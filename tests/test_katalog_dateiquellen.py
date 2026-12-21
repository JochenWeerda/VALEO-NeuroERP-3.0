"""Herstellerkatalog-Framework K3a: Dateiquellen, generischer Datei-Provider, Versionserkennung (ADR Punkte 29-30).

Nur synthetische Daten: erfundener Hersteller, GTINs mit im Test berechneter Pruefziffer. Kein echter Herstellerkatalog
gehoert in das oeffentliche Repository.
"""
from __future__ import annotations

import base64
import csv
import io
import json
from datetime import date

import pytest
from test_beleg_artikel import (  # noqa: F401 - Pruefstand-Fixture wiederverwenden
    TID,
    verbindung,
)
from test_katalog_register import HEUTE, _app, _provider, _sitzung

FREMD = "fremder-testmandant"


def _gtin(basis12: str) -> str:
    ziffern = [int(z) for z in basis12.zfill(13)]
    summe = sum(z * (3 if i % 2 == 0 else 1) for i, z in enumerate(ziffern))
    return basis12 + str((10 - summe % 10) % 10)


G1, G2 = _gtin("400000000001"), _gtin("400000000002")
SAAT_ZUORDNUNG = {"externe_id": "Art.-Nr.", "bezeichnung": "Bezeichnung", "sorte": "Sorte", "fruchtart": "Kultur",
                  "koerner_je_eh": "Koerner/EH", "gtin": "EAN", "z_lizenzgebuehr": "Z-Lizenz",
                  "gueltig_bis": "Lieferbar bis", "merkmal:beizung_mittel": "Beize"}
SAAT_CSV = (
    "Art.-Nr.;Bezeichnung;Sorte;Kultur;Koerner/EH;EAN;Z-Lizenz;Lieferbar bis;Beize;Interner Vermerk\n"
    f"SYN-M1;Probemais S 230 50.000 K;Probemais;Mais;50.000;{G1};12,50;30.06.2027;Probebeize;geheim\n"
    f"SYN-M2;Probemais S 250 50.000 K;Probemais Plus;Mais;50.000;{G2};13,10;30.06.2027;;\n"
    "SYN-M3;Fehlerzeile;Probemais;Mais;viele;;;;;\n"
)


def _provider_datei(format_: str, inhalt: bytes, zuordnung=None, einstellungen=None, typ="sorte"):
    from app.services.katalog.datei_provider import DateiProvider

    return DateiProvider(quelle="hersteller_liste", format=format_, eintragstyp=typ,
                         zuordnung=zuordnung or SAAT_ZUORDNUNG, einstellungen=einstellungen or {}, inhalt=inhalt)


# ------------------------------------------------------------------------------------------------ ohne Datenbank

def test_zuordnung_wird_gegen_die_zielfelder_geprueft():
    from app.services.katalog.datei_provider import (
        ZuordnungUngueltig,
        zielfelder,
        zuordnung_pruefen,
    )

    assert {"sorte", "koerner_je_eh", "z_lizenzgebuehr"} <= {z["feld"] for z in zielfelder("sorte")}
    assert "zulassungsnummer" not in {z["feld"] for z in zielfelder("sorte")}
    assert "zulassungsnummer" in {z["feld"] for z in zielfelder("psm_mittel")}
    with pytest.raises(ZuordnungUngueltig, match="Pflichtzuordnung"):
        zuordnung_pruefen("sorte", {"externe_id": "Nr"}, "csv", {})
    with pytest.raises(ZuordnungUngueltig, match="zulassungsnummer"):
        zuordnung_pruefen("sorte", {**SAAT_ZUORDNUNG, "zulassungsnummer": "X"}, "csv", {})
    with pytest.raises(ZuordnungUngueltig, match="Datensatz-Element"):
        zuordnung_pruefen("sorte", SAAT_ZUORDNUNG, "xml", {})
    with pytest.raises(ZuordnungUngueltig, match="Format"):
        zuordnung_pruefen("sorte", SAAT_ZUORDNUNG, "docx", {})
    assert zuordnung_pruefen("produkt", {"externe_id": " A ", "bezeichnung": "B", "merkmal:n_gehalt": "N"},
                             "csv", {})["externe_id"] == "A"


