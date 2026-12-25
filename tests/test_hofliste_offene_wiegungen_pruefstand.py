"""EW-01: Hofliste als Arbeitsliste der offenen Wiegungen und Zweitwiegung - gegen den gemeinsamen Pruefstand."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import hofliste
from app.core.database import get_db
from app.core.screen_definitions import get_screen_definition
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
PFAD = "/api/v1/waage/hofliste/offene-wiegungen"


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"ew01-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                session.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                                {"id": mandant})
                app = FastAPI()
                app.include_router(hofliste.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield {"client": TestClient(app), "db": session, "t": mandant}
        finally:
            transaktion.rollback()
    engine.dispose()


def _ticket(u, nr: str, *, richtung: str = "in", brutto=None, tara=None, erst: bool = True, mandant=None) -> str:
    tid = str(uuid.uuid4())
    u["db"].execute(text(
        "INSERT INTO domain_inventory.weighing_tickets (id, ticket_number, vehicle_plate, gross_weight, tare_weight, "
        "direction, tenant_id, first_weighing_at, status, allocation_status) VALUES (:id, :nr, 'LER-AB 12', :b, :ta, "
        ":r, :t, CASE WHEN :erst THEN now() - interval '20 minutes' END, 'open', 'unallocated')"),
        {"id": tid, "nr": nr, "b": brutto, "ta": tara, "r": richtung, "t": mandant or u["t"], "erst": erst})
    return tid


def _kopf(u, mandant=None):
    return {"X-Tenant-ID": mandant or u["t"]}


def test_arbeitsliste_zeigt_nur_offene_wiegungen_mit_hofdaten(umgebung):
    offen = _ticket(umgebung, "WS-1", brutto=38000)
    _ticket(umgebung, "WS-OHNE-ERST", brutto=None, erst=False)
    _ticket(umgebung, "WS-FREMD", brutto=30000, mandant="default")
    umgebung["db"].execute(text(
        "INSERT INTO domain_shared.waage_hofliste (id, tenant_id, kfz_kennzeichen, fahrer_name, lieferant_name, status, "
        "partievorerfassung, wiegeschein_id) VALUES (:id, :t, 'LER-AB 12', 'Jan', 'Hof Eilers', 'in_waegung', false, "
        ":ws)"), {"id": str(uuid.uuid4()), "t": umgebung["t"], "ws": offen})
    r = umgebung["client"].get(PFAD, headers=_kopf(umgebung))
    assert r.status_code == 200, r.text
    zeilen = r.json()
    assert [z["wiegeschein_nr"] for z in zeilen] == ["WS-1"]
    z = zeilen[0]
    assert (z["kennzeichen"], z["erstgewicht_kg"], z["lieferant_name"], z["fahrer_name"]) == (
        "LER-AB 12", 38000.0, "Hof Eilers", "Jan")
    spalten = {c["key"] for c in get_screen_definition("waage/hofliste")["tables"][0]["columns"]}
    assert spalten <= set(z)


def test_zweitwiegung_bei_anlieferung_setzt_tara_netto_und_schliesst(umgebung):
    tid = _ticket(umgebung, "WS-2", brutto=38000)
    hof = str(uuid.uuid4())
    umgebung["db"].execute(text(
        "INSERT INTO domain_shared.waage_hofliste (id, tenant_id, kfz_kennzeichen, status, partievorerfassung, "
        "wiegeschein_id) VALUES (:id, :t, 'LER-AB 12', 'in_waegung', false, :ws)"),
        {"id": hof, "t": umgebung["t"], "ws": tid})
    r = umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 14000}, headers=_kopf(umgebung))
    assert r.status_code == 200, r.text
    assert (r.json()["brutto_kg"], r.json()["tara_kg"], r.json()["netto_kg"]) == (38000.0, 14000.0, 24000.0)
    zeile = umgebung["db"].execute(text("SELECT status, net_weight, second_weighing_at FROM "
                                        "domain_inventory.weighing_tickets WHERE id = :id"), {"id": tid}).one()
    assert zeile.status == "closed" and float(zeile.net_weight) == 24000 and zeile.second_weighing_at is not None
    assert umgebung["db"].execute(text("SELECT status FROM domain_shared.waage_hofliste WHERE id = :id"),
                                  {"id": hof}).scalar() == "gewogen"
    assert umgebung["client"].get(PFAD, headers=_kopf(umgebung)).json() == []
    assert umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 14000},
                                   headers=_kopf(umgebung)).status_code == 409


def test_auslieferung_setzt_brutto_und_prueft_tara_unter_brutto(umgebung):
    tid = _ticket(umgebung, "WS-3", richtung="out", tara=13500)
    assert umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 12000},
                                   headers=_kopf(umgebung)).status_code == 422
    r = umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 40000}, headers=_kopf(umgebung))
    assert r.status_code == 200 and r.json()["netto_kg"] == 26500.0


def test_fremder_mandant_und_fehlende_erstwiegung(umgebung):
    tid = _ticket(umgebung, "WS-4", brutto=30000)
    fremd = f"ew01-fremd-{uuid.uuid4().hex[:4]}"
    assert umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 10000},
                                   headers=_kopf(umgebung, fremd)).status_code == 404
    ohne = _ticket(umgebung, "WS-5", brutto=30000, erst=False)
    assert umgebung["client"].post(f"{PFAD}/{ohne}/zweitwiegung", json={"gewicht_kg": 10000},
                                   headers=_kopf(umgebung)).status_code == 409
    assert umgebung["client"].post(f"{PFAD}/{tid}/zweitwiegung", json={"gewicht_kg": 0},
                                   headers=_kopf(umgebung)).status_code == 422
