"""Tenant-scoped audit events for mandate decisions."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Protocol, TYPE_CHECKING
from uuid import uuid4
from app.services.customer_mandate_policy import (
    CustomerMandate, MandateDecision, feeding_mandate_receipt,
    issue_customer_mandate, revoke_customer_mandate,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

@dataclass(frozen=True)
class MandateAuditEvent:
    event_id: str
    event_at: datetime
    tenant_id: str
    customer_id: str
    mandate_id: str
    mandate_version: int
    actor_id: str
    action: str
    allowed: bool
    decision_code: str
    policy_version: str
    def to_audit_record(self) -> dict[str, Any]:
        record = asdict(self)
        record["event_at"] = self.event_at.astimezone(timezone.utc).isoformat()
        return record

def build_mandate_audit_event(*, event_id: str, mandate: CustomerMandate,
    actor_id: str, action: str, decision: MandateDecision,
    now: datetime | None = None) -> MandateAuditEvent:
    if not event_id.strip() or not actor_id.strip() or not action.strip():
        raise ValueError("MANDATE_AUDIT_CONTEXT_INCOMPLETE")
    at = now or datetime.now(timezone.utc)
    if at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("MANDATE_AUDIT_TIMEZONE_REQUIRED")
    return MandateAuditEvent(event_id=event_id, event_at=at,
        tenant_id=mandate.tenant_id, customer_id=mandate.customer_id,
        mandate_id=mandate.mandate_id, mandate_version=mandate.mandate_version,
        actor_id=actor_id, action=action, allowed=decision.allowed,
        decision_code=decision.code, policy_version=mandate.policy_version)


class WithdrawalStore(Protocol):
    """All operations use the supplied session and never commit independently."""

    def load_for_update(self, db: "Session", tenant_id: str, customer_id: str,
                        mandate_id: str) -> CustomerMandate | None: ...

    def append_revision(self, db: "Session", previous_version: int,
                        revision: CustomerMandate) -> int: ...

    def append_event(self, db: "Session", event: MandateAuditEvent) -> int: ...


def withdraw_mandate(db: "Session", store: WithdrawalStore, *, tenant_id: str,
                      customer_id: str, customer_actor_id: str, expected_id: str,
                      expected_version: int) -> CustomerMandate:
    """Own a fresh session transaction. Caller supplies authenticated identities."""
    with db.begin():
        current = store.load_for_update(db, tenant_id, customer_id, expected_id)
        if current is None:
            raise PermissionError("MANDATE_ACCESS_DENIED")
        revision = revoke_customer_mandate(
            current, tenant_id=tenant_id, customer_id=customer_id,
            customer_actor_id=customer_actor_id, expected_id=expected_id,
            expected_version=expected_version, now=datetime.now(timezone.utc),
        )
        if revision is current:
            return current
        event = build_mandate_audit_event(
            event_id=str(uuid4()), mandate=revision, actor_id=customer_actor_id,
            action="mandate.revoke", now=revision.revoked_at,
            decision=MandateDecision(True, "MANDATE_WITHDRAWAL_ALLOWED", "Widerruf erlaubt."),
        )
        written = store.append_revision(db, current.mandate_version, revision)
        if type(written) is not int or written != 1:
            raise RuntimeError("MANDATE_REVISION_WRITE_FAILED")
        recorded = store.append_event(db, event)
        if type(recorded) is not int or recorded != 1:
            raise RuntimeError("MANDATE_AUDIT_WRITE_FAILED")
    return revision


class GrantStore(WithdrawalStore, Protocol):
    """Lock the active customer, owner binding and advisor until commit.

    append_revision with previous_version zero must atomically reject a
    competing active grant for this customer, advisor and purpose.
    load_for_update must read flushed storage, bypassing cached objects.
    """

    def lock_assignment(self, db: "Session", tenant_id: str, customer_id: str,
                        customer_actor_id: str) -> str | None: ...


def grant_feeding_mandate(db: "Session", store: GrantStore, *, tenant_id: str,
                          customer_id: str, customer_actor_id: str,
                          selection: dict[str, Any]) -> dict[str, Any]:
    """Use authenticated server identities and return only after commit."""
    with db.begin():
        advisor = store.lock_assignment(db, tenant_id, customer_id, customer_actor_id)
        if type(advisor) is not str or not advisor.strip():
            raise PermissionError("MANDATE_ACCESS_DENIED")
        revision = issue_customer_mandate(
            tenant_id=tenant_id, customer_id=customer_id, customer_actor_id=customer_actor_id,
            assigned_advisor_id=advisor, selection=selection, now=datetime.now(timezone.utc),
        )
        written = store.append_revision(db, 0, revision)
        if type(written) is not int or written != 1:
            raise RuntimeError("MANDATE_REVISION_WRITE_FAILED")
        event = build_mandate_audit_event(
            event_id=str(uuid4()), mandate=revision, actor_id=customer_actor_id,
            action="mandate.grant", now=revision.valid_from,
            decision=MandateDecision(True, "MANDATE_GRANT_ALLOWED", "Freigabe erteilt."),
        )
        recorded = store.append_event(db, event)
        if type(recorded) is not int or recorded != 1:
            raise RuntimeError("MANDATE_AUDIT_WRITE_FAILED")
        stored = store.load_for_update(db, tenant_id, customer_id, revision.mandate_id)
        if stored != revision:
            raise RuntimeError("MANDATE_REVISION_MISMATCH")
        receipt = feeding_mandate_receipt(
            stored, tenant_id=tenant_id, customer_id=customer_id, customer_actor_id=customer_actor_id,
            assigned_advisor_id=advisor, now=datetime.now(timezone.utc),
        )
    return receipt
