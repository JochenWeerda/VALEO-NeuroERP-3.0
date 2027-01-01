"""Pflege der Lohnparameter: erfassen, Vier Augen, Abloesen, Rueckwirkung, Rechte (Nutzerentscheidung 01.01.2027).

Die Parameter gelten fuer alle Mandanten: Erfassen und Freigeben sind Plattformrecht, Lesen darf das Personalwesen.
Ein Wert gilt erst nach Freigabe durch eine zweite Person; die Rechnung nimmt ihn danach sofort.
"""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.v1.endpoints import personal_lohnparameter as wege
from app.auth.deps import get_current_user
from app.core.database import get_db
from app.core.screen_definitions import get_screen_definition
from app.services import lohn_parameter_pflege as pflege
from app.services.lohn_parameter_service import lade_parametersatz

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")

ERFASSER = {"sub": "erfasser-1", "roles": ["admin"]}
PRUEFER = {"sub": "pruefer-2", "roles": ["admin"]}
PERSONAL = {"sub": "personal-3", "roles": ["PERSONAL_BEARBEITEN"]}


@pytest.fixture
def db():
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    try:
        yield s
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


@pytest.fixture
def client(db):
    app = FastAPI()
    app.include_router(wege.router, prefix="/api/v1")
    wer = {"nutzer": ERFASSER}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: wer["nutzer"]

    def als(nutzer: dict) -> TestClient:
        wer["nutzer"] = nutzer
        return TestClient(app)

    return als


def _neu(**werte) -> dict:
    daten = {"schluessel": "kv_additional_rate_avg", "wert": "0.0315", "gueltig_ab": "2027-07-01",
             "status": "enacted", "szenario": "verbindlich", "quelle_fundstelle": "BMG-Bekanntmachung (Test)"}
    daten.update(werte)
    return daten


@pytest.mark.integration
def test_wert_gilt_erst_nach_freigabe_durch_eine_zweite_person(client, db):
    angelegt = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu())
    assert angelegt.status_code == 201, angelegt.text
    zeile = angelegt.json()
    assert (zeile["stand"], zeile["erfasst_von"], zeile["block"], zeile["einheit"]) == (
        "offen", "erfasser-1", "beitragssaetze", "Satz")
    assert zeile["anwendbar_ab_periode"] == "2027-07-01"
    assert lade_parametersatz(db, date(2027, 7, 1)).kv_additional_rate_avg != Decimal("0.0315")

    selbst = client(ERFASSER).post(f"/api/v1/personal/lohn/parameter/{zeile['id']}/freigeben")
    assert selbst.status_code == 409 and "Vier Augen" in selbst.json()["detail"]

    frei = client(PRUEFER).post(f"/api/v1/personal/lohn/parameter/{zeile['id']}/freigeben")
    assert frei.status_code == 200, frei.text
    assert (frei.json()["stand"], frei.json()["freigegeben_von"]) == ("gueltig", "pruefer-2")
    nochmal = client(PRUEFER).post(f"/api/v1/personal/lohn/parameter/{zeile['id']}/freigeben")
    assert nochmal.status_code == 409


@pytest.mark.integration
def test_abloesen_macht_die_alte_zeile_abgeloest_und_die_rechnung_nimmt_den_neuen_wert(client, db):
    alt = db.execute(sa.text(
        "SELECT id::text FROM domain_hr.lohn_parameter WHERE schluessel = 'kv_additional_rate_avg' "
        "AND gueltig_ab = '2027-01-01' AND szenario = 'verbindlich' AND NOT EXISTS "
        "(SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = lohn_parameter.id)")).scalar_one()
    neu = client(ERFASSER).post("/api/v1/personal/lohn/parameter",
                                json=_neu(gueltig_ab="2027-01-01", wert="0.0290", ersetzt_id=alt)).json()
    assert client(PRUEFER).post(f"/api/v1/personal/lohn/parameter/{neu['id']}/freigeben").status_code == 200
    abgeloest = client(PERSONAL).get("/api/v1/personal/lohn/parameter",
                                     params={"schluessel": "kv_additional_rate_avg", "stand": "abgeloest"}).json()
    assert alt in {z["id"] for z in abgeloest}
    satz = lade_parametersatz(db, date(2027, 3, 1))
    assert satz.kv_additional_rate_avg == Decimal("0.0290")
    assert satz.beitragssaetze_status == "unverified"  # die anderen Saetze 2027 bleiben ungeprueft


@pytest.mark.integration
@pytest.mark.parametrize(("werte", "meldung"), [
    ({"schluessel": "erfundener_wert"}, "Unbekannter Lohnparameter"),
    ({"anwendbar_ab_periode": "2027-09-01"}, "Rechtsgrundlage"),
    ({"szenario": "entwurf"}, "Status draft"),
    ({"ersetzt_id": "00000000-0000-0000-0000-000000000000"}, "gibt es nicht"),
])
def test_fachliche_absagen_sind_verstaendlich(client, werte, meldung):
    antwort = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu(**werte))
    assert antwort.status_code == 422, antwort.text
    assert meldung in antwort.json()["detail"]


@pytest.mark.integration
def test_rueckwirkend_mit_grundlage_wird_erfasst(client):
    antwort = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu(
        schluessel="grundfreibetrag_year", wert="12600", gueltig_ab="2027-01-01", anwendbar_ab_periode="2027-05-01",
        rueckrechnung_grundlage="§ 41c Abs. 1 EStG"))
    assert antwort.status_code == 201, antwort.text
    assert antwort.json()["rueckrechnung_grundlage"] == "§ 41c Abs. 1 EStG"


