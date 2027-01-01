"""Dienstankuendigungen: geaenderte Lohnparameter ankuendigen, je Mandant zur Kenntnis nehmen, Uebergabe sperren.

Eine freigegebene verbindliche Parameterzeile wird in derselben Transaktion angekuendigt (alter und neuer Wert,
Gueltigkeit, Anwendung, Fundstelle, bei Rueckwirkung die Grundlage). Die Lohnzustaendigen jedes Mandanten nehmen sie
zur Kenntnis; bis dahin sperrt die Uebergabe des betroffenen Monats an den Steuerberater (Monatsabschluss).
"""

from __future__ import annotations

import asyncio
import os

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import rls_domain_support as support
from app.api.v1.endpoints import compat, dienst_ankuendigungen as wege, personal_lohnabrechnung, personal_lohnparameter
from app.auth.deps import get_current_user
from app.core.database import get_db
from app.core.screen_definitions import get_screen_definition
from app.core.tenant import get_tenant_id
from app.services import dienst_ankuendigungen as ankuendigungen
from rls_domain_support import A, B, SYSTEM

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")
MANDANT = "00000000-0000-0000-0000-00000000a001"

ERFASSER = {"sub": "erfasser-1", "roles": ["admin"]}
PRUEFER = {"sub": "pruefer-2", "roles": ["admin"]}
LOHN = {"sub": "lohn-3", "roles": ["PERSONAL_BEARBEITEN"]}
FIBU_LESEN = {"sub": "fibu-4", "roles": ["FINANCE_LESEN"]}
OHNE = {"sub": "lager-5", "roles": ["LAGER_BEARBEITEN"]}
KENNTNIS = "/api/v1/dienst-ankuendigungen/{}/kenntnisnahme"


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
    for router in (wege.router, personal_lohnparameter.router, personal_lohnabrechnung.router):
        app.include_router(router, prefix="/api/v1")
    wer = {"nutzer": ERFASSER}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: wer["nutzer"]
    app.dependency_overrides[get_tenant_id] = lambda: MANDANT

    def als(nutzer: dict) -> TestClient:
        wer["nutzer"] = nutzer
        return TestClient(app)

    return als


def _freigegeben(client, **werte) -> dict:
    daten = {"schluessel": "kv_additional_rate_avg", "wert": "0.0315", "gueltig_ab": "2027-07-01",
             "status": "enacted", "szenario": "verbindlich", "quelle_fundstelle": "BMG-Bekanntmachung (Test)"}
    daten.update(werte)
    zeile = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json=daten)
    assert zeile.status_code == 201, zeile.text
    frei = client(PRUEFER).post(f"/api/v1/personal/lohn/parameter/{zeile.json()['id']}/freigeben")
    assert frei.status_code == 200, frei.text
    return frei.json()


def _zu(db, lohn_parameter_id: str) -> dict | None:
    return db.execute(sa.text("SELECT * FROM domain_shared.dienst_ankuendigungen WHERE lohn_parameter_id = "
                              "CAST(:i AS uuid)"), {"i": lohn_parameter_id}).mappings().first()


@pytest.mark.integration
def test_freigabe_kuendigt_mit_altem_und_neuem_wert_an(client, db):
    zeile = _freigegeben(client)
    a = _zu(db, zeile["id"])
    assert a is not None and a["bereich"] == "PERSONAL" and a["veroeffentlicht_von"] == "pruefer-2"
    assert (float(a["wert_alt"]), float(a["wert_neu"]), a["rueckwirkend"]) == (0.029, 0.0315, False)
    assert "anzuwenden ab Abrechnungsmonat 07/2027" in a["text"] and "BMG-Bekanntmachung (Test)" in a["text"]


@pytest.mark.integration
def test_rueckwirkende_aenderung_nennt_rueckrechnung_und_grundlage(client, db):
    zeile = _freigegeben(client, schluessel="grundfreibetrag_year", wert="12600", gueltig_ab="2027-01-01",
                         anwendbar_ab_periode="2027-05-01", status="enacted",
                         rueckrechnung_grundlage="§ 41c Abs. 1 EStG")
    a = _zu(db, zeile["id"])
    assert a["rueckwirkend"] and a["rueckrechnung_grundlage"] == "§ 41c Abs. 1 EStG"
    assert "Rueckwirkend: Abrechnungsmonate 01/2027 bis vor 05/2027 neu rechnen" in a["text"]


