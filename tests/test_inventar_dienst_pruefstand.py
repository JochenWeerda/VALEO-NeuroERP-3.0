"""Abläufe des Inventar-Dienstes auf dem Prüfstand: als valeo_app, unter RLS, mit Mandantenbindung.

Ersetzt services/inventory/tests (SQLite, in ci.yml mit ``|| true`` - konnte nie rot werden). Hier laufen
dieselben Abläufe gegen die migrierten Tabellen (valeo_probe), in einer Transaktion, die am Ende zurückrollt.
Die Sitzung ist die des Dienstes (``MandantenSession``): ``app.tenant_id`` kommt aus ``session.info``.

Mitgeprüft (31.12.2026): Die NATS-Handler buchten, committeten aber nie, und jedes Ereignis mit Partienummer
scheiterte an ``models.select`` - über NATS gemeldete Wareneingänge kamen nie im Bestand an.
"""

from __future__ import annotations

import os
from datetime import datetime
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from rls_domain_support import A, B
from test_dienst_mandantenbindung import _lade_inventar  # legt auch packages/auth-shared in den Suchpfad

from auth_shared.tenant import SITZUNGS_MANDANT  # noqa: E402

pytestmark = pytest.mark.integration

URL = os.environ.get("TEST_DATABASE_URL", "")
INV = _lade_inventar()


@pytest_asyncio.fixture
async def verbindung():
    if not URL.startswith("postgresql"):
        pytest.skip("TEST_DATABASE_URL (Pruefstand) nicht gesetzt")
    engine = create_async_engine(URL.replace("postgresql://", "postgresql+asyncpg://", 1))
    conn = await engine.connect()
    aussen = await conn.begin()
    await conn.execute(sa.text("SET LOCAL ROLE valeo_app"))
    try:
        yield conn
    finally:
        await aussen.rollback()
        await conn.close()
        await engine.dispose()


@pytest.fixture
def fabrik(verbindung):
    """Sitzungsfabrik des Dienstes auf der Testverbindung; commit gibt nur einen Sicherungspunkt frei."""
    return async_sessionmaker(bind=verbindung, class_=AsyncSession, expire_on_commit=False,
                              sync_session_class=INV.session.MandantenSession,
                              join_transaction_mode="create_savepoint")


def _sitzung(fabrik, mandant: str) -> AsyncSession:
    sitzung = fabrik()
    sitzung.info[SITZUNGS_MANDANT] = mandant
    return sitzung


def _kennung(praefix: str) -> str:
    return f"{praefix}-{uuid4().hex[:8]}"


async def _lager(dienst, *plaetze: str):
    lager = await dienst.create_warehouse(INV.schemas.WarehouseCreate(code=_kennung("WH"), name="Lager"))
    return lager, [await dienst.add_location(lager.id, INV.schemas.LocationCreate(code=p)) for p in plaetze]


@pytest.mark.asyncio
async def test_eingang_umlagerung_und_rueckverfolgung(fabrik):
    async with _sitzung(fabrik, A) as sitzung:
        dienst = INV.service.InventoryService(sitzung)
        lager, (platz_a, platz_b) = await _lager(dienst, "A1", "B1")
        eingang = await dienst.receive_stock(INV.schemas.ReceiptCreate(
            warehouse_id=lager.id, location_id=platz_a.id, sku=_kennung("SKU"), lot_number="LOT1", quantity=10,
            production_date=datetime.utcnow()))
        assert eingang.quantity == 10
        ziel = await dienst.transfer_stock(INV.schemas.TransferCreate(
            source_stock_item_id=eingang.id, source_location_id=platz_a.id, source_warehouse_id=lager.id,
            destination_location_id=platz_b.id, destination_warehouse_id=lager.id, lot_id=eingang.lot_id, quantity=5))
        assert ziel.quantity == 5
        spur = await dienst.trace_lot(eingang.lot_id)
        assert len(spur.transactions) == 2
        mandanten = (await sitzung.execute(sa.text(
            "SELECT DISTINCT tenant_id FROM public.inventory_transactions WHERE stock_item_id IN (:a, :b)"
        ), {"a": eingang.id, "b": ziel.id})).scalars().all()
        assert mandanten == [A]


