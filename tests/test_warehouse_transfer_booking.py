"""Transferbuchung auf dem vorhandenen PostgreSQL-Prüfstand."""
import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.v1.endpoints.articles import lookup_articles
from app.api.v1.endpoints.warehouse_transfers import (
    TransferCreate,
    TransferLineCreate,
    create_transfer,
    create_transfer_line,
    delete_transfer,
    get_transfer_lines,
    list_transfers,
    post_transfer,
    update_transfer_line,
)
from app.core.screen_definitions_listen import build_lager_umlagerung
from app.infrastructure.models import WarehouseTransfer, WarehouseTransferLine
from testgrenze import pruefstand_erlaubt


def _seed(db, quantity):
    tenant, source, target, article = (str(uuid4()) for _ in range(4))
    scope = {"tenant": tenant, "source": source, "target": target, "article": article}
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) "
                    "VALUES (:tenant, :tenant, true)"), scope)
    db.execute(text("INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id, is_active) "
                    "VALUES (:source, 'SRC', 'Quelle', :tenant, true), "
                    "(:target, 'DST', 'Ziel', :tenant, true)"), scope)
    db.execute(text("INSERT INTO domain_inventory.articles "
                    "(id, tenant_id, article_number, name, unit, current_stock, is_active) "
                    "VALUES (:article, :tenant, 'ART', 'Artikel', 'kg', 26, true)"), scope)
    db.execute(text("INSERT INTO domain_inventory.inventory_stock_movements "
                    "(id, tenant_id, warehouse_id, article_id, movement_type, quantity, unit, charge, "
                    "movement_date, previous_stock, new_stock, ownership_type) VALUES "
                    "(:a, :tenant, :source, :article, 'in', 6, 'kg', 'C1', CURRENT_DATE, 0, 6, 'owned'), "
                    "(:b, :tenant, :source, :article, 'in', 20, 'kg', 'C2', CURRENT_DATE, 6, 26, 'owned')"),
               {**scope, "a": str(uuid4()), "b": str(uuid4())})
    transfer = WarehouseTransfer(id=str(uuid4()), tenant_id=tenant, transfer_number="UML-1",
                                 from_warehouse_id=source, to_warehouse_id=target, status="draft")
    db.add(transfer)
    db.flush()
    transfer_id = transfer.id
    db.add(WarehouseTransferLine(id=str(uuid4()), tenant_id=tenant, transfer_id=transfer_id,
                                 article_id=article, quantity=quantity, batch_number="C1"))
    db.commit()
    return tenant, transfer_id


def _request():
    return Request({"type": "http", "state": {"token_claims": {"sub": "lager-person"}}})


@pytest.mark.asyncio
async def test_transfer_lehnt_fremden_und_deaktivierten_artikel_ab(require_db):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(engine.url)
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                tenant, transfer_id = _seed(db, 4)
                foreign_tenant, foreign_id = _seed(db, 4)
                transfer = db.get(WarehouseTransfer, transfer_id)
                line = db.query(WarehouseTransferLine).filter_by(transfer_id=transfer_id).one()
                foreign = db.query(WarehouseTransferLine).filter_by(transfer_id=foreign_id).one()
                bad = TransferLineCreate(article_id=foreign.article_id, quantity=4)
                with pytest.raises(HTTPException) as create_error:
                    await create_transfer(TransferCreate(
                        transfer_number="UML-Fremd",
                        from_warehouse_id=transfer.from_warehouse_id,
                        to_warehouse_id=transfer.to_warehouse_id,
                        lines=[bad],
                    ), tenant, db)
                with pytest.raises(HTTPException) as append_error:
                    await create_transfer_line(transfer_id, bad, tenant, db)
                with pytest.raises(HTTPException) as edit_error:
                    await update_transfer_line(transfer_id, line.id, bad, tenant, db)
                assert {create_error.value.status_code, append_error.value.status_code, edit_error.value.status_code} == {404}
                assert db.query(WarehouseTransfer).filter_by(tenant_id=tenant).count() == 1
                assert db.query(WarehouseTransferLine).filter_by(transfer_id=transfer_id).count() == 1
                assert line.article_id != foreign.article_id
                assert lookup_articles("ART", 5, db, foreign_tenant)[0].value == foreign.article_id

                db.execute(text("UPDATE domain_inventory.articles SET is_active = false WHERE id = :id"),
                           {"id": line.article_id})
                assert lookup_articles("ART", 5, db, tenant) == []
                with pytest.raises(HTTPException) as book_error:
                    await post_transfer(transfer_id, _request(), tenant, db)
                assert book_error.value.status_code == 404
                assert transfer.status == "draft"
                assert db.execute(text("SELECT count(*) FROM domain_inventory.inventory_stock_movements "
                                       "WHERE tenant_id = :tenant AND source_document_id = :transfer"),
                                  {"tenant": tenant, "transfer": transfer_id}).scalar_one() == 0
        finally:
            outer.rollback()
    engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("quantity, allowed", [(4, True), (7, False)])
