#!/usr/bin/env python3
"""Golden Fixtures DSFinV-K 2.4 (TSE-04) aus dem Testdatensatz TSE04-DS-01 erzeugen.

    python tests/fixtures/dsfinvk/erzeuge.py          # schreiben
    python tests/fixtures/dsfinvk/erzeuge.py --check  # nur pruefen, ob die Fixtures aktuell sind

Jeder Fall ist ein Exportverzeichnis (20 CSV, amtliche index.xml und DTD) mit ``erwartet.json``. Die Erwartung
steht hier von Hand - sie wird nie aus einem der beiden Pruefprogramme abgeleitet.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from dsfinvk_testdaten import als_dateien, zeilen  # noqa: E402

AMTLICH = HIER / "amtlich"


def _kopf_tauschen(dateien, datei):
    text = dateien[datei].decode("utf-8").split("\r\n")
    kopf = text[0].split(";")
    kopf[3], kopf[4] = kopf[4], kopf[3]
    dateien[datei] = "\r\n".join([";".join(kopf), *text[1:]]).encode("utf-8")


def _feld_anhaengen(dateien, datei):
    text = dateien[datei].decode("utf-8").split("\r\n")
    text[1] += ";zuviel"
    dateien[datei] = "\r\n".join(text).encode("utf-8")


def _index_ohne_spalte(dateien, _datei):
    dateien["index.xml"] = dateien["index.xml"].replace(
        b"<Name>BON_NOTIZ</Name>", b"<Name>BON_BEMERKUNG</Name>", 1)


def _setze(datei, nr, **werte):
    def aendern(daten):
        daten[datei][nr].update(werte)
    return aendern


def _ohne(datei):
    def aendern(dateien, _):
        del dateien[datei]
    return aendern


# fall: (beschreibung, Zeilenaenderung, Dateiaenderung, erwartet dsfinvk_check, erwartet Vorpruefung)
FAELLE = {
    "gueltig": ("Barverkauf 19 %/7 %, Karte, Storno, Einlage, Entnahme, Abschluss - gueltig",
                None, None, [], []),
    "fehlende_datei": ("tse.csv fehlt", None, (_ohne("tse.csv"), None), ["datei_fehlt"], ["schema"]),
    "falsche_kopfzeile": ("vat.csv: Spalten 4 und 5 der Kopfzeile vertauscht", None,
                          (_kopf_tauschen, "vat.csv"), ["kopfzeile"], ["schema"]),
    "falsche_spaltenanzahl": ("lines.csv: erste Datenzeile mit einem Feld zu viel", None,
                              (_feld_anhaengen, "lines.csv"), ["spaltenanzahl"], ["schema"]),
    "unbekannte_zahlart": ("datapayment.csv: ZAHLART_TYP 'Karte' (nicht in Anhang D)",
                           _setze("datapayment.csv", 1, ZAHLART_TYP="Karte"), None, ["zahlart"], ["zahlungsart"]),
    "falscher_ust_bezug": ("lines_vat.csv: Steuerschluessel 3 fehlt in vat.csv",
                           _setze("lines_vat.csv", 0, UST_SCHLUESSEL="3"), None, ["ust_bezug"],
                           ["summe", "umsatzsteuer"]),
    "unaufgeloeste_tse": ("transactions_tse.csv: TSE_ID 2 fehlt in tse.csv",
                          _setze("transactions_tse.csv", 0, TSE_ID="2"), None, ["tse_bezug"], ["referenz"]),
    "fehlerhafte_summe": ("transactions.csv: UMS_BRUTTO von Bon 1 22,70 statt 22,60",
                          _setze("transactions.csv", 0, UMS_BRUTTO="22,70"), None, ["summe"], ["summe"]),
    "fehlender_kassenabschluss": ("location.csv: Z_NR 2 ohne Kassenabschluss",
                                  _setze("location.csv", 0, Z_NR="2"), None, ["abschluss_fehlt"], ["referenz"]),
    "inkonsistente_index": ("index.xml des Exports: Spalte BON_NOTIZ umbenannt", None,
                            (_index_ohne_spalte, None), ["index_inkonsistent"], []),
}
HINWEISE = {
    "inkonsistente_index": "Die Vorpruefung des ERP liest die index.xml des Exports nicht; nur dsfinvk-check "
                           "gleicht sie mit der amtlichen ab. Beabsichtigte Arbeitsteilung der zwei Pruefstrecken.",
    "falscher_ust_bezug": "Die Vorpruefung meldet zusaetzlich den Summenbruch: Steuerzeilen von Bon 1 je Schluessel "
                          "gehen nicht mehr auf.",
}


def faelle() -> dict[str, dict[str, bytes]]:
    ergebnis = {}
    for fall, (beschreibung, zeilen_aendern, datei_aendern, check, vorpruefung) in FAELLE.items():
        daten = zeilen()
        if zeilen_aendern:
            zeilen_aendern(daten)
        dateien = als_dateien(daten)
        dateien["index.xml"] = (AMTLICH / "index.xml").read_bytes()
        dateien["gdpdu-01-09-2004.dtd"] = (AMTLICH / "gdpdu-01-09-2004.dtd").read_bytes()
        if datei_aendern:
            datei_aendern[0](dateien, datei_aendern[1])
        erwartet = {"fall": fall, "beschreibung": beschreibung, "datensatz": "TSE04-DS-01",
                    "dsfinvk_check": {"valid": not check, "codes": sorted(check)},
                    "vorpruefung": {"bestanden": not vorpruefung, "klassen": sorted(vorpruefung)}}
        if fall in HINWEISE:
            erwartet["hinweis"] = HINWEISE[fall]
        dateien["erwartet.json"] = (json.dumps(erwartet, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        ergebnis[fall] = dateien
    return ergebnis


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    abweichend = []
    for fall, dateien in faelle().items():
        ordner = HIER / fall
        vorhanden = {p.name for p in ordner.iterdir()} if ordner.exists() else set()
        if args.check:
            if vorhanden != set(dateien) or any((ordner / n).read_bytes() != b for n, b in dateien.items()):
                abweichend.append(fall)
            continue
        ordner.mkdir(exist_ok=True)
        for name in vorhanden - set(dateien):
            (ordner / name).unlink()
        for name, inhalt in dateien.items():
            (ordner / name).write_bytes(inhalt)
    if abweichend:
        print(f"DRIFT: Fixtures veraltet: {', '.join(abweichend)} - python tests/fixtures/dsfinvk/erzeuge.py")
        return 1
    print(f"{'OK' if args.check else 'Geschrieben'}: {len(FAELLE)} DSFinV-K-Fixtures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
