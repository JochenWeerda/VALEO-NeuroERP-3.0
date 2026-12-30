"""PostgreSQL count-sheet contracts on shared probe; each test rolls back its rows."""
import os
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.services import inventory_count_sheet_command as service

TENANT = '00000000-0000-0000-0000-000000000001'
OTHER = '00000000-0000-0000-0000-000000000002'


@pytest.fixture
def probe(monkeypatch):
    raw = os.environ.get('TEST_DATABASE_URL')
    if not raw:
        pytest.skip('explicit shared probe URL required')
    url = make_url(raw)
    assert url.database == 'valeo_probe'
    engine = create_engine(url, connect_args={'connect_timeout': 5, 'application_name': 'agent:inventory-count-sheet'})
    identity = SimpleNamespace(subject='inventory-count-sheet-test', tenant_id=TENANT,
                               roles={'LAGER_BEARBEITEN'}, scopes={'masks:write'},
                               claims={'identity_type': 'human'})
    monkeypatch.setattr(service, 'current_identity', lambda: identity)
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text("SET LOCAL lock_timeout = '3s'"))
            yield connection, identity
        finally:
            transaction.rollback()
    engine.dispose()


def seed(connection, tenant):
    ids = {name: str(uuid4()) for name in ('warehouse', 'article', 'count', 'line', 'user')}
    ids['tenant'] = tenant
    ids['email'] = ids['user'] + '@example.invalid'
    ids['warehouse_code'] = ids['warehouse'][:18]
    ids['article_number'] = ids['article'][:18]
    connection.execute(text('INSERT INTO domain_shared.users (id,keycloak_id,username,email,tenant_id) '
                            'VALUES (:user,:user,:user,:email,:tenant)'), ids)
    connection.execute(text('INSERT INTO domain_inventory.warehouses (id,tenant_id,warehouse_code,name) '
                            "VALUES (:warehouse,:tenant,:warehouse_code,'Probe')"), ids)
    connection.execute(text('INSERT INTO domain_inventory.articles (id,tenant_id,article_number,name,purchase_price,unit) '
                            "VALUES (:article,:tenant,:article_number,'Probe',2,'t')"), ids)
    connection.execute(text('INSERT INTO domain_inventory.inventory_counts '
                            '(id,tenant_id,warehouse_id,counted_by,status) '
                            "VALUES (:count,:tenant,:warehouse,:user,'open')"), ids)
    connection.execute(text('INSERT INTO domain_inventory.inventory_count_lines '
                            '(id,tenant_id,inventory_count_id,article_id,warehouse_id,expected_qty,counted_qty) '
                            'VALUES (:line,:tenant,:count,:article,:warehouse,10,5)'), ids)
    return ids


def cmd(count, revision, key=None):
    return service.CountSheetCommand(inventory_count_id=count, expected_revision=revision,
                                     idempotency_key=key or str(uuid4()), reason='Isolierter Testlauf')


def set_app(connection, tenant):
    connection.exec_driver_sql('SET LOCAL ROLE valeo_app')
    connection.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"), {'tenant': tenant})


