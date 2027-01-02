"""Barverkauf an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K1).

Der Bon ist ein DocFlow-Beleg mit eigener TSE-Transaktion von der ersten Position an. Geprueft auf ``valeo_probe`` mit
zurueckgerollten Zeilen und dem ausdruecklich erlaubten Simulationsprovider; nur synthetische Artikel und Personen.
"""
from __future__ import annotations

import asyncio
import os
import uuid
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.fiscalization.providers import SimulationProvider
from app.services.pos_kassentag import Kassentage
from app.services.pos_verkauf import KassenVerkauf, brutto_je_einheit, position_aus_brutto

VORLAGE = {"inhaber_name": "Max Probe", "nachweis_nr": "SYN-SK-9", "ausstellende_stelle": "LWK Probe",
           "ausweis_geprueft": True, "abholer": "erwerber"}


@pytest.fixture
def k(require_db):
    from stammsaetze import lege_kunden_an
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t = f"kasse-{uuid.uuid4().hex[:8]}"

    def sql(anweisung, **werte):
        return s.execute(sa.text(anweisung), {"t": t, **werte})

    try:
        sql("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)")
        kunde = str(uuid.uuid4())
        lege_kunden_an(s, t, kunde)
        sql("INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id) "
            "VALUES (:l, 'LADEN', 'Laden', :t)", l=f"laden-{t}")
        for code, satz in (("2", 7), ("3", 19)):
            sql("INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, gueltig_von) "
                "VALUES (:id, :t, :c, 'Kasse', :s, DATE '2020-01-01')", id=str(uuid.uuid4()), c=code, s=satz)
        for nr, name, preis, code in (("SYN-FUTTER", "Hühnerfutter 5 kg", "9.99", "2"),
                                      ("SYN-ZANGE", "Drahtzange", "8.39", "3"),
                                      ("SYN-PROFI", "Profifungizid 5 l", "100", "3"),
                                      ("SYN-PROFI2", "Profiherbizid 5 l", "80", "3"),
                                      ("SYN-OHNE", "Ohne Steuerschlüssel", "5", None)):
            sql("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
                "steuerschluessel_verkauf, current_stock, is_active) VALUES (:id, :t, :nr, :n, 'Stk', :p, :c, 10, TRUE)",
                id=f"{nr}-{t}", nr=nr, n=name, p=preis, c=code)
        from app.services import artikel_kennungen

        artikel_kennungen.anlegen(s, t, f"SYN-PROFI-{t}", "bvl_kennnummer", "SYN201-00", "test")
        artikel_kennungen.anlegen(s, t, f"SYN-PROFI2-{t}", "bvl_kennnummer", "SYN203-00", "test")
        artikel_kennungen.anlegen(s, t, f"SYN-FUTTER-{t}", "gtin", "4006381333931", "test")
        sql("INSERT INTO domain_docflow.pos_fiscal_provider_configs (tenant_id, provider, dsfinvk_provider, "
            "cash_register_id, client_id, simulation_allowed) "
            "VALUES (:t, 'simulation', 'simulation', 'KASSE-1', 'CLIENT-1', true)")
        s.commit()
        Kassentage(s, t, "anna").oeffnen(D("100"))
        yield {"db": s, "t": t, "kunde": kunde, "sql": sql, "kasse": KassenVerkauf(s, t, "anna")}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _beginnen(k, *positionen, kunde=None):
    return asyncio.run(k["kasse"].beginnen(
        [{"artikelnummer": nr, "menge": D(str(menge)), **(mehr[0] if mehr else {})} for nr, menge, *mehr in positionen],
        kunde))


def _setzen(k, bon, *positionen, version=None):
    return asyncio.run(k["kasse"].positionen_setzen(
        bon["id"], [{"artikelnummer": nr, "menge": D(str(menge))} for nr, menge in positionen], version))


def _fiskal(k, bon):
    return k["sql"]("SELECT state, gross_total, payment_breakdown, vat_breakdown, receipt_number FROM "
                    "domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t AND transaction_id = :x",
                    x=bon["id"]).mappings().one()


def _bestand(k, nr):
    return D(str(k["sql"]("SELECT current_stock FROM domain_inventory.articles WHERE tenant_id = :t "
                          "AND article_number = :nr", nr=nr).scalar()))


