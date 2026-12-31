"""Fail-closed contract for customer mandates in feeding advice.

Persistence and HTTP layers must call evaluate_customer_mandate immediately
before reads, calculations, draft writes, AI jobs and offer projections.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class CustomerMandatePermission(str, Enum):
    READ_RATIONS = "rations.read"
    CALCULATE_RATIONS = "rations.calculate"
    WRITE_DRAFTS = "rations.drafts.write"
    AI_ADVICE = "rations.ai.advice"
    PERSONALIZED_OFFERS = "offers.personalized"

@dataclass(frozen=True)
class CustomerMandate:
    mandate_id: str
    tenant_id: str
    customer_id: str
    advisor_actor_id: str
    granted_by_actor_id: str
    permissions: frozenset[str]
    valid_from: datetime
    valid_until: datetime | None = None
    revoked_at: datetime | None = None
    purpose: str = "feeding_advice"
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
    advisor_actor_id: str, permission: CustomerMandatePermission | str,
    now: datetime | None = None,
) -> MandateDecision:
    """Evaluate one request against the exact customer mandate.

    Every failure is explicit and deny-by-default. The caller supplies tenant
    and customer from authenticated context, never from a client payload.
    """
    requested = permission.value if isinstance(permission, CustomerMandatePermission) else str(permission)
    if mandate is None:
        return MandateDecision(False, "MANDATE_REQUIRED", "Kein aktives Kundenmandat vorhanden.")
    if not all((tenant_id, customer_id, advisor_actor_id, mandate.mandate_id)):
        return MandateDecision(False, "MANDATE_CONTEXT_INCOMPLETE", "Mandatskontext ist unvollständig.")
    if mandate.tenant_id != tenant_id:
        return MandateDecision(False, "MANDATE_TENANT_MISMATCH", "Mandant des Mandats stimmt nicht überein.")
    if mandate.customer_id != customer_id:
        return MandateDecision(False, "MANDATE_CUSTOMER_MISMATCH", "Kunde des Mandats stimmt nicht überein.")
    if mandate.advisor_actor_id != advisor_actor_id:
        return MandateDecision(False, "MANDATE_ADVISOR_MISMATCH", "Außendienst ist nicht der freigeschaltete Akteur.")
    if mandate.granted_by_actor_id == advisor_actor_id:
        return MandateDecision(False, "MANDATE_SELF_GRANT", "Der freigeschaltete Akteur darf sich nicht selbst autorisieren.")
    if mandate.revoked_at is not None:
        return MandateDecision(False, "MANDATE_REVOKED", "Das Mandat wurde widerrufen.")
    if not mandate.purpose.strip():
        return MandateDecision(False, "MANDATE_PURPOSE_REQUIRED", "Zweckbindung des Mandats fehlt.")
    if requested not in mandate.permissions:
        return MandateDecision(False, "MANDATE_PERMISSION_MISSING", f"Berechtigung {requested} fehlt.")
    current = _utc(now or datetime.now(timezone.utc))
    if current < _utc(mandate.valid_from):
        return MandateDecision(False, "MANDATE_NOT_YET_VALID", "Das Mandat ist noch nicht gültig.")
    if mandate.valid_until is not None and current >= _utc(mandate.valid_until):
        return MandateDecision(False, "MANDATE_EXPIRED", "Das Mandat ist abgelaufen.")
    return MandateDecision(True, "MANDATE_ALLOWED", "Mandat und Zweckbindung sind gültig.")