def test_csv_mit_deutschen_zahlen_und_fehlerzeile():
    provider = _provider_datei("csv", SAAT_CSV.encode("utf-8"))
    roh = provider.abrufen()
    assert [s["externe_id"] for s in roh.saetze] == ["SYN-M1", "SYN-M2"]
    erster = roh.saetze[0]
    assert (erster["koerner_je_eh"], erster["z_lizenzgebuehr"], erster["gueltig_bis"], erster["gtin"]) == (
        "50000", "12.5", "2027-06-30", G1)
    assert erster["merkmale"] == {"beizung_mittel": "Probebeize"}
    assert "Interner Vermerk" not in json.dumps(roh.saetze)  # nur zugeordnete Felder (Datenminimierung)
    assert provider.anzahl_fehlerhaft == 1 and provider.fehlerhaft[0].startswith("Zeile 4: koerner_je_eh")
    satz = provider.normalisieren(erster, HEUTE)
    assert (satz.eintragstyp, satz.status, satz.gueltig_bis) == ("sorte", "aktiv", date(2027, 6, 30))
    assert "externe_id" not in satz.daten and satz.daten["sorte"] == "Probemais"


def test_falsche_gtin_ist_eine_fehlerzeile():
    inhalt = SAAT_CSV.replace(G2, G2[:-1] + str((int(G2[-1]) + 1) % 10)).encode("utf-8")
    provider = _provider_datei("csv", inhalt)
    assert [s["externe_id"] for s in provider.abrufen().saetze] == ["SYN-M1"]
    assert any("Pruefziffer" in f for f in provider.fehlerhaft)


def test_excel_json_und_xml_mit_derselben_logik():
    from openpyxl import Workbook

    mappe = Workbook()
    blatt = mappe.active
    blatt.title = "Preise"
    blatt.append(["Titel der Liste (wird uebersprungen)"])
    blatt.append(["Nr", "Name", "Preis", "Ab"])
    blatt.append(["SYN-P1", "Probedünger 25 kg", 19.9, date(2027, 1, 1)])
    blatt.append([None, None, None, None])
    blatt.append([4711, "Probedünger 600 kg", "345,00", "01.01.2027"])
    puffer = io.BytesIO()
    mappe.save(puffer)
    preis = {"externe_id": "Nr", "bezeichnung": "Name", "preis": "Preis", "gueltig_ab": "Ab"}
    saetze = _provider_datei("xlsx", puffer.getvalue(), preis, {"blatt": "Preise", "kopfzeile": 2},
                             typ="preis").abrufen().saetze
    assert [(s["externe_id"], s["preis"], s["gueltig_ab"]) for s in saetze] == [
        ("SYN-P1", "19.9", "2027-01-01"), ("4711", "345", "2027-01-01")]

    daten = {"katalog": {"artikel": [{"nr": "SYN-J1", "name": "Probemittel", "zulassung": {"kennr": "SYN001-00"},
                                      "wirkstoffe": "Probestoff A; Probestoff B"}]}}
    psm = {"externe_id": "nr", "bezeichnung": "name", "zulassungsnummer": "zulassung.kennr",
           "wirkstoffe": "wirkstoffe"}
    satz = _provider_datei("json", json.dumps(daten).encode(), psm, {"datensatzpfad": "katalog.artikel"},
                           typ="psm_mittel").abrufen().saetze[0]
    assert (satz["zulassungsnummer"], satz["wirkstoffe"]) == ("SYN001-00", ["Probestoff A", "Probestoff B"])

    xml = (b'<?xml version="1.0"?><katalog><artikel nr="SYN-X1"><name>Probesaat</name>'
           b'<gebinde menge="25" einheit="kg"/></artikel><artikel nr="SYN-X2"><name>Probesaat 2</name></artikel>'
           b'</katalog>')
    zuordnung = {"externe_id": "@nr", "bezeichnung": "name", "gebinde_menge": "gebinde/@menge",
                 "gebinde_einheit": "gebinde/@einheit"}
    saetze = _provider_datei("xml", xml, zuordnung, {"datensatz": "artikel"}, typ="produkt").abrufen().saetze
    assert [(s["externe_id"], s.get("gebinde_menge"), s.get("gebinde_einheit")) for s in saetze] == [
        ("SYN-X1", "25", "kg"), ("SYN-X2", None, None)]


