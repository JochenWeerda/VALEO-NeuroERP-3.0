import json
from dataclasses import replace
from unittest.mock import Mock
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


@pytest.mark.parametrize("fail_audit", [False, True])
def test_delegation_written_with_draft_before_commit(mandate, monkeypatch, fail_audit):
    from app.services.customer_mandate_policy import GroupMandateContext, create_advisor_draft
    from app.services.feeding_ration_editor_service import FeedingRationEditorService
    from app.services.rations_lifecycle_service import RationLifecycleService

    grant = replace(mandate, permissions=frozenset({
        "rations.read", "rations.calculate", "rations.drafts.write",
    }))
    context = GroupMandateContext(grant, "c-1", "owner-1", "rep-1")
    db = Mock()
    events = []

    def execute(query, params):
        result = Mock()
        result.scalar_one_or_none.return_value = "farm"
        result.scalar_one.return_value = 0
        result.mappings.return_value.first.return_value = {"group_id": "g"}
        result.mappings.return_value.one.return_value = {"id": params.get("id")}
        if "INSERT INTO domain_agrar.ration_audit_events" in str(query):
            db.commit.assert_not_called()
            events.append(params)
            if fail_audit:
                raise RuntimeError("audit unavailable")
        return result

    db.execute.side_effect = execute
    monkeypatch.setattr(FeedingRationEditorService, "evaluate", Mock(return_value={"requirement_profile_id": "p"}))
    monkeypatch.setattr(RationLifecycleService, "get_ration", Mock(return_value={"status": "draft"}))
    args = dict(tenant_id="t-1", advisor_id="rep-1", group_id="g", name="Draft",
                components=[{"feed_id": "hay", "kg_fm": 2}], load_context=lambda *_: context)
    if fail_audit:
        with pytest.raises(RuntimeError, match="audit unavailable"):
            create_advisor_draft(db, **args)
        db.rollback.assert_called_once_with()
        db.commit.assert_not_called()
    else:
        assert create_advisor_draft(db, **args) == {"status": "draft"}
        db.commit.assert_called_once_with()
    event, = events
    assert event["event_type"] == "version_created"
    evidence = json.loads(event["delta"])["delegation"]
    assert evidence["actor_id"] == event["actor"] == "rep-1"
    assert evidence["tenant_id"] == event["tenant_id"] == "t-1"
    assert evidence["customer_id"] == "c-1"
    assert evidence["mandate_id"] == "m-1" and evidence["mandate_version"] == 2
    assert evidence["allowed"] is True and evidence["action"] == "rations.drafts.write"
    assert "components" not in evidence and "reason" not in evidence


@pytest.mark.parametrize("change", [
    {"tenant_id": "other"}, {"actor_id": "other"}, {"mandate_version": 3},
    {"allowed": False}, {"action": "rations.read"}, {"decision_code": "MANDATE_REVOKED"},
])
def test_reject_inconsistent_evidence_before_version_write(mandate, change):
    from app.services.rations_lifecycle_service import RationLifecycleService

    event = build_mandate_audit_event(
        event_id="e", mandate=mandate, actor_id="rep-1", action="rations.drafts.write",
        decision=MandateDecision(True, "MANDATE_ALLOWED", "ok"),
    )
    db = Mock()
    with pytest.raises(PermissionError, match="MANDATE_AUDIT_MISMATCH"):
        RationLifecycleService(db, "t-1", "rep-1")._create_version_locked(
            ration_id="r", snapshot={"mandate_id": "m-1", "mandate_version": 2},
            source="editor", comment=None, based_on_version_id=None,
            expected_latest_version_no=0, mandate_event=replace(event, **change),
        )
    db.execute.assert_not_called()
