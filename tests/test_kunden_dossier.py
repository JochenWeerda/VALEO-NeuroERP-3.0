"""KI-Zusammenfassung der Kundenakte (M4 CRM-Paritaet, 24.12.2026)."""
import json

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.api.v1.endpoints import customer_master_profile as api
from app.auth.deps import get_current_user
from app.core.screen_definitions import build_crm_customer_360_screen_definition
from app.services import kunden_dossier as dossier
from app.services.llm_gateway import parse_json_object

PROFIL = {"id": "synthetic-customer", "company_name": "Musterhof eG", "city": "Musterdorf", "credit_limit": 10000,
          "chefanweisung": "", "gesperrt_lieferung": False, "gesperrt_rechnung": False,
          "contact_person": "Erika Muster", "email": "erika@example.invalid", "iban": "DE02120300000000202051"}


def _fakten(**aenderung):
    werte = dict(kreditlimit=10000.0, offen=0.0, ueberfaellig=0.0, max_tage_ueberfaellig=0, offene_posten=0,
                 auftraege=3, auftragsvolumen=4200.0, kontakte=2, gesperrt=False, chefanweisung="")
    werte.update(aenderung)
    return dossier.Fakten(**werte)


def test_fakten_kommen_aus_den_registern_der_akte():
    f = dossier.fakten(PROFIL, [{"amount": 500, "days_overdue": 0}, {"amount": 700.5, "days_overdue": 45},
                                {"amount": 0, "days_overdue": 99}],
                       [{"total_amount": 1000}, {"total_amount": "250.5"}], [{"id": "a"}])
    assert (f.offen, f.ueberfaellig, f.max_tage_ueberfaellig, f.offene_posten) == (1200.5, 700.5, 45, 2)
    assert (f.auftraege, f.auftragsvolumen, f.kontakte, f.kreditlimit) == (2, 1250.5, 1, 10000.0)


@pytest.mark.parametrize(("aenderung", "status"), [
    ({}, "Stabil"),
    ({"offen": 4000.0}, "Beobachten"),
    ({"ueberfaellig": 100.0, "max_tage_ueberfaellig": 40}, "Beobachten"),
    ({"offen": 9500.0}, "Risiko"),
    ({"gesperrt": True}, "Risiko"),
    ({"ueberfaellig": 100.0, "max_tage_ueberfaellig": 61}, "Risiko"),
])
def test_status_folgt_fester_regel(aenderung, status):
    assert dossier.bewerten(_fakten(**aenderung)).status == status


def test_risiken_und_chancen_sind_konkret():
    d = dossier.bewerten(_fakten(gesperrt=True, ueberfaellig=1234.5, max_tage_ueberfaellig=70, offen=9500.0,
                                 auftraege=0, kontakte=0, chefanweisung="Nur gegen Vorkasse"))
    assert any("gesperrt" in r for r in d.risiken)
    assert any("1.234,50 EUR" in r and "70 Tage" in r for r in d.risiken)
    assert any("95 %" in r for r in d.risiken)
    assert any("Nur gegen Vorkasse" in r for r in d.risiken)
    assert any("Angebot" in c for c in d.chancen) and any("Kontakt" in c for c in d.chancen)


def test_sprachmodell_bekommt_nur_kennzahlen_und_darf_den_status_nicht_aendern():
    f = dossier.fakten({**PROFIL, "gesperrt_lieferung": True}, [], [], [])
    regel = dossier.bewerten(f)
    gesehen = []

    def modell(prompt):
        gesehen.append(prompt)
        return json.dumps({"text": "Lage angespannt.", "hinweise": ["Freigabe einholen", "", "Besuch", "x", "y"],
                           "status": "Stabil", "score": 99})

    d = dossier.mit_sprachmodell(f, regel, modell, parse_json_object)
    assert (d.status, d.score, d.quelle) == (regel.status, regel.score, "KI")
    assert d.text == "Lage angespannt." and d.hinweise == ("Freigabe einholen", "Besuch", "x")
    for persoenlich in ("Musterhof", "Musterdorf", "Erika", "example.invalid", "DE021203"):
        assert persoenlich not in gesehen[0]


