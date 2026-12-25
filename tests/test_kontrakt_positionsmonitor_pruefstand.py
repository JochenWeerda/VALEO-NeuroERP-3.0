"""KS-02: Kontraktvergleich EK/VK je Artikel (Long/Short, gewichteter Preis, Spread) - gegen den Pruefstand."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import kontrakte, kontrakte_positionen
from app.core.database import get_db
from app.services.kontrakt_position_service import KontraktPositionService
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"ks02-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                session.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                                {"id": mandant})
                app = FastAPI()
                app.include_router(kontrakte_positionen.router, prefix="/api/v1")
                app.include_router(kontrakte.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield {"client": TestClient(app), "db": session, "t": mandant}
        finally:
            transaktion.rollback()
    engine.dispose()


def _kontrakt(u, art: str, artikel: str, menge: float, preis: float | None, *, status: str = "OFFEN",
              mandant: str | None = None) -> str:
    kid, zeile = str(uuid.uuid4()), str(uuid.uuid4())
    t = mandant or u["t"]
    u["db"].execute(text(
        "INSERT INTO domain_ops.kon_contract (contract_id, contract_no, contract_type, party_id, quantity_type, "
        "total_quantity, unit, status, tenant_id) VALUES (:k, :nr, :art, 'P-1', 'FEST', :m, 't', :s, :t)"),
        {"k": kid, "nr": f"K-{kid[:8]}", "art": art, "m": menge, "s": status, "t": t})
    u["db"].execute(text(
        "INSERT INTO domain_ops.kon_contract_line (line_id, contract_id, position_no, article_id, description1, "
        "qty_contract, unit_price, tenant_id) VALUES (:z, :k, 1, :a, :a, :m, :p, :t)"),
        {"z": zeile, "k": kid, "a": artikel, "m": menge, "p": preis, "t": t})
    return zeile


def _bewegung(u, zeile: str, menge: float, *, storniert: bool = False) -> None:
    kid = u["db"].execute(text("SELECT contract_id FROM domain_ops.kon_contract_line WHERE line_id = :z"),
                          {"z": zeile}).scalar_one()
    u["db"].execute(text(
        "INSERT INTO domain_ops.kon_contract_movement (movement_id, contract_id, line_id, quantity, tenant_id, "
        "is_storniert) VALUES (:id, :k, :z, :m, :t, :s)"),
        {"id": str(uuid.uuid4()), "k": kid, "z": zeile, "m": menge, "t": u["t"], "s": storniert})


def test_long_short_gewichteter_preis_und_spread(umgebung):
    artikel = f"WEIZEN-{uuid.uuid4().hex[:4]}"
    _kontrakt(umgebung, "EINKAUF", artikel, 1, 300)
    _kontrakt(umgebung, "ZUKAUF", artikel, 99, 200)
    verkauf = _kontrakt(umgebung, "VERKAUF", artikel, 150, 230)
    _bewegung(umgebung, verkauf, 30)
    _bewegung(umgebung, verkauf, 40, storniert=True)  # zaehlt nicht
    _kontrakt(umgebung, "VERKAUF", artikel, 500, 999, status="ERLEDIGT")  # erledigt: nicht offen
    _kontrakt(umgebung, "VERKAUF", artikel, 500, 999, mandant="default")  # fremder Mandant

    p = next(x for x in KontraktPositionService(umgebung["db"]).compute_positions(umgebung["t"]).positions
             if x.article_id == artikel)
    assert float(p.buy_avg_price) == pytest.approx(201.0), "1 t zu 300 und 99 t zu 200 ergeben 201, nicht 250"
    assert float(p.sell_rest_qty) == 120.0, "stornierte Bewegung mindert den Rest nicht"
    assert (float(p.net_position), p.signal) == (-20.0, "SHORT")
    assert float(p.spread) == pytest.approx(29.0)


def test_leseweg_fuer_die_maske_und_statische_route(umgebung):
    artikel = f"RAPS-{uuid.uuid4().hex[:4]}"
    _kontrakt(umgebung, "EINKAUF", artikel, 50, 400)
    kopf = {"X-Tenant-ID": umgebung["t"]}
    r = umgebung["client"].get("/api/v1/kontrakte/positionen/artikel", headers=kopf)
    assert r.status_code == 200, r.text
    zeile = next(z for z in r.json() if z["article_id"] == artikel)
    assert (zeile["id"], zeile["signal"], zeile["buy_rest_qty"]) == (artikel, "LONG", 50.0)
    # /positionen steht vor der Detailroute /{contract_id} (Router-Reihenfolge wie in api.py).
    r = umgebung["client"].get("/api/v1/kontrakte/positionen", headers=kopf)
    assert r.status_code == 200 and "positions" in r.json(), r.text
    from app.core.screen_definitions import get_screen_definition

    spalten = {c["key"] for c in get_screen_definition("kontrakte/positionen")["tables"][0]["columns"]}
    assert spalten <= set(zeile)