def _bar(betrag):
    return [{"art": "bar", "betrag": D(str(betrag))}]


def test_brutto_ist_fuehrend_und_geht_auf():
    assert brutto_je_einheit(D("9.99"), D("7")) == D("10.69")
    # Netto je Zeile gerechnet ergaebe 32.07 (29.97 x 1,07); auf dem Regal steht 3 x 10,69.
    assert position_aus_brutto(D("3"), D("10.69"), D("0"), D("7")) == (D("29.97"), D("2.10"), D("32.07"))
    netto, steuer, brutto = position_aus_brutto(D("7"), D("0.99"), D("10"), D("19"))
    assert brutto == D("6.24") and netto + steuer == brutto


def test_verkauf_von_der_ersten_position_bis_zum_bon(k):
    bon = _beginnen(k, ("SYN-FUTTER", 1))
    assert bon["status"] == "draft" and bon["nummer"].startswith("POS")
    assert _fiskal(k, bon)["state"] == "ACTIVE"  # § 2 KassenSichV: Beginn des Vorgangs, nicht erst die Zahlung
    assert _bestand(k, "SYN-FUTTER") == 10

    bon = _setzen(k, bon, ("SYN-FUTTER", 2), ("SYN-ZANGE", 1), version=bon["version"])
    assert [(p["preis_brutto"], p["gesamt_brutto"]) for p in bon["positionen"]] == [
        (D("10.69"), D("21.38")), (D("9.98"), D("9.98"))]
    assert bon["gesamt"] == D("31.36")
    assert [(s["steuersatz"], s["brutto"]) for s in bon["steuern"]] == [(D("19"), D("9.98")), (D("7"), D("21.38"))]

    fertig = k["kasse"].abschliessen(bon["id"], _bar("31.36"), D("50"))
    assert (fertig["status"], fertig["nummer"], D(fertig["rueckgeld"])) == ("completed", bon["nummer"], D("18.64"))
    tse = fertig["tse"]
    assert tse["zustand"] == "FINISHED" and tse["signatur"] and tse["simuliert"]
    fiskal = _fiskal(k, bon)
    # Der Tagesabschluss liest diese Zeile: der frueh begonnene Bon traegt am Ende Betrag, Zahlart, Saetze, Nummer.
    assert (fiskal["gross_total"], fiskal["receipt_number"]) == (D("31.36"), bon["nummer"])
    assert fiskal["payment_breakdown"] == {"BAR": "31.36"}
    assert {s: D(b) for s, b in fiskal["vat_breakdown"].items()} == {"7": D("21.38"), "19": D("9.98")}
    assert (_bestand(k, "SYN-FUTTER"), _bestand(k, "SYN-ZANGE")) == (8, 9)
    nachweis = k["sql"]("SELECT tse_transaction_id, tse_signature FROM domain_docflow.pos_receipt_compliance "
                        "WHERE tenant_id = :t AND header_id = :h", h=bon["id"]).one()
    assert tuple(nachweis) == (bon["id"], tse["signatur"])


def test_doppelter_abschluss_signiert_und_bucht_nur_einmal(k):
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    erster = k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    zweiter = k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    assert zweiter["tse"] == erster["tse"] and _bestand(k, "SYN-ZANGE") == 9
    with pytest.raises(ConflictError, match="nicht mehr offen"):
        _setzen(k, bon, ("SYN-ZANGE", 2))
    with pytest.raises(ConflictError, match="nicht mehr offen"):
        k["kasse"].abbrechen(bon["id"], "vertippt")


def test_fehler_nach_der_signatur_wird_nachgeholt(k, monkeypatch):
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    echt = k["kasse"]._tse_nachweis

    def stoerung(doc_id):
        raise RuntimeError("Verbindung weg")

    monkeypatch.setattr(k["kasse"], "_tse_nachweis", stoerung)
    with pytest.raises(RuntimeError):
        k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    k["db"].rollback()
    assert _fiskal(k, bon)["state"] == "FINISHED" and _bestand(k, "SYN-ZANGE") == 10
    assert [o["signiert"] for o in k["kasse"].offene()] == [True]
    with pytest.raises(ConflictError, match="bereits signiert"):
        _setzen(k, bon, ("SYN-ZANGE", 5))
    signatur = k["kasse"].bon(bon["id"])["tse"]["signatur"]
    k["db"].rollback()

    monkeypatch.setattr(k["kasse"], "_tse_nachweis", echt)
    monkeypatch.setattr(SimulationProvider, "finish", stoerung)  # eine zweite Signatur fiele auf
    fertig = k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    assert fertig["status"] == "completed" and fertig["tse"]["signatur"] == signatur
    assert _bestand(k, "SYN-ZANGE") == 9 and k["kasse"].offene() == []


