"""PM-01: Rezeptur ueber die Maske anlegen - Komponenten in Prozent, Einzelfuttermittel im Mandanten aufgeloest."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import futter_stamm
from app.core.database import get_db
from app.core.screen_definitions import get_screen_definition
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
PFAD = "/api/v1/futter/rezepte"


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"pm01-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                session.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                                {"id": mandant})
                app = FastAPI()
                app.include_router(futter_stamm.router, prefix="/api/v1/futter")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield {"client": TestClient(app), "db": session, "t": mandant}
        finally:
            transaktion.rollback()
    engine.dispose()


def _einzelfutter(u, nummer: str, name: str, mandant: str | None = None) -> str:
    fid = str(uuid.uuid4())
    u["db"].execute(text(
        "INSERT INTO domain_shared.futtermittel_einzelfutter (id, tenant_id, artikel_nummer, name, art) "
        "VALUES (:id, :t, :nr, :n, 'getreide')"), {"id": fid, "t": mandant or u["t"], "nr": nummer, "n": name})
    return fid


def _rumpf(**komponenten) -> dict:
    return {"rezept_code": f"R-{uuid.uuid4().hex[:5]}", "name": "Milchleistungsfutter 18", "tierart": "Rind",
            "komponenten": [{"einzelfutter_id": ref, "anteil_prozent": anteil} for ref, anteil in komponenten.items()]}


def test_anlage_wie_aus_der_maske_loest_nummer_und_name_auf(umgebung):
    gerste = _einzelfutter(umgebung, "EF-GERSTE", "Gerste")
    soja = _einzelfutter(umgebung, "EF-SOJA", "Sojaschrot")
    kopf = {"X-Tenant-ID": umgebung["t"]}
    r = umgebung["client"].post(PFAD, json=_rumpf(**{"EF-GERSTE": 60, "Sojaschrot": 40}), headers=kopf)
    assert r.status_code == 201, r.text
    komponenten = {k["einzelfutter_id"]: (k["komponente_name"], k["anteil"]) for k in r.json()["komponenten"]}
    assert komponenten == {gerste: ("Gerste", 0.6), soja: ("Sojaschrot", 0.4)}
    zeile = next(z for z in umgebung["client"].get(PFAD, headers=kopf).json() if z["id"] == r.json()["id"])
    spalten = {c["key"] for c in get_screen_definition("rezepte/editor")["tables"][0]["columns"]}
    assert spalten <= set(zeile)


def test_unbekannt_fremd_und_summe_ungleich_100(umgebung):
    _einzelfutter(umgebung, "EF-WEIZEN", "Weizen")
    _einzelfutter(umgebung, "EF-FREMD", "Mais", mandant="default")
    kopf = {"X-Tenant-ID": umgebung["t"]}
    assert umgebung["client"].post(PFAD, json=_rumpf(**{"EF-WEIZEN": 50, "EF-FREMD": 50}),
                                   headers=kopf).status_code == 422, "fremdes Einzelfuttermittel"
    assert umgebung["client"].post(PFAD, json=_rumpf(**{"EF-WEIZEN": 50, "Hafer": 50}),
                                   headers=kopf).status_code == 422, "unbekannt"
    assert umgebung["client"].post(PFAD, json=_rumpf(**{"EF-WEIZEN": 90}), headers=kopf).status_code == 422


def test_deaktivieren_nimmt_die_rezeptur_aus_der_liste(umgebung):
    _einzelfutter(umgebung, "EF-ROGGEN", "Roggen")
    kopf = {"X-Tenant-ID": umgebung["t"]}
    rid = umgebung["client"].post(PFAD, json=_rumpf(**{"EF-ROGGEN": 100}), headers=kopf).json()["id"]
    assert umgebung["client"].delete(f"{PFAD}/{rid}", headers=kopf).status_code == 204
    assert rid not in {z["id"] for z in umgebung["client"].get(PFAD, headers=kopf).json()}
