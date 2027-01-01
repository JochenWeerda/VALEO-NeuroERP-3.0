from datetime import datetime, timedelta, timezone
import pytest
from app.services.customer_mandate_policy import CustomerMandate, CustomerMandatePermission, evaluate_customer_mandate

NOW = datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)

def mandate(**changes):
    values = {
        "mandate_id": "mandate-1", "mandate_version": 7, "tenant_id": "tenant-a", "customer_id": "customer-7",
        "advisor_actor_id": "advisor-3", "granted_by_actor_id": "customer-7",
        "permissions": frozenset({p.value for p in (
            CustomerMandatePermission.READ_RATIONS, CustomerMandatePermission.CALCULATE_RATIONS,
            CustomerMandatePermission.WRITE_DRAFTS, CustomerMandatePermission.AI_ADVICE)}),
        "valid_from": NOW - timedelta(days=1), "valid_until": NOW + timedelta(days=30),
        "purpose": "feeding_advice",
    }
    values.update(changes)
    return CustomerMandate(**values)

@pytest.mark.parametrize(("kwargs", "code"), [
    ({"mandate": mandate(granted_by_actor_id="other")}, "MANDATE_GRANTOR_MISMATCH"),
    ({"mandate": mandate(purpose="marketing")}, "MANDATE_PURPOSE_MISMATCH"),
    ({"mandate": mandate(permissions=frozenset({"admin"})), "permission": "admin"}, "MANDATE_PERMISSION_MISSING"),
    ({"mandate": mandate(permissions="rations.calculate")}, "MANDATE_PERMISSION_MISSING"),
    *[({"mandate": mandate(mandate_version=value)}, "MANDATE_INVALID")
      for value in (None, True, 0, -1, 1.5, "7")],
    ({"mandate": mandate(policy_version="v0")}, "MANDATE_INVALID"),
    ({"mandate": None}, "MANDATE_REQUIRED"),
    ({"tenant_id": "tenant-b"}, "MANDATE_TENANT_MISMATCH"),
    ({"customer_id": "customer-8"}, "MANDATE_CUSTOMER_MISMATCH"),
    ({"advisor_actor_id": "advisor-9"}, "MANDATE_ADVISOR_MISMATCH"),
    ({"permission": "offers.personalized"}, "MANDATE_PERMISSION_MISSING"),
    ({"mandate": mandate(granted_by_actor_id="advisor-3")}, "MANDATE_SELF_GRANT"),
    ({"mandate": mandate(revoked_at=NOW - timedelta(minutes=1))}, "MANDATE_REVOKED"),
    ({"mandate": mandate(valid_from=NOW + timedelta(minutes=1))}, "MANDATE_NOT_YET_VALID"),
    ({"mandate": mandate(valid_until=NOW)}, "MANDATE_EXPIRED"),
    ({"mandate": mandate(purpose="   ")}, "MANDATE_PURPOSE_REQUIRED"),
])
def test_mandate_denies_out_of_scope_requests(kwargs, code):
    values = {"mandate": mandate(), "tenant_id": "tenant-a", "customer_id": "customer-7",
              "advisor_actor_id": "advisor-3", "permission": CustomerMandatePermission.CALCULATE_RATIONS, "now": NOW}
    values.update(kwargs)
    decision = evaluate_customer_mandate(customer_actor_id="customer-7", assigned_advisor_id="advisor-3", **values)
    assert not decision.allowed
    assert decision.code == code

def test_mandate_allows_calculation_for_exact_customer_and_advisor():
    decision = evaluate_customer_mandate(mandate(), customer_actor_id="customer-7", assigned_advisor_id="advisor-3", tenant_id="tenant-a", customer_id="customer-7",
                                         advisor_actor_id="advisor-3",
                                         permission=CustomerMandatePermission.CALCULATE_RATIONS, now=NOW)
    assert decision.allowed
    assert decision.code == "MANDATE_ALLOWED"

def test_ai_permission_is_separate_from_offer_permission():
    decision = evaluate_customer_mandate(mandate(), customer_actor_id="customer-7", assigned_advisor_id="advisor-3", tenant_id="tenant-a", customer_id="customer-7",
                                         advisor_actor_id="advisor-3", permission=CustomerMandatePermission.PERSONALIZED_OFFERS, now=NOW)
    assert decision.code == "MANDATE_PERMISSION_MISSING"

def test_naive_timestamp_is_rejected_fail_closed():
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluate_customer_mandate(mandate(), customer_actor_id="customer-7", assigned_advisor_id="advisor-3", tenant_id="tenant-a", customer_id="customer-7",
                                  advisor_actor_id="advisor-3", permission=CustomerMandatePermission.READ_RATIONS,
                                  now=datetime(2026, 12, 31, 14, 0))