@pytest.mark.integration
def test_entwurf_und_offene_zeile_werden_nicht_angekuendigt(client, db):
    entwurf = _freigegeben(client, szenario="entwurf", status="draft")
    assert _zu(db, entwurf["id"]) is None
    offen = client(ERFASSER).post("/api/v1/personal/lohn/parameter", json={
        "schluessel": "kv_additional_rate_avg", "wert": "0.0316", "gueltig_ab": "2027-08-01", "status": "enacted",
        "quelle_fundstelle": "BMG-Bekanntmachung (Test)"}).json()
    assert _zu(db, offen["id"]) is None


@pytest.mark.integration
def test_abloesung_heisst_korrektur_und_nennt_den_abgeloesten_wert(client, db):
    erste = _freigegeben(client)
    zweite = _freigegeben(client, wert="0.0320", ersetzt_id=erste["id"])
    a = _zu(db, zweite["id"])
    assert a["text"].startswith("Korrektur:") and (float(a["wert_alt"]), float(a["wert_neu"])) == (0.0315, 0.032)


@pytest.mark.integration
def test_kenntnisnahme_durch_lohnzustaendige_einmal_und_bleibend(client, db):
    a = _zu(db, _freigegeben(client)["id"])
    liste = client(FIBU_LESEN).get("/api/v1/dienst-ankuendigungen", params={"nur_offen": True})
    assert liste.status_code == 200 and str(a["id"]) in {z["id"] for z in liste.json()}
    assert client(FIBU_LESEN).post(KENNTNIS.format(a["id"])).status_code == 403
    assert client(OHNE).get("/api/v1/dienst-ankuendigungen").status_code == 403

    erste = client(LOHN).post(KENNTNIS.format(a["id"]))
    assert erste.status_code == 200, erste.text
    assert (erste.json()["stand"], erste.json()["zur_kenntnis_von"]) == ("zur_kenntnis_genommen", "lohn-3")
    nochmal = client({"sub": "lohn-6", "roles": ["PERSONAL_ADMIN"]}).post(KENNTNIS.format(a["id"])).json()
    assert (nochmal["zur_kenntnis_von"], nochmal["zur_kenntnis_am"]) == ("lohn-3", erste.json()["zur_kenntnis_am"])
    offen = client(LOHN).get("/api/v1/dienst-ankuendigungen", params={"nur_offen": True}).json()
    assert str(a["id"]) not in {z["id"] for z in offen}
    assert client(LOHN).post(KENNTNIS.format("00000000-0000-0000-0000-000000000000")).status_code == 404


@pytest.mark.integration
def test_uebergabe_an_den_steuerberater_sperrt_bis_zur_kenntnisnahme(client, db):
    abschluss = {"period": "2027-01", "employees": [{"employeeRef": "ma-1", "gross": 3500, "taxClass": 1}]}
    gesperrt = client(LOHN).post("/api/v1/personal/lohn/closeout-preview", json=abschluss)
    assert gesperrt.status_code == 200, gesperrt.text
    body = gesperrt.json()
    offen = {a["titel"] for a in body["parameterAenderungen"] if a["stand"] == "offen"}
    assert {"Lohnparameter bbg_kv_pv_month ab 01.01.2027", "Lohnparameter jaeg_year ab 01.01.2027"} <= offen
    assert body["status"] == "blocked"
    assert {b["code"] for b in body["blockers"]} == {ankuendigungen.BLOCKER_KENNTNISNAHME}

    for a in body["parameterAenderungen"]:
        assert client(LOHN).post(KENNTNIS.format(a["id"])).status_code == 200
    frei = client(LOHN).post("/api/v1/personal/lohn/closeout-preview", json=abschluss).json()
    assert frei["status"] == "ready_for_external_approval" and frei["blockers"] == []
    assert all(a["stand"] == "zur_kenntnis_genommen" for a in frei["parameterAenderungen"])
    # Ein anderer Monat betrifft die Jahreswerte nicht.
    maerz = client(LOHN).post("/api/v1/personal/lohn/closeout-preview", json={**abschluss, "period": "2027-03"})
    assert maerz.json()["parameterAenderungen"] == []


