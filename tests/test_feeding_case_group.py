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

    actor = str(uuid4())
    tenants = [str(uuid4()), str(uuid4())]
    partners = [str(uuid4()), str(uuid4())]
    records = {}

    with engine.connect() as conn:
        outer = conn.begin()
        try:
            for tenant in tenants:
                conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
                conn.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:t, :t)"),
                             {"t": tenant})
                with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                    businesses = FeedingBusinessService(db, tenant, actor)
                    groups = RationLifecycleService(db, tenant, actor)
                    cases = FeedingConsultingService(db, tenant, actor)
                    records[tenant] = []
                    # Identical partner keys in both tenants must remain independent.
                    for partner in partners:
                        bid = businesses.upsert_business({"name": partner, "business_partner_id": partner})["id"]
                        group = FeedingGroupIn(name=partner, animal_count=20, feeding_system="TMR",
                                               profile_code="fresh_cow", pregnancy_status="unknown", business_id=bid)
                        gid = groups.create_group(group.model_dump())["id"]
                        case = cases.create_case(dict(title=partner, case_type="visit", group_id=gid))
                        assert case["business_id"] == bid
                        records[tenant].append((bid, gid, case["id"]))

            for tenant, other in (tenants, tenants[::-1]):
                conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
                with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                    cases = FeedingConsultingService(db, tenant, actor)
                    for i, (bid, gid, cid) in enumerate(records[tenant]):
                        foreign_bid, foreign_gid, foreign_cid = records[other][i]
                        wrong_bid = records[tenant][1 - i][0]
                        for refs in (dict(group_id=gid, business_id=wrong_bid),
                                     dict(group_id=foreign_gid), dict(business_id=foreign_bid)):
                            with pytest.raises(LookupError, match="nicht gefunden"):
                                cases.create_case(dict(title=actor, case_type="visit", **refs))
                        with pytest.raises(LookupError, match="Beratungsfall nicht gefunden"):
                            cases.get_case(foreign_cid)
                        with pytest.raises(LookupError, match="Beratungsfall nicht gefunden"):
                            cases.add_observation(foreign_cid, {"category": "fuetterung", "text": "Test"})
                        with pytest.raises(LookupError, match="Beratungsfall nicht gefunden"):
                            cases.close_case(foreign_cid, "Test")
                        own = cases.get_case(cid)
                        assert (own["business_id"], own["group_id"]) == (bid, gid)
                        assert own["status"] == "open" and own["observations"] == []
                    assert {row["id"] for row in cases.list_cases()} == {r[2] for r in records[tenant]}
        finally:
            outer.rollback()
