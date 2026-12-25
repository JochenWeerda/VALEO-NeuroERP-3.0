"""LO-08: Lieferavis mit Lieferschein und Tour verknuepft, Abgleich nach der Zustellung - gegen den Pruefstand.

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

from app.api.v1.endpoints import versandprofile
from app.core.database import get_db
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
PFAD = "/api/v1/logistik/versand/avise"


@pytest.fixture()
def umgebung():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    mandant = f"lo08-{uuid.uuid4().hex[:8]}"
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                ls_id, tour_id, stopp_id = (str(uuid.uuid4()) for _ in range(3))
                ls_nr = f"LS-{ls_id[:6]}"
                session.execute(text("INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, "
                                     "status) VALUES (:id, :t, 'sales_delivery', :nr, 'open')"),
                                {"id": ls_id, "t": mandant, "nr": ls_nr})
                session.execute(text("INSERT INTO domain_logistics.tours (id, tenant_id, date, status) "
                                     "VALUES (:id, :t, now(), 'GEPLANT')"), {"id": tour_id, "t": mandant})
                session.execute(text("INSERT INTO domain_logistics.tour_stops (id, tour_id, tenant_id, stop_order, "
                                     "delivery_note_ref, status) VALUES (:id, :tour, :t, 1, :nr, 'GEPLANT')"),
                                {"id": stopp_id, "tour": tour_id, "t": mandant, "nr": ls_nr})
                app = FastAPI()
                app.include_router(versandprofile.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield {"client": TestClient(app), "db": session, "t": mandant, "ls_id": ls_id, "ls_nr": ls_nr,
                       "tour_id": tour_id, "stopp_id": stopp_id}
        finally:
            transaktion.rollback()
    engine.dispose()


def _kopf(u, mandant: str | None = None) -> dict[str, str]:
    return {"X-Tenant-ID": mandant or u["t"]}


def _avis(u, **mehr):
    return u["client"].post(PFAD, json={"avis_datum": "2026-12-25", **mehr}, headers=_kopf(u))


def test_avis_wird_mit_lieferschein_und_tour_verknuepft(umgebung):
    r = _avis(umgebung, lieferschein_nr=umgebung["ls_nr"], kunden_nr="K-1")
    assert r.status_code == 201, r.text
    avis = r.json()
    assert (avis["lieferschein_id"], avis["tour_id"], avis["lieferschein_nr"]) == (
        umgebung["ls_id"], umgebung["tour_id"], umgebung["ls_nr"])
    # auch ueber die Beleg-ID
    assert _avis(umgebung, lieferschein_nr=umgebung["ls_id"]).json()["lieferschein_nr"] == umgebung["ls_nr"]


def test_unbekannter_oder_fremder_lieferschein_ist_422(umgebung):
    assert _avis(umgebung, lieferschein_nr="LS-GIBT-ES-NICHT").status_code == 422
    fremd = umgebung["client"].post(PFAD, json={"avis_datum": "2026-12-25", "lieferschein_nr": umgebung["ls_nr"]},
                                    headers=_kopf(umgebung, f"lo08-fremd-{uuid.uuid4().hex[:4]}"))
    assert fremd.status_code == 422


def test_abgleich_schliesst_erst_nach_der_zustellung(umgebung):
    avis = _avis(umgebung, lieferschein_nr=umgebung["ls_nr"]).json()
    pfad = f"{PFAD}/{avis['id']}/abgleichen"
    offen = umgebung["client"].post(pfad, headers=_kopf(umgebung))
    assert offen.status_code == 409 and "noch nicht zugestellt" in offen.text
    umgebung["db"].execute(text("UPDATE domain_logistics.tour_stops SET status = 'ABGELIEFERT', "
                                "actual_arrival = '2026-12-27 10:30+01' WHERE id = :id"), {"id": umgebung["stopp_id"]})
    r = umgebung["client"].post(pfad, headers=_kopf(umgebung))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "abgeschlossen" and r.json()["zugestellt_am"].startswith("2026-12-27")
    assert umgebung["client"].post(f"{PFAD}/{avis['avis_nr']}/abgleichen", headers=_kopf(umgebung)).status_code == 409


def test_avis_ohne_lieferschein_hat_nichts_abzugleichen(umgebung):
    avis = _avis(umgebung).json()
    assert avis["lieferschein_id"] is None
    r = umgebung["client"].post(f"{PFAD}/{avis['avis_nr']}/abgleichen", headers=_kopf(umgebung))
    assert r.status_code == 409


def test_tour_nach_dem_avis_wird_beim_abgleich_gefunden(umgebung):
    umgebung["db"].execute(text("UPDATE domain_logistics.tour_stops SET delivery_note_ref = 'anderer' WHERE id = :id"),
                           {"id": umgebung["stopp_id"]})
    avis = _avis(umgebung, lieferschein_nr=umgebung["ls_nr"]).json()
    assert avis["tour_id"] is None
    umgebung["db"].execute(text("UPDATE domain_logistics.tour_stops SET delivery_note_ref = :nr, "
                                "status = 'GELIEFERT' WHERE id = :id"),
                           {"nr": umgebung["ls_id"], "id": umgebung["stopp_id"]})
    r = umgebung["client"].post(f"{PFAD}/{avis['avis_nr']}/abgleichen", headers=_kopf(umgebung))
    assert r.status_code == 200 and r.json()["tour_id"] == umgebung["tour_id"]