@pytest.mark.integration
def test_ankuendigung_und_kenntnisnahme_sind_unveraenderlich(client, db):
    a = _zu(db, _freigegeben(client)["id"])
    client(LOHN).post(KENNTNIS.format(a["id"]))
    for sql in ("UPDATE domain_shared.dienst_ankuendigungen SET titel = 'x' WHERE id = :i",
                "DELETE FROM domain_shared.dienst_ankuendigungen WHERE id = :i",
                "DELETE FROM domain_shared.dienst_ankuendigung_kenntnisnahmen WHERE ankuendigung_id = :i"):
        with pytest.raises(DBAPIError, match="Nachweise"):
            with db.begin_nested():
                db.execute(sa.text(sql), {"i": a["id"]})


@pytest.mark.integration
def test_benachrichtigungszentrum_zeigt_ankuendigungen_nur_den_betroffenen_rollen(client, db):
    a = _zu(db, _freigegeben(client)["id"])
    fuer_lohn = asyncio.run(compat.list_benachrichtigungen(tenant_id=MANDANT, db=db, user=LOHN))["items"]
    eintrag = next(e for e in fuer_lohn if e["id"] == str(a["id"]))
    assert (eintrag["typ"], eintrag["gelesen"]) == ("info", False)
    assert asyncio.run(compat.list_benachrichtigungen(tenant_id=MANDANT, db=db, user=OHNE))["items"] == []


@pytest.fixture(scope="module")
def rls_probe():
    tabelle = "domain_shared.dienst_ankuendigung_kenntnisnahmen"
    with support.probe((tabelle,)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        ankuendigung = conn.execute(sa.text(
            "SELECT id FROM domain_shared.dienst_ankuendigungen ORDER BY veroeffentlicht_am LIMIT 1")).scalar_one()
        rows = {t: str(support.seed_row(conn, tabelle, t, ankuendigung_id=ankuendigung)["id"]) for t in (A, B, SYSTEM)}
        support.as_app(conn)
        yield conn, rows


@pytest.mark.integration
def test_kenntnisnahme_nur_im_eigenen_mandanten(rls_probe):
    """Wie support.assert_tenant_isolation, ohne Aendern und Loeschen: die Kenntnisnahme ist ein Nachweis."""
    conn, rows = rls_probe
    tabelle = "domain_shared.dienst_ankuendigung_kenntnisnahmen"
    with support.tenant_scope(A, "test"):
        sichtbar = support.keys(conn, tabelle, "id")
        assert rows[A] in sichtbar and not sichtbar & {rows[B], rows[SYSTEM]}
        with conn.begin_nested():
            support.insert_row(conn, tabelle, A, "id", ankuendigung_id=_zweite_ankuendigung(conn))
        for fremd in (B, SYSTEM):
            assert "row-level security" in support.rejected_insert_with(conn, tabelle, fremd, "id",
                                                                        ankuendigung_id=_eine_ankuendigung(conn))
    assert not support.keys(conn, tabelle, "id")


def _zweite_ankuendigung(conn) -> str:
    return conn.execute(sa.text(
        "SELECT id FROM domain_shared.dienst_ankuendigungen ORDER BY veroeffentlicht_am OFFSET 1 LIMIT 1")).scalar_one()


def _eine_ankuendigung(conn) -> str:
    return conn.execute(sa.text(
        "SELECT id FROM domain_shared.dienst_ankuendigungen ORDER BY veroeffentlicht_am LIMIT 1")).scalar_one()


@pytest.mark.unit
def test_maske_fuehrt_die_kenntnisnahme_als_serveraktion():
    screen = get_screen_definition("personal/dienst-ankuendigungen")
    assert '"/api/v1/dienst-ankuendigungen"' in __import__("json").dumps(screen)
    aktion = {a["key"]: a for a in screen["tables"][0]["rowActions"]}["zur_kenntnis_nehmen"]
    assert aktion["commandEndpoint"] == "/api/v1/dienst-ankuendigungen/{entity_id}/kenntnisnahme"
    assert aktion["forbiddenForAgents"] and aktion["visibleWhen"] == {"field": "stand", "values": ["offen"]}