def test_profimittel_erst_nach_der_vorlage(k):
    assert asyncio.run(k["kasse"].artikel("SYN-PROFI"))["sachkunde_noetig"]
    bon = _beginnen(k, ("SYN-PROFI", 1))
    assert bon["sachkunde"]["erforderlich"] and not bon["sachkunde"]["erfuellt"]
    with pytest.raises(ValidationFailedError, match="Sachkundenachweis des Erwerbers liegt nicht vor"):
        k["kasse"].abschliessen(bon["id"], _bar("119"))
    k["db"].rollback()
    # Die Ablehnung kommt vor der Signatur: der Bon ist offen, nichts ist ausgebucht.
    assert _fiskal(k, bon)["state"] == "ACTIVE" and _bestand(k, "SYN-PROFI") == 10

    assert k["kasse"].sachkunde_vorlage(bon["id"], **VORLAGE)["sachkunde"]["erfuellt"]
    assert _setzen(k, bon, ("SYN-PROFI", 2), ("SYN-ZANGE", 1))["sachkunde"]["erfuellt"]
    with pytest.raises(ValidationFailedError, match="eigenen Bon"):
        _setzen(k, bon, ("SYN-PROFI", 1), ("SYN-PROFI2", 1))
    k["db"].rollback()
    assert k["kasse"].abschliessen(bon["id"], [{"art": "karte", "betrag": D("247.98")}])["status"] == "completed"
    assert _fiskal(k, bon)["payment_breakdown"] == {"KARTE": "247.98"}


def test_parken_und_abbrechen(k):
    from app.core.business_time import business_today

    bleibt = _beginnen(k, ("SYN-FUTTER", 1))
    k["kasse"].parken(bleibt["id"], " Herr im blauen Pullover ")
    weg = _beginnen(k, ("SYN-ZANGE", 1))
    assert weg["nummer"] != bleibt["nummer"]
    assert [(o["doc_number"], o["notiz"]) for o in k["kasse"].offene()] == [
        (bleibt["nummer"], "Herr im blauen Pullover"), (weg["nummer"], None)]

    abgebrochen = k["kasse"].abbrechen(weg["id"], "Kunde hat es sich anders überlegt")
    assert (abgebrochen["status"], abgebrochen["nummer"]) == ("cancelled", weg["nummer"])
    assert len(abgebrochen["positionen"]) == 1  # der Abbruch bleibt nachvollziehbar
    fiskal = _fiskal(k, weg)
    assert (fiskal["state"], fiskal["gross_total"]) == ("CANCELLED", 0)
    tag = k["kasse"].fiskal.daily_summary(business_today())
    assert tag["incomplete_count"] == 1  # nur der geparkte Bon haelt den Tagesabschluss auf
    k["kasse"].abschliessen(bleibt["id"], _bar("10.69"))
    tag = k["kasse"].fiskal.daily_summary(business_today())
    assert (tag["incomplete_count"], tag["gross_total"], tag["cash_total"]) == (0, D("10.69"), D("10.69"))
    assert tag["gross_by_rate_total"] == tag["gross_total"]


@pytest.mark.parametrize("zahlungen, gegeben, meldung", [
    (_bar("9.97"), None, "decken den Bon"),
    ([], None, "decken den Bon"),
    ([{"art": "scheck", "betrag": D("9.98")}], None, "gibt es hier nicht"),
    ([{"art": "gutschein", "betrag": D("9.98")}], None, "Gutscheincode hat zwölf Zeichen"),
    (_bar("9.98"), D("5"), "reicht"),
    ([*_bar("9.98"), {"art": "karte", "betrag": D("0")}], None, "größer als 0"),
])
def test_unstimmige_zahlung_signiert_nicht(k, zahlungen, gegeben, meldung):
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match=meldung):
        k["kasse"].abschliessen(bon["id"], zahlungen, gegeben)
    k["db"].rollback()
    assert _fiskal(k, bon)["state"] == "ACTIVE"


