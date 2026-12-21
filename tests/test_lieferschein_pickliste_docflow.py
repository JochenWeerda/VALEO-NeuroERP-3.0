"""Lieferschein (DocFlow) -> WMS-Pickliste -> Lagerabgang genau einmal (BELEG-052 Phase 1, 09.11.2026).

Der Lagerabgang eines Lieferscheins entsteht beim Bestaetigen der Pickliste. Bis 09.11.2026 scheiterte jede Anlage
einer Pickliste am Schema (Nummer, Mandant und Sollmenge fehlten - es gab keine einzige), eine wiederholte Bestaetigung
haette den Bestand ein zweites Mal ausgebucht, und die Pickliste kannte nur den Altspeicher des Lieferscheins.
Gegen den frischen Pruefstand, in einer Transaktion, die zurueckgerollt wird.
"""
from __future__ import annotations

import os
import uuid
from decimal import Decimal

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")


@pytest.fixture
def lager():
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    if not verbindung.execute(sa.text(
            "SELECT 1 FROM information_schema.columns WHERE table_schema = 'domain_inventory' "
            "AND table_name = 'pick_list_lines' AND column_name = 'status'")).scalar():
        import importlib.util
        from pathlib import Path

        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        datei = Path(__file__).resolve().parents[1] / "alembic/versions/wms_pickposition_stand_20261110.py"
        spec = importlib.util.spec_from_file_location("m", datei)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        with Operations.context(MigrationContext.configure(verbindung)):
            modul.upgrade()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t = f"pl-{uuid.uuid4().hex[:8]}"
    ids = {k: str(uuid.uuid4()) for k in ("lager", "zone", "platz", "artikel", "bestand", "ls", "pos")}
    nr = f"W-{uuid.uuid4().hex[:6]}"
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    s.execute(sa.text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                      "VALUES (:id, :t, 'L1', 'Hauptlager')"), {"id": ids["lager"], "t": t})
    s.execute(sa.text("INSERT INTO domain_inventory.warehouse_zones (id, warehouse_id, zone_code, name, tenant_id) "
                      "VALUES (:id, :w, 'Z1', 'Halle 1', :t)"), {"id": ids["zone"], "w": ids["lager"], "t": t})
    s.execute(sa.text("INSERT INTO domain_inventory.warehouse_bins (id, zone_id, warehouse_id, bin_code, tenant_id) "
                      "VALUES (:id, :z, :w, 'F1', :t)"), {"id": ids["platz"], "z": ids["zone"], "w": ids["lager"], "t": t})
    s.execute(sa.text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, current_stock) "
                      "VALUES (:id, :t, :nr, 'Weizen A', 'kg', 5000)"), {"id": ids["artikel"], "t": t, "nr": nr})
    s.execute(sa.text("INSERT INTO domain_inventory.bin_stock (id, bin_id, article_id, quantity_kg, tenant_id) "
                      "VALUES (:id, :b, :a, 5000, :t)"), {"id": ids["bestand"], "b": ids["platz"], "a": ids["artikel"], "t": t})
    s.execute(sa.text(
        "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, source_system, "
        "currency, total_net, total_tax, total_gross, document_date, version, created_at, updated_at) "
        "VALUES (:id, :t, 'sales_delivery', :nr, 'open', 'test', 'EUR', 0, 0, 0, NOW(), 1, NOW(), NOW())"),
        {"id": ids["ls"], "t": t, "nr": f"LS-{uuid.uuid4().hex[:6]}"})
    s.execute(sa.text(
        "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, article_number, quantity, "
        "unit, unit_price, discount_percent, tax_rate, line_total_net, line_total_tax, line_total_gross, created_at, "
        "updated_at) VALUES (:id, :t, :h, 1, :nr, 30, 'dt', 0, 0, 0, 0, 0, 0, NOW(), NOW())"),
        {"id": ids["pos"], "t": t, "h": ids["ls"], "nr": nr})
    s.flush()
    try:
        yield {"db": s, "t": t, **ids}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _bestand(l) -> float:
    return float(l["db"].execute(sa.text("SELECT quantity_kg FROM domain_inventory.bin_stock WHERE id = :id"),
                                 {"id": l["bestand"]}).scalar())


def _teilstand(lager, liste, zeile):
    row = lager["db"].execute(sa.text("""
        SELECT l.quantity_picked, l.status, p.status,
               (SELECT status FROM domain_docflow.document_headers WHERE id = :ls)
        FROM domain_inventory.pick_list_lines l
        JOIN domain_inventory.pick_lists p ON p.id = l.pick_list_id
        WHERE l.id = :zeile AND p.id = :liste
    """), {"ls": lager["ls"], "zeile": zeile, "liste": liste["id"]}).one()
    return (*row, _bestand(lager))


