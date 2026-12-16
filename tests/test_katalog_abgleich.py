"""Katalogabgleich K3b: Dublettenpruefung, Aenderungsvorschau, Uebernahme mit Feldherkunft und Pruefkorb
(ADR Punkte 21, 22, 28, 30). Nur synthetische Katalogdaten und Testartikel."""
from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_dateiquellen import G1, SAAT_CSV, _dateiquelle
from test_katalog_register import HEUTE, _app, _provider, _sitzung


def _artikel(conn, aid: str, nummer: str, name: str) -> None:
    conn.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, purchase_price, "
        "steuerschluessel_verkauf, is_active) VALUES (:id, :t, :n, :name, 'EH', 100, 80, '1', TRUE)"),
        {"id": aid, "t": TID, "n": nummer, "name": name})


def _welt(conn):
    """Zwei Testartikel, Merkmale, eine synthetische Maisliste. art-k1 traegt die GTIN von SYN-M1, art-k2 heisst wie
    SYN-M2."""
    from app.services import artikel_kennungen, artikel_vorlagen as av
    from app.services.katalog import dateiquellen, import_lauf

    db = _sitzung(conn)
    _artikel(conn, "art-k1", "K3B-1", "Mais Probe 230 (eigene Bezeichnung)")
    _artikel(conn, "art-k2", "K3B-2", "Probemais S 250 50.000 K")
    for schluessel, typ in (("koerner_je_eh", "zahl"), ("beizung_mittel", "text"), ("sorte", "text"),
                            ("zulassungsende", "datum")):
        av.merkmal_anlegen(db, TID, schluessel=schluessel, bezeichnung=schluessel, datentyp=typ,
                           merkmalsart="spezifikation")
    artikel_kennungen.anlegen(db, TID, "art-k1", "gtin", G1, "pruefer")
    av.merkmalwert_setzen(db, TID, "art-k1", "sorte", "Von Hand", "pruefer")
    d = _dateiquelle(db)
    dateiquellen.importieren(db, TID, d["id"], SAAT_CSV.encode(), "mais.csv", "pruefer", synthetisch=True, heute=HEUTE)
    eintraege = {e["externe_id"]: e for e in import_lauf.eintraege(db, TID, "hersteller_liste", suche="SYN-M",
                                                                     limit=10)["items"]}
    return db, d, eintraege


def _aktionen(zeilen):
    return {z["feld"]: z["aktion"] for z in zeilen}


def test_dublettenpruefung_ueber_kennung_und_bezeichnung(verbindung):  # noqa: F811
    from app.services.katalog import abgleich

    db, _d, e = _welt(verbindung)
    m1 = abgleich.kandidaten(db, TID, e["SYN-M1"]["id"])
    assert [(k["artikelnummer"], k["sicherheit"]) for k in m1] == [("K3B-1", "eindeutig")]
    assert m1[0]["treffer"] == [f"GTIN/EAN {G1}"]
    m2 = abgleich.kandidaten(db, TID, e["SYN-M2"]["id"])
    assert [(k["artikelnummer"], k["sicherheit"]) for k in m2] == [("K3B-2", "moeglich")]
    assert abgleich.normalisiert("Probemais S 250 50.000 K") == "probemais s 250 50 000 k"
    from app.core.exceptions import ValidationFailedError

    with pytest.raises(ValidationFailedError, match="Kein eindeutiger Artikel"):
        abgleich.zielartikel(db, TID, e["SYN-M2"]["id"], None, None)  # nur ein moeglicher Treffer


