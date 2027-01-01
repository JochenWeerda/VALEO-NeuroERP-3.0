"""Tenant-scoped audit events for mandate decisions."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from app.services.customer_mandate_policy import CustomerMandate, MandateDecision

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