def test_lieferschein_wird_genau_einmal_ausgebucht(lager):
    from app.services.warehouse_service import WarehouseService

    wms = WarehouseService(db=lager["db"], tenant_id=lager["t"])
    liste = wms.create_pick_list_from_delivery_note(lager["ls"], warehouse_id=lager["lager"])
    assert liste["delivery_note_id"] == lager["ls"]
    zeilen = lager["db"].execute(sa.text(
        "SELECT id, quantity_required, unit, bin_id FROM domain_inventory.pick_list_lines WHERE pick_list_id = :p"),
        {"p": liste["id"]}).mappings().all()
    assert [(float(z["quantity_required"]), z["unit"], z["bin_id"]) for z in zeilen] == [(3000.0, "kg", lager["platz"])]
    zeile = str(zeilen[0]["id"])

    # Teilmenge, dann der Rest: ausgebucht wird nur der Zuwachs
    assert wms.confirm_pick_list(liste["id"], [{"line_id": zeile, "quantity_picked": 1000}])["status"] == "IN_PROGRESS"
    assert _bestand(lager) == 4000.0
    vorher = _teilstand(lager, liste, zeile)
    assert vorher[:3] == (1000, "PARTIAL", "IN_PROGRESS")
    assert vorher[3] != "completed"
    with pytest.raises(ValueError, match="Sollmenge"):
        wms.confirm_pick_list(liste["id"], [{"line_id": zeile, "quantity_picked": 3001}])
    assert _teilstand(lager, liste, zeile) == vorher
    assert wms.confirm_pick_list(liste["id"], [{"line_id": zeile, "quantity_picked": 1000}])["status"] == "IN_PROGRESS"
    assert _teilstand(lager, liste, zeile) == vorher

    assert wms.confirm_pick_list(liste["id"], [{"line_id": zeile, "quantity_picked": 3000}])["status"] == "COMPLETED"
    assert _bestand(lager) == 2000.0

    kopf = lager["db"].execute(sa.text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                               {"id": lager["ls"]}).scalar()
    assert kopf == "completed"
    historie = lager["db"].execute(sa.text(
        "SELECT command FROM domain_docflow.document_status_history WHERE header_id = :id AND to_status = 'completed'"),
        {"id": lager["ls"]}).scalars().all()
    assert historie == ["deliver"]
    with pytest.raises(ValueError, match="bereits abgeschlossen"):
        wms.confirm_pick_list(liste["id"], [{"line_id": zeile, "quantity_picked": 3000}])
    assert _bestand(lager) == 2000.0


def test_nicht_freigegebener_lieferschein_wird_nicht_kommissioniert(lager):
    from app.services.warehouse_service import WarehouseService

    lager["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'draft' WHERE id = :id"),
                        {"id": lager["ls"]})
    with pytest.raises(ValueError, match="freigegeben"):
        WarehouseService(db=lager["db"], tenant_id=lager["t"]).create_pick_list_from_delivery_note(lager["ls"])


def test_picklistennummer_laeuft_je_mandant(lager):
    from app.services.warehouse_service import WarehouseService

    wms = WarehouseService(db=lager["db"], tenant_id=lager["t"])
    eins = wms.create_pick_list(lager["lager"], [{"article_id": lager["artikel"], "quantity_required": 1}])
    zwei = wms.create_pick_list(lager["lager"], [{"article_id": lager["artikel"], "quantity_required": 1}])
    nummern = lager["db"].execute(sa.text(
        "SELECT pick_list_number FROM domain_inventory.pick_lists WHERE id IN (:a, :b) ORDER BY pick_list_number"),
        {"a": eins["id"], "b": zwei["id"]}).scalars().all()
    assert nummern == [1, 2]


def test_abschluss_ist_wiederholbar_und_nur_fuer_freigegebene_lieferscheine(lager):
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services.docflow_service import DocflowService

    svc = DocflowService(lager["db"], lager["t"], "wms")
    svc.lieferung_abschliessen(lager["ls"], "PL-1")
    svc.lieferung_abschliessen(lager["ls"], "PL-1")  # schon abgeschlossen: ohne Wirkung
    historie = lager["db"].execute(sa.text(
        "SELECT count(*) FROM domain_docflow.document_status_history WHERE header_id = :id AND to_status = 'completed'"),
        {"id": lager["ls"]}).scalar()
    assert historie == 1
    lager["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'draft' WHERE id = :id"),
                        {"id": lager["ls"]})
    with pytest.raises(ValidationFailedError, match="freigegebener"):
        svc.lieferung_abschliessen(lager["ls"], "PL-2")
    with pytest.raises(EntityNotFoundError):
        svc.lieferung_abschliessen(str(uuid.uuid4()), "PL-3")


