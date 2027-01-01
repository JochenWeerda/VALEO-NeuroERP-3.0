"""Real PostgreSQL grant races, with the editor and draft writer isolated."""

from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.services.customer_mandate_policy import (
    CustomerMandate, GroupMandateContext, create_advisor_draft,
)


@pytest.mark.needs_live_db
@pytest.mark.parametrize("revoke_early", [True, False], ids=["before-recheck", "during-save"])
def test_advisor_grant_race(require_db, monkeypatch, revoke_early):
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

    def evaluate(self, **kwargs):
        if revoke_early:
            revoke()
        return {"requirement_profile_id": key}

    def save(self, **kwargs):
        assert not revoke_early
        with pytest.raises(DBAPIError) as caught:
            revoke()
        error = caught.value.orig
        assert getattr(error, "sqlstate", None) == "55P03" or getattr(error, "pgcode", None) == "55P03"
        return {"id": key}

    monkeypatch.setattr(FeedingRationEditorService, "evaluate", evaluate)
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