def test_vorschau_und_uebernahme_mit_feldherkunft(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_vorlagen as av
    from app.services.katalog import abgleich

    db, _d, e = _welt(verbindung)
    eid = e["SYN-M1"]["id"]
    zeilen = abgleich.vorschau(db, TID, eid, "art-k1")
    assert _aktionen(zeilen) == {
        "feld.name": "vorschlag",              # kaufmaennisch: nie still ueberschreiben
        "kennung.gtin": "gleich",
        "merkmal.koerner_je_eh": "setzen",
        "merkmal.beizung_mittel": "setzen",
        "merkmal.sorte": "vorschlag",          # von Hand gepflegt
        "merkmal.fruchtart": "hinweis",        # im Mandanten nicht angelegt
    }
    assert next(z for z in zeilen if z["feld"] == "merkmal.koerner_je_eh")["soll"] == 50000
    with pytest.raises(ValidationFailedError, match="Vorschau hat sich geaendert"):
        abgleich.uebernehmen(db, TID, eid, "pruefer", erwartet=3)
    assert av.variante(db, TID, "art-k1")["merkmale"].get("koerner_je_eh") is None  # nichts geschrieben

    ergebnis = abgleich.uebernehmen(db, TID, eid, "pruefer", erwartet=4)  # Artikel aus der Dublettenpruefung
    assert (ergebnis["artikel_id"], ergebnis["anzahl_setzen"], ergebnis["anzahl_vorschlag"]) == ("art-k1", 2, 2)
    merkmale = av.variante(db, TID, "art-k1")["merkmale"]
    assert (merkmale["koerner_je_eh"], merkmale["beizung_mittel"], merkmale["sorte"]) == (50000, "Probebeize",
                                                                                          "Von Hand")
    herkunft = {z["feld"]: z for z in verbindung.execute(text(
        "SELECT feld, quelle, externe_id, quelle_stand, synthetisch, wert FROM domain_inventory.artikel_feldherkunft "
        "WHERE tenant_id = :t AND artikel_id = 'art-k1'"), {"t": TID}).mappings()}
    assert set(herkunft) == {"kennung.gtin", "merkmal.koerner_je_eh", "merkmal.beizung_mittel"}
    assert (herkunft["merkmal.koerner_je_eh"]["quelle"], herkunft["merkmal.koerner_je_eh"]["quelle_stand"],
            herkunft["merkmal.koerner_je_eh"]["synthetisch"]) == ("hersteller_liste", "Wirtschaftsjahr 2026/27", True)
    protokoll = verbindung.execute(text(
        "SELECT quelle FROM domain_inventory.artikel_aenderungen WHERE tenant_id = :t AND objekt_id = 'art-k1' "
        "AND feld = 'merkmal.koerner_je_eh'"), {"t": TID}).scalar_one()
    assert protokoll == "katalog"
    assert abgleich.kandidaten(db, TID, eid)[0]["sicherheit"] == "zugeordnet"

    # Zweiter Abgleich: Uebernommenes ist gleich, offene Vorschlaege werden nicht doppelt angelegt.
    assert _aktionen(abgleich.vorschau(db, TID, eid, "art-k1"))["merkmal.koerner_je_eh"] == "gleich"
    abgleich.uebernehmen(db, TID, eid, "pruefer", erwartet=2)
    assert len(abgleich.vorschlaege(db, TID, artikel_id="art-k1")) == 2


def test_katalogupdate_schreibt_fort_aber_nicht_ueber_handpflege(verbindung):  # noqa: F811
    from app.services import artikel_vorlagen as av
    from app.services.katalog import abgleich, dateiquellen

    db, d, e = _welt(verbindung)
    eid = e["SYN-M1"]["id"]
    abgleich.uebernehmen(db, TID, eid, "pruefer", erwartet=4)
    av.merkmalwert_setzen(db, TID, "art-k1", "beizung_mittel", "Eigene Beize", "pruefer")  # Handpflege
    neu = SAAT_CSV.replace("50.000;" + G1, "80.000;" + G1).replace("Probebeize", "Neue Probebeize")
    dateiquellen.importieren(db, TID, d["id"], neu.encode(), "mais_v2.csv", "pruefer", synthetisch=True, heute=HEUTE)
    zeilen = {z["feld"]: z for z in abgleich.vorschau(db, TID, eid, "art-k1")}
    assert (zeilen["merkmal.koerner_je_eh"]["aktion"], zeilen["merkmal.koerner_je_eh"]["ist"],
            zeilen["merkmal.koerner_je_eh"]["soll"]) == ("setzen", 50000, 80000)
    assert (zeilen["merkmal.beizung_mittel"]["aktion"], zeilen["merkmal.beizung_mittel"]["grund"]) == (
        "vorschlag", "von Hand gepflegt")


def test_feldvorrang_der_massgeblichen_quelle(verbindung):  # noqa: F811
    from app.services.katalog import abgleich

    db, _d, e = _welt(verbindung)
    verbindung.execute(text(
        "UPDATE domain_inventory.artikel_merkmalwerte w SET wert = '\"Amtliche Sorte\"' FROM "
        "domain_inventory.merkmal_definitionen m WHERE m.id = w.merkmal_id AND m.tenant_id = w.tenant_id "
        "AND w.tenant_id = :t AND w.artikel_id = 'art-k1' AND m.schluessel = 'sorte'"), {"t": TID})
    verbindung.execute(text(
        "INSERT INTO domain_inventory.artikel_feldherkunft (tenant_id, artikel_id, feld, quelle, externe_id, wert, "
        "synthetisch, uebernommen_von) VALUES (:t, 'art-k1', 'merkmal.sorte', 'bsa_sortenzulassung', 'SYN-BSA-1', "
        "'\"Amtliche Sorte\"', true, 'pruefer')"), {"t": TID})
    zeile = next(z for z in abgleich.vorschau(db, TID, e["SYN-M1"]["id"], "art-k1") if z["feld"] == "merkmal.sorte")
    assert (zeile["aktion"], zeile["grund"]) == ("vorrang", "Quelle bsa_sortenzulassung hat fuer dieses Feld Vorrang")
    assert abgleich.VORRANG["merkmal.zulassungsende"] == ("bvl_psm",)


def test_pruefkorb_uebernehmen_und_ablehnen(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_vorlagen as av
    from app.services.katalog import abgleich

    db, _d, e = _welt(verbindung)
    eid = e["SYN-M1"]["id"]
    abgleich.uebernehmen(db, TID, eid, "pruefer", erwartet=4)
    offen = {v["feld"]: v for v in abgleich.vorschlaege(db, TID)}
    assert set(offen) == {"feld.name", "merkmal.sorte"}
    assert (offen["feld.name"]["ist"], offen["feld.name"]["soll"]) == ("Mais Probe 230 (eigene Bezeichnung)",
                                                                       "Probemais S 230 50.000 K")
    angenommen = abgleich.vorschlag_uebernehmen(db, TID, offen["feld.name"]["id"], "pruefer", "passt")
    assert (angenommen["status"], angenommen["entschieden_von"]) == ("uebernommen", "pruefer")
    assert verbindung.execute(text("SELECT name FROM domain_inventory.articles WHERE id = 'art-k1'")).scalar_one() == (
        "Probemais S 230 50.000 K")
    abgelehnt = abgleich.vorschlag_ablehnen(db, TID, offen["merkmal.sorte"]["id"], "pruefer", "Sorte gilt von Hand")
    assert abgelehnt["status"] == "abgelehnt"
    assert av.variante(db, TID, "art-k1")["merkmale"]["sorte"] == "Von Hand"
    with pytest.raises(ValidationFailedError, match="schon entschieden"):
        abgleich.vorschlag_ablehnen(db, TID, offen["merkmal.sorte"]["id"], "pruefer", "nochmal")
    zeilen = {z["feld"]: z for z in abgleich.vorschau(db, TID, eid, "art-k1")}
    assert (zeilen["merkmal.sorte"]["aktion"], zeilen["merkmal.sorte"]["grund"]) == (
        "hinweis", "Vorschlag wurde schon abgelehnt")
    assert zeilen["feld.name"]["aktion"] == "gleich"
    assert abgleich.vorschlaege(db, TID) == []


def test_bvl_eintrag_und_gesperrte_quelle(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_kennungen
    from app.services.katalog import abgleich, import_lauf, register

    db, _d, _e = _welt(verbindung)
    _artikel(verbindung, "art-k3", "K3B-3", "Probefungizid EC 5 l")
    artikel_kennungen.anlegen(db, TID, "art-k3", "bvl_kennnummer", "SYN001-00", "pruefer")
    register.freischalten(db, TID, "bvl_psm", "admin")
    import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), heute=HEUTE)
    eintrag = next(x for x in import_lauf.eintraege(db, TID, "bvl_psm", suche="SYN001", limit=5)["items"]
                   if not x["synthetisch"])
    assert abgleich.kandidaten(db, TID, eintrag["id"])[0]["sicherheit"] == "eindeutig"
    assert _aktionen(abgleich.vorschau(db, TID, eintrag["id"], "art-k3")) == {
        "kennung.bvl_kennnummer": "gleich", "merkmal.zulassungsende": "setzen", "feld.name": "vorschlag"}
    register.sperren(db, TID, "bvl_psm", "admin")
    with pytest.raises(ValidationFailedError, match="nicht \\(mehr\\) freigeschaltet"):
        abgleich.uebernehmen(db, TID, eintrag["id"], "pruefer", erwartet=2)


def test_http_abgleich_und_pruefkorb(verbindung):  # noqa: F811
    from fastapi import Depends

    from app.api.v1.endpoints import katalog_abgleich
    from app.core.security import require_bearer_token

    _db, _d, e = _welt(verbindung)
    stammdaten, lesen = _app(verbindung, "EINKAUF_BEARBEITEN"), _app(verbindung)
    for client in (stammdaten, lesen):
        client.app.include_router(katalog_abgleich.router, prefix="/api/v1",
                                  dependencies=[Depends(require_bearer_token)])
    basis = "/api/v1/stammdaten/katalog"
    liste = {z["externe_id"]: z for z in lesen.get(f"{basis}/abgleich", params={"quelle": "hersteller_liste"}).json()}
    assert (liste["SYN-M1"]["sicherheit"], liste["SYN-M1"]["artikelnummer"], liste["SYN-M1"]["anzahl_aenderungen"]) == (
        "eindeutig", "K3B-1", 4)
    assert (liste["SYN-M2"]["sicherheit"], liste["SYN-M2"]["anzahl_aenderungen"]) == ("moeglich", None)
    eid = e["SYN-M2"]["id"]
    vorschau = lesen.get(f"{basis}/eintraege/{eid}/vorschau", params={"artikelnummer": "K3B-2"})
    assert vorschau.status_code == 200, vorschau.text
    erwartet = sum(1 for z in vorschau.json() if z["aktion"] in ("setzen", "vorschlag"))
    pfad = f"{basis}/eintraege/{eid}/actions/uebernehmen"
    assert lesen.post(pfad, json={"erwartet": erwartet, "artikelnummer": "K3B-2"}).status_code == 403
    assert stammdaten.post(pfad, json={"erwartet": erwartet}).status_code == 409  # kein eindeutiger Kandidat
    antwort = stammdaten.post(pfad, json={"erwartet": erwartet, "artikelnummer": "K3B-2"})
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["artikel_id"] == "art-k2"
    assert stammdaten.post(f"{basis}/eintraege/gibt-es-nicht/actions/uebernehmen",
                           json={"erwartet": 0, "artikelnummer": "K3B-2"}).status_code == 404

    stammdaten.post(f"{basis}/eintraege/{e['SYN-M1']['id']}/actions/uebernehmen", json={"erwartet": 4})
    offen = lesen.get(f"{basis}/aenderungsvorschlaege").json()
    sorte = next(v for v in offen if v["feld"] == "merkmal.sorte")
    assert json.dumps(sorte["soll"]) == '"Probemais"'
    assert stammdaten.post(f"{basis}/aenderungsvorschlaege/{sorte['id']}/actions/ablehnen",
                           json={}).status_code == 422
    assert stammdaten.post(f"{basis}/aenderungsvorschlaege/{sorte['id']}/actions/ablehnen",
                           json={"bemerkung": "Sorte gilt von Hand"}).json()["status"] == "abgelehnt"
    assert sorte["id"] not in {v["id"] for v in lesen.get(f"{basis}/aenderungsvorschlaege").json()}
