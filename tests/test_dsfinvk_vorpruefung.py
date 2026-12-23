"""TSE-04: Vorpruefung eines DSFinV-K-Exports gegen die amtliche Strukturreferenz (ohne Netz, ohne Zugangsdaten).

Testmatrix TSE04-OFF-01 bis -05 aus dem Expose; jeder kuenftig behobene Fehler bekommt hier einen eigenen Fall.
"""
import io
import json
import tarfile
import zipfile
from pathlib import Path

import pytest

from app.services.fiscalization.dsfinvk_vorpruefung import (
    BON_TYPEN, GV_TYPEN, ZAHLART_TYPEN, lade_referenz, lies_export, pruefe)
from dsfinvk_testdaten import als_dateien, zeilen

pytestmark = pytest.mark.unit


def _klassen(ergebnis):
    return {(m.klasse, m.datei, m.spalte) for m in ergebnis.meldungen}


def test_referenz_ist_die_amtliche_index_xml_der_version_2_4():
    ref = lade_referenz()
    assert ref["version"] == "2.4"
    assert ref["sammlung_sha256"] == "efd6816f95d86d773015c38e8a80fd0c9eca1bc2bba9968b900cfd9564e7b1a7"
    assert len(ref["tabellen"]) == 20
    transactions = next(t for t in ref["tabellen"] if t["datei"] == "transactions.csv")
    assert (transactions["dezimalzeichen"], transactions["spaltentrenner"], transactions["satztrenner"]) == (",", ";", "\r\n")
    assert [s["name"] for s in transactions["spalten"]][:4] == ["Z_KASSE_ID", "Z_ERSTELLUNG", "Z_NR", "BON_ID"]
    # Jede Datei haengt ueber die drei Abschlussfelder am Kassenabschluss: die Referenzpruefung stuetzt sich darauf.
    assert all([s["name"] for s in t["spalten"]][:3] == ["Z_KASSE_ID", "Z_ERSTELLUNG", "Z_NR"] for t in ref["tabellen"])


def test_off_01_gueltiger_testdatensatz_besteht_die_vorpruefung():
    ergebnis = pruefe(als_dateien())
    assert ergebnis.meldungen == []
    assert ergebnis.bestanden
    assert ergebnis.zeilen["transactions.csv"] == 5 and ergebnis.zeilen["lines.csv"] == 6


def test_off_02_fehlende_pflichtspalte_wird_mit_datei_und_spalte_gemeldet():
    dateien = als_dateien()
    text = dateien["transactions.csv"].decode("utf-8").split("\r\n")
    kopf = text[0].split(";")
    weg = kopf.index("UMS_BRUTTO")
    text = [";".join(f for i, f in enumerate(z.split(";")) if i != weg) if z else z for z in text]
    dateien["transactions.csv"] = "\r\n".join(text).encode("utf-8")
    ergebnis = pruefe(dateien)
    assert not ergebnis.bestanden
    meldung = next(m for m in ergebnis.meldungen if m.datei == "transactions.csv")
    assert meldung.klasse == "schema" and meldung.zeile == 1 and "UMS_BRUTTO" in meldung.text


def test_off_03_falsche_betragssumme_ist_ein_summenfehler():
    daten = zeilen()
    daten["transactions.csv"][0]["UMS_BRUTTO"] = "22,70"
    ergebnis = pruefe(als_dateien(daten))
    assert ("summe", "transactions.csv", "UMS_BRUTTO") in _klassen(ergebnis)
    assert ("summe", "datapayment.csv", "BASISWAEH_BETRAG") in _klassen(ergebnis)


def test_off_03b_positionen_und_steuerzeilen_muessen_aufgehen():
    daten = zeilen()
    daten["lines_vat.csv"][0].update(POS_BRUTTO="11,80000", POS_NETTO="9,90000")
    ergebnis = pruefe(als_dateien(daten))
    assert ("summe", "lines_vat.csv", "POS_BRUTTO") in _klassen(ergebnis)
    daten = zeilen()
    daten["transactions_vat.csv"][0]["BON_UST"] = "1,80000"
    assert ("summe", "transactions_vat.csv", "BON_BRUTTO") in _klassen(pruefe(als_dateien(daten)))


def test_off_04_unaufgeloeste_referenz_ist_ein_referenzfehler():
    daten = zeilen()
    daten["datapayment.csv"][0]["BON_ID"] = "99"
    daten["lines_vat.csv"][0]["POS_ZEILE"] = "7"
    daten["transactions_tse.csv"][0]["TSE_ID"] = "2"
    daten["lines.csv"][0]["Z_NR"] = "2"
    klassen = _klassen(pruefe(als_dateien(daten)))
    assert ("referenz", "datapayment.csv", "BON_ID") in klassen
    assert ("referenz", "lines_vat.csv", "POS_ZEILE") in klassen
    assert ("referenz", "transactions_tse.csv", "TSE_ID") in klassen
    assert ("referenz", "lines.csv", "Z_NR") in klassen


def test_off_05_falscher_abschlussbezug_ist_ein_abschlussfehler():
    daten = zeilen()
    daten["cashpointclosing.csv"][0].update(Z_ENDE_ID="6", Z_SE_BARZAHLUNGEN="72,60")
    daten["transactions.csv"].append(dict(daten["transactions.csv"][1]))
    klassen = _klassen(pruefe(als_dateien(daten)))
    assert ("kassenabschluss", "cashpointclosing.csv", "Z_ENDE_ID") in klassen
    assert ("kassenabschluss", "cashpointclosing.csv", "Z_SE_BARZAHLUNGEN") in klassen
    assert ("kassenabschluss", "transactions.csv", "BON_ID") in klassen


