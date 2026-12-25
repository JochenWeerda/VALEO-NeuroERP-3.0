"""LO-05: Frachtauftraege gegen den gemeinsamen Pruefstand - Vertrag, Mandantengrenze, Fehlerpfade.

Mini-App mit dem echten Router; Mandant aus dem Kopf der Testanfrage, Datenbank in einer zurueckgerollten
Transaktion (Savepoint je Commit des Endpunkts).
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import einkauf_lieferschein
from app.core.database import get_db
from testgrenze import ALLE_FACHROLLEN, ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
PFAD = "/api/v1/einkauf/frachtauftraege"


@pytest.fixture()
def client():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                app = FastAPI()
                app.include_router(einkauf_lieferschein.router, prefix="/api/v1")
                ersetze_nutzer(app, *ALLE_FACHROLLEN)
                ersetze_mandant(app)
                app.dependency_overrides[get_db] = lambda: session
                yield TestClient(app)
        finally:
            transaktion.rollback()
    engine.dispose()


def _kopf(mandant: str) -> dict[str, str]:
    return {"X-Tenant-ID": mandant}


def _neu(client: TestClient, mandant: str, nr: str, **mehr) -> dict:
    r = client.post(PFAD, json={"frachtauftrag_nr": nr, "spediteur_nr": "SP-7", "spediteur_name": "Spedition Janssen",
                                "lade_datum": "2026-12-28", **mehr}, headers=_kopf(mandant))
    assert r.status_code == 201, r.text
    return r.json()


def test_anlegen_lesen_aendern_loeschen(client: TestClient):
    mandant = f"fa-{uuid.uuid4().hex[:8]}"
    fa = _neu(client, mandant, "FA-1", belegnummer="LS-4711")
    assert fa["tenant_id"] == mandant and fa["spediteur_name"] == "Spedition Janssen"

    liste = client.get(PFAD, headers=_kopf(mandant)).json()
    assert [x["frachtauftrag_nr"] for x in liste] == ["FA-1"]

    r = client.patch(f"{PFAD}/{fa['id']}", json={"liefertermin": "2026-12-30"}, headers=_kopf(mandant))
    assert r.status_code == 200 and r.json()["liefertermin"] == "2026-12-30"

    assert client.delete(f"{PFAD}/{fa['id']}", headers=_kopf(mandant)).status_code == 204
    assert client.get(PFAD, headers=_kopf(mandant)).json() == []


def test_fremder_mandant_sieht_und_aendert_nichts(client: TestClient):
    eigen, fremd = f"fa-{uuid.uuid4().hex[:8]}", f"fa-{uuid.uuid4().hex[:8]}"
    fa = _neu(client, eigen, "FA-2")
    assert client.get(PFAD, headers=_kopf(fremd)).json() == []
    assert client.patch(f"{PFAD}/{fa['id']}", json={"telefon": "0491 1"}, headers=_kopf(fremd)).status_code == 404
    assert client.delete(f"{PFAD}/{fa['id']}", headers=_kopf(fremd)).status_code == 404
    assert [x["id"] for x in client.get(PFAD, headers=_kopf(eigen)).json()] == [fa["id"]]


def test_nummer_je_mandant_eindeutig(client: TestClient):
    eigen, fremd = f"fa-{uuid.uuid4().hex[:8]}", f"fa-{uuid.uuid4().hex[:8]}"
    _neu(client, eigen, "FA-3")
    doppelt = client.post(PFAD, json={"frachtauftrag_nr": "FA-3"}, headers=_kopf(eigen))
    assert doppelt.status_code == 409, doppelt.text
    _neu(client, fremd, "FA-3")  # derselbe Nummernkreis in einem anderen Mandanten ist erlaubt
    assert len(client.get(PFAD, headers=_kopf(eigen)).json()) == 1


def test_pflichtfeld_und_unbekannte_id(client: TestClient):
    mandant = f"fa-{uuid.uuid4().hex[:8]}"
    assert client.post(PFAD, json={"spediteur_nr": "SP-7"}, headers=_kopf(mandant)).status_code == 422
    assert client.patch(f"{PFAD}/gibt-es-nicht", json={}, headers=_kopf(mandant)).status_code == 404


def _lieferschein(client: TestClient, mandant: str, gewicht: float | None = 24500.0) -> str:
    from sqlalchemy import text

    session = client.app.dependency_overrides[get_db]()
    ls_id = str(uuid.uuid4())
    session.execute(text(
        "INSERT INTO einkauf_lieferscheine (id, tenant_id, lieferschein_nr, lieferschein_datum, niederlassung, "
        "lieferant_id, lieferant_name, liefer_termin, summe_gewicht) VALUES (:id, :t, :nr, '2026-12-27', 'NL Leer', "
        "'L-42', 'Agrarhandel Ems', '2026-12-29', :g)"),
        {"id": ls_id, "t": mandant, "nr": f"ELS-{ls_id[:6]}", "g": gewicht})
    return ls_id


def test_frachtauftrag_aus_lieferschein_uebernimmt_beleg_termine_und_gewicht(client: TestClient):
    mandant = f"lo05-{uuid.uuid4().hex[:8]}"
    ls_id = _lieferschein(client, mandant)
    r = client.post(f"{PFAD}/aus-lieferschein/{ls_id}", json={"spediteur_name": "Spedition Janssen",
                                                              "fracht_preis": 380.0}, headers=_kopf(mandant))
    assert r.status_code == 201, r.text
    fa = r.json()
    assert fa["lieferschein_id"] == ls_id and fa["belegnummer"].startswith("ELS-")
    assert fa["frachtauftrag_nr"] == f"FA-{fa['belegnummer']}"
    assert (fa["niederlassung"], fa["lade_datum"], fa["liefertermin"]) == ("NL Leer", "2026-12-27", "2026-12-29")
    assert (fa["kunde_name"], fa["gewicht_kg"], fa["fracht_preis"]) == ("Agrarhandel Ems", 24500.0, 380.0)
    assert fa["spediteur_name"] == "Spedition Janssen"
    # je Lieferschein ein Frachtauftrag
    assert client.post(f"{PFAD}/aus-lieferschein/{ls_id}", headers=_kopf(mandant)).status_code == 409


def test_lieferschein_eines_anderen_mandanten_ist_nicht_gefunden(client: TestClient):
    ls_id = _lieferschein(client, f"lo05-{uuid.uuid4().hex[:8]}")
    fremd = f"lo05-{uuid.uuid4().hex[:8]}"
    assert client.post(f"{PFAD}/aus-lieferschein/{ls_id}", headers=_kopf(fremd)).status_code == 404


def test_gewicht_und_preis_nicht_negativ(client: TestClient):
    mandant = f"lo05-{uuid.uuid4().hex[:8]}"
    r = client.post(PFAD, json={"frachtauftrag_nr": "FA-NEG", "gewicht_kg": -1}, headers=_kopf(mandant))
    assert r.status_code == 422
    fa = _neu(client, mandant, "FA-PREIS", gewicht_kg=1200, fracht_preis=95.5)
    r = client.patch(f"{PFAD}/{fa['id']}", json={"fracht_preis": -3}, headers=_kopf(mandant))
    assert r.status_code == 422


def test_maskenweg_ueber_die_lieferscheinnummer(client: TestClient):
    mandant = f"lo05-{uuid.uuid4().hex[:8]}"
    ls_id = _lieferschein(client, mandant, gewicht=None)
    nr = client.app.dependency_overrides[get_db]().execute(
        __import__("sqlalchemy").text("SELECT lieferschein_nr FROM einkauf_lieferscheine WHERE id = :id"),
        {"id": ls_id}).scalar()
    r = client.post(f"{PFAD}/aus-lieferschein", json={"lieferschein_nr": nr, "spediteur_nr": "SP-9"},
                    headers=_kopf(mandant))
    assert r.status_code == 201, r.text
    assert (r.json()["lieferschein_id"], r.json()["spediteur_nr"], r.json()["gewicht_kg"]) == (ls_id, "SP-9", None)
    assert client.post(f"{PFAD}/aus-lieferschein", json={"lieferschein_nr": "GIBT-ES-NICHT"},
                       headers=_kopf(mandant)).status_code == 404


def test_fracht_ermitteln_wendet_den_spediteurtarif_an(client: TestClient):
    from sqlalchemy import text

    mandant = f"lo09-{uuid.uuid4().hex[:8]}"
    session = client.app.dependency_overrides[get_db]()
    session.execute(text(
        "INSERT INTO domain_logistics.freight_tariffs (id, carrier_id, zone_from, zone_to, weight_from_kg, "
        "weight_to_kg, price_per_100kg, min_charge, tenant_id, status) VALUES "
        "(:id, 'SP-7', '26', '49', 0, 30000, 2.5, 120, :t, 'AKTIV')"), {"id": str(uuid.uuid4()), "t": mandant})
    fa = _neu(client, mandant, "FA-TARIF", gewicht_kg=24000)
    r = client.post(f"{PFAD}/{fa['id']}/fracht-ermitteln", json={"plz_von": "26789", "plz_nach": "49377"},
                    headers=_kopf(mandant))
    assert r.status_code == 200, r.text
    assert r.json()["fracht_preis"] == 600.0  # 240 x 2,50 EUR je 100 kg
    klein = _neu(client, mandant, "FA-KLEIN", gewicht_kg=1000)
    r = client.post(f"{PFAD}/{klein['id']}/fracht-ermitteln", json={"plz_von": "26789", "plz_nach": "49377"},
                    headers=_kopf(mandant))
    assert r.json()["fracht_preis"] == 120.0  # Mindestfracht


def test_fracht_ermitteln_ohne_tarif_gewicht_oder_spediteur(client: TestClient):
    mandant = f"lo09-{uuid.uuid4().hex[:8]}"
    plz = {"plz_von": "26789", "plz_nach": "80331"}
    ohne_tarif = _neu(client, mandant, "FA-OT", gewicht_kg=1000)
    assert client.post(f"{PFAD}/{ohne_tarif['id']}/fracht-ermitteln", json=plz,
                       headers=_kopf(mandant)).status_code == 404
    ohne_gewicht = _neu(client, mandant, "FA-OG")
    assert client.post(f"{PFAD}/{ohne_gewicht['id']}/fracht-ermitteln", json=plz,
                       headers=_kopf(mandant)).status_code == 422
    fremd = f"lo09-{uuid.uuid4().hex[:8]}"
    assert client.post(f"{PFAD}/{ohne_tarif['id']}/fracht-ermitteln", json=plz,
                       headers=_kopf(fremd)).status_code == 404
