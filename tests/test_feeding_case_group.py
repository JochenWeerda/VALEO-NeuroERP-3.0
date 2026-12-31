"""F24: consulting cases must preserve the group's business association."""
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.services.feeding_consulting_service import FeedingConsultingService


@pytest.mark.parametrize("group,requested,expected", [
    (None, "A", False),
    ({"business_id": "B"}, "A", False),
    ({"business_id": None}, "A", False),
    ({"business_id": "A"}, "A", True),
    ({"business_id": "A"}, None, True),
    ({"business_id": None}, None, True),
])
def test_case_group_binding(group, requested, expected):
    db = Mock()
    db.execute.return_value.mappings.return_value.first.return_value = group
    db.execute.return_value.mappings.return_value.one.return_value = {}
    service = FeedingConsultingService(db, "tenant", "advisor")
    payload = dict(title="Test", case_type="visit", business_id=requested, group_id="G")
    if expected:
        service.create_case(payload)
        assert db.execute.call_args.args[1]["business_id"] == group["business_id"]
        db.commit.assert_called_once()
    else:
        with pytest.raises(LookupError):
            service.create_case(payload)
        assert db.execute.call_count == 1
        db.commit.assert_not_called()
    query, params = db.execute.call_args_list[0].args
    assert params == {"tenant_id": "tenant", "group_id": "G"}
    assert "tenant_id=:tenant_id AND id=:group_id FOR SHARE" in str(query)


@pytest.mark.needs_live_db
def test_case_group_postgres(require_db):
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.api.v1.endpoints.rations_lifecycle import FeedingGroupIn
    from app.core.database import engine
    from app.services.feeding_business_service import FeedingBusinessService
    from app.services.rations_lifecycle_service import RationLifecycleService

    tenant = "00000000-0000-0000-0000-000000000001"
    actor = str(uuid4())
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
            with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                businesses = FeedingBusinessService(db, tenant, actor)
                a, b = [businesses.upsert_business({"name": f"{label}-{actor}"})["id"]
                        for label in ("A", "B")]
                group = FeedingGroupIn(name=f"Test-{actor}", animal_count=20, feeding_system="TMR",
                                       profile_code="fresh_cow", pregnancy_status="unknown", business_id=a)
                gid = RationLifecycleService(db, tenant, actor).create_group(group.model_dump())["id"]
                cases = FeedingConsultingService(db, tenant, actor)
                data = dict(title=actor, case_type="visit", group_id=gid)
                with pytest.raises(LookupError):
                    cases.create_case(dict(data, business_id=b))
                assert db.scalar(text("SELECT count(*) FROM domain_agrar.consulting_cases "
                                      "WHERE tenant_id=:t AND group_id=:g"), {"t": tenant, "g": gid}) == 0
                assert cases.create_case(data)["business_id"] == a
        finally:
            outer.rollback()