def test_xml_mit_entitaeten_wird_abgelehnt():
    bombe = (b'<?xml version="1.0"?><!DOCTYPE k [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
             b'<katalog><artikel nr="1"><name>&b;</name></artikel></katalog>')
    with pytest.raises(Exception, match="(?i)entit"):
        _provider_datei("xml", bombe, {"externe_id": "@nr", "bezeichnung": "name"}, {"datensatz": "artikel"},
                        typ="produkt").abrufen()


# ------------------------------------------------------------------------------------------------ Pruefstand

def _dateiquelle(db, **abweichend):
    from app.services.katalog import dateiquellen

    daten = {"quelle": "hersteller_liste", "bezeichnung": "Probesaat GmbH Mais 2027 (synthetisch)",
             "anbieter": "Probesaat GmbH", "format": "csv", "eintragstyp": "sorte", "feldzuordnung": SAAT_ZUORDNUNG,
             "einstellungen": {"trennzeichen": ";"}, "wirtschaftsjahr": "2026/27", "intervall_tage": 30}
    daten.update(abweichend)
    return dateiquellen.anlegen(db, TID, daten, "pruefer")


def test_dateiquelle_anlegen_und_pruefen(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import dateiquellen

    db = _sitzung(verbindung)
    d = _dateiquelle(db)
    assert (d["format"], d["eintragstyp"], d["aktualisierung_faellig"], d["letzter_status"]) == (
        "csv", "sorte", True, None)
    assert d["feldzuordnung"]["koerner_je_eh"] == "Koerner/EH"
    with pytest.raises(ValidationFailedError, match="nicht als Datei"):
        _dateiquelle(db, quelle="bvl_psm", bezeichnung="BVL als Datei")
    with pytest.raises(ValidationFailedError, match="kein gueltiges JSON"):
        _dateiquelle(db, bezeichnung="Kaputt", feldzuordnung="{nicht json")
    with pytest.raises(ValidationFailedError, match="Unbekannte Einstellungen"):
        _dateiquelle(db, bezeichnung="Kaputt 2", einstellungen={"makro": "x"})
    geaendert = dateiquellen.aendern(db, TID, d["id"], {"feldzuordnung": json.dumps(
        {**SAAT_ZUORDNUNG, "beizung": "Beize"}), "aktiv": False}, "pruefer")
    assert geaendert["feldzuordnung"]["beizung"] == "Beize" and not geaendert["aktiv"]
    with pytest.raises(ValidationFailedError, match="stillgelegt"):
        dateiquellen.importieren(db, TID, d["id"], SAAT_CSV.encode(), "x.csv", "pruefer", synthetisch=True)
    assert all(z["id"] != d["id"] for z in dateiquellen.liste(db, FREMD))


def test_probelesen_schreibt_nichts(verbindung):  # noqa: F811
    from sqlalchemy import text

    from app.services.katalog import dateiquellen

    db = _sitzung(verbindung)
    d = _dateiquelle(db)
    probe = dateiquellen.probelesen(db, TID, d["id"], SAAT_CSV.encode(), heute=HEUTE)
    assert (probe["anzahl_saetze"], probe["anzahl_fehlerhaft"], len(probe["beispiele"])) == (2, 1, 2)
    assert probe["beispiele"][0]["daten"]["fruchtart"] == "Mais"
    assert verbindung.execute(text("SELECT count(*) FROM domain_shared.katalog_importlaeufe "
                                   "WHERE dateiquelle_id = :d"), {"d": d["id"]}).scalar_one() == 0


def test_import_versionserkennung_und_trennung_je_dateiquelle(verbindung):  # noqa: F811
    from app.services.katalog import dateiquellen, import_lauf

    db = _sitzung(verbindung)
    a = _dateiquelle(db)
    b = _dateiquelle(db, bezeichnung="Andere Probesaat KG (synthetisch)", anbieter="Andere Probesaat KG")

    erster = dateiquellen.importieren(db, TID, a["id"], SAAT_CSV.encode(), "mais.csv", "pruefer", synthetisch=True,
                                      heute=HEUTE)
    assert (erster["status"], erster["anzahl_neu"], erster["anzahl_fehlerhaft"]) == ("fertig", 2, 1)
    assert erster["quelle_stand"] == "Wirtschaftsjahr 2026/27" and len(erster["datei_pruefsumme"]) == 64
    assert "Zeile 4" in erster["fehler"] and erster["datei_name"] == "mais.csv"

    gleich = dateiquellen.importieren(db, TID, a["id"], SAAT_CSV.encode(), "mais_kopie.csv", "pruefer",
                                      synthetisch=True, heute=HEUTE)
    assert (gleich["status"], gleich["anzahl_neu"], gleich["anzahl_unveraendert"]) == ("unveraendert", 0, 2)
    assert gleich["pruefsumme"] == erster["pruefsumme"]

    # Dieselbe Artikelnummer bei einem anderen Hersteller ist ein eigener Eintrag.
    anderer = dateiquellen.importieren(db, TID, b["id"], SAAT_CSV.encode(), "b.csv", "pruefer", synthetisch=True,
                                       heute=HEUTE)
    assert anderer["anzahl_neu"] == 2

    neu = SAAT_CSV.replace("12,50", "12,90").replace(f"SYN-M2;Probemais S 250 50.000 K;Probemais Plus;Mais;50.000;{G2};13,10;30.06.2027;;\n", "")
    dritter = dateiquellen.importieren(db, TID, a["id"], neu.encode(), "mais_v2.csv", "pruefer", synthetisch=True,
                                       heute=HEUTE)
    assert (dritter["status"], dritter["anzahl_geaendert"], dritter["anzahl_entfallen"]) == ("fertig", 1, 1)
    eintraege = {(e["externe_id"], e["status"]) for e in import_lauf.eintraege(db, TID, "hersteller_liste",
                                                                                 suche="SYN-M", limit=50)["items"]}
    assert eintraege == {("SYN-M1", "aktiv"), ("SYN-M2", "entfallen"), ("SYN-M2", "aktiv")}  # B unberuehrt


def test_echter_import_nur_mit_bestaetigtem_nutzungsrecht(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import dateiquellen, register

    db = _sitzung(verbindung)
    d = _dateiquelle(db)
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        dateiquellen.importieren(db, TID, d["id"], SAAT_CSV.encode(), "mais.csv", "pruefer", heute=HEUTE)
    register.freischalten(db, TID, "hersteller_liste", "admin", nutzungsrecht_bestaetigt=True,
                          bemerkung="Liefervertrag (Test)")
    lauf = dateiquellen.importieren(db, TID, d["id"], SAAT_CSV.encode(), "mais.csv", "pruefer", heute=HEUTE)
    assert (lauf["status"], lauf["synthetisch"]) == ("fertig", False)
    assert dateiquellen.eine(db, TID, d["id"])["letzter_status"] == "fertig"
    assert not dateiquellen.eine(db, TID, d["id"])["aktualisierung_faellig"]


def test_unveraenderter_api_stand_schreibt_nichts(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    erster = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True, heute=HEUTE)
    zweiter = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True,
                                     heute=HEUTE)
    assert (erster["status"], zweiter["status"], zweiter["quelle_stand"]) == ("fertig", "unveraendert", "2026-12-01")
    assert zweiter["anzahl_unveraendert"] == erster["anzahl_neu"]


def test_http_dateiquellen(verbindung):  # noqa: F811
    from fastapi import Depends

    from app.api.v1.endpoints import katalog_dateiquellen
    from app.core.security import require_bearer_token

    basis = "/api/v1/stammdaten/katalog/dateiquellen"
    stammdaten = _app(verbindung, "EINKAUF_BEARBEITEN")
    lesen = _app(verbindung)
    for client in (stammdaten, lesen):
        client.app.include_router(katalog_dateiquellen.router, prefix="/api/v1",
                                  dependencies=[Depends(require_bearer_token)])
    rumpf = {"quelle": "hersteller_liste", "bezeichnung": "HTTP-Probesaat (synthetisch)", "format": "csv",
             "eintragstyp": "sorte", "feldzuordnung": json.dumps(SAAT_ZUORDNUNG), "wirtschaftsjahr": "2026/27"}
    assert lesen.post(basis, json=rumpf).status_code == 403
    antwort = stammdaten.post(basis, json=rumpf)
    assert antwort.status_code == 201, antwort.text
    d = antwort.json()
    assert stammdaten.post(basis, json={**rumpf, "wirtschaftsjahr": "2026"}).status_code == 422
    assert {f["feld"] for f in lesen.get(f"{basis}/zielfelder", params={"eintragstyp": "preis"}).json()} >= {"preis"}

    assert lesen.post(f"{basis}/{d['id']}/probe", files={"datei": ("m.csv", b"x", "text/csv")}).status_code == 403
    probe = stammdaten.post(f"{basis}/{d['id']}/probe", files={"datei": ("m.csv", SAAT_CSV.encode(), "text/csv")})
    assert probe.status_code == 200 and probe.json()["anzahl_saetze"] == 2
    lauf = stammdaten.post(f"{basis}/{d['id']}/import", files={"datei": ("m.csv", SAAT_CSV.encode(), "text/csv")},
                           data={"synthetisch": "true"})
    assert lauf.status_code == 201, lauf.text
    assert (lauf.json()["status"], lauf.json()["gestartet_von"]) == ("fertig", "5f0c2a9e")
    text_lauf = stammdaten.post(f"{basis}/{d['id']}/actions/import-text",
                                json={"inhalt": SAAT_CSV, "datei_name": "m.csv", "synthetisch": True})
    assert text_lauf.status_code == 201 and text_lauf.json()["status"] == "unveraendert"
    kaputt = stammdaten.post(f"{basis}/{d['id']}/actions/import-text",
                             json={"inhalt": "ÿþ", "synthetisch": True})
    assert kaputt.status_code == 422 and "Keine gueltigen Datensaetze" in kaputt.json()["detail"]
    assert stammdaten.post(f"{basis}/gibt-es-nicht/actions/import-text",
                           json={"inhalt": "x", "synthetisch": True}).status_code == 404

    # Dokumentweg der Maske: Excel als Base64 (Feldvertrag encoding base64)
    from openpyxl import Workbook

    mappe = Workbook()
    for zeile in csv.reader(io.StringIO(SAAT_CSV), delimiter=";"):
        mappe.active.append(zeile)
    puffer = io.BytesIO()
    mappe.save(puffer)
    x = stammdaten.post(basis, json={**rumpf, "bezeichnung": "Excel-Probesaat (synthetisch)", "format": "xlsx"}).json()
    dokument = f"{basis}/{x['id']}/actions/import-dokument"
    rumpf_dok = {"inhalt": base64.b64encode(puffer.getvalue()).decode(), "datei_name": "m.xlsx", "synthetisch": True}
    assert lesen.post(dokument, json=rumpf_dok).status_code == 403
    excel = stammdaten.post(dokument, json=rumpf_dok)
    assert excel.status_code == 201 and excel.json()["status"] == "fertig", excel.text
    assert excel.json()["datei_name"] == "m.xlsx" and excel.json()["anzahl_fehlerhaft"] == 1  # SYN-M3 wie in der CSV
    for falsch in ("kein base64!", "QUJD=", base64.b64encode(b"ABC").decode()):
        assert stammdaten.post(dokument, json={**rumpf_dok, "inhalt": falsch}).status_code == 422
    assert d["id"] in {z["id"] for z in lesen.get(basis).json()}
