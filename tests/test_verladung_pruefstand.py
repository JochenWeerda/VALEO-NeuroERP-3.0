"""LO-07 gegen den gemeinsamen Pruefstand: Verladung anlegen, lesen, aendern, loeschen - Mandantengrenze, Frachtbrief.

Mini-App mit dem echten Router; Mandant fest, Datenbank in einer zurueckgerollten Transaktion.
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

from app.api.v1.endpoints import verladung
from app.core.database import get_db
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture()
def db():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                yield session
        finally:
            transaktion.rollback()
    engine.dispose()


def _client(db: Session, mandant: str, *rollen: str) -> TestClient:
    app = FastAPI()
    app.include_router(verladung.router, prefix="/api/v1")
    ersetze_nutzer(app, *(rollen or ALLE_FACHROLLEN))
    ersetze_mandant(app, mandant)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def _mandant() -> str:
    return f"lo07-{uuid.uuid4().hex[:8]}"


_EINGABE = {"kennzeichen": "LER-AB 12", "fahrer": "Janssen", "artikel": "Weizen B", "menge": 24.5, "einheit": "t",
            "ladeort": "Silo Leer", "kunde": "Muehle Aurich", "datum": "2026-12-28T07:00:00"}


def _frachtbriefe(db: Session, mandant: str) -> list:
    return db.execute(text("SELECT nummer, kennzeichen, menge FROM domain_logistics.frachtbriefe "
                           "WHERE tenant_id = :t"), {"t": mandant}).all()


def test_anlegen_lesen_aendern_im_eigenen_mandanten(db: Session):
    mandant = _mandant()
    client = _client(db, mandant)
    r = client.post("/api/v1/verladung", json=_EINGABE)
    assert r.status_code == 201, r.text
    vid = r.json()["id"]
    assert r.json()["tenant_id"] == mandant and r.json()["status"] == "geplant"
    assert [v["id"] for v in client.get("/api/v1/verladung").json()] == [vid]
    assert client.get(f"/api/v1/verladung/{vid}").json()["kennzeichen"] == "LER-AB 12"
    r = client.patch(f"/api/v1/verladung/{vid}", json={"menge": 25.0, "notiz": "Rampe 2"})
    assert r.status_code == 200 and (r.json()["menge"], r.json()["notiz"]) == (25.0, "Rampe 2")
    assert _frachtbriefe(db, mandant) == [], "geplant erzeugt noch keinen Frachtbrief"


def test_verladen_erzeugt_genau_einen_frachtbrief_und_sperrt_das_loeschen(db: Session):
    mandant = _mandant()
    client = _client(db, mandant)
    vid = client.post("/api/v1/verladung", json=_EINGABE).json()["id"]
    assert client.patch(f"/api/v1/verladung/{vid}", json={"status": "verladen"}).status_code == 200
    assert client.patch(f"/api/v1/verladung/{vid}", json={"notiz": "nachgetragen"}).status_code == 200
    briefe = _frachtbriefe(db, mandant)
    assert len(briefe) == 1 and briefe[0][0] == f"FB-{vid}"[:60] and float(briefe[0][2]) == 24.5
    assert client.delete(f"/api/v1/verladung/{vid}").status_code == 409


def test_ohne_frachtbrief_wird_geloescht(db: Session):
    client = _client(db, _mandant())
    vid = client.post("/api/v1/verladung", json=_EINGABE).json()["id"]
    assert client.delete(f"/api/v1/verladung/{vid}").status_code == 204
    assert client.get(f"/api/v1/verladung/{vid}").status_code == 404


def test_fremder_mandant_sieht_und_aendert_nichts(db: Session):
    eigen, fremd = _mandant(), _mandant()
    vid = _client(db, eigen).post("/api/v1/verladung", json=_EINGABE).json()["id"]
    andere = _client(db, fremd)
    assert andere.get("/api/v1/verladung").json() == []
    assert andere.get(f"/api/v1/verladung/{vid}").status_code == 404
    assert andere.patch(f"/api/v1/verladung/{vid}", json={"menge": 1}).status_code == 404
    assert andere.delete(f"/api/v1/verladung/{vid}").status_code == 404


def test_schreiben_verlangt_die_lagerrolle_und_gueltige_eingaben(db: Session):
    mandant = _mandant()
    assert _client(db, mandant, "VERKAUF_LESEN").post("/api/v1/verladung", json=_EINGABE).status_code == 403
    client = _client(db, mandant)
    assert client.post("/api/v1/verladung", json={**_EINGABE, "menge": 0}).status_code == 422
    assert client.post("/api/v1/verladung", json={**_EINGABE, "kennzeichen": "X"}).status_code == 422


def test_status_nur_im_wertebereich(db: Session):
    client = _client(db, _mandant())
    vid = client.post("/api/v1/verladung", json=_EINGABE).json()["id"]
    assert client.patch(f"/api/v1/verladung/{vid}", json={"status": "irgendwas"}).status_code == 422
    assert client.patch(f"/api/v1/verladung/{vid}", json={"status": "in-verladung"}).json()["status"] == "in-verladung"


def test_maske_bedient_anlegen_aendern_und_verladen():
    from app.core.screen_definitions import get_screen_definition

    d = get_screen_definition("verladung/liste")
    anlegen = next(a for a in d["actions"] if a["key"] == "anlegen")
    assert (anlegen["commandEndpoint"], anlegen["method"]) == ("/api/v1/verladung", "POST")
    pflicht = {f["key"] for f in anlegen["inputFields"] if f.get("required")}
    assert pflicht == {"datum", "kennzeichen", "artikel", "menge"}
    zeile = {a["key"]: a for a in d["tables"][0]["rowActions"]}
    assert zeile["verladen"]["inputFields"][0]["defaultValue"] == "verladen"
    assert zeile["verladen"]["requiresConfirmation"] is True
    assert not d["tables"][0].get("rowRouteTemplate"), "keine Detailseite - kein toter Zeilenweg"
