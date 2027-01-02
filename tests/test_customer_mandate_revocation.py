"""Interleave customer withdrawal and draft evaluation without a database."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from threading import Event
from unittest.mock import Mock

import pytest

from app.services.customer_mandate_policy import (
    CustomerMandate, GroupMandateContext, create_advisor_draft,
)
from app.services.feeding_ration_editor_service import FeedingRationEditorService
from app.services.rations_lifecycle_service import RationLifecycleService

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("change", "code"), [
    ("withdraw", "MANDATE_REVOKED"),
    ("remove", "MANDATE_REQUIRED"),
    ("read_only", "MANDATE_PERMISSION_MISSING"),
    ("new_version", "MANDATE_CONTEXT_CHANGED"),
    ("regrant", "MANDATE_CONTEXT_CHANGED"),
])
def test_customer_changes_consent_during_calculation(monkeypatch, change, code):
    grant = CustomerMandate(
        mandate_id="first", mandate_version=1, tenant_id="t", customer_id="c", advisor_actor_id="rep",
        granted_by_actor_id="owner", purpose="feeding_advice",
        permissions=frozenset({"rations.read", "rations.calculate", "rations.drafts.write"}),
        valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    context = GroupMandateContext(grant, "c", "owner", "rep")
    started, resume = Event(), Event()
    reads = []

    def resolve(session, tenant, group, advisor, lock):
        reads.append((tenant, group, advisor, lock))
        return context

    def calculate(*args, **kwargs):
        started.set()
        assert resume.wait(10)
        return {"requirement_profile_id": "profile"}

    save = Mock()
    monkeypatch.setattr(FeedingRationEditorService, "evaluate", calculate)
    monkeypatch.setattr(RationLifecycleService, "create_ration", save)
    db = Mock()
    db.execute.return_value.scalar_one_or_none.return_value = "farm"
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            create_advisor_draft, db, tenant_id="t", group_id="g", advisor_id="rep",
            name="Draft", components=[{"feed_id": "hay", "kg_fm": 2}], load_context=resolve,
        )
        try:
            assert started.wait(10)
            if change == "remove":
                context = None
            else:
                changed = {
                    "withdraw": replace(grant, revoked_at=datetime.now(timezone.utc)),
                    "read_only": replace(grant, permissions=frozenset({"rations.read"})),
                    "new_version": replace(grant, mandate_version=2),
                    "regrant": replace(grant, mandate_id="second"),
                }[change]
                context = replace(context, mandate=changed)
        finally:
            resume.set()
        with pytest.raises(PermissionError) as denied:
            future.result(timeout=10)
    assert denied.value.args == (code,)
    assert reads == [("t", "g", "rep", False), ("t", "g", "rep", True)]
    save.assert_not_called()
    db.rollback.assert_called_once_with()