def test_geteilte_zahlung(k):
    bon = _beginnen(k, ("SYN-ZANGE", 2))
    fertig = k["kasse"].abschliessen(bon["id"], [*_bar("10"), {"art": "karte", "betrag": D("9.96")}], D("20"))
    assert D(fertig["rueckgeld"]) == 10
    assert _fiskal(k, bon)["payment_breakdown"] == {"BAR": "10", "KARTE": "9.96"}


def test_belegnummer_des_kartenterminals_steht_am_bon(k):
    """K6b: Die Nummer vom Terminalstreifen wird von Hand mitgegeben und nur an der Kartenzahlung gefuehrt."""
    bon = _beginnen(k, ("SYN-ZANGE", 2))
    fertig = k["kasse"].abschliessen(bon["id"], [
        {**_bar("10")[0], "terminal_beleg": "ignoriert"},
        {"art": "karte", "betrag": D("9.96"), "terminal_beleg": "  004711  "}], D("10"))
    assert "terminal_beleg" not in fertig["zahlungen"][0]
    assert fertig["zahlungen"][1]["terminal_beleg"] == "004711"
    assert _fiskal(k, bon)["payment_breakdown"] == {"BAR": "10", "KARTE": "9.96"}  # die TSE kennt keine Terminalnummer


def test_ohne_eingerichtete_tse_entsteht_kein_bon(k, monkeypatch):
    # Ein Ausfall der TSE haelt den Verkauf nicht auf (test_pos_notbetrieb); eine falsch eingerichtete Kasse schon.
    def falsch(self, command):
        raise RuntimeError("Simulation ist fuer diesen Mandanten nicht freigegeben")

    monkeypatch.setattr(SimulationProvider, "start", falsch)
    with pytest.raises(RuntimeError):
        _beginnen(k, ("SYN-ZANGE", 1))
    k["db"].rollback()
    assert k["sql"]("SELECT count(*) FROM domain_docflow.document_headers WHERE tenant_id = :t").scalar() == 0


@pytest.mark.parametrize("code", [
    "04006381333931",                                  # GTIN-14 zum EAN-13 im Stamm
    "]E04006381333931",                                # Symbologie-Kennung des Scanners
    "(01)04006381333931(10)SYN-LOS-7",                  # GS1-Datenmatrix in Klammerform
    "0104006381333931\x1d10SYN-LOS-7",                  # ... wie der Scanner sie mit Gruppentrenner tippt
    "https://id.gs1.org/01/04006381333931/10/SYN-LOS-7",  # QR-Code als GS1 Digital Link
])
def test_artikel_ueber_gs1_und_qr_code(k, code):
    artikel = asyncio.run(k["kasse"].artikel(code))
    assert artikel["artikelnummer"] == "SYN-FUTTER"
    assert artikel["charge_aus_code"] == ("SYN-LOS-7" if "SYN-LOS-7" in code else None)


def test_artikel_ueber_strichcode_kunde_rabatt_und_version(k):
    assert asyncio.run(k["kasse"].artikel("4006381333931"))["artikelnummer"] == "SYN-FUTTER"
    with pytest.raises(EntityNotFoundError):
        asyncio.run(k["kasse"].artikel("gibt-es-nicht"))
    with pytest.raises(ValidationFailedError, match="Steuerschlüssel"):
        _beginnen(k, ("SYN-OHNE", 1))
    k["db"].rollback()
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET settings = '{\"rabatt_max_prozent\": 10}' "
             "WHERE tenant_id = :t")
    bon = _beginnen(k, ("4006381333931", 1, {"rabatt_prozent": D("10")}))
    assert bon["positionen"][0]["gesamt_brutto"] == D("9.62")
    mit_kunde = asyncio.run(k["kasse"].kunde_setzen(bon["id"], k["kunde"]))
    assert mit_kunde["kunde_id"] == k["kunde"] and mit_kunde["gesamt"] == D("9.62")  # Handrabatt bleibt
    with pytest.raises(EntityNotFoundError):
        asyncio.run(k["kasse"].kunde_setzen(bon["id"], str(uuid.uuid4())))
    k["db"].rollback()
    with pytest.raises(ConflictError, match="anderer Stelle"):
        _setzen(k, bon, ("SYN-ZANGE", 1), version=bon["version"])