def test_fremde_pickposition_stoppt_vor_bestandsbuchung(lager):
    from app.services.warehouse_service import WarehouseService

    wms = WarehouseService(db=lager["db"], tenant_id=lager["t"])
    items = [{"article_id": lager["artikel"], "quantity_required": 1}]
    first = wms.create_pick_list(lager["lager"], items)
    other = wms.create_pick_list(lager["lager"], items)
    before = _bestand(lager)
    with pytest.raises(ValueError, match="gehört nicht"):
        wms.confirm_pick_list(first["id"], [
            {"line_id": entry["lines"][0]["id"], "quantity_picked": 1}
            for entry in (first, other)
        ])
    assert _bestand(lager) == before
    assert lager["db"].execute(sa.text(
        "SELECT status FROM domain_inventory.pick_lists WHERE id = :id AND tenant_id = :tenant"),
        {"id": first["id"], "tenant": lager["t"]}).scalar_one() == "OPEN"


def test_umlagerung_fehlendes_ziel_und_wiederholung(lager):
    from app.services.warehouse_service import WarehouseService

    db = lager["db"]
    wms = WarehouseService(db=db, tenant_id=lager["t"])
    ziel = str(uuid.uuid4())
    params = {"t": lager["t"], "a": lager["artikel"], "ziel": ziel}
    artikel = sa.text("SELECT current_stock FROM domain_inventory.articles WHERE tenant_id=:t AND id=:a")
    journal = sa.text("""
        SELECT id, movement_type, bin_id, quantity
        FROM domain_inventory.inventory_stock_movements
        WHERE tenant_id=:t AND article_id=:a
    """)
    # Nur den Fixture-Savepoint abschließen. Die äußere Testtransaktion bleibt offen.
    db.commit()
    with pytest.raises(ValueError, match=ziel):
        wms.transfer_bin_to_bin(lager["platz"], ziel, lager["artikel"], None, Decimal("25"))
    assert _bestand(lager) == 5000
    assert db.execute(artikel, params).scalar_one() == 5000
    assert db.execute(journal, params).all() == []

    db.execute(sa.text("""
        INSERT INTO domain_inventory.warehouse_bins (id, zone_id, warehouse_id, bin_code, tenant_id)
        VALUES (:ziel, :zone, :lager, 'F2', :t)
    """), {**params, "zone": lager["zone"], "lager": lager["lager"]})
    result = wms.transfer_bin_to_bin(lager["platz"], ziel, lager["artikel"], None, Decimal("25"))
    assert _bestand(lager) == 4975
    assert db.execute(sa.text("""
        SELECT quantity_kg FROM domain_inventory.bin_stock
        WHERE tenant_id=:t AND article_id=:a AND bin_id=:ziel
    """), params).scalar_one() == 25
    assert db.execute(artikel, params).scalar_one() == 5000
    rows = db.execute(journal, params).all()
    assert len(rows) == 2
    assert {(str(r.id), r.movement_type, str(r.bin_id), r.quantity) for r in rows} == {
        (result["from_movement_id"], "umbuchung_ausgang", lager["platz"], 25),
        (result["to_movement_id"], "umbuchung_eingang", ziel, 25),
    }


