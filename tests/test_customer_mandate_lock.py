"""Real PostgreSQL grant races, and draft persistence with synthetic feed and requirement inputs."""

from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.services.customer_mandate_policy import (
    CustomerMandate, GroupMandateContext, create_advisor_draft,
)


@pytest.mark.needs_live_db
@pytest.mark.parametrize("scenario", ["before-recheck", "during-save", "persist", "rollback"])
def test_advisor_grant_race(require_db, monkeypatch, scenario):
    revoke_early = scenario == "before-recheck"
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from sqlalchemy.orm import Session

    from app.core.database import engine
    from app.services.feeding_ration_editor_service import FeedingRationEditorService
    from app.services.rations_lifecycle_service import RationLifecycleService

    tenant = "00000000-0000-0000-0000-000000000001"
    key = str(uuid4())
    customer, group, advisor = (str(uuid4()) for _ in range(3))
    params = {"t": tenant, "k": key, "customer": customer, "group_id": group, "advisor": advisor}
    params.update(partner=str(uuid4()), nr=key[:16], other_partner=str(uuid4()), other_nr=key[-16:])
    grant = CustomerMandate(
        mandate_id=key, mandate_version=1, tenant_id=tenant, customer_id=customer, advisor_actor_id=advisor,
        granted_by_actor_id="customer", purpose="feeding_advice",
        permissions=frozenset({"rations.read", "rations.calculate", "rations.drafts.write"}),
        valid_from=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    context = GroupMandateContext(grant, customer, "customer", advisor)

    def scope(conn):
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
        conn.execute(text("SET LOCAL lock_timeout = '2s'"))

    def revoke():
        with engine.begin() as other:
            scope(other)
            changed = other.execute(text("""
                UPDATE domain_agrar.feeding_business_grants SET revoked_at=clock_timestamp()
                WHERE tenant_id=:t AND id=:k AND subject=:advisor AND revoked_at IS NULL
            """), params)
            assert changed.rowcount == 1

    from app.services.feeding_feed_catalog_service import FeedingFeedCatalogService

    feed = {"dm_frac": 0.35, "price": 0.20, "me": 11.0, "cp": 150.0}
    targets = {"me_mj": 8.0, "cp_g": 110.0}
    profile = str(uuid4())

    def requirements(self, group_id, requirement_profile_id):
        assert group_id == group and requirement_profile_id is None
        return profile, targets

    def get_feed(self, feed_id):
        assert feed_id == key
        return {"solver_feed": feed}

    if scenario in ("before-recheck", "during-save"):
        monkeypatch.setattr(FeedingRationEditorService, "_requirements", requirements)
        monkeypatch.setattr(FeedingFeedCatalogService, "get_feed", get_feed)
    real_evaluate = FeedingRationEditorService.evaluate

    def evaluate(self, **kwargs):
        result = real_evaluate(self, **kwargs)
        if scenario in ("persist", "rollback"):
            expected = params["expected_profile"]
            assert result["requirement_profile_id"] == expected["id"]
            targets_by_metric = {item["metric"]: item["target"] for item in result["deltas"]}
            assert targets_by_metric["me_mj"] == pytest.approx(expected["requirements"]["me_mj"])
            assert targets_by_metric["dm_kg"] == pytest.approx(expected["requirements"]["dmi_target_kg"])
        totals = result["totals"]
        assert totals["dm_kg"] == pytest.approx(0.7)
        assert totals["me_mj"] == pytest.approx(7.7)
        assert totals["cp_g"] == pytest.approx(105.0)
        assert totals["cost_eur"] == pytest.approx(0.14)
        assert result["coverage"]["ndf_g"]["complete"] is False
        if revoke_early:
            revoke()
        return result

    def save(self, **kwargs):
        assert not revoke_early
        with pytest.raises(DBAPIError) as caught:
            revoke()
        error = caught.value.orig
        assert getattr(error, "sqlstate", None) == "55P03" or getattr(error, "pgcode", None) == "55P03"
        return {"id": key}

    monkeypatch.setattr(FeedingRationEditorService, "evaluate", evaluate)
    if scenario in ("before-recheck", "during-save"):
        monkeypatch.setattr(RationLifecycleService, "create_ration", save)
    with engine.begin() as conn:
        scope(conn)
        conn.execute(text("""
            INSERT INTO domain_crm.business_partners
            (partner_id,tenant_id,partner_number,name_1,status,is_customer)
            VALUES (:partner,:t,:nr,'Testbetrieb','active',true),
                   (:other_partner,:t,:other_nr,'Fremdbetrieb','active',true)
        """), params)
        conn.execute(text("""
            INSERT INTO domain_crm.customers
            (id,tenant_id,customer_number,company_name,business_partner_id,is_active)
            VALUES (:customer,:t,:nr,'Testbetrieb',:partner,true),
                   (:partner,:t,:other_nr,'Fremdbetrieb',:other_partner,true)
        """), params)
        conn.execute(text("""
            INSERT INTO domain_agrar.feeding_businesses
            (id,tenant_id,business_partner_id,name,created_by,updated_by)
            VALUES (:k,:t,:partner,:k,:k,:k)
        """), params)
        conn.execute(text("""
            INSERT INTO domain_agrar.feeding_groups
            (id,tenant_id,business_id,name,animal_count,created_by,updated_by)
            VALUES (:group_id,:t,:k,:k,5,:k,:k)
        """), params)
        conn.execute(text("""
            INSERT INTO domain_agrar.feeding_business_grants
            (id,tenant_id,business_id,subject,scope,granted_by)
            VALUES (:k,:t,:k,:advisor,'write','customer')
        """), params)

    try:
        with Session(engine) as db:
            scope(db)
            args = dict(tenant_id=tenant, advisor_id=advisor, group_id=group, name="Test",
                        components=[{"feed_id": key, "kg_fm": 2}], load_context=lambda *_: context)
            # Deliberate cross-table collision: the other customer's ID is this
            # business's partner ID. A direct ID comparison would grant access.
            foreign = replace(context, customer_id=params["partner"],
                              mandate=replace(grant, customer_id=params["partner"]))
            with monkeypatch.context() as guard:
                def unexpected_call(*args, **kwargs):
                    pytest.fail("Foreign customer reached evaluation or persistence")

                guard.setattr(FeedingRationEditorService, "evaluate", unexpected_call)
                guard.setattr(RationLifecycleService, "create_ration", unexpected_call)
                with pytest.raises(PermissionError, match="^GROUP_WRITE_REQUIRED$"):
                    create_advisor_draft(db, **{**args, "load_context": lambda *_: foreign})
            assert not db.in_transaction()
            scope(db)
            if scenario in ("persist", "rollback"):
                db.rollback()
                _check_persistence(engine, scope, args, params, scenario)
                return
            if revoke_early:
                with pytest.raises(PermissionError, match="GROUP_WRITE_REQUIRED"):
                    create_advisor_draft(db, **args)
            else:
                assert create_advisor_draft(db, **args) == {"id": key}
                db.rollback()
                revoke()
    finally:
        with engine.begin() as conn:
            scope(conn)
            conn.execute(text("DELETE FROM domain_agrar.feeding_business_grants WHERE tenant_id=:t AND id=:k"), params)
            conn.execute(text("DELETE FROM domain_agrar.feeding_groups WHERE tenant_id=:t AND id=:group_id"), params)
            conn.execute(text("DELETE FROM domain_agrar.feeding_businesses WHERE tenant_id=:t AND id=:k"), params)
            conn.execute(text("DELETE FROM domain_crm.customers WHERE tenant_id=:t AND id IN (:customer,:partner)"), params)
            conn.execute(text("DELETE FROM domain_crm.business_partners WHERE tenant_id=:t AND partner_id IN (:partner,:other_partner)"), params)


def _check_persistence(engine, scope, args, params, scenario):
    from sqlalchemy import event, text
    from app.services.feeding_ration_editor_service import FeedingRationEditorService
    from app.services.feeding_requirements_service import FeedingRequirementsService, REQUIREMENTS_SYSTEM_ID
    from app.services.feeding_feed_catalog_service import FeedingFeedCatalogService
    from sqlalchemy.orm import Session

    def interrupt_after_audit(conn, cursor, statement, parameters, context, executemany):
        if "INSERT INTO domain_agrar.ration_audit_events" in statement:
            raise RuntimeError("audit interrupted")

    # The outer transaction contains the service's commit and is always discarded.
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            scope(conn)
            # Separate sessions ensure the editor resolves the persisted catalog row.
            with Session(bind=conn, join_transaction_mode="create_savepoint") as setup:
                catalog = FeedingFeedCatalogService(setup, params["t"], params["advisor"])
                catalog.create_feed({
                    "id": params["k"], "artikel_nummer": params["nr"], "name": "Test-Silage",
                    "art": "Silage", "feed_kind": "forage", "trockensubstanz": 35,
                    "energie": 11, "protein": 15, "preis_pro_t": 70, "min_bestand_t": 0,
                })
                service = FeedingRequirementsService(setup, params["t"], params["advisor"])
                other_group = str(uuid4())
                setup.execute(text("""
                    INSERT INTO domain_agrar.feeding_groups
                    (id,tenant_id,business_id,name,animal_count,created_by,updated_by)
                    VALUES (:other,:t,:k,:other,8,:advisor,:advisor)
                """), {**params, "other": other_group})
                foreign = service.create_requirement_profile(other_group, {
                    "milk_kg_day": 18, "body_weight_kg": 600,
                })
                editor = FeedingRationEditorService(setup, params["t"], params["advisor"])
                assert editor._requirements(other_group, foreign["id"])[0] == foreign["id"]
                # No profile yet for the requested group. Never fall back to another group.
                with pytest.raises(LookupError, match="Kein Bedarfsprofil"):
                    editor.evaluate(group_id=params["group_id"], requirement_profile_id=None,
                                    components=args["components"])
                saved = service.create_requirement_profile(params["group_id"], {
                    "milk_kg_day": 32, "body_weight_kg": 680,
                })
                assert saved["group_id"] == params["group_id"]
                assert saved["tenant_id"] == params["t"]
                assert "breed" in saved["estimated_inputs"]
                assert "milk_kg_day" not in saved["estimated_inputs"]
                assert saved["requirements"]["me_mj"] > 0
                assert setup.execute(text("""
                    SELECT system_id FROM domain_agrar.evaluation_system_versions
                    WHERE id=:version AND is_current
                """), {"version": saved["system_version_id"]}).scalar_one() == REQUIREMENTS_SYSTEM_ID
                assert saved["requirements"]["me_mj"] != foreign["requirements"]["me_mj"]
                # Even with a valid local profile, reject a foreign explicit selection.
                with pytest.raises(LookupError, match="Kein Bedarfsprofil"):
                    editor.evaluate(group_id=params["group_id"], requirement_profile_id=foreign["id"],
                                    components=args["components"])
                params["expected_profile"] = saved
            with Session(bind=conn, join_transaction_mode="create_savepoint") as writer:
                if scenario == "rollback":
                    event.listen(conn, "after_cursor_execute", interrupt_after_audit)
                    with pytest.raises(RuntimeError, match="audit interrupted"):
                        create_advisor_draft(writer, **args)
                    assert not writer.in_transaction()
                else:
                    create_advisor_draft(writer, **args)
            rows = conn.execute(text("""
                SELECT v.snapshot, a.delta, a.actor
                FROM domain_agrar.rations r
                LEFT JOIN domain_agrar.ration_versions v
                  ON v.tenant_id=r.tenant_id AND v.ration_id=r.id
                LEFT JOIN domain_agrar.ration_audit_events a
                  ON a.tenant_id=r.tenant_id AND a.ration_id=r.id AND a.version_id=v.id
                WHERE r.tenant_id=:t AND r.group_id=:group_id
            """), params).mappings().all()
            if scenario == "rollback":
                assert rows == []
            else:
                row, = rows
                assert row["snapshot"]["requirement_profile_id"] == saved["id"]
                assert row["snapshot"]["components"] == args["components"]
                proof = row["delta"]["delegation"]
                assert proof["mandate_id"] == row["snapshot"]["mandate_id"] == params["k"]
                assert proof["customer_id"] == params["customer"]
                assert proof["actor_id"] == row["actor"] == params["advisor"]
                assert proof["allowed"] is True
        finally:
            outer.rollback()