def test_mehrere_lager_brauchen_eine_festlegung(k):
    k["sql"]("INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id) "
             "VALUES (:l, 'HALLE', 'Halle', :t)", l=f"halle-{k['t']}")
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="kein Lager festgelegt"):
        k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    k["db"].rollback()
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET settings = '{\"lager\": \"LADEN\"}' "
             "WHERE tenant_id = :t")
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    lager = k["sql"]("SELECT warehouse_id, movement_type, source_document_type FROM "
                     "domain_inventory.inventory_stock_movements WHERE tenant_id = :t").one()
    assert tuple(lager) == (f"laden-{k['t']}", "abgang", "pos_receipt")


def test_fremder_mandant_sieht_den_bon_nicht(k):
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    fremd = KassenVerkauf(k["db"], "ein-anderer", "eva")
    with pytest.raises(EntityNotFoundError):
        fremd.bon(bon["id"])
    assert fremd.offene() == []


def test_storno_uebernimmt_keine_fremde_signatur(k):
    from app.services.docflow_service import DocflowConvertRequestIntern

    bon = _beginnen(k, ("SYN-ZANGE", 1))
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    for ziel in ("pos_storno", "pos_retoure"):
        with pytest.raises(ValidationFailedError, match="eigene TSE-Signatur"):
            k["kasse"].belege.convert(bon["id"], DocflowConvertRequestIntern(ziel, f"ziel-{uuid.uuid4().hex}", {}))
        k["db"].rollback()


def test_schnittstelle_uebersetzt_fehler_und_nimmt_keinen_preis_an(k):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import pos_verkauf as weg
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id

    app = FastAPI()
    app.include_router(weg.router)
    app.dependency_overrides[get_db] = lambda: k["db"]
    app.dependency_overrides[get_tenant_id] = lambda: k["t"]
    app.dependency_overrides[weg.get_current_user] = lambda: {"sub": "anna", "roles": ["admin"]}
    for rechte in weg.SCHREIBRECHT:
        app.dependency_overrides[rechte.dependency] = lambda: None
    client = TestClient(app)
    position = {"artikelnummer": "SYN-PROFI", "menge": 1}
    assert client.post("/pos/verkauf", json={"positionen": [{**position, "preis": 1}]}).status_code == 422
    assert client.post("/pos/verkauf", json={"positionen": [{**position, "artikelnummer": "?"}]}).status_code == 404
    antwort = client.post("/pos/verkauf", json={"positionen": [position]})
    assert antwort.status_code == 201, antwort.text
    bon = f"/pos/verkauf/{antwort.json()['id']}"
    zahlen = {"zahlungen": [{"art": "bar", "betrag": "119.00"}], "gegeben": "120"}
    assert client.post(f"{bon}/abschliessen", json=zahlen).status_code == 422
    assert client.post(f"{bon}/sachkunde-vorlage", json=VORLAGE).status_code == 200
    assert client.put(f"{bon}/positionen", json={"positionen": [position], "version": 1}).status_code == 409
    assert client.post(f"{bon}/parken", json={"notiz": "Hof"}).json()["notiz"] == "Hof"
    assert client.get("/pos/verkauf/offene").json()[0]["notiz"] == "Hof"
    assert client.get("/pos/verkauf/kacheln", params={"suche": "zange"}).json()[0]["preis_brutto"] == "9.98"
    assert client.get("/pos/verkauf/warengruppen").status_code == 200
    assert client.get(f"{bon}/beleg").status_code == 409
    assert client.put(f"{bon}/kunde", json={"kunde_id": k["kunde"]}).json()["kunde_id"] == k["kunde"]
    fertig = client.post(f"{bon}/abschliessen", json=zahlen)
    assert fertig.status_code == 200 and D(fertig.json()["rueckgeld"]) == 1
    assert client.get(bon).json()["status"] == "completed"
    assert client.get(f"{bon}/beleg").json()["verkaeufer"]["name"] == k["t"]
    assert client.post(f"{bon}/abbrechen", json={"grund": "zu spät"}).status_code == 409
    k["sql"]("DELETE FROM domain_docflow.pos_fiscal_provider_configs WHERE tenant_id = :t")
    ohne = client.post("/pos/verkauf", json={"positionen": [{**position, "artikelnummer": "SYN-ZANGE"}]})
    # Fehlende Einrichtung ist kein TSE-Ausfall: 409 (Zustand des Mandanten), der Verkauf beginnt nicht.
    assert ohne.status_code == 409
    assert ohne.json()["detail"].startswith("Kasse nicht eingerichtet")