def test_fefo_teilentnahme_nach_mhd_ueber_mehrere_chargen(lager):
    from app.services.warehouse_service import WarehouseService

    db = lager["db"]
    wms = WarehouseService(db=db, tenant_id=lager["t"])
    params = {"t": lager["t"], "a": lager["artikel"], "b": lager["platz"]}
    # 5000 kg aufteilen. Die alphabetisch erste Charge hat das spätere MHD.
    db.execute(sa.text("UPDATE domain_inventory.bin_stock SET quantity_kg = 2000 "
                       "WHERE id = :id AND tenant_id = :t"), {"id": lager["bestand"], "t": lager["t"]})
    for charge, tage, menge in [("A", 60, 2000), ("Z", 30, 1000)]:
        db.execute(sa.text("""
            INSERT INTO domain_inventory.bin_stock
                (id, bin_id, article_id, batch_number, best_before_date, quantity_kg, tenant_id)
            VALUES (:id, :b, :a, :charge, CURRENT_DATE + :tage, :menge, :t)
        """), {**params, "id": str(uuid.uuid4()), "charge": charge, "tage": tage, "menge": menge})

    liste = wms.create_pick_list(lager["lager"], [{"article_id": lager["artikel"], "quantity_required": 1500}])
    assert [(z["batch_number"], z["pick_kg"]) for z in liste["lines"]] == [("Z", 1000), ("A", 500)]
    assert liste["lines"][0]["best_before_date"] < liste["lines"][1]["best_before_date"]
    picked = [{"line_id": z["id"], "quantity_picked": z["pick_kg"]} for z in liste["lines"]]
    assert wms.confirm_pick_list(liste["id"], picked)["status"] == "COMPLETED"

    rows = db.execute(sa.text("""
        SELECT batch_number, quantity_kg FROM domain_inventory.bin_stock
        WHERE tenant_id=:t AND article_id=:a AND bin_id=:b
    """), params).all()
    assert dict(rows) == {"Z": 0, "A": 1500, None: 2000}
    assert db.execute(sa.text("SELECT current_stock FROM domain_inventory.articles "
                              "WHERE tenant_id=:t AND id=:a"), params).scalar_one() == 3500


def test_fefo_abgelaufene_charge_bleibt_unberuehrt(lager):
    from app.services.warehouse_service import WarehouseService

    db = lager["db"]
    wms = WarehouseService(db=db, tenant_id=lager["t"])
    db.execute(sa.text("""
        UPDATE domain_inventory.bin_stock
        SET batch_number='ALT', best_before_date=CURRENT_DATE - 1, quantity_kg=4900
        WHERE id=:id AND tenant_id=:t
    """), {"id": lager["bestand"], "t": lager["t"]})
    db.execute(sa.text("""
        INSERT INTO domain_inventory.bin_stock
            (id, bin_id, article_id, batch_number, best_before_date, quantity_kg, tenant_id)
        VALUES (:id, :b, :a, 'HEUTE', CURRENT_DATE, 100, :t)
    """), {"id": str(uuid.uuid4()), "b": lager["platz"], "a": lager["artikel"], "t": lager["t"]})
    liste = wms.create_pick_list(lager["lager"], [{"article_id": lager["artikel"], "quantity_required": 150}])
    heute, rest = liste["lines"]
    assert (heute["batch_number"], heute["pick_kg"]) == ("HEUTE", 100)
    assert (rest["bin_id"], rest["batch_number"], rest["pick_kg"]) == (None, None, 50)
    result = wms.confirm_pick_list(liste["id"], [{"line_id": heute["id"], "quantity_picked": 100}])
    assert result["status"] == "IN_PROGRESS"
    assert _bestand(lager) == 4900


@pytest.mark.parametrize("table", ["bin_stock", "pick_list_lines"])
def test_mhd_nach_pickplanung_abgelaufen(lager, table):
    from app.services.warehouse_service import WarehouseService

    db = lager["db"]
    wms = WarehouseService(db=db, tenant_id=lager["t"])
    liste = wms.create_pick_list(lager["lager"], [{"article_id": lager["artikel"], "quantity_required": 100}])
    line = liste["lines"][0]["id"]
    if table == "bin_stock":
        db.execute(sa.text("UPDATE domain_inventory.bin_stock SET best_before_date=CURRENT_DATE - 1 "
                           "WHERE tenant_id=:t AND id=:id"), {"t": lager["t"], "id": lager["bestand"]})
    else:
        db.execute(sa.text("UPDATE domain_inventory.pick_list_lines SET best_before_date=CURRENT_DATE - 1 "
                           "WHERE tenant_id=:t AND id=:id"), {"t": lager["t"], "id": line})
    vorher = _teilstand(lager, liste, line)
    with pytest.raises(ValueError, match="MHD"):
        wms.confirm_pick_list(liste["id"], [{"line_id": line, "quantity_picked": 100}])
    assert _teilstand(lager, liste, line) == vorher
    assert db.execute(sa.text("SELECT count(*) FROM domain_inventory.inventory_stock_movements "
                              "WHERE tenant_id=:t AND article_id=:a"),
                      {"t": lager["t"], "a": lager["artikel"]}).scalar_one() == 0


