"""Tenant-scoped audit events for mandate decisions."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Protocol, TYPE_CHECKING
from uuid import uuid4
from app.services.customer_mandate_policy import CustomerMandate, MandateDecision, revoke_customer_mandate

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