def test_wertebereich_zeit_steuer_und_zahlart():
    daten = zeilen()
    daten["transactions.csv"][0].update(BON_TYP="Rechnung", BON_START="23.12.2026 09:00")
    daten["transactions.csv"][1].update(BON_START="2026-12-23T11:00:00")
    daten["datapayment.csv"][1]["ZAHLART_TYP"] = "Karte"
    daten["lines_vat.csv"][0]["UST_SCHLUESSEL"] = "3"
    daten["payment.csv"][0]["Z_ZAHLART_BETRAG"] = "52.60"
    daten["cashpointclosing.csv"][0]["STNR"] = ""
    klassen = _klassen(pruefe(als_dateien(daten)))
    assert ("wertebereich", "transactions.csv", "BON_TYP") in klassen
    assert ("zeitbezug", "transactions.csv", "BON_START") in klassen
    assert ("zahlungsart", "datapayment.csv", "ZAHLART_TYP") in klassen
    assert ("umsatzsteuer", "lines_vat.csv", "UST_SCHLUESSEL") in klassen
    assert ("wertebereich", "payment.csv", "Z_ZAHLART_BETRAG") in klassen  # Dezimalpunkt statt Komma
    assert ("pflichtfeld", "cashpointclosing.csv", "STNR") in klassen


def test_kodierung_satztrenner_und_fehlende_datei():
    dateien = als_dateien()
    dateien["vat.csv"] = dateien["vat.csv"].replace(b"\r\n", b"\n")
    dateien["location.csv"] = dateien["location.csv"].decode("utf-8").encode("utf-16")
    del dateien["tse.csv"]
    meldungen = {(m.klasse, m.datei, m.text) for m in pruefe(dateien).meldungen}
    assert ("schema", "vat.csv", "Satztrenner ist nicht CRLF") in meldungen
    assert ("schema", "location.csv", "Datei ist nicht UTF-8 kodiert") in meldungen
    assert ("schema", "tse.csv", "Pflichtdatei fehlt") in meldungen


def test_wertelisten_entsprechen_den_anhaengen_b_c_d():
    assert len(BON_TYPEN) == 9 and "AVSonstige" in BON_TYPEN
    assert len(GV_TYPEN) == 25 and {"Privateinlage", "Privatentnahme", "Geldtransit", "DifferenzSollIst"} <= GV_TYPEN
    assert ZAHLART_TYPEN == {"Bar", "Unbar", "Keine", "ECKarte", "Kreditkarte", "ElZahlungsdienstleister",
                             "Guthabenkarte"}


@pytest.mark.parametrize("verpackung", ["zip", "tar", "verzeichnis"])
def test_export_wird_aus_archiv_oder_verzeichnis_gelesen(verpackung, tmp_path):
    dateien = als_dateien()
    if verpackung == "zip":
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w") as archiv:
            for name, inhalt in dateien.items():
                archiv.writestr(f"export/{name}", inhalt)
        quelle = puffer.getvalue()
    elif verpackung == "tar":
        puffer = io.BytesIO()
        with tarfile.open(fileobj=puffer, mode="w") as archiv:
            for name, inhalt in dateien.items():
                info = tarfile.TarInfo(name)
                info.size = len(inhalt)
                archiv.addfile(info, io.BytesIO(inhalt))
        quelle = puffer.getvalue()
    else:
        for name, inhalt in dateien.items():
            (tmp_path / name).write_bytes(inhalt)
        quelle = tmp_path
    assert pruefe(lies_export(quelle)).bestanden


def test_ci_03_gleicher_datensatz_gleiches_normalisiertes_ergebnis():
    daten = zeilen()
    daten["transactions.csv"][0]["UMS_BRUTTO"] = "22,70"
    erstes = json.dumps(pruefe(als_dateien(daten)).als_dict(), sort_keys=True)
    zweites = json.dumps(pruefe(als_dateien(daten)).als_dict(), sort_keys=True)
    assert erstes == zweites
    assert json.loads(erstes)["je_klasse"]["summe"] == 2


def test_referenzdatei_wird_nur_vom_generator_geschrieben():
    text = (Path(__file__).resolve().parents[1] / "config/dsfinvk/v2_4/referenz.json").read_text(encoding="utf-8")
    assert "scripts/dsfinvk_referenz.py" in json.loads(text)["hinweis"]


def test_regression_ganz_fehlender_steuerschluessel_der_positionen_ist_ein_summenfehler():
    """Gefunden 23.12.2026 ueber die Golden Fixture falscher_ust_bezug: fehlten die Positions-Steuerzeilen eines
    Schluessels ganz, verglich die Vorpruefung nichts - der Bon ging unbemerkt nicht auf."""
    daten = zeilen()
    daten["lines_vat.csv"][1]["UST_SCHLUESSEL"] = "1"  # Eier (7 %) als 19 % gefuehrt: Schluessel 2 fehlt ganz
    meldungen = [m for m in pruefe(als_dateien(daten)).meldungen if m.klasse == "summe"]
    assert {m.text for m in meldungen} == {
        "Positionen des Bons 1 mit Schluessel 1 ergeben 22.60000 statt 11.90000",
        "Positionen des Bons 1 mit Schluessel 2 ergeben 0 statt 10.70000"}


def test_regression_kaputte_struktur_erzeugt_keine_folgefehler():
    """Erst Struktur, dann Inhalt: eine kaputte vat.csv meldet nicht zusaetzlich jeden Steuerbezug."""
    dateien = als_dateien()
    dateien["vat.csv"] = dateien["vat.csv"].replace(b"UST_SATZ;", b"UST_RATE;", 1)
    assert {m.klasse for m in pruefe(dateien).meldungen} == {"schema"}