def test_lot_fefo_unterdeckung_rollback_und_wiederholung(lager, monkeypatch):
    from datetime import timedelta
    from app.services import inventory_lot_trace_service as lots

    db = lager["db"]
    tenant, article, warehouse = lager["t"], lager["artikel"], lager["lager"]
    today = db.execute(sa.text("SELECT CURRENT_DATE")).scalar_one()

    def create(number, days, qty):
        expiry = None if days is None else today + timedelta(days=days)
        return lots.create_lot(db, tenant, article, warehouse, number, qty, mhd=expiry)["id"]

    expired = create("ALT", -1, 100)
    undated = create("OHNE", None, 2)
    later = create("A", 60, 10)
    first = create("Z", 30, 5)

    def state():
        balances = db.execute(sa.text("""
            SELECT id, current_qty FROM domain_inventory.inventory_lots
            WHERE tenant_id=:t AND article_id=:a AND warehouse_id=:w
        """), {"t": tenant, "a": article, "w": warehouse}).all()
        movements = db.execute(sa.text("""
            SELECT lot_id, quantity FROM domain_inventory.inventory_lot_movements
            WHERE tenant_id=:t AND movement_type='OUT'
        """), {"t": tenant}).all()
        return dict(balances), sorted(tuple(row) for row in movements)

    before = ({expired: 100, undated: 2, later: 10, first: 5}, [])
    assert state() == before
    with pytest.raises(lots.LotTraceError, match="Unterdeckung"):
        lots.pick_lots_fefo(db, tenant, article, warehouse, 18)
    assert state() == before

    consume = lots.consume_lot

    def fail_second(session, lot_id, *args, **kwargs):
        if lot_id == later:
            assert state()[1] == [(first, 5)]
            raise RuntimeError("zweite Charge")
        return consume(session, lot_id, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(lots, "consume_lot", fail_second)
        with pytest.raises(RuntimeError, match="zweite Charge"):
            lots.pick_lots_fefo(db, tenant, article, warehouse, 8)
    assert state() == before

    result = lots.pick_lots_fefo(db, tenant, article, warehouse, 8)
    assert [entry["lot_id"] for entry in result] == [first, later]
    assert state() == ({expired: 100, undated: 2, later: 7, first: 0}, sorted([(first, 5), (later, 3)]))


def test_sperrgrund_blockiert_einzelentnahme_und_fefo(lager):
    from datetime import timedelta
    from app.services import inventory_lot_trace_service as lots

    db = lager["db"]
    scope = (db, lager["t"], lager["artikel"], lager["lager"])
    today = db.execute(sa.text("SELECT CURRENT_DATE")).scalar_one()
    held = lots.create_lot(*scope, "HOLD", 10, mhd=today + timedelta(days=1), sperrgrund="QS")["id"]
    free = lots.create_lot(*scope, "FREE", 2, mhd=today + timedelta(days=2))["id"]

    with pytest.raises(lots.LotTraceError, match="gesperrt"):
        lots.consume_lot(db, held, lager["t"], 1)
    with pytest.raises(lots.LotTraceError, match="Unterdeckung"):
        lots.pick_lots_fefo(*scope, 3)
    result = lots.pick_lots_fefo(*scope, 2)
    assert [entry["lot_id"] for entry in result] == [free]

    params = {"t": lager["t"], "held": held, "free": free}
    row = db.execute(sa.text("""
        SELECT current_qty, status, sperrgrund FROM domain_inventory.inventory_lots
        WHERE tenant_id=:t AND id=:held
    """), params).one()
    assert tuple(row) == (10, "AKTIV", "QS")
    movements = db.execute(sa.text("""
        SELECT lot_id, quantity FROM domain_inventory.inventory_lot_movements
        WHERE tenant_id=:t AND lot_id IN (:held, :free) AND movement_type='OUT'
    """), params).all()
    assert [tuple(row) for row in movements] == [(free, 2)]


def test_chargeneingang_praezision_und_journal(lager):
    from app.services import inventory_lot_trace_service as lots

    db, tenant = lager["db"], lager["t"]
    scope = (db, tenant, lager["artikel"], lager["lager"])
    with pytest.raises(lots.LotTraceError, match="NUMERIC"):
        lots.create_lot(*scope, "ZU-KLEIN", 0.0001)
    created = lots.create_lot(*scope, "MINIMUM", 0.001)
    rows = db.execute(sa.text("""
        SELECT l.id, l.initial_qty, l.current_qty, m.movement_type, m.quantity
        FROM domain_inventory.inventory_lots l
        LEFT JOIN domain_inventory.inventory_lot_movements m
          ON m.tenant_id=l.tenant_id AND m.lot_id=l.id
        WHERE l.tenant_id=:t AND l.article_id=:a AND l.warehouse_id=:w
    """), {"t": tenant, "a": lager["artikel"], "w": lager["lager"]}).all()
    minimum = Decimal("0.001")
    assert [tuple(row) for row in rows] == [(created["id"], minimum, minimum, "IN", minimum)]