# ── K2: Kacheln, Rabattgrenze, Bondruck ───────────────────────────────────────

def _rabatt(k, bon, prozent, kasse=None, nr="SYN-ZANGE"):
    return asyncio.run((kasse or k["kasse"]).positionen_setzen(
        bon["id"], [{"artikelnummer": nr, "menge": D("1"), "rabatt_prozent": D(str(prozent))}]))


def test_kacheln_zeigen_den_kassenpreis_oder_den_grund(k):
    k["sql"]("UPDATE domain_inventory.articles SET warengruppe = 'Werkzeug' WHERE tenant_id = :t "
             "AND article_number = 'SYN-ZANGE'")
    alle = {z["artikelnummer"]: z for z in asyncio.run(k["kasse"].kacheln())}
    assert len(alle) == 5
    assert (alle["SYN-ZANGE"]["preis_brutto"], alle["SYN-ZANGE"]["bestand"]) == (D("9.98"), 10)
    assert alle["SYN-PROFI"]["sachkunde_noetig"] and not alle["SYN-FUTTER"]["sachkunde_noetig"]
    assert alle["SYN-OHNE"]["preis_brutto"] is None and "Steuerschlüssel" in alle["SYN-OHNE"]["hinderung"]
    assert [z["artikelnummer"] for z in asyncio.run(k["kasse"].kacheln("drahtz"))] == ["SYN-ZANGE"]
    assert asyncio.run(k["kasse"].kacheln("%")) == []  # Platzhalter sucht woertlich
    assert [z["artikelnummer"] for z in asyncio.run(k["kasse"].kacheln(warengruppe="Werkzeug"))] == ["SYN-ZANGE"]
    assert {"warengruppe": "Werkzeug", "artikel": 1} in k["kasse"].warengruppen()

    bon = _beginnen(k, ("SYN-ZANGE", 1))
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    assert asyncio.run(k["kasse"].kacheln())[0]["artikelnummer"] == "SYN-ZANGE"  # oft verkauft steht vorn


def test_handrabatt_nur_bis_zur_grenze_der_kasse(k):
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="über der Grenze dieser Kasse"):
        _rabatt(k, bon, 5)
    k["db"].rollback()
    k["sql"]("UPDATE domain_docflow.pos_fiscal_provider_configs SET settings = '{\"rabatt_max_prozent\": 5}' "
             "WHERE tenant_id = :t")
    assert _rabatt(k, bon, 5)["positionen"][0]["rabatt_gewaehlt"] == 5
    with pytest.raises(ValidationFailedError, match="Verkaufsleitung"):
        _rabatt(k, bon, "5.5")
    k["db"].rollback()
    leitung = KassenVerkauf(k["db"], k["t"], "chefin", rabatt_frei=True)
    assert _rabatt(k, bon, 20, leitung)["gesamt"] == D("7.98")
    # Den Rabatt der Verkaufsleitung behaelt die Kassenkraft beim Weiterkassieren, mehr gibt sie nicht.
    assert _rabatt(k, bon, 20)["gesamt"] == D("7.98")
    assert asyncio.run(k["kasse"].kunde_setzen(bon["id"], k["kunde"]))["gesamt"] == D("7.98")
    with pytest.raises(ValidationFailedError):
        _rabatt(k, bon, 21)
    k["db"].rollback()


def test_gesperrter_artikel_bekommt_auch_von_der_leitung_keinen_rabatt(k):
    k["sql"]("UPDATE domain_inventory.articles SET rabattfaehig = FALSE WHERE tenant_id = :t "
             "AND article_number = 'SYN-ZANGE'")
    leitung = KassenVerkauf(k["db"], k["t"], "chefin", rabatt_frei=True)
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    with pytest.raises(ValidationFailedError, match="nicht rabattfaehig"):
        _rabatt(k, bon, 1, leitung)