@pytest.mark.asyncio
async def test_gleiche_partienummer_bleibt_je_mandant_getrennt(fabrik):
    """Vorher fand der Eingang von B die Partie von A (Artikel + Partienummer) und buchte darauf."""
    sku = _kennung("SKU")
    partien = {}
    for mandant in (A, B):
        async with _sitzung(fabrik, mandant) as sitzung:
            dienst = INV.service.InventoryService(sitzung)
            lager, (platz,) = await _lager(dienst, "C1")
            eingang = await dienst.receive_stock(INV.schemas.ReceiptCreate(
                warehouse_id=lager.id, location_id=platz.id, sku=sku, lot_number="LOT-XYZ", quantity=7.5))
            partien[mandant] = eingang.lot_id
            liste = await dienst.list_lots(search=sku)
            assert liste.total == 1
            assert liste.items[0].lot_number == "LOT-XYZ"
            await sitzung.commit()
    assert partien[A] != partien[B]


@pytest.mark.asyncio
async def test_bewegungen_und_artikelbestand(fabrik):
    sku = _kennung("SKU")
    async with _sitzung(fabrik, A) as sitzung:
        dienst = INV.service.InventoryService(sitzung)
        lager, (platz,) = await _lager(dienst, "MAIN")
        rein = await dienst.create_stock_movement(INV.schemas.StockMovementCreate(
            article_id=sku, warehouse_id=lager.id, location_id=platz.id, movement_type="in", quantity=20,
            lot_number="LOT-100"))
        raus = await dienst.create_stock_movement(INV.schemas.StockMovementCreate(
            article_id=sku, warehouse_id=lager.id, location_id=platz.id, movement_type="out", quantity=5,
            lot_number="LOT-100"))
        assert (rein.movement_type, raus.movement_type) == ("receipt", "adjustment")
        artikel = [a for a in await dienst.list_articles() if a.article_number == sku]
        assert [a.current_stock for a in artikel] == [15]


@pytest.mark.asyncio
async def test_eingang_in_fremdes_lager_wird_abgewiesen(fabrik):
    async with _sitzung(fabrik, A) as sitzung:
        lager, (platz,) = await _lager(INV.service.InventoryService(sitzung), "X1")
        await sitzung.commit()
    eingang = INV.schemas.ReceiptCreate(warehouse_id=lager.id, location_id=platz.id, sku=_kennung("SKU"),
                                        lot_number="L", quantity=1)
    async with _sitzung(fabrik, B) as sitzung:
        dienst = INV.service.InventoryService(sitzung)
        # Geprueft wird die Meldung der Datenbank (Verbundschluessel oder RLS), nicht ein Ausnahmetyp.
        with pytest.raises(Exception) as fehler:  # noqa: B017
            await dienst.receive_stock(eingang)
    assert "fk_inventory_stock_items" in str(fehler.value) or "row-level security" in str(fehler.value)


@pytest.mark.asyncio
async def test_nats_wareneingang_bucht_bestand_und_epcis_im_mandanten(fabrik):
    async with _sitzung(fabrik, A) as sitzung:
        lager, (platz,) = await _lager(INV.service.InventoryService(sitzung), "DOCK")
        await sitzung.commit()
    sku = _kennung("SKU")
    abo = INV.subscribers.InventoryEventSubscribers(bus=None, session_factory=fabrik)
    await abo._handle_purchase_receipt({"tenant": A, "data": {
        "warehouseId": str(lager.id), "defaultLocationId": str(platz.id), "dock": "DOCK-1",
        "lines": [{"sku": sku, "quantity": 3, "lotNumber": "NATS-1"}, {"sku": None}]}})
    await abo._handle_sales_shipment({"tenant": A, "data": {
        "warehouseId": str(lager.id), "locationId": str(platz.id), "shipmentId": "SHP-1",
        "lines": [{"sku": sku, "quantity": 1, "lotNumber": "NATS-1"}]}})
    async with _sitzung(fabrik, A) as sitzung:
        bestand = (await sitzung.execute(sa.text(
            "SELECT s.quantity FROM public.inventory_stock_items s JOIN public.inventory_lots l ON l.id = s.lot_id "
            "WHERE l.sku = :sku"), {"sku": sku})).scalars().all()
        ereignisse = (await sitzung.execute(sa.text(
            "SELECT e.biz_step, e.tenant_id, l.lot_number FROM public.inventory_epcis_events e "
            "JOIN public.inventory_lots l ON l.id = e.lot_id WHERE e.sku = :sku ORDER BY e.biz_step"),
            {"sku": sku})).all()
    assert [float(m) for m in bestand] == [2.0]
    assert ereignisse == [("receiving", A, "NATS-1"), ("shipping", A, "NATS-1")]
    async with _sitzung(fabrik, B) as sitzung:
        fremd = (await sitzung.execute(sa.text(
            "SELECT count(*) FROM public.inventory_epcis_events WHERE sku = :sku"), {"sku": sku})).scalar_one()
    assert fremd == 0


