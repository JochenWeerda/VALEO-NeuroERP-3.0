"""LO-03 gegen den gemeinsamen Pruefstand: eine offene Tour aendern - Kopf, Fuhrpark, Stoppreihenfolge, Grenzen.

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

from app.api.v1.endpoints import logistics_tour_aendern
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


def _kennung(praefix: str) -> str:
    return f"{praefix}-{uuid.uuid4().hex[:10]}"


def _fahrzeug(db: Session, mandant: str) -> str:
    fid = _kennung("F")
    db.execute(text("INSERT INTO domain_ops.ops_fahrzeuge (id, tenant_id, kennzeichen, typ) "
                    "VALUES (:id, :tid, :kz, 'LKW')"), {"id": fid, "tid": mandant, "kz": fid[-8:]})
    return fid


def _fahrer(db: Session, mandant: str) -> str:
    did = _kennung("DR")
    db.execute(text("INSERT INTO domain_ops.ops_fahrer (id, tenant_id, name, fuehrerschein) "
                    "VALUES (:id, :tid, 'Janssen', 'CE')"), {"id": did, "tid": mandant})
    return did


def _tour(db: Session, mandant: str, *stoppstatus: str, status: str = "GEPLANT") -> tuple[str, list[str]]:
    tour_id = _kennung("T")
    db.execute(text("INSERT INTO domain_logistics.tours (id, date, status, tenant_id) "
                    "VALUES (:id, now(), :status, :tid)"), {"id": tour_id, "status": status, "tid": mandant})
    stopps = []
    for platz, st in enumerate(stoppstatus, start=1):
        sid = _kennung("S")
        db.execute(text("INSERT INTO domain_logistics.tour_stops (id, tour_id, stop_order, status, tenant_id) "
                        "VALUES (:id, :tour, :platz, :status, :tid)"),
                   {"id": sid, "tour": tour_id, "platz": platz, "status": st, "tid": mandant})
        stopps.append(sid)
    return tour_id, stopps


@pytest.fixture()
def mandant() -> str:
    return _kennung("lo03")


@pytest.fixture()
def client(db: Session, mandant: str) -> TestClient:
    app = FastAPI()
    app.include_router(logistics_tour_aendern.router, prefix="/api/v1")
    ersetze_nutzer(app, *ALLE_FACHROLLEN)
    ersetze_mandant(app, mandant)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def _reihe(db: Session, tour_id: str) -> list[str]:
    return [r[0] for r in db.execute(text(
        "SELECT id FROM domain_logistics.tour_stops WHERE tour_id = :t ORDER BY stop_order"), {"t": tour_id})]


def test_kopf_und_reihenfolge_einer_offenen_tour_aendern(db: Session, client: TestClient, mandant: str):
    fahrzeug, fahrer = _fahrzeug(db, mandant), _fahrer(db, mandant)
    tour_id, (s1, s2, s3) = _tour(db, mandant, "ABGELIEFERT", "GEPLANT", "GEPLANT")
    r = client.patch(f"/api/v1/logistik/tours/{tour_id}", json={
        "vehicle_id": fahrzeug, "driver_id": fahrer, "date": "2026-12-28T06:00:00+01:00",
        "notes": "Hof zuerst", "stopp_reihenfolge": [s3, s2]})
    assert r.status_code == 200, r.text
    assert (r.json()["vehicle_id"], r.json()["driver_id"], r.json()["notes"]) == (fahrzeug, fahrer, "Hof zuerst")
    # der gelieferte Stopp bleibt vorn, die offenen in der neuen Folge
    assert _reihe(db, tour_id) == [s1, s3, s2]
    assert [s["id"] for s in r.json()["stops"]] == [s1, s3, s2]


def test_fahrzeug_eines_anderen_mandanten_wird_abgewiesen(db: Session, client: TestClient, mandant: str):
    fremd = _fahrzeug(db, _kennung("fremd"))
    tour_id, _ = _tour(db, mandant, "GEPLANT")
    r = client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"vehicle_id": fremd})
    assert r.status_code == 422
    assert "Fuhrpark" in r.json()["detail"]


def test_reihenfolge_muss_jeden_offenen_stopp_genau_einmal_nennen(db: Session, client: TestClient, mandant: str):
    tour_id, (s1, s2) = _tour(db, mandant, "ABGELIEFERT", "GEPLANT")
    for falsch in ([s1, s2], [s2, s2], []):
        r = client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"stopp_reihenfolge": falsch})
        assert r.status_code == 422, falsch


@pytest.mark.parametrize("status", ["STORNIERT", "ABGESCHLOSSEN"])
def test_stornierte_oder_abgeschlossene_tour_bleibt_wie_sie_ist(db: Session, client: TestClient, mandant: str,
                                                                status: str):
    tour_id, _ = _tour(db, mandant, "GEPLANT", status=status)
    r = client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"notes": "nachtraeglich"})
    assert r.status_code == 409


def test_tour_eines_anderen_mandanten_ist_nicht_gefunden(db: Session, client: TestClient):
    tour_id, _ = _tour(db, _kennung("fremd"), "GEPLANT")
    assert client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"notes": "x"}).status_code == 404


def test_leere_aenderung_und_unbekannte_felder(db: Session, client: TestClient, mandant: str):
    tour_id, _ = _tour(db, mandant, "GEPLANT")
    assert client.patch(f"/api/v1/logistik/tours/{tour_id}", json={}).status_code == 422
    assert client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"status": "ABGESCHLOSSEN"}).status_code == 422
    assert client.patch(f"/api/v1/logistik/tours/{tour_id}", json={"date": None}).status_code == 422
