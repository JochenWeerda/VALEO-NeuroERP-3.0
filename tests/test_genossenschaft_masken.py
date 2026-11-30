"""Studio-Masken der Ergebnisverwendung (ADR-087, Schnitt 8): Maskenaktionen, Listenwege, ScreenDefinitions.

Die Objektmaske schickt bei Aktionen ab Gefahrstufe "moderate" erst einen Trockenlauf (``_mode: dryRun``). Der
REST-Schritt kannte keinen Modus und haette ihn ausgefuehrt; der Maskenweg prueft im Trockenlauf nur und schreibt nichts.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.api.v1.endpoints.genossenschaft_masken_kommandos import angaben
from app.core.database import SessionLocal
from test_genossenschaft_ergebnisverwendung_lauf import JAHR, _buche, mandant  # noqa: F401  (Fixture)

BASIS = "/genossenschaft/ergebnisverwendung"


@pytest.mark.unit
def test_dialogwerte_kommen_in_der_form_des_laufwegs_an():
    werte = angaben("berechnen", {"dividendensatz": 0.04, "dividendenbasis": 10000, "rueckverguetung": "5000"})
    assert (werte.dividendensatz, werte.dividendenbasis, werte.rueckverguetung) == ("0.04", "10000", "5000")
    deckung = angaben("verlustdeckung_beschliessen", {"datum": "2026-12-01", "deckung_vortrag": 1500.5,
                                                      "deckung_kapitalruecklage": None})
    assert deckung.deckung.vortrag == "1500.5" and deckung.deckung.kapitalruecklage is None
    with pytest.raises(ValueError, match="Unbekannte Angaben: ausschuettung"):
        angaben("berechnen", {"ausschuettung": 1})
    with pytest.raises(ValueError, match="Datum fehlt"):
        angaben("feststellen", {})
    with pytest.raises(ValueError, match="Deckungsart"):
        angaben("verlustdeckung_beschliessen", {"datum": "2026-12-01"})


@pytest.mark.unit
def test_masken_sind_studio_masken_mit_fachwegen():
    from app.core.screen_definitions import get_screen_definition
    from app.services.genossenschaft_ergebnisverwendung_service import SCHRITT_ZUSTAENDE, ZUSTAENDE

    lauf = get_screen_definition("genossenschaft/ergebnisverwendung")
    schritte = {a["key"]: a for a in lauf["actions"]}
    assert set(schritte) == set(SCHRITT_ZUSTAENDE), "jeder Schritt des Laufs ist eine Aktion der Maske"
    assert [p["key"] for p in lauf["workflow"]["phases"]] == list(ZUSTAENDE)
    for key, aktion in schritte.items():
        assert aktion["commandEndpoint"] == f"/api/v1{BASIS}/{{entity_id}}/actions/{key}"
        assert aktion.get("forbiddenForAgents") is (None if key == "berechnen" else True), key
    assert schritte["auszahlen"]["dangerLevel"] == "critical" and schritte["auszahlen"]["auditReasonRequired"]
    for screen_id in ("ergebnisverwendung-liste", "satzungsprofile", "kontenrollen", "nebenbuch",
                      "nebenbuch-abstimmung"):
        definition = get_screen_definition(f"genossenschaft/{screen_id}")
        pfade = [a.get("commandEndpoint") or "" for t in definition["tables"] for a in t["rowActions"]]
        pfade += [a.get("commandEndpoint") or "" for a in definition["actions"]]
        # Das CLI kennt nur {entity_id} als Pfadparameter (Masken-Studio-Ratsche aktionen_ohne_cli).
        assert all(p.count("{") == p.count("{entity_id}") for p in pfade), (screen_id, pfade)


def _client(kennung: str, rolle: str):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import (genossenschaft_ergebnisverwendung, genossenschaft_masken_kommandos,
                                      genossenschaft_nebenbuch, genossenschaft_satzung)
    from app.core.database import get_db
    from app.core.exceptions import register_domain_exception_handlers
    from testgrenze import ersetze_mandant, ersetze_nutzer

    app = FastAPI()
    register_domain_exception_handlers(app)
    for modul in (genossenschaft_masken_kommandos, genossenschaft_ergebnisverwendung, genossenschaft_nebenbuch,
                  genossenschaft_satzung):
        app.include_router(modul.router)

    def sitzung():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = sitzung
    ersetze_mandant(app, kennung)
    ersetze_nutzer(app, rolle)
    return TestClient(app)


@pytest.fixture
def mandant_mit_audit(mandant):  # noqa: F811
    yield mandant
    with SessionLocal() as db:
        db.execute(text("DELETE FROM domain_crm.crm_action_audit_log WHERE tenant_id = :t"), {"t": mandant})
        db.commit()


@pytest.mark.integration
def test_maskenaktionen_pruefen_ohne_zu_schreiben_und_fuehren_den_schritt_einmal_aus(mandant_mit_audit):
    kennung = mandant_mit_audit
    beleg = _buche(kennung, date(JAHR + 1, 3, 15), "Warenverkauf", [("1200", D("100000")), ("8400", D("-100000"))])
    berechnen = {"dividendensatz": 0.04, "dividendenbasis": 10000, "_idempotencyKey": "gev-berechnen-1"}
    with _client(kennung, "FINANCE_LESEN") as leser:
        verboten = leser.post(f"{BASIS}/actions/anlegen", json={"geschaeftsjahr": JAHR})
    with _client(kennung, "FINANCE_ADMIN") as client:
        trocken_anlegen = client.post(f"{BASIS}/actions/anlegen", json={"geschaeftsjahr": JAHR, "_mode": "dryRun"})
        nach_trockenlauf = client.get(f"{BASIS}/{JAHR}")
        angelegt = client.post(f"{BASIS}/actions/anlegen", json={"geschaeftsjahr": JAHR, "_idempotencyKey": "gev-a"})
        doppelt = client.post(f"{BASIS}/actions/anlegen", json={"geschaeftsjahr": JAHR, "_mode": "dryRun"})
        zu_frueh = client.post(f"{BASIS}/{JAHR}/actions/pruefen", json={"_mode": "dryRun"})
        trocken = client.post(f"{BASIS}/{JAHR}/actions/berechnen", json={**berechnen, "_mode": "dryRun"})
        nach_trocken = client.get(f"{BASIS}/{JAHR}").json()["status"]
        ausgefuehrt = client.post(f"{BASIS}/{JAHR}/actions/berechnen", json=berechnen)
        wiederholt = client.post(f"{BASIS}/{JAHR}/actions/berechnen", json=berechnen)
        liste = client.get(BASIS).json()
        rechnung = {z["id"]: z for z in client.get(f"{BASIS}/{JAHR}/verwendungsrechnung").json()}
        kontrollen = client.get(f"{BASIS}/{JAHR}/kontrollen").json()
        protokoll = [z["aktion"] for z in client.get(f"{BASIS}/{JAHR}/protokoll").json()]
        abstimmungen = client.get("/genossenschaft/nebenbuch/abstimmungen").json()
        rollen = client.get("/genossenschaft/kontenrollen").json()
        konten = client.get("/genossenschaft/nebenbuch/konten")
    assert verboten.status_code == 403
    assert trocken_anlegen.json()["success"] is True and nach_trockenlauf.status_code == 404
    assert angelegt.json()["success"] is True, angelegt.json()
    assert doppelt.json()["success"] is False and "bereits" in doppelt.json()["error"]
    assert zu_frueh.json()["success"] is False and "ENTWURF" in zu_frueh.json()["error"]
    assert trocken.json()["success"] is True and nach_trocken == "ENTWURF"
    assert ausgefuehrt.json()["success"] is True, ausgefuehrt.json()
    assert "BERECHNET" in ausgefuehrt.json()["summary"]
    assert wiederholt.json()["success"] is True and protokoll == ["anlegen", "berechnen"]
    assert [(z["id"], z["status"]) for z in liste] == [(str(JAHR), "BERECHNET")]
    assert D(rechnung["gesetzliche"]["vorschlag"]) == D("50000") and rechnung["gesetzliche"]["beschluss"] is None
    assert kontrollen and all({"name", "erfuellt"} <= set(k) for k in kontrollen)
    assert {"Heute", f"Ende Geschaeftsjahr {JAHR}"} <= {a["anlass"] for a in abstimmungen}
    assert all(r["id"] == r["rolle"] for r in rollen)
    assert konten.status_code == 200 and isinstance(konten.json(), list)
    # Der Kopf zeigt Belegnummern, keine Journal-IDs.
    from app.core.tenant_context import tenant_scope
    from app.services.genossenschaft_ergebnisverwendung_service import belegnummern

    with tenant_scope(kennung, "Belegnummern im Test"), SessionLocal() as db:
        nummer = db.execute(text("SELECT entry_number FROM domain_erp.journal_entries WHERE id::text = :i"),
                            {"i": beleg}).scalar()
        nummern = belegnummern(db, kennung, {"rueckverguetung_journal_id": beleg, "vorweg_journal_id": None})
    assert nummer and nummern == {"rueckverguetung_journal_nr": nummer, "vorweg_journal_nr": None,
                                  "beschluss_journal_nr": None}
