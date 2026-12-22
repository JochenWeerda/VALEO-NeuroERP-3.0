"""Eine Belegmaske, neun Varianten (BELEG-020): erzeugte ScreenDefinitions und die Wege, aus denen sie lesen.

Geprueft gegen die echte Datenbank, an den Referenzbelegen.
"""

from __future__ import annotations

import importlib.util
import pathlib
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1.endpoints import belege as belege_endpunkt
from app.core import belegvertrag as bv
from app.core import screen_definitions_beleg as sdb
from app.core.belegkommandos import BELEGKOMMANDOS
from app.core.database import SessionLocal
from app.core.screen_governance import governance_errors, ux_lint
from app.services import docflow_service
from testgrenze import ersetze_mandant, ersetze_nutzer

WURZEL = pathlib.Path(__file__).resolve().parent.parent


def _modul(name: str):
    spec = importlib.util.spec_from_file_location(name, WURZEL / f"scripts/{name}.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _spalten(definition: dict, reiter: str) -> list[str]:
    tab = next(t for t in definition["tabs"] if t["key"] == reiter)
    return [c["key"] for c in tab["tables"][0]["columns"]]


def _felder(definition: dict) -> list[str]:
    return [f["key"] for f in definition["tabs"][0]["fields"]]


# ── Die Definitionen (ohne Datenbank) ─────────────────────────────────────────

@pytest.mark.parametrize("belegart", sorted(bv.BELEGARTEN))
def test_jede_variante_besteht_die_regeln_der_masken(belegart):
    definition = sdb.build_beleg_screen_definition(belegart)
    assert governance_errors(definition) == []
    assert [f for f in ux_lint(definition)] == []
    assert [t["key"] for t in definition["tabs"]] == list(sdb.reiter(belegart))
    assert definition["title"] == bv.BELEGARTEN[belegart].bezeichnung
    assert definition["variant"]["belegart"] == belegart
    assert len([a for a in definition["actions"] if a["kind"] == "primary"]) == 1


def test_es_gibt_eine_quelle_und_neun_kennungen():
    alle = sdb.alle_beleg_screen_definitions()
    assert len(alle) == 9 and all(k == d["id"] and k.startswith("beleg/") for k, d in alle.items())
    # Das Geruest ist dasselbe: dieselben Reiter, dieselben Spalten in Kette, Dokumenten und Verlauf.
    for reiter in ("kette", "dokumente", "historie"):
        assert len({tuple(_spalten(d, reiter)) for d in alle.values()}) == 1


def test_preise_gibt_es_nur_in_varianten_mit_preisen():
    preisspalten = {"einzelpreis", "rabatt_prozent", "steuerschluessel", "netto", "aufwandskonto"}
    for belegart, variante in bv.BELEGARTEN.items():
        definition = sdb.build_beleg_screen_definition(belegart)
        spalten, felder = set(_spalten(definition, "positionen")), set(_felder(definition))
        if variante.mit_preisen:
            assert {"einzelpreis", "netto", "steuerschluessel"} <= spalten and {"netto", "steuer", "brutto"} <= felder
        else:
            assert not spalten & preisspalten and not felder & {"netto", "steuer", "brutto", "waehrung"}
            assert definition["agentContract"]["sensitiveFields"] == []
        assert ("aufwandskonto" in spalten) is (variante.mit_preisen and variante.richtung == "einkauf")
        assert ("menge_offen" in spalten) is bool(variante.folgebelege)
        assert ("buchungsstand" in felder) is variante.bucht
    lieferschein = sdb.build_beleg_screen_definition("sales_delivery")
    assert _spalten(lieferschein, "positionen") == ["pos_nr", "artikel_nr", "bezeichnung", "menge", "einheit", "charge", "gewicht_kg", "kontrakt", "lagerplatz", "menge_offen"]


def test_beschriftung_folgt_der_variante():
    rechnung = sdb.build_beleg_screen_definition("sales_invoice")
    eingang = sdb.build_beleg_screen_definition("purchase_invoice")
    kopf = lambda d: {f["key"]: f["label"] for f in d["tabs"][0]["fields"]}  # noqa: E731
    assert kopf(rechnung)["beleg_nr"] == "Rechnung Nr." and kopf(rechnung)["partner_name"] == "Kunde"
    assert kopf(rechnung)["steuer"] == "Umsatzsteuer"
    assert kopf(eingang)["beleg_nr"] == "Eingangsrechnung Nr." and kopf(eingang)["partner_name"] == "Lieferant"
    assert kopf(eingang)["steuer"] == "Vorsteuer"


@pytest.mark.parametrize("belegart", sorted(bv.BELEGARTEN))
def test_aktionen_kommen_aus_dem_verzeichnis_und_der_variante(belegart):
    variante = bv.BELEGARTEN[belegart]
    alle = {a["key"]: a for a in sdb.build_beleg_screen_definition(belegart)["actions"]}
    # Belegdruck (BELEG-052 Stufe 2b) ist ein Leseweg ohne Kommando: PDF aus dem Belegvertrag.
    druck = alle.pop("drucken")
    versand = alle.pop("versenden")
    erechnung = alle.pop("erechnung", None)
    if belegart in ("sales_invoice", "sales_credit_memo", "purchase_invoice"):
        # E-Rechnung: erst erzeugen und archivieren (Kommando), dann das archivierte Original laden.
        assert erechnung["commandEndpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/actions/erechnung"
        assert erechnung["download"]["endpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/erechnung"
        if belegart == "purchase_invoice":  # nur die Gutschrift (389), freigeschaltet vom Kopf
            assert erechnung["enabledWhen"] == sdb.zustandsfeld("erechnung")
            assert erechnung["kommando"] == "gutschrift.erechnung"
    else:
        assert erechnung is None
    assert versand["commandEndpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/actions/versenden"
    assert versand["permission"] == "belege.ausstellen" and versand["forbiddenForAgents"] is True
    assert druck["download"]["endpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/druck"
    # Druckvermerk (GoBD): erst das Kommando (zaehlt, Nachdruck mit Begruendung), dann das PDF.
    assert druck["commandEndpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/actions/drucken"
    assert druck["permission"] == "belege.bearbeiten" and druck["kommando"] == "docflow.record_print"
    assert druck["enabledWhen"] == sdb.zustandsfeld("drucken")
    aktionen = alle
    erwartet = {"bearbeiten", "freigeben", "stornieren"} | {f"umwandeln:{f}" for f in variante.folgebelege}
    if belegart == "sales_order":
        erwartet.add("bestaetigen")  # Auftragsbestaetigung (Nutzerentscheidung 09.11.2026)
    if belegart == "goods_receipt":
        erwartet.add("einlagern")  # Zugang ins Lager, Wareneingang abgeschlossen (BELEG-052 Phase 3b)
        erwartet.add("strecke_bestaetigen")  # Direktlieferung: Wareneinsatz an WE/RE statt Lagerzugang (Z2d)
    if belegart in ("sales_delivery", "sales_invoice"):
        erwartet.add("sachkunde_vorlage")  # Sachkunde des Erwerbers am Abgabebeleg (Paragraf 23 PflSchG, P1)
    if belegart in ("purchase_invoice", "sales_invoice"):
        erwartet.add("quelle_uebernehmen")  # Sammelrechnung ueber mehrere Vorgaengerbelege (Z2d)
    if belegart in ("purchase_invoice", "purchase_credit_memo"):
        erwartet.add("positionen_korrigieren")  # Preis/Menge laut Rechnung, Bezug bleibt (Z2d)
    for fachaktion in (("post", "reverse") if variante.bucht else ("reverse",)):
        erwartet |= {f"freigabe_{verb}:{fachaktion}" for verb in ("anfordern", "erteilen", "ablehnen")}
    gutschrift = {k: aktionen.pop(k) for k in ("widerspruch", "vorsteuerkorrektur", "beanstanden",
                                                "beanstandung_klaeren") if k in aktionen}
    if belegart == "purchase_invoice":
        # Einwaende gegen eine Gutschrift (15.12.2026): ueber den Aktionsweg, der Kopf schaltet sie nur an der
        # gebuchten Gutschrift frei.
        assert set(gutschrift) == {"widerspruch", "vorsteuerkorrektur", "beanstanden", "beanstandung_klaeren"}
        for key, aktion in gutschrift.items():
            assert aktion["commandEndpoint"] == f"/api/v1/belege/{belegart}/{{entity_id}}/actions/{key}"
            assert aktion["kommando"] == f"gutschrift.{key}" and aktion["forbiddenForAgents"] is True
            assert aktion["permission"] == f"belege.{BELEGKOMMANDOS[aktion['kommando']].recht}"
            assert aktion["enabledWhen"] == sdb.zustandsfeld(key)
    else:
        assert not gutschrift
    assert set(aktionen) == erwartet | ({"buchen"} if variante.bucht else set())
    for aktion in aktionen.values():
        kommando = BELEGKOMMANDOS[aktion["kommando"]]
        assert aktion["commandEndpoint"] == f"/api/v1{kommando.pfad}".replace("{doc_id}", "{entity_id}")
        assert aktion["method"] == kommando.methode
        if aktion["key"].startswith("freigabe_"):
            reverse = aktion["key"].endswith(":reverse")
            recht = ("stornieren" if reverse else "buchen") if "anfordern" in aktion["key"] else (
                "freigeben_erhoeht" if reverse else "freigeben")
            assert aktion["permission"] == f"belege.{recht}"
        else:
            assert aktion["permission"] == f"belege.{kommando.recht}"
        assert aktion["commandBinding"]["adapter"] == "docflow.v1"
        assert aktion["commandBinding"]["command"] == kommando.name.removeprefix("docflow.")
        assert aktion["forbiddenForAgents"] is True
        # Ab R3 bestaetigt der Mensch ausdruecklich.
        assert aktion["requiresConfirmation"] is (kommando.freigabe_noetig or kommando.name == "docflow.approval_decide")
    assert aktionen["stornieren"]["dangerLevel"] == "critical"


# ── Die Wege, aus denen die Maske liest ───────────────────────────────────────

AUFRAEUMEN = (
    "DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
    "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
    "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
    "DELETE FROM domain_erp.offene_posten WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.approval_log WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.approvals WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_status_history WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_command_log WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.command_idempotency_keys WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.create_request_idempotency WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_links WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_header_links WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_postings WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_items WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_headers WHERE tenant_id = :t",
    "DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t",
    "DELETE FROM domain_inventory.articles WHERE tenant_id = :t",  # Standardartikel der Einrichtung
    "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
    "DELETE FROM domain_shared.system_properties WHERE tenant_id = :t",
    "DELETE FROM domain_shared.tenants WHERE id = :t",
)


@pytest.fixture(scope="module")
def satz():
    mandant = f"sd-{uuid.uuid4().hex[:8]}"
    patch = pytest.MonkeyPatch()
    patch.setattr(docflow_service, "assert_customer_allowed_for_invoice", lambda *_a, **_k: None)
    with SessionLocal() as db:
        _modul("sichtpruefung_mandant_einrichten").richte_ein(db, mandant, "Belegmaske Test")
        db.commit()
        angelegt = _modul("referenzbelege_anlegen").lege_an(db, mandant)
    yield {"mandant": mandant, **{b["rolle"]: b for b in angelegt}}
    patch.undo()
    with SessionLocal() as db:
        db.execute(text("SELECT set_config('valeo.docflow_wartung', 'loeschen', true)"))
        for sql in AUFRAEUMEN:
            db.execute(text(sql), {"t": mandant})
        db.commit()


@pytest.fixture(scope="module")
def http(satz):
    app = FastAPI()
    app.include_router(belege_endpunkt.router, prefix="/api/v1/belege")
    ersetze_mandant(app, satz["mandant"])
    client = TestClient(app)

    def als(*rollen: str) -> TestClient:
        ersetze_nutzer(app, *rollen)
        return client

    return als


def test_jede_quelle_der_definition_antwortet_und_liefert_jedes_feld_und_jede_spalte(http, satz):
    """Die Definition verspricht nichts, was der Weg nicht liefert — fuer alle 17 Referenzbelege."""
    for rolle in (r for r in satz if r != "mandant"):
        b = satz[rolle]
        definition = sdb.build_beleg_screen_definition(b["doc_type"])
        quellen = {q["key"]: q["endpoint"].replace("{entity_id}", b["id"]) for q in definition["dataSources"]}
        kopf = http("admin").get(quellen["entity"])
        assert kopf.status_code == 200, (rolle, kopf.text)
        fehlend = [f for f in _felder(definition) if f not in kopf.json()]
        assert fehlend == [], (rolle, fehlend)
        assert kopf.json()[definition["identityField"]] == b["doc_number"]
        for reiter in sdb.REITER[1:]:
            seite = http("admin").get(quellen[reiter], params={"limit": 50})
            assert seite.status_code == 200, (rolle, reiter, seite.text)
            daten = seite.json()
            assert daten["tab_key"] == reiter and daten["total"] == len(daten["items"])
            for zeile in daten["items"]:
                assert set(_spalten(definition, reiter)) <= set(zeile), (rolle, reiter)
        positionen = http("admin").get(quellen["positionen"]).json()
        assert positionen["total"] > 0, rolle


def test_kopf_und_reiter_gelten_dieselben_rechte_wie_der_beleg(http, satz):
    rechnung = satz["vk-rechnung-1"]
    basis = f"/api/v1/belege/sales_invoice/{rechnung['id']}"
    for weg in ("/kopf", "/tabs/positionen", "/tabs/historie"):
        assert http("EINKAUF_ADMIN").get(basis + weg).status_code == 403
        assert http().get(basis + weg).status_code == 403
    # Das Lager sieht Mengen, aber an keiner Stelle einen Betrag.
    kopf = http("LAGER_LESEN").get(basis + "/kopf").json()
    assert kopf["preise_sichtbar"] is False and not {"netto", "steuer", "brutto"} & set(kopf)
    for zeile in http("LAGER_LESEN").get(basis + "/tabs/positionen").json()["items"]:
        assert all(zeile[feld] is None for feld in bv.PREISFELDER) and float(zeile["menge"]) > 0
    mit_preisen = http("SALES_LESEN").get(basis + "/kopf").json()
    assert float(mit_preisen["brutto"]) > 0
    assert all(a["erlaubt"] is False for a in mit_preisen["aktionen"])
    assert http("admin").get(basis + "/tabs/geheim").status_code == 404
    assert http("admin").get(f"/api/v1/belege/sales_order/{rechnung['id']}/kopf").status_code == 404


def test_kette_und_verlauf_sind_lesbar_beschriftet_und_blaettern(http, satz):
    auftrag = f"/api/v1/belege/sales_order/{satz['vk-auftrag']['id']}"
    kette = http("admin").get(auftrag + "/tabs/kette").json()["items"]
    assert {(k["richtung"], k["bezeichnung"]) for k in kette} == {("Vorgänger", "Angebot"), ("Nachfolger", "Lieferschein")}
    seite1 = http("admin").get(auftrag + "/tabs/kette", params={"limit": 2, "page": 1}).json()
    seite2 = http("admin").get(auftrag + "/tabs/kette", params={"limit": 2, "page": 2}).json()
    assert seite1["total"] == 3 and len(seite1["items"]) == 2 and len(seite2["items"]) == 1
    verlauf = http("admin").get(f"/api/v1/belege/sales_invoice/{satz['vk-rechnung-storno']['id']}/tabs/historie").json()
    assert [v["nach_status"] for v in verlauf["items"]][-2:] == ["posted", "reversed"]


def test_jeder_knopf_haengt_am_zustand_den_der_server_liefert(http, satz):
    """Bis 13.10.2026 waren die Knoepfe der Maske immer aktiv — auch am stornierten Beleg (Befund der Sichtpruefung)."""
    for belegart in bv.BELEGARTEN:
        for aktion in sdb.build_beleg_screen_definition(belegart)["actions"]:
            if "download" in aktion or aktion["key"] == "versenden":  # Druck, Versand: der Weg prueft den Stand
                continue
            state_key = (aktion.get("commandBinding") or {}).get("stateAction", aktion["key"])
            assert aktion["enabledWhen"] == sdb.zustandsfeld(state_key) and ":" not in aktion["enabledWhen"]

    def kopf(rolle: str, *rollen: str) -> dict:
        b = satz[rolle]
        return http(*(rollen or ("admin",))).get(f"/api/v1/belege/{b['doc_type']}/{b['id']}/kopf").json()

    storniert = kopf("ek-rechnung-storno")
    assert not [k for k, v in storniert.items() if k.startswith("aktion_") and v is True]
    # Offene Ausgangsrechnung unter der Grenze: buchen geht, stornieren (nicht gebucht) nicht.
    offen = kopf("vk-rechnung-2")
    assert offen["aktion_buchen"] is True and offen["aktion_stornieren"] is False
    assert "Stornieren: Storniert wird nur ein gebuchter Beleg." in offen["aktionshinweis"]
    # Eingangsrechnung ueber der Schwelle: buchbar; der Betrag allein sperrt nicht (FIN-CONTROL-001).
    gross = kopf("ek-rechnung-2")
    assert gross["aktion_buchen"] is True and "aktion_freigabe_anfordern_post" not in gross
    assert "Buchen: Wird im Prüfkorb des Controllers vermerkt:" in gross["aktionshinweis"]
    # Gebuchte Rechnung: buchen wird gar nicht angeboten; Gutschrift erstellen ja.
    gebucht = kopf("vk-rechnung-1")
    assert "aktion_buchen" not in gebucht and gebucht["aktion_umwandeln_sales_credit_memo"] is True
    # Ohne Recht ist nichts aktiv.
    leser = kopf("vk-rechnung-2", "SALES_LESEN")
    assert not [k for k, v in leser.items() if k.startswith("aktion_") and v is True]
    # Auftrag mit Lieferungen: Rechnung direkt gesperrt.
    auftrag = kopf("vk-auftrag")
    assert auftrag["aktion_umwandeln_sales_invoice"] is False and "Rechnung erstellen:" in auftrag["aktionshinweis"]


def test_offene_freigabe_id_kommt_vom_server(http, satz):
    from app.services.docflow_freigabe import DocflowFreigabe
    doc = satz["ek-rechnung-2"]
    with SessionLocal() as db:
        # Eine Freigabe gibt es nur noch fuer kritische Befunde (FIN-CONTROL-001): dieselbe Fremdnummer an zwei
        # Eingangsrechnungen desselben Lieferanten ist eine moegliche Dublette.
        db.execute(text("UPDATE domain_docflow.document_headers SET source_ref = 'LR-4711' WHERE id IN (:a, :b)"),
                   {"a": doc["id"], "b": satz["ek-rechnung-ohne-schluessel"]["id"]})
        db.commit()
        approval = DocflowFreigabe(db, satz["mandant"]).beantrage(doc["id"], "post", "requesting-person", "Pruefen")
    response = http("FINANCE_ADMIN").get(f"/api/v1/belege/purchase_invoice/{doc['id']}/kopf")
    assert response.status_code == 200, response.text
    action = next(a for a in response.json()["aktionen"] if a["key"] == "freigabe_erteilen:post")
    assert approval["action"] == "post" and "subject_version" in approval
    assert "subject_id" not in approval and "subject_type" not in approval
    assert action["approval_id"] == str(approval["id"])
    assert action["erlaubt"] is True


def test_jedes_belegkommando_kennt_der_frontend_adapter():
    """"Sachkunde-Vorlage erfassen" stand in der Maske, der Adapter kannte das Kommando nicht (Abnahme ST-08)."""
    import re
    from pathlib import Path

    from app.core.beleg_maske_parent import beleg_aktionen
    from app.core.belegvertrag import BELEGARTEN

    quelle = Path(__file__).resolve().parents[1].joinpath(
        "packages/frontend-web/src/components/mask-builder/runtime/docflow-command-adapter.ts").read_text("utf-8")
    block = quelle[quelle.index("const paths = {"):quelle.index("} as const")]
    pfade = {k.strip("'"): v for k, v in re.findall(r"('[\w.]+'|\b\w+): '([^']*)'", block)}
    fehlend = {(b["command"], a["commandEndpoint"]) for v in BELEGARTEN.values() for a in beleg_aktionen(v)
               if (b := a.get("commandBinding")) and b["adapter"] == "docflow.v1"
               and a["commandEndpoint"] != f"/api/v1/docflow/{{entity_id}}{pfade.get(b['command'])}"}
    assert not fehlend