@pytest.mark.parametrize("antwort", [None, "", "kein json", json.dumps({"text": ""}), json.dumps([1, 2])])
def test_ohne_brauchbare_modellantwort_bleibt_die_regel(antwort):
    f = _fakten()
    regel = dossier.bewerten(f)
    assert dossier.mit_sprachmodell(f, regel, lambda _p: antwort, parse_json_object) == regel


def test_zeilen_haben_feste_reihenfolge_und_nennen_die_quelle():
    arten = [z["art"] for z in dossier.zeilen(dossier.bewerten(_fakten()))]
    assert arten[:2] == ["Status", "Lage"] and arten[-1] == "Quelle"
    assert dossier.zeilen(dossier.bewerten(_fakten()))[-1]["aussage"] == "regelbasiert"


def test_akte_hat_das_register_lazy():
    definition = build_crm_customer_360_screen_definition()
    tab = next(t for t in definition["tabs"] if t["key"] == "zusammenfassung")
    assert tab["lazy"] is True and tab["label"] == "KI-Zusammenfassung"
    quelle = next(s for s in definition["dataSources"] if s["key"] == "zusammenfassung")
    assert quelle["endpoint"] == "/api/v1/crm/customers/{entity_id}/zusammenfassung"


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(api.router)
    state = {"roles": ["CRM_LESEN"], "sub": "synthetic-verified-actor"}

    def user(request: Request):
        request.state.token_claims = dict(state)
        return dict(state)

    app.dependency_overrides[get_current_user] = user
    app.dependency_overrides[api.get_tenant_id] = lambda: "synthetic-tenant"
    app.dependency_overrides[api.get_db] = lambda: object()
    gelesen = []
    monkeypatch.setattr(api, "read_profile", lambda db, tenant, cid: gelesen.append((tenant, cid)) or dict(PROFIL))
    import app.api.v1.endpoints.crm_360_reads as reads
    import app.api.v1.endpoints.crm_360_sql as sql
    import app.services.llm_gateway as llm
    monkeypatch.setattr(sql, "_kunde_finden", lambda db, cid, tenant: {"id": cid, "kunden_nr": "K-4711"})
    register = {"dokumente": [{"amount": 300, "days_overdue": 10}], "auftraege": [{"total_amount": 900}],
                "aktivitaeten": []}
    monkeypatch.setattr(reads, "_fetch_customer_tab_items", lambda db, **kw: (kw["tab_key"], register[kw["tab_key"]]))

    class OhneModell:
        def __init__(self, db, tenant):
            gelesen.append(("llm", tenant))

        def complete_or_none(self, prompt, max_tokens=0):
            return None

    monkeypatch.setattr(llm, "LLMGateway", OhneModell)
    return TestClient(app), state, gelesen


def test_endpunkt_bewertet_fuer_den_mandanten_des_aufrufs(client):
    http, _, gelesen = client
    antwort = http.get("/crm/customers/synthetic-customer/zusammenfassung")
    assert antwort.status_code == 200, antwort.text
    zeilen = antwort.json()
    # 300 EUR seit 10 Tagen ueberfaellig: Score 78 -> "Beobachten"
    assert zeilen[0] == {"id": "01", "art": "Status", "aussage": "Beobachten (Score 78 von 100)"}
    assert zeilen[-1]["aussage"] == "regelbasiert"
    assert ("synthetic-tenant", "synthetic-customer") in gelesen and ("llm", "synthetic-tenant") in gelesen


@pytest.mark.parametrize("roles", [[], ["portal_customer"]])
def test_endpunkt_verlangt_ein_leserecht_der_akte(client, roles):
    http, state, gelesen = client
    state["roles"] = roles
    assert http.get("/crm/customers/synthetic-customer/zusammenfassung").status_code == 403
    assert not gelesen