@pytest.mark.integration
def test_abloesen_nur_desselben_parameters_und_nur_freigegebener_zeilen(client, db):
    fremd = db.execute(sa.text(
        "SELECT id::text FROM domain_hr.lohn_parameter WHERE schluessel = 'bbg_kv_pv_month' LIMIT 1")).scalar_one()
    antwort = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu(ersetzt_id=fremd))
    assert antwort.status_code == 422 and "desselben Schluessels" in antwort.json()["detail"]
    offen = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu()).json()
    antwort = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=_neu(ersetzt_id=offen["id"]))
    assert antwort.status_code == 422 and "nicht freigegebene" in antwort.json()["detail"]


@pytest.mark.integration
def test_personal_liest_aber_pflegt_nicht(client):
    liste = client(PERSONAL).get("/api/v1/personal/lohn/parameter")
    assert liste.status_code == 200 and len(liste.json()) >= 66
    assert client(PERSONAL).post("/api/v1/personal/lohn/parameter", json=_neu()).status_code == 403


@pytest.mark.unit
def test_ohne_fachrolle_weder_lesen_noch_freigeben():
    app = FastAPI()
    app.include_router(wege.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: {"sub": "x", "roles": ["SALES_BEARBEITEN"]}
    app.dependency_overrides[get_db] = lambda: None
    c = TestClient(app)
    assert c.get("/api/v1/personal/lohn/parameter").status_code == 403
    assert c.post("/api/v1/personal/lohn/parameter/00000000-0000-0000-0000-000000000001/freigeben").status_code == 403


@pytest.mark.unit
def test_freigabe_einer_unbekannten_zeile_ist_404(monkeypatch):
    app = FastAPI()
    app.include_router(wege.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: PRUEFER

    class _Db:
        def rollback(self):
            pass

    app.dependency_overrides[get_db] = lambda: _Db()

    def _nicht_da(*_a):
        raise pflege.PflegeAbgelehnt(pflege.NICHT_GEFUNDEN)

    monkeypatch.setattr(pflege, "freigeben", _nicht_da)
    antwort = TestClient(app).post("/api/v1/personal/lohn/parameter/00000000-0000-0000-0000-000000000001/freigeben")
    assert antwort.status_code == 404


@pytest.mark.unit
def test_maske_freigabe_nur_fuer_offene_zeilen_und_fuer_agenten_gesperrt():
    d = get_screen_definition("personal/lohnparameter")
    freigeben = next(a for a in d["tables"][0]["rowActions"] if a["key"] == "freigeben")
    assert freigeben["visibleWhen"] == {"field": "stand", "values": ["offen"]}
    erfassen = next(a for a in d["actions"] if a["key"] == "erfassen")
    assert freigeben["forbiddenForAgents"] and erfassen["forbiddenForAgents"]
    assert {f["key"] for f in erfassen["inputFields"]} >= {"schluessel", "wert", "gueltig_ab", "status", "szenario",
                                                           "quelle_fundstelle", "rueckrechnung_grundlage", "ersetzt_id"}


@pytest.mark.integration
def test_geltende_zeilen_tragen_die_einheit_ihrer_groesse(db):
    """Saetze sind Satz, Monatsgroessen EUR/Monat, Tariffaktoren Faktor, der Rest EUR/Jahr (Fund 01.01.2027)."""
    zeilen = db.execute(sa.text(
        "SELECT p.schluessel, p.einheit FROM domain_hr.lohn_parameter p WHERE NOT EXISTS "
        "(SELECT 1 FROM domain_hr.lohn_parameter n WHERE n.ersetzt_id = p.id)")).all()
    satz = {"kv_general_rate", "kv_additional_rate_avg", "rv_rate", "alv_rate", "pv_rate",
            "pv_childless_surcharge_employee"}

    def erwartet(schluessel: str) -> str:
        if schluessel in satz:
            return "Satz"
        if schluessel.endswith("_month"):
            return "EUR/Monat"
        return "Faktor" if "faktor" in schluessel else "EUR/Jahr"

    falsch = sorted({(s, e) for s, e in zeilen if e != erwartet(s)})
    assert not falsch


@pytest.mark.integration
def test_einheit_kommt_von_der_nicht_abgeloesten_zeile_auch_bei_gleichem_zeitstempel(db):
    """CI 01.01.2027: Startwerte und Einheitenkorrektur entstehen in derselben Migrationstransaktion (gleiches
    ``erfasst_am``); die Einheit eines neuen Werts kam dann zufaellig von der abgeloesten Zeile."""
    alt = db.execute(sa.text("""
        INSERT INTO domain_hr.lohn_parameter (schluessel, block, wert, einheit, gueltig_ab, anwendbar_ab_periode,
            status, quelle_fundstelle, erfasst_von, freigegeben_von, freigegeben_am)
        VALUES ('kv_additional_rate_avg', 'beitragssaetze', 0.03, 'EUR/Jahr', DATE '2031-01-01', DATE '2031-01-01',
                'enacted', 'Test', 'a', 'b', now()) RETURNING id
    """)).scalar_one()
    db.execute(sa.text("""
        INSERT INTO domain_hr.lohn_parameter (schluessel, block, wert, einheit, gueltig_ab, anwendbar_ab_periode,
            status, quelle_fundstelle, ersetzt_id, erfasst_von, freigegeben_von, freigegeben_am)
        VALUES ('kv_additional_rate_avg', 'beitragssaetze', 0.03, 'Satz', DATE '2031-01-01', DATE '2031-01-01',
                'enacted', 'Test', :alt, 'a', 'b', now())
    """), {"alt": alt})
    for _ in range(5):
        assert pflege._art(db, "kv_additional_rate_avg") == ("beitragssaetze", "Satz")
