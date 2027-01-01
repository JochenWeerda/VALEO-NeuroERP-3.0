from datetime import datetime, timezone
import pytest
from app.services.customer_mandate_audit import build_mandate_audit_event
from app.services.customer_mandate_policy import CustomerMandate, MandateDecision

@pytest.fixture
def mandate():
    return CustomerMandate(mandate_id="m-1", mandate_version=2, tenant_id="t-1", customer_id="c-1",
        advisor_actor_id="rep-1", granted_by_actor_id="owner-1",
        permissions=frozenset({"rations.read"}), valid_from=datetime(2026,1,1,tzinfo=timezone.utc),
        purpose="feeding_advice")

def test_audit_event_is_tenant_scoped_and_excludes_payload(mandate):
    event=build_mandate_audit_event(event_id="e-1", mandate=mandate, actor_id="rep-1",
        action="rations.read", decision=MandateDecision(False,"MANDATE_REVOKED","private reason"),
        now=datetime(2027,1,1,tzinfo=timezone.utc))
    record=event.to_audit_record()
    assert record["tenant_id"]=="t-1" and record["customer_id"]=="c-1"
    assert record["allowed"] is False and record["decision_code"]=="MANDATE_REVOKED"
    assert "private reason" not in repr(record) and record["event_at"].endswith("+00:00")

@pytest.mark.parametrize("value", ["", " "])
def test_audit_event_rejects_missing_context(mandate, value):
    with pytest.raises(ValueError, match="MANDATE_AUDIT_CONTEXT_INCOMPLETE"):
        build_mandate_audit_event(event_id=value, mandate=mandate, actor_id="rep-1",
            action="read", decision=MandateDecision(True,"MANDATE_ALLOWED","ok"))