async def test_transfer_bucht_chargenpaar_hoechstens_einmal(require_db, quantity, allowed):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(engine.url)
    with engine.connect() as conn:
        outer = conn.begin()
        try:
            with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                tenant, template_id = _seed(db, quantity)
                template = db.get(WarehouseTransfer, template_id)
                line = db.query(WarehouseTransferLine).filter_by(transfer_id=template_id).one()
                screen = build_lager_umlagerung()
                assert screen["actions"][0]["commandEndpoint"] == "/api/v1/warehouses/transfers/"
                assert screen["tables"][0]["rowActions"][1]["commandEndpoint"].endswith("/{entity_id}/post")
                position_fields = screen["actions"][0]["inputFields"][-1]["rowFields"]
                assert position_fields[0]["lookupEndpoint"] == "/api/v1/articles/lookup"
                (selected,) = lookup_articles("ART", 5, db, tenant)
                assert selected.value == line.article_id
                assert selected.label == "ART · Artikel (kg)"
                assert lookup_articles("ART", 5, db, str(uuid4())) == []
                transfer = await create_transfer(TransferCreate(
                    transfer_number="UML-Maske",
                    from_warehouse_id=template.from_warehouse_id,
                    to_warehouse_id=template.to_warehouse_id,
                    lines=[{"article_id": selected.value, "quantity": quantity, "batch_number": "C1"}],
                ), tenant, db)
                transfer_id = transfer.id
                # LG-05 Browserabnahme 26.12.2026: Liste und Positionen zeigen Namen statt UUIDs
                liste = await list_transfers(tenant, 0, 25, db)
                kopf = next(i for i in liste.items if i.id == transfer_id)
                assert (kopf.from_warehouse_name, kopf.to_warehouse_name) == ("Quelle", "Ziel")
                (pos,) = await get_transfer_lines(transfer_id, tenant, db)
                assert (pos.article_number, pos.article_name, pos.batch_number) == ("ART", "Artikel", "C1")
                request = _request()
                if allowed:
                    result = await post_transfer(transfer_id, request, tenant, db)
                    replay = await post_transfer(transfer_id, request, tenant, db)
                    assert (result.status, result.movements_created) == ("posted", 2)
                    assert replay.replayed and replay.movements_created == 0
                    with pytest.raises(HTTPException) as immutable:
                        await delete_transfer(transfer_id, tenant, db)
                    assert immutable.value.status_code == 409
                else:
                    with pytest.raises(HTTPException) as denied:
                        await post_transfer(transfer_id, request, tenant, db)
                    assert denied.value.status_code == 409
                    db.rollback()
                    assert db.get(WarehouseTransfer, transfer_id).status == "draft"

                rows = db.execute(text("SELECT movement_type, quantity, unit, charge, booking_user "
                                       "FROM domain_inventory.inventory_stock_movements "
                                       "WHERE tenant_id = :tenant AND source_document_id = :transfer "
                                       "ORDER BY movement_type"), {"tenant": tenant, "transfer": transfer_id}).all()
                assert rows == ([("in", 4, "kg", "C1", "lager-person"),
                                 ("out", 4, "kg", "C1", "lager-person")] if allowed else [])
        finally:
            outer.rollback()
    engine.dispose()


def test_parallele_transferbuchung_hat_genau_einen_schreiber(require_db):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(engine.url)
    with Session(engine) as db:
        tenant, transfer_id = _seed(db, 4)
    start = Barrier(2, timeout=10)

    def book():
        with Session(engine) as db:
            start.wait()
            return asyncio.run(post_transfer(transfer_id, _request(), tenant, db))

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = list(pool.map(lambda _: book(), range(2)))
        assert sorted([first.movements_created, second.movements_created]) == [0, 2]
        assert sorted([first.replayed, second.replayed]) == [False, True]
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM domain_inventory.inventory_stock_movements "
                                     "WHERE tenant_id = :tenant AND source_document_id = :transfer"),
                                {"tenant": tenant, "transfer": transfer_id}).scalar_one() == 2
    finally:
        with engine.begin() as conn:
            for table in ("inventory_stock_movements", "warehouse_transfer_lines", "warehouse_transfers",
                          "articles", "warehouses"):
                conn.execute(text(f"DELETE FROM domain_inventory.{table} WHERE tenant_id = :tenant"),  # nosec B608
                             {"tenant": tenant})
            conn.execute(text("DELETE FROM domain_shared.tenants WHERE id = :tenant"), {"tenant": tenant})
        engine.dispose()