def test_recheck_before_draft_write():
    from app.services.customer_mandate_policy import require_ration_operation

    context = dict(tenant_id="tenant-a", customer_id="customer-7", customer_actor_id="customer-7",
                   advisor_actor_id="advisor-3", assigned_advisor_id="advisor-3", now=NOW)
    require_ration_operation(mandate(), automated=True, save_draft=False, **context)
    with pytest.raises(PermissionError, match="REVOKED"):
        require_ration_operation(mandate(revoked_at=NOW), automated=True, save_draft=True, **context)
    for right in mandate().permissions:
        limited = mandate(permissions=mandate().permissions - {right})
        with pytest.raises(PermissionError, match="PERMISSION_MISSING"):
            require_ration_operation(limited, automated=True, save_draft=True, **context)
    context["assigned_advisor_id"] = "new-advisor"
    with pytest.raises(PermissionError, match="ADVISOR_MISMATCH"):
        require_ration_operation(mandate(), automated=False, save_draft=True, **context)


@pytest.mark.parametrize("subject", ["unknown", "UNKNOWN", "user\x00id", "user\u200bid"])
@pytest.mark.parametrize("role", ["customer", "advisor"])
def test_matching_fallback_subject_cannot_authorize_draft(subject, role):
    from app.services.customer_mandate_policy import require_ration_operation

    customer = subject if role == "customer" else "customer-7"
    advisor = subject if role == "advisor" else "advisor-3"
    grant = mandate(granted_by_actor_id=customer, advisor_actor_id=advisor)
    with pytest.raises(PermissionError, match="MANDATE_CONTEXT_INCOMPLETE"):
        require_ration_operation(
            grant, tenant_id="tenant-a", customer_id="customer-7",
            customer_actor_id=customer, advisor_actor_id=advisor,
            assigned_advisor_id=advisor, automated=True, save_draft=True, now=NOW,
        )


@pytest.mark.parametrize(("purpose", "requested", "permissions", "allowed"), [
    ("feeding_advice", "rations.read", {"rations.read", "offers.personalized"}, False),
    ("personalized_offers", "offers.personalized", {"rations.read", "offers.personalized"}, False),
    ("personalized_offers", "offers.personalized", {"offers.personalized"}, True),
    ("feeding_advice", "rations.read", {"rations.read"}, True),
])
def test_mandate_permissions_belong_to_one_purpose(purpose, requested, permissions, allowed):
    decision = evaluate_customer_mandate(
        mandate(purpose=purpose, permissions=frozenset(permissions)),
        tenant_id="tenant-a", customer_id="customer-7", customer_actor_id="customer-7",
        advisor_actor_id="advisor-3", assigned_advisor_id="advisor-3", permission=requested, now=NOW,
    )
    assert decision.allowed is allowed
    assert decision.code == ("MANDATE_ALLOWED" if allowed else "MANDATE_PURPOSE_MISMATCH")


@pytest.mark.parametrize("event", ["ok", "missing", "revoked", "reassigned", "replaced", "lost_write", "business_changed", "unbound"])
def test_advisor_draft_reloads_authority_before_write(event):
    from dataclasses import replace
    from unittest.mock import Mock, patch
    from app.services.customer_mandate_policy import GroupMandateContext, create_advisor_draft
    from app.services.feeding_ration_editor_service import FeedingRationEditorService
    from app.services.rations_lifecycle_service import RationLifecycleService

    db = Mock()
    db.execute.return_value.scalar_one_or_none.side_effect = [
        None if event == "unbound" else "farm",
        {"lost_write": None, "business_changed": "other"}.get(event, "farm"),
    ]
    first = GroupMandateContext(mandate(valid_until=None), "customer-7", "customer-7", "advisor-3")
    second = {
        "revoked": replace(first, mandate=replace(first.mandate, revoked_at=NOW)),
        "reassigned": replace(first, assigned_advisor_id="other"),
        "replaced": replace(first, mandate=replace(first.mandate, mandate_id="new")),
    }.get(event, first)
    load = Mock(side_effect=[None if event == "missing" else first, second])
    args = dict(tenant_id="tenant-a", advisor_id="advisor-3", group_id="g", name="Test",
                components=[{"feed_id": "f", "kg_fm": 2}], load_context=load)
    with patch.object(FeedingRationEditorService, "evaluate", return_value={"requirement_profile_id": "p"}) as evaluate, \
         patch.object(RationLifecycleService, "create_ration") as save:
        if event == "ok":
            create_advisor_draft(db, **args)
            save.assert_called_once()
            read, write = db.execute.call_args_list
            assert "FOR SHARE" not in str(read.args[0])
            assert "FOR SHARE OF g, b, a, c" in str(write.args[0])
            assert "c.tenant_id=b.tenant_id AND c.business_partner_id=b.business_partner_id" in str(write.args[0])
            assert "c.id=:customer AND c.is_active IS TRUE AND c.deleted_at IS NULL" in str(write.args[0])
            assert write.args[1] == dict(tenant="tenant-a", group_id="g",
                                         customer="customer-7", advisor="advisor-3")
            assert save.call_args.kwargs["snapshot"]["mandate_id"] == "mandate-1"
            assert save.call_args.kwargs["snapshot"]["mandate_version"] == 7
            db.rollback.assert_not_called()
        else:
            with pytest.raises(PermissionError):
                create_advisor_draft(db, **args)
            save.assert_not_called()
            db.rollback.assert_called_once()
        assert evaluate.call_count == (0 if event in ("missing", "unbound") else 1)
        assert [c.args for c in load.call_args_list] == [
            (db, "tenant-a", "g", "advisor-3", lock)
            for lock in ([False] if event in ("missing", "unbound") else [False, True])
        ]
