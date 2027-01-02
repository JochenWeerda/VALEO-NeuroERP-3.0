"""Fail-closed contract for customer mandates in feeding advice.

Persistence and HTTP layers must call evaluate_customer_mandate immediately
before reads, calculations, draft writes, AI jobs and offer projections.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

class CustomerMandatePermission(str, Enum):
    READ_RATIONS = "rations.read"
    CALCULATE_RATIONS = "rations.calculate"
    WRITE_DRAFTS = "rations.drafts.write"
    AI_ADVICE = "rations.ai.advice"
    PERSONALIZED_OFFERS = "offers.personalized"

@dataclass(frozen=True)
class CustomerMandate:
    mandate_id: str
    mandate_version: int
    tenant_id: str
    customer_id: str
    advisor_actor_id: str
    granted_by_actor_id: str
    permissions: frozenset[str]
    valid_from: datetime
    purpose: str
    valid_until: datetime | None = None
    revoked_at: datetime | None = None
    policy_version: str = "f25-v1"

@dataclass(frozen=True)
class MandateDecision:
    allowed: bool
    code: str
    reason: str

def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("mandate timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)

def evaluate_customer_mandate(
    mandate: CustomerMandate | None, *, tenant_id: str, customer_id: str,
    advisor_actor_id: str, customer_actor_id: str, assigned_advisor_id: str,
    permission: CustomerMandatePermission | str,
    now: datetime | None = None,
) -> MandateDecision:
    """Evaluate one request against the exact customer mandate.

    Every failure is explicit and deny-by-default. The caller supplies tenant
    and customer from authenticated context, never from a client payload.
    """
    requested = permission.value if isinstance(permission, CustomerMandatePermission) else permission
    if mandate is None:
        return MandateDecision(False, "MANDATE_REQUIRED", "Kein aktives Kundenmandat vorhanden.")
    if type(mandate.mandate_version) is not int or mandate.mandate_version < 1:
        return MandateDecision(False, "MANDATE_INVALID", "Ungültige Mandatsversion.")
    identities = (tenant_id, customer_id, advisor_actor_id, mandate.mandate_id,
                  customer_actor_id, assigned_advisor_id, mandate.granted_by_actor_id)
    if any(not isinstance(key, str) or not key or key.strip() != key for key in identities):
        return MandateDecision(False, "MANDATE_CONTEXT_INCOMPLETE", "Mandatskontext ist unvollständig.")
    # Match the consulting API subject rules even if both records share a fallback.
    actors = (customer_actor_id, advisor_actor_id, assigned_advisor_id, mandate.granted_by_actor_id)
    if any(not actor.isprintable() or actor.casefold() == "unknown" for actor in actors):
        return MandateDecision(False, "MANDATE_CONTEXT_INCOMPLETE", "Eindeutige Benutzerkennung erforderlich.")
    if mandate.tenant_id != tenant_id:
        return MandateDecision(False, "MANDATE_TENANT_MISMATCH", "Mandant des Mandats stimmt nicht überein.")
    if mandate.customer_id != customer_id:
        return MandateDecision(False, "MANDATE_CUSTOMER_MISMATCH", "Kunde des Mandats stimmt nicht überein.")
    if mandate.advisor_actor_id != advisor_actor_id or assigned_advisor_id != advisor_actor_id:
        return MandateDecision(False, "MANDATE_ADVISOR_MISMATCH", "Außendienst ist nicht der freigeschaltete Akteur.")
    if mandate.granted_by_actor_id == advisor_actor_id:
        return MandateDecision(False, "MANDATE_SELF_GRANT", "Der freigeschaltete Akteur darf sich nicht selbst autorisieren.")
    if mandate.granted_by_actor_id != customer_actor_id:
        return MandateDecision(False, "MANDATE_GRANTOR_MISMATCH", "Kundenfreigabe fehlt.")
    if mandate.revoked_at is not None:
        return MandateDecision(False, "MANDATE_REVOKED", "Das Mandat wurde widerrufen.")
    if not isinstance(mandate.purpose, str) or not mandate.purpose.strip():
        return MandateDecision(False, "MANDATE_PURPOSE_REQUIRED", "Zweckbindung des Mandats fehlt.")
    if mandate.policy_version != "f25-v1" or not isinstance(requested, str):
        return MandateDecision(False, "MANDATE_INVALID", "Ungültiger Mandatsvertrag.")
    known = {item.value for item in CustomerMandatePermission}
    if (not isinstance(mandate.permissions, frozenset) or not mandate.permissions <= known
            or requested not in mandate.permissions):
        return MandateDecision(False, "MANDATE_PERMISSION_MISSING", f"Berechtigung {requested} fehlt.")
    offer = CustomerMandatePermission.PERSONALIZED_OFFERS.value
    purpose_rights = {
        "personalized_offers": {offer},
        "feeding_advice": {
            CustomerMandatePermission.READ_RATIONS.value,
            CustomerMandatePermission.CALCULATE_RATIONS.value,
            CustomerMandatePermission.WRITE_DRAFTS.value,
            CustomerMandatePermission.AI_ADVICE.value,
        },
    }
    if not mandate.permissions <= purpose_rights.get(mandate.purpose, set()):
        return MandateDecision(False, "MANDATE_PURPOSE_MISMATCH", "Zweck stimmt nicht überein.")
    current = _utc(now if now is not None else datetime.now(timezone.utc))
    if current < _utc(mandate.valid_from):
        return MandateDecision(False, "MANDATE_NOT_YET_VALID", "Das Mandat ist noch nicht gültig.")
    if mandate.valid_until is not None and current >= _utc(mandate.valid_until):
        return MandateDecision(False, "MANDATE_EXPIRED", "Das Mandat ist abgelaufen.")
    return MandateDecision(True, "MANDATE_ALLOWED", "Mandat und Zweckbindung sind gültig.")


def require_ration_operation(
    mandate: CustomerMandate | None, *, tenant_id: str, customer_id: str,
    customer_actor_id: str, advisor_actor_id: str, assigned_advisor_id: str,
    automated: bool, save_draft: bool, now: datetime | None = None,
) -> MandateDecision:
    """Use fresh server-side context at calculation and again under lock at save.

    Automated operations additionally need the separate ERP autonomy gate.
    """
    if type(automated) is not bool or type(save_draft) is not bool:
        raise PermissionError("MANDATE_INVALID")
    rights = CustomerMandatePermission
    required = [rights.READ_RATIONS, rights.CALCULATE_RATIONS]
    if automated:
        required.append(rights.AI_ADVICE)
    if save_draft:
        required.append(rights.WRITE_DRAFTS)
    for right in required:
        decision = evaluate_customer_mandate(
            mandate, tenant_id=tenant_id, customer_id=customer_id,
            customer_actor_id=customer_actor_id, advisor_actor_id=advisor_actor_id,
            assigned_advisor_id=assigned_advisor_id, permission=right, now=now,
        )
        if not decision.allowed:
            raise PermissionError(decision.code)
    return decision


@dataclass(frozen=True)
class GroupMandateContext:
    mandate: CustomerMandate
    customer_id: str
    customer_actor_id: str
    assigned_advisor_id: str


def create_advisor_draft(
    db: Session, *, tenant_id: str, advisor_id: str, group_id: str,
    name: str, components: list[dict[str, Any]],
    load_context: Callable[[Session, str, str, str, bool], GroupMandateContext | None],
) -> dict[str, Any]:
    """Manual advisor path. Caller supplies an isolated session and trusted resolver.

    Resolve the group's current customer, grantor, assignment and mandate from
    server data. On the second read the resolver must lock those rows in this
    session until the lifecycle service commits. Never accept a client resolver.
    """
    from app.core.uuid7 import uuid7
    from app.services.customer_mandate_audit import build_mandate_audit_event
    from math import isfinite
    from sqlalchemy import text
    from app.services.feeding_ration_editor_service import FeedingRationEditorService
    from app.services.rations_lifecycle_service import RationLifecycleService

    if not name.strip() or len(name) > 240 or not components:
        raise ValueError("INVALID_DRAFT")
    items = []
    for row in components:
        feed, amount = row.get("feed_id"), row.get("kg_fm")
        if (not isinstance(feed, str) or not feed.strip() or type(amount) not in (int, float)
                or not isfinite(amount) or amount <= 0):
            raise ValueError("INVALID_COMPONENT")
        items.append({"feed_id": feed, "kg_fm": amount})
    lifecycle = RationLifecycleService(db, tenant_id, advisor_id)

    def authorize(lock: bool) -> tuple[GroupMandateContext, str, MandateDecision]:
        context = load_context(db, tenant_id, group_id, advisor_id, lock)
        if context is None:
            raise PermissionError("MANDATE_REQUIRED")
        # Delegation always requires an explicit grant, even for a group creator.
        query = """
            SELECT g.business_id
            FROM domain_agrar.feeding_groups g
            JOIN domain_agrar.feeding_businesses b
              ON b.tenant_id=g.tenant_id AND b.id=g.business_id
            JOIN domain_crm.customers c
              ON c.tenant_id=b.tenant_id AND c.business_partner_id=b.business_partner_id
            JOIN domain_agrar.feeding_business_grants a
              ON a.tenant_id=b.tenant_id AND a.business_id=b.id
            WHERE g.tenant_id=:tenant AND g.id=:group_id AND g.active AND b.active
              AND c.id=:customer AND c.is_active IS TRUE AND c.deleted_at IS NULL AND a.subject=:advisor
              AND a.scope IN ('write','approve','admin') AND a.revoked_at IS NULL
              AND a.valid_from <= clock_timestamp()
              AND (a.valid_until IS NULL OR a.valid_until > clock_timestamp())
            ORDER BY a.id LIMIT 1
        """
        if lock:
            query += " FOR SHARE OF g, b, a, c"
        binding = db.execute(text(query), {
            "tenant": tenant_id, "group_id": group_id,
            "customer": context.customer_id, "advisor": advisor_id,
        }).scalar_one_or_none()
        if not binding:
            raise PermissionError("GROUP_WRITE_REQUIRED")
        decision = require_ration_operation(
            context.mandate, tenant_id=tenant_id, customer_id=context.customer_id,
            customer_actor_id=context.customer_actor_id, advisor_actor_id=advisor_id,
            assigned_advisor_id=context.assigned_advisor_id, automated=False, save_draft=True,
        )
        return context, binding, decision

    try:
        initial = authorize(False)
        result = FeedingRationEditorService(db, tenant_id, advisor_id).evaluate(
            group_id=group_id, requirement_profile_id=None, components=items,
        )
        locked = authorize(True)
        if locked != initial:
            raise PermissionError("MANDATE_CONTEXT_CHANGED")
        audit = build_mandate_audit_event(
            event_id=str(uuid7()), mandate=locked[0].mandate, actor_id=advisor_id,
            action=CustomerMandatePermission.WRITE_DRAFTS.value, decision=locked[2],
        )
        return lifecycle.create_ration(
            mandate_event=audit,
            group_id=group_id, name=name, description=None, source="editor", comment=None,
            snapshot={"components": items, "requirement_profile_id": result["requirement_profile_id"],
                      "mandate_id": initial[0].mandate.mandate_id,
                      "mandate_version": initial[0].mandate.mandate_version},
        )
    except Exception:
        db.rollback()
        raise


def revoke_customer_mandate(
    mandate: CustomerMandate, *, tenant_id: str, customer_id: str,
    customer_actor_id: str, expected_id: str, expected_version: int, now: datetime,
) -> CustomerMandate:
    """Apply a customer revocation to a server-loaded mandate under caller's lock.

    The granting customer can withdraw even after reassignment or expiry.
    Persist the returned revision and its audit event in one transaction.
    """
    identities = (tenant_id, customer_id, customer_actor_id, expected_id)
    if any(not isinstance(key, str) or not key or key.strip() != key
           or not key.isprintable() or key.casefold() == "unknown" for key in identities):
        raise PermissionError("MANDATE_CONTEXT_INCOMPLETE")
    if (mandate.tenant_id != tenant_id or mandate.customer_id != customer_id
            or mandate.granted_by_actor_id != customer_actor_id
            or mandate.advisor_actor_id == customer_actor_id
            or mandate.mandate_id != expected_id):
        raise PermissionError("MANDATE_ACCESS_DENIED")
    if (type(expected_version) is not int or expected_version < 1
            or type(mandate.mandate_version) is not int
            or expected_version != mandate.mandate_version):
        raise ValueError("MANDATE_VERSION_CONFLICT")
    if mandate.revoked_at is not None:
        return mandate
    return replace(mandate, mandate_version=expected_version + 1, revoked_at=_utc(now))


def issue_customer_mandate(
    *, tenant_id: str, customer_id: str, customer_actor_id: str,
    assigned_advisor_id: str, selection: dict[str, Any], now: datetime,
) -> CustomerMandate:
    """Build a first revision from explicit portal choices and trusted server context.

    Resolve the current assignment under lock before calling. Only selection is
    client input. The caller must persist the revision and audit atomically.
    """
    from uuid import uuid4

    fields = {"advisor_id", "purpose", "permissions", "confirmed", "valid_until"}
    if type(selection) is not dict or set(selection) != fields or selection["confirmed"] is not True:
        raise ValueError("MANDATE_SELECTION_INVALID")
    if type(selection["advisor_id"]) is not str or selection["advisor_id"] != assigned_advisor_id:
        raise PermissionError("MANDATE_ADVISOR_MISMATCH")
    chosen = selection["permissions"]
    if (type(chosen) is not list or not chosen or len(chosen) > len(CustomerMandatePermission)
            or any(type(item) is not str for item in chosen) or len(set(chosen)) != len(chosen)):
        raise ValueError("MANDATE_SELECTION_INVALID")
    start = _utc(now)
    expiry = selection["valid_until"]
    if expiry is not None:
        if type(expiry) is not str or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3}0*)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)", expiry
        ):
            raise ValueError("MANDATE_EXPIRY_INVALID")
        try:
            expiry = _utc(datetime.fromisoformat(expiry.replace("Z", "+00:00")))
        except (ValueError, OverflowError) as exc:
            raise ValueError("MANDATE_EXPIRY_INVALID") from exc
        if expiry <= start:
            raise ValueError("MANDATE_EXPIRY_INVALID")
    mandate = CustomerMandate(
        mandate_id=str(uuid4()), mandate_version=1, tenant_id=tenant_id,
        customer_id=customer_id, advisor_actor_id=assigned_advisor_id,
        granted_by_actor_id=customer_actor_id, permissions=frozenset(chosen),
        valid_from=start, valid_until=expiry, purpose=selection["purpose"],
    )
    for right in chosen:
        decision = evaluate_customer_mandate(
            mandate, tenant_id=tenant_id, customer_id=customer_id,
            advisor_actor_id=assigned_advisor_id, customer_actor_id=customer_actor_id,
            assigned_advisor_id=assigned_advisor_id, permission=right, now=start,
        )
        if not decision.allowed:
            raise PermissionError(decision.code)
    if mandate.purpose == "feeding_advice":
        required = {"rations.read"}
        if mandate.permissions & {"rations.drafts.write", "rations.ai.advice"}:
            required.add("rations.calculate")
        if not required <= mandate.permissions:
            raise ValueError("MANDATE_SELECTION_INCOMPLETE")
    return mandate


def feeding_mandate_receipt(
    mandate: CustomerMandate, *, tenant_id: str, customer_id: str,
    customer_actor_id: str, assigned_advisor_id: str, now: datetime,
) -> dict[str, Any]:
    """Serialize a committed portal revision for its granting customer only."""
    identities = (tenant_id, customer_id, customer_actor_id, mandate.advisor_actor_id, mandate.mandate_id)
    if (any(type(key) is not str or not key or key.strip() != key or not key.isprintable()
            or key.casefold() == "unknown" for key in identities)
            or mandate.tenant_id != tenant_id or mandate.customer_id != customer_id
            or mandate.granted_by_actor_id != customer_actor_id
            or mandate.advisor_actor_id == customer_actor_id or mandate.purpose != "feeding_advice"):
        raise PermissionError("MANDATE_ACCESS_DENIED")
    version = mandate.mandate_version
    if type(version) is not int or not 1 <= version <= 2**53 - 1:
        raise ValueError("MANDATE_VERSION_INVALID")
    receipt = dict(mandate_id=mandate.mandate_id, mandate_version=version,
                   advisor_id=mandate.advisor_actor_id, purpose=mandate.purpose)
    if mandate.revoked_at is not None:
        if version < 2 or _utc(mandate.revoked_at) > _utc(now):
            raise ValueError("MANDATE_REVOCATION_INVALID")
        return dict(receipt, status="revoked")
    if version != 1:
        raise ValueError("MANDATE_VERSION_INVALID")
    decision = evaluate_customer_mandate(
        mandate, tenant_id=tenant_id, customer_id=customer_id, customer_actor_id=customer_actor_id,
        advisor_actor_id=mandate.advisor_actor_id, assigned_advisor_id=assigned_advisor_id,
        permission=CustomerMandatePermission.READ_RATIONS, now=now,
    )
    if not decision.allowed:
        raise PermissionError(decision.code)
    expiry = None
    if mandate.valid_until is not None:
        timestamp = _utc(mandate.valid_until)
        if timestamp.microsecond % 1000:
            raise ValueError("MANDATE_EXPIRY_PRECISION")
        expiry = timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return dict(receipt, status="active", permissions=sorted(mandate.permissions), valid_until=expiry)