def test_real_rls_snapshot_and_replay(probe):
    connection, _ = probe
    own, foreign = seed(connection, TENANT), seed(connection, OTHER)
    set_app(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        version = service.snapshot(db, TENANT, own['count'])
        assert version['line_count'] == 1 and len(version['revision']) == 64
        with pytest.raises(HTTPException) as exc:
            service.snapshot(db, TENANT, foreign['count'])
        assert exc.value.status_code == 404
        request = cmd(own['count'], version['revision'])
        first = service.create_count_sheet(db, TENANT, request)
        db.commit()
        assert service.create_count_sheet(db, TENANT, request) == {**first, 'replayed': True}
        db.commit()
    connection.exec_driver_sql('RESET ROLE')
    assert connection.execute(text('SELECT count(*) FROM domain_inventory.inventory_auxiliary_batches '
                                   'WHERE tenant_id=:tenant AND inventory_count_id=:count'), own).scalar_one() == 1
    assert connection.execute(text('SELECT count(*) FROM domain_inventory.inventory_auxiliary_audit '
                                   'WHERE tenant_id=:tenant AND batch_id=:id'),
                              {'tenant': TENANT, 'id': first['id']}).scalar_one() == 1


def test_changed_unit_invalidates_count_sheet_and_is_saved_on_refresh(probe):
    connection, _ = probe
    own = seed(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        before = service.snapshot(db, TENANT, own['count'])['revision']
        db.execute(text("UPDATE domain_inventory.articles SET unit='kg' "
                        "WHERE id=:article AND tenant_id=:tenant"), own)
        db.commit()
        with pytest.raises(HTTPException) as exc:
            service.create_count_sheet(db, TENANT, cmd(own['count'], before))
        assert exc.value.status_code == 409
        db.rollback()
        after = service.snapshot(db, TENANT, own['count'])['revision']
        assert after != before
        sheet = service.create_count_sheet(db, TENANT, cmd(own['count'], after))
        saved = db.execute(text("SELECT payload FROM domain_inventory.inventory_auxiliary_batches "
                                "WHERE tenant_id=:tenant AND id=:id"),
                           {"tenant": TENANT, "id": sheet["id"]}).scalar_one()
        assert saved[0]["unit"] == "kg"


def test_stale_line_or_article_value_is_rejected(probe):
    connection, _ = probe
    own = seed(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        version = service.snapshot(db, TENANT, own['count'])['revision']
        connection.execute(text('UPDATE domain_inventory.articles SET purchase_price=3 WHERE id=:article AND tenant_id=:tenant'), own)
        with pytest.raises(HTTPException) as exc:
            service.create_count_sheet(db, TENANT, cmd(own['count'], version))
        assert exc.value.status_code == 409
        db.rollback()
    assert connection.execute(text('SELECT count(*) FROM domain_inventory.inventory_auxiliary_batches '
                                   'WHERE tenant_id=:tenant AND inventory_count_id=:count'), own).scalar_one() == 0


def test_outbox_failure_rolls_back_business_audit_and_replay(probe):
    connection, _ = probe
    own = seed(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        version = service.snapshot(db, TENANT, own['count'])['revision']
        with patch.object(service, '_write_outbox', side_effect=RuntimeError('synthetic')):
            with pytest.raises(RuntimeError):
                service.create_count_sheet(db, TENANT, cmd(own['count'], version))
            db.rollback()
    assert connection.execute(text('SELECT count(*) FROM domain_inventory.inventory_auxiliary_batches '
                                   'WHERE tenant_id=:tenant AND inventory_count_id=:count'), own).scalar_one() == 0


def test_posted_difference_is_tenant_scoped_and_replay_safe(probe):
    from app.services.inventory_count_close_service import CountCloseError, differenz_buchen

    connection, _ = probe
    own, foreign = seed(connection, TENANT), seed(connection, OTHER)
    for count in (own, foreign):
        connection.execute(text(
            "UPDATE domain_inventory.inventory_counts SET status='posted' "
            "WHERE tenant_id=:tenant AND id=:count"
        ), count)
        connection.execute(text(
            "UPDATE domain_inventory.inventory_count_lines SET expected_qty=0, counted_qty=5 "
            "WHERE tenant_id=:tenant AND id=:line"
        ), count)

    set_app(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        with pytest.raises(CountCloseError, match='nicht gefunden'):
            differenz_buchen(db, foreign['count'], TENANT)
        first = differenz_buchen(db, own['count'], TENANT)
        assert first['correction_line_ids'] == [own['line']]
        replay = differenz_buchen(db, own['count'], TENANT)
        assert replay['corrections_created'] == 0
        assert replay['lines_skipped_idempotent'] == 1

    # Inspect both synthetic lines outside the app role so RLS cannot hide a stray write.
    connection.exec_driver_sql('RESET ROLE')
    movements = connection.execute(text(
        "SELECT tenant_id, source_document_id, article_id, warehouse_id, quantity, previous_stock, new_stock, unit "
        "FROM domain_inventory.inventory_stock_movements "
        "WHERE source_document_id IN (:own, :foreign)"
    ), {'own': own['line'], 'foreign': foreign['line']}).all()
    assert [tuple(row) for row in movements] == [
        (TENANT, own['line'], own['article'], own['warehouse'], 5, 0, 5, 't')
    ]


def test_difference_and_repeated_reversal_restore_article_and_journal(probe):
    from app.services.inventory_correction_service import CorrectionError, storno_korrektur
    from app.services.inventory_count_close_service import differenz_buchen
    from app.services.inventory_stock_balance import current_stock

    connection, _ = probe
    own = seed(connection, TENANT)
    connection.execute(text("UPDATE domain_inventory.inventory_counts SET status='posted' "
                            "WHERE tenant_id=:tenant AND id=:count"), own)
    connection.execute(text("UPDATE domain_inventory.inventory_count_lines SET expected_qty=0 "
                            "WHERE tenant_id=:tenant AND id=:line"), own)
    set_app(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        def check_balance(expected):
            article = db.execute(text(
                "SELECT current_stock, available_stock FROM domain_inventory.articles "
                "WHERE tenant_id=:tenant AND id=:article"
            ), own).one()
            assert tuple(article) == (expected, expected)
            assert current_stock(db, tenant_id=TENANT, article_id=own['article'],
                                 warehouse_id=own['warehouse']) == expected

        differenz_buchen(db, own['count'], TENANT)
        check_balance(5)
        movement = db.execute(text(
            "SELECT id FROM domain_inventory.inventory_stock_movements "
            "WHERE tenant_id=:tenant AND source_document_id=:line"
        ), own).scalar_one()
        reversal = storno_korrektur(db, movement, TENANT)
        assert not reversal['idempotent']
        repeated = storno_korrektur(db, movement, TENANT)
        assert repeated['idempotent'] and repeated['id'] == reversal['id']
        with pytest.raises(CorrectionError, match='selbst ein Storno'):
            storno_korrektur(db, reversal['id'], TENANT)
        assert differenz_buchen(db, own['count'], TENANT)['corrections_created'] == 0
        check_balance(0)


def test_regular_adjustment_and_difference_share_booking_key(probe):
    from decimal import Decimal
    from app.domains.inventory.application.services.inventory_service import InventoryService
    from app.services.inventory_count_close_service import differenz_buchen

    connection, _ = probe
    own = seed(connection, TENANT)
    connection.execute(text("UPDATE domain_inventory.inventory_counts SET status='posted' "
                            "WHERE tenant_id=:tenant AND id=:count"), own)
    connection.execute(text("UPDATE domain_inventory.inventory_count_lines SET expected_qty=0 "
                            "WHERE tenant_id=:tenant AND id=:line"), own)
    set_app(connection, TENANT)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        InventoryService(db).process_stock_movement(
            own['article'], own['warehouse'], 'adjustment', Decimal('5'), unit='kg',
            tenant_id=TENANT, buchungsschluessel=f"inventur:{own['count']}:{own['line']}", commit=False,
        )
        db.commit()
        result = differenz_buchen(db, own['count'], TENANT)
        assert result['corrections_created'] == 0
        assert result['lines_skipped_idempotent'] == 1
        assert db.execute(text(
            "SELECT count(*), sum(quantity) FROM domain_inventory.inventory_stock_movements "
            "WHERE tenant_id=:tenant AND article_id=:article"
        ), own).one() == (1, 5)


def test_compat_inventory_scopes_list_completion_and_delete(probe):
    from app.core.exceptions import EntityNotFoundError
    from app.services.inventory_compat_service import InventoryCompatService

    connection, _ = probe
    own, foreign = seed(connection, TENANT), seed(connection, OTHER)
    with Session(bind=connection, join_transaction_mode='create_savepoint') as db:
        inventory = InventoryCompatService(db, TENANT)
        visible = {item['id'] for item in inventory.list_inventur_counts()['items']}
        assert own['count'] in visible
        assert foreign['count'] not in visible
        assert inventory.complete_inventur_counts([own['count'], foreign['count']])['updated'] == 1
        with pytest.raises(EntityNotFoundError):
            inventory.delete_inventur_count(foreign['count'])
        assert connection.execute(text(
            "SELECT status FROM domain_inventory.inventory_counts WHERE tenant_id=:tenant AND id=:count"
        ), foreign).scalar_one() == 'open'
