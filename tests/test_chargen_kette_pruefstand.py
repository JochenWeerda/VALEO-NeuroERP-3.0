"""LG-10: Kette einer Charge rueckwaerts und vorwaerts (Lieferant, Lager, Lieferschein, Kunde) - gegen den Pruefstand."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import charges
from app.core.database import get_db
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"lg10-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as db:
                db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                           {"id": mandant})
                artikel, lager = str(uuid.uuid4()), str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit) "
                                "VALUES (:id, :t, 'WEIZEN', 'Weizen', 't')"), {"id": artikel, "t": mandant})
                db.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                                "VALUES (:id, :t, 'L1', 'Halle 1')"), {"id": lager, "t": mandant})
                app = FastAPI()
                app.include_router(charges.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: db
                yield {"client": TestClient(app), "db": db, "t": mandant, "artikel": artikel, "lager": lager}
        finally:
            transaktion.rollback()
    engine.dispose()


def _beleg(u, art: str, nummer: str, charge: str, menge: float, *, lieferant=None, kunde=None,
           status: str = "posted") -> None:
    kopf = str(uuid.uuid4())
    u["db"].execute(text(
        "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, supplier_id, "
        "customer_id, document_date) VALUES (:id, :t, :art, :nr, :s, :l, :k, now())"),
        {"id": kopf, "t": u["t"], "art": art, "nr": nummer, "s": status, "l": lieferant, "k": kunde})
    u["db"].execute(text(
        "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, article_number, quantity, "
        "unit, charge) VALUES (:id, :t, :h, 1, 'WEIZEN', :m, 't', :c)"),
        {"id": str(uuid.uuid4()), "t": u["t"], "h": kopf, "m": menge, "c": charge})


def test_kette_rueckwaerts_lager_vorwaerts(umgebung):
    u, nr = umgebung, f"CH-{uuid.uuid4().hex[:6]}"
    kennung = str(uuid.uuid4())
    u["db"].execute(text(
        "INSERT INTO domain_ops.ops_chargen (id, chargen_id, artikel, artikel_id, menge, lagerort, eingang, tenant_id) "
        "VALUES (:id, :nr, 'WEIZEN', :a, 30, 'Halle 1', now(), :t)"), {"id": kennung, "nr": nr, "a": u["artikel"],
                                                                      "t": u["t"]})
    u["db"].execute(text(
        "INSERT INTO domain_inventory.charge_lineage_links (id, tenant_id, article_id, from_charge, to_charge, "
        "process_type, quantity_share) VALUES (:id, :t, :a, 'CH-ROH', :nr, 'mix', 30)"),
        {"id": str(uuid.uuid4()), "t": u["t"], "a": u["artikel"], "nr": nr})
    _beleg(u, "goods_receipt", "WE-1", nr, 30, lieferant="L-HOF")
    _beleg(u, "goods_receipt", "WE-STORNO", nr, 99, lieferant="L-X", status="cancelled")
    u["db"].execute(text(
        "INSERT INTO domain_inventory.inventory_stock_movements (id, article_id, warehouse_id, movement_type, quantity, "
        "previous_stock, new_stock, tenant_id, charge, reference_number, unit, movement_date) VALUES (:id, :a, :w, "
        "'wareneingang', 30, 0, 30, :t, :nr, 'WE-1', 't', current_date)"),
        {"id": str(uuid.uuid4()), "a": u["artikel"], "w": u["lager"], "t": u["t"], "nr": nr})
    _beleg(u, "sales_delivery", "LS-7", nr, 12, kunde="K-MUELLER")

    r = u["client"].get(f"/api/v1/chargen/{kennung}/kette", headers={"X-Tenant-ID": u["t"]})
    assert r.status_code == 200, r.text
    zeilen = [(z["richtung"], z["stufe"], z["beleg"], z["partner"], z["lager"], z["menge"], z["charge"])
              for z in r.json()]
    assert zeilen == [
        ("rueckwaerts", "Vorgaengercharge", "mix", None, None, 30.0, "CH-ROH"),
        ("rueckwaerts", "Wareneingang", "WE-1", "L-HOF", None, 30.0, nr),
        ("lager", "Lagerbewegung wareneingang", "WE-1", None, "Halle 1", 30.0, nr),
        ("vorwaerts", "Lieferschein", "LS-7", "K-MUELLER", None, 12.0, nr),
    ]
    # Ueber die Chargen-Nr. dieselbe Kette; ein fremder Mandant sieht sie nicht.
    assert len(u["client"].get(f"/api/v1/chargen/{nr}/kette", headers={"X-Tenant-ID": u["t"]}).json()) == 4
    assert u["client"].get(f"/api/v1/chargen/{nr}/kette", headers={"X-Tenant-ID": "default"}).status_code == 404


def test_unbekannte_charge_und_statistik_route(umgebung):
    kopf = {"X-Tenant-ID": umgebung["t"]}
    assert umgebung["client"].get("/api/v1/chargen/GIBTS-NICHT/kette", headers=kopf).status_code == 404
    # /stats/summary faengt die Detailroute /{charge_id} nicht mehr ab.
    assert umgebung["client"].get("/api/v1/chargen/stats/summary", headers=kopf).status_code == 200