def test_bondruck_nennt_pflichtangaben_und_luecken(k):
    bon = _beginnen(k, ("SYN-ZANGE", 1), kunde=k["kunde"])
    with pytest.raises(ConflictError, match="bezahlte"):
        k["kasse"].beleg(bon["id"])
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))
    beleg = k["kasse"].beleg(bon["id"])
    assert beleg["kunde"] and beleg["fehlende_angaben"] == [
        "Straße des Unternehmens", "PLZ des Unternehmens", "Ort des Unternehmens"]
    k["sql"]("UPDATE domain_shared.tenants SET settings = CAST(:s AS jsonb) WHERE id = :t",
             s='{"anschrift": {"strasse": "Hofweg 1", "plz": "26000", "ort": "Probedorf"}, "steuernummer": "SYN-1"}')
    beleg = k["kasse"].beleg(bon["id"])
    assert beleg["fehlende_angaben"] == [] and beleg["verkaeufer"]["ort"] == "Probedorf"
    assert beleg["tse"]["beginn"] <= beleg["tse"]["ende"] and beleg["tse"]["signatur"]


def test_nachdruck_bucht_nichts_und_signiert_nicht_neu(k):
    """ADR-FIN-CASH-001 BON-03: Nachdruck und Druckfehler erzeugen keine Umsatzbuchung und keine zweite Signatur."""
    bon = _beginnen(k, ("SYN-ZANGE", 1))
    k["kasse"].abschliessen(bon["id"], _bar("9.98"))

    def stand():
        return (
            k["sql"]("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t").scalar_one(),
            k["sql"]("SELECT count(*) FROM domain_docflow.pos_fiscal_transactions WHERE tenant_id = :t").scalar_one(),
            k["sql"]("SELECT count(*) FROM outbox_events WHERE tenant_id = :t").scalar_one(),
        )

    vorher, erster = stand(), k["kasse"].beleg(bon["id"])
    for _ in range(3):  # Nachdruck, auch nach einem Druckfehler wiederholt
        nachdruck = k["kasse"].beleg(bon["id"])
        assert nachdruck["tse"] == erster["tse"] and nachdruck["gesamt"] == erster["gesamt"]
    assert stand() == vorher


def test_bon_traegt_alle_pflichtangaben_nach_paragraf_6_kassensichv(k):
    """ADR-FIN-CASH-001 BON-01: Katalog des § 6 KassenSichV gegen die Druckdaten des Servers."""
    k["sql"]("UPDATE domain_shared.tenants SET settings = CAST(:s AS jsonb) WHERE id = :t",
             s='{"anschrift": {"strasse": "Hofweg 1", "plz": "26000", "ort": "Probedorf"}, "steuernummer": "SYN-1"}')
    bon = _beginnen(k, ("SYN-ZANGE", 1), ("SYN-FUTTER", 2))
    k["kasse"].abschliessen(bon["id"], _bar("31.36"))
    b = k["kasse"].beleg(bon["id"])
    tse = b["tse"]
    katalog = {
        "Nr. 1 vollstaendiger Name und Anschrift des leistenden Unternehmers":
            all(b["verkaeufer"][f] for f in ("name", "strasse", "plz", "ort")),
        "Nr. 2 Datum der Belegausstellung, Beginn und Ende des Vorgangs":
            tse["beginn"] is not None and tse["ende"] is not None and tse["beginn"] <= tse["ende"],
        "Nr. 3 Menge und Art der Lieferung": bool(b["positionen"]) and all(
            p["menge"] > 0 and (p["bezeichnung"] or p["artikelnummer"]) for p in b["positionen"]),
        "Nr. 4 Transaktionsnummer": bool(tse["transaktionsnummer"]),
        "Nr. 5 Entgelt und Steuerbetrag mit Steuersatz": D(str(b["gesamt"])) == D("31.36") and bool(b["steuern"])
            and all(s["steuersatz"] is not None and s["steuer"] is not None for s in b["steuern"])
            and sum(D(str(s["brutto"])) for s in b["steuern"]) == D("31.36"),
        "Nr. 6 Seriennummer des Aufzeichnungssystems oder des Sicherheitsmoduls": bool(tse["seriennummer"]),
        "Signaturzaehler und Pruefwert": tse["signaturzaehler"] is not None and bool(tse["signatur"]),
    }
    assert [angabe for angabe, erfuellt in katalog.items() if not erfuellt] == []
    assert b["fehlende_angaben"] == []
    # Beide Steuersaetze stehen getrennt auf dem Bon
    assert {D(str(s["steuersatz"])) for s in b["steuern"]} == {D("19"), D("7")}