def _app(mandant: str) -> FastAPI:
    """Die Router des Dienstes; die Claims legt sonst die AuthMiddleware nach der Token-Pruefung ab."""
    app = FastAPI()

    @app.middleware("http")
    async def geprueft(request, call_next):
        request.state.auth_claims = {"tenant_id": mandant}
        return await call_next(request)

    app.include_router(INV.api.api_router, prefix="/api/v1")
    return app


@pytest.mark.asyncio
async def test_anlagen_ueber_http_werden_gespeichert(fabrik, monkeypatch):
    """Bis 31.12.2026 committete nur der Wareneingang: Lager und EPCIS meldeten 201 und verwarfen die Zeile."""
    monkeypatch.setattr(INV.session, "get_session_factory", lambda: fabrik)
    code = _kennung("WH")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(A)), base_url="http://dienst") as client:
        lager = await client.post("/api/v1/warehouses/", json={"code": code, "name": "Lager"})
        ereignis = await client.post("/api/v1/inventory/epcis/events", json={
            "event_type": "ObjectEvent", "biz_step": "receiving", "read_point": "WH1/DOCK-1", "sku": code,
            "quantity": 5.0, "extensions": {"poNumber": "PO-123"}})
        assert (lager.status_code, ereignis.status_code) == (201, 201), (lager.text, ereignis.text)
        liste = await client.get("/api/v1/inventory/epcis/events")
        assert code in [e["sku"] for e in liste.json()["items"]]
    async with _sitzung(fabrik, A) as sitzung:
        gespeichert = (await sitzung.execute(sa.text(
            "SELECT (SELECT count(*) FROM public.inventory_warehouses WHERE code = :c), "
            "(SELECT count(*) FROM public.inventory_epcis_events WHERE sku = :c AND tenant_id = :t)"),
            {"c": code, "t": A})).one()
    assert tuple(gespeichert) == (1, 1)


@pytest.mark.asyncio
async def test_kopfzeile_eines_anderen_mandanten_wird_abgewiesen(fabrik, monkeypatch):
    monkeypatch.setattr(INV.session, "get_session_factory", lambda: fabrik)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(A)), base_url="http://dienst") as client:
        antwort = await client.get("/api/v1/inventory/epcis/events", headers={"X-Tenant-ID": B})
    assert antwort.status_code == 403


SITZUNG_ROH = __import__("re").compile(r"Depends\(\s*get_session\s*\)")


def test_endpunkte_binden_die_sitzung_vor_der_antwort():
    """Ohne scope="function" laeuft der commit nach dem Senden: ein fehlgeschlagener commit hiesse trotzdem 201."""
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[1] / "services" / "inventory" / "app"
    roh = [str(p.relative_to(wurzel)) for p in wurzel.rglob("*.py") if SITZUNG_ROH.search(p.read_text(encoding="utf-8"))]
    assert roh == []
    assert INV.session.SITZUNG.dependency is INV.session.get_session
    assert INV.session.SITZUNG.scope == "function"
    assert SITZUNG_ROH.search("session=Depends(get_session)")
    assert not SITZUNG_ROH.search('session=Depends(get_session, scope="function")')


# ── Startsperre: RLS muss fuer die Dienstverbindung greifen (31.12.2026) ────────────────────────────


@pytest.mark.asyncio
async def test_rls_greift_fuer_valeo_app(verbindung):
    assert await INV.session.rls_probleme(verbindung) == []


@pytest.mark.asyncio
async def test_superuser_verweigert_den_produktionsstart():
    """Als Superuser bindet keine Policy - der Dienst darf so in der Produktion nicht starten."""
    if not URL.startswith("postgresql"):
        pytest.skip("TEST_DATABASE_URL (Pruefstand) nicht gesetzt")
    engine = create_async_engine(URL.replace("postgresql://", "postgresql+asyncpg://", 1))
    try:
        async with engine.connect() as conn:
            superuser = (await conn.execute(sa.text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user"))).scalar()
        if not superuser:
            pytest.skip("Pruefstand-Login ist kein Superuser")
        probleme = await INV.session.pruefe_rls_wirksam(engine, "development")
        assert any("Superuser" in p for p in probleme), probleme
        with pytest.raises(RuntimeError, match="RLS UNWIRKSAM"):
            await INV.session.pruefe_rls_wirksam(engine, "production")
    finally:
        await engine.dispose()
