"""LG-06: Empfangsschein der Fremdeinlagerung anlegen - gegen den gemeinsamen Pruefstand.

Mini-App mit dem echten Router, Mandant aus dem Kopf, Datenbank in einer zurueckgerollten Transaktion.
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import einkauf_bestellvorschlag
from app.core.database import get_db
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
PFAD = "/api/v1/einkauf/fremdwaren-einlagerung"


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"lg06-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                lager, kunde, artikel = (str(uuid.uuid4()) for _ in range(3))
                session.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                                {"id": mandant})
                session.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                                     "VALUES (:id, :t, 'HALLE-3', 'Halle 3')"), {"id": lager, "t": mandant})
                session.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, "
                                     "unit) VALUES (:id, :t, 'RAPS-1', 'Raps', 't')"), {"id": artikel, "t": mandant})
                session.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name) "
                                     "VALUES (:id, :t, 'K-4711', 'Hof Janssen')"), {"id": kunde, "t": mandant})
                app = FastAPI()
                app.include_router(einkauf_bestellvorschlag.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield {"client": TestClient(app), "db": session, "t": mandant, "lager": lager, "kunde": kunde,
                       "artikel": artikel}
        finally:
            transaktion.rollback()
    engine.dispose()


def _post(u, mandant: str | None = None, **daten):
    rumpf = {"eigentuemer_id": "K-4711", "warehouse_id": "HALLE-3", "artikel_nr": "RAPS-1", "menge_eingelagert": 24.5,
             "einlagerungsdatum": "2026-12-25", **daten}
    return u["client"].post(PFAD, json=rumpf, headers={"X-Tenant-ID": mandant or u["t"]})


def _zeile(u, nummer: str) -> dict:
    return dict(u["db"].execute(text(
        "SELECT * FROM domain_einkauf.fremdwaren_einlagerung WHERE tenant_id = :t AND einlagerungs_nr = :n"),
        {"t": u["t"], "n": nummer}).mappings().one())


def test_empfangsschein_loest_lager_eigentuemer_und_artikel_auf(umgebung):
    r = _post(umgebung, charge="CH-RAPS-9", lagerort="Box 4")
    assert r.status_code == 201, r.text
    nummer = r.json()["einlagerungs_nr"]
    assert nummer == "ES-20261225-001"
    zeile = _zeile(umgebung, nummer)
    assert (zeile["warehouse_id"], zeile["eigentuemer_id"], zeile["article_id"]) == (
        umgebung["lager"], umgebung["kunde"], umgebung["artikel"])
    assert (zeile["eigentuemer_name"], zeile["artikel_bezeichnung"], zeile["einheit"]) == ("Hof Janssen", "Raps", "t")
    assert float(zeile["menge_aktuell"]) == 24.5 and zeile["status"] == "eingelagert"
    assert _post(umgebung).json()["einlagerungs_nr"] == "ES-20261225-002"


def test_doppelte_nummer_ist_409(umgebung):
    assert _post(umgebung, einlagerungs_nr="ES-HAND-1").status_code == 201
    assert _post(umgebung, einlagerungs_nr="ES-HAND-1").status_code == 409


def test_fehlende_oder_fremde_stammdaten_sind_422(umgebung):
    assert _post(umgebung, warehouse_id="HALLE-9").status_code == 422
    assert _post(umgebung, artikel_nr="GIBT-ES-NICHT").status_code == 422
    assert _post(umgebung, eigentuemer_id="K-0000").status_code == 422
    assert _post(umgebung, eigentuemer_id="K-0000", eigentuemer_name="Fremdpartner Nord").status_code == 201
    assert _post(umgebung, menge_eingelagert=0).status_code == 422
    # fremder Mandant sieht weder Lager noch Kunde
    assert _post(umgebung, mandant=f"lg06-fremd-{uuid.uuid4().hex[:4]}").status_code == 422
