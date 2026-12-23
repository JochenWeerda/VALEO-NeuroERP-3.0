#!/usr/bin/env python3
"""dsfinvk-check: zweite, unabhaengige Pruefstrecke fuer DSFinV-K-2.4-Exporte (TSE-04).

Bewusst getrennt von der Vorpruefung des ERP (``app/services/fiscalization/dsfinvk_vorpruefung.py``):

* nur Standardbibliothek, kein Import aus ``app/``, eigene Regelumsetzung;
* liest die **amtliche** ``index.xml`` selbst (aus der BMF-Dateisammlung oder als Einzeldatei) und prueft deren
  SHA-256 gegen den hier festgeschriebenen Wert - nicht die vom ERP abgeleitete Referenzdatei;
* gleicht zusaetzlich die ``index.xml`` **im Export** mit der amtlichen ab.

    python tools/dsfinvk_check/dsfinvk_check.py validate EXPORT --index AMTLICHE_INDEX.xml|--sammlung BMF.zip
    python tools/dsfinvk_check/dsfinvk_check.py read-index EXPORT
    python tools/dsfinvk_check/dsfinvk_check.py list-files EXPORT

Ausgabe JSON auf stdout. Exit 0 gueltig, 1 ungueltig, 2 Aufruf- oder Lesefehler. Keine steuerliche Abnahme.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import tarfile
import xml.etree.ElementTree as ET  # nosec B405  # amtliche index.xml (Pruefsumme) bzw. Exportbeschreibung, keine DTD-Aufloesung
import zipfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

WERKZEUG_VERSION = "1.0.0"
DSFINVK_VERSION = "2.4"
#: SHA-256 der amtlichen index.xml aus dsfinv_k_v_2_4.zip (BZSt, Stand Januar 2024).
AMTLICH_INDEX_SHA256 = "d0b1fed31a50dc6370d7a54528034a1e0ac2f982f82e3c0a9250a15c64c85160"
AMTLICH_SAMMLUNG_SHA256 = "efd6816f95d86d773015c38e8a80fd0c9eca1bc2bba9968b900cfd9564e7b1a7"
SAMMLUNG_INDEX_PFAD = "02_index.xml/index.xml"

ZAHLARTEN = frozenset(("Bar", "Unbar", "Keine", "ECKarte", "Kreditkarte", "ElZahlungsdienstleister", "Guthabenkarte"))
LINK = ("Z_KASSE_ID", "Z_ERSTELLUNG", "Z_NR")


class Aufruffehler(Exception):
    pass


# --- amtliche Beschreibung ---------------------------------------------------------------------------------------

def amtliche_index(index: str | None, sammlung: str | None) -> bytes:
    if sammlung:
        daten = Path(sammlung).read_bytes()
        if hashlib.sha256(daten).hexdigest() != AMTLICH_SAMMLUNG_SHA256:
            raise Aufruffehler("Pruefsumme der BMF-Dateisammlung weicht ab")
        with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
            inhalt = archiv.read(SAMMLUNG_INDEX_PFAD)
    elif index:
        inhalt = Path(index).read_bytes()
    else:
        raise Aufruffehler("--index oder --sammlung fehlt (amtliche index.xml)")
    if hashlib.sha256(inhalt).hexdigest() != AMTLICH_INDEX_SHA256:
        raise Aufruffehler("Pruefsumme der amtlichen index.xml weicht ab")
    return inhalt


def beschreibung(inhalt: bytes) -> list[dict]:
    """Tabellen einer GDPdU-index.xml: Datei, Format und Spalten (Name, numerisch mit Stellen, Laenge)."""
    wurzel = ET.fromstring(inhalt.decode("utf-8-sig"))  # nosec B314  # keine externen Entitaeten in ElementTree
    tabellen = []
    for tabelle in wurzel.iter("Table"):
        format_ = tabelle.find("VariableLength")
        spalten = []
        for spalte in format_.iter("VariableColumn") if format_ is not None else []:
            zahl = spalte.find("Numeric")
            spalten.append((spalte.findtext("Name"),
                            None if zahl is None else int(zahl.findtext("Accuracy") or 0),
                            int(spalte.findtext("MaxLength") or 0)))
        tabellen.append({
            "url": tabelle.findtext("URL"),
            "dezimal": tabelle.findtext("DecimalSymbol"),
            "trenner": format_.findtext("ColumnDelimiter") if format_ is not None else None,
            "satz": format_.findtext("RecordDelimiter") if format_ is not None else None,
            "begrenzer": format_.findtext("TextEncapsulator") if format_ is not None else None,
            "ab": int(tabelle.find("Range").findtext("From")) if tabelle.find("Range") is not None else 1,
            "spalten": spalten,
        })
    return tabellen


# --- Export lesen ------------------------------------------------------------------------------------------------

def export_lesen(pfad: str) -> dict[str, bytes]:
    quelle = Path(pfad)
    if quelle.is_dir():
        return {p.name: p.read_bytes() for p in sorted(quelle.iterdir()) if p.is_file()}
    if not quelle.is_file():
        raise Aufruffehler(f"Export nicht gefunden: {pfad}")
    daten = quelle.read_bytes()
    try:
        if zipfile.is_zipfile(io.BytesIO(daten)):
            with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
                return {Path(n).name: archiv.read(n) for n in sorted(archiv.namelist()) if not n.endswith("/")}
        with tarfile.open(fileobj=io.BytesIO(daten)) as archiv:
            return {Path(m.name).name: archiv.extractfile(m).read() for m in archiv.getmembers() if m.isfile()}
    except (tarfile.TarError, zipfile.BadZipFile, OSError) as fehler:
        raise Aufruffehler(f"Export nicht lesbar: {fehler}") from fehler


# --- Pruefung ----------------------------------------------------------------------------------------------------

class Bericht:
    def __init__(self) -> None:
        self.fehler: list[dict] = []
        self.warnungen: list[dict] = []

    def f(self, code: str, datei: str, text: str, zeile: int | None = None, spalte: str | None = None) -> None:
        self.fehler.append({"code": code, "file": datei, "line": zeile, "column": spalte, "message": text})

    def w(self, code: str, datei: str, text: str) -> None:
        self.warnungen.append({"code": code, "file": datei, "line": None, "column": None, "message": text})


def _betrag(text: str) -> Decimal:
    return Decimal(text.replace(",", ".")) if re.fullmatch(r"-?\d+(,\d+)?", text or "") else Decimal(0)


def pruefen(export: dict[str, bytes], amtlich: list[dict]) -> Bericht:
    b = Bericht()
    # 1. index.xml des Exports gegen die amtliche
    if "index.xml" not in export:
        b.f("index_fehlt", "index.xml", "Export enthaelt keine index.xml")
    else:
        try:
            eigene = {t["url"]: t for t in beschreibung(export["index.xml"])}
        except ET.ParseError as fehler:
            b.f("index_unlesbar", "index.xml", f"index.xml nicht wohlgeformt: {fehler}")
            eigene = None
        if eigene is not None:
            for t in amtlich:
                if t["url"] not in eigene:
                    b.f("index_inkonsistent", "index.xml", f"{t['url']} fehlt in der index.xml des Exports")
                elif eigene[t["url"]] != t:
                    b.f("index_inkonsistent", "index.xml", f"Beschreibung von {t['url']} weicht von der amtlichen ab")
            for url in sorted(set(eigene) - {t["url"] for t in amtlich}):
                b.f("index_inkonsistent", "index.xml", f"{url} ist keine Datei der DSFinV-K {DSFINVK_VERSION}")
    if "gdpdu-01-09-2004.dtd" not in export:
        b.w("dtd_fehlt", "gdpdu-01-09-2004.dtd", "DTD der index.xml liegt dem Export nicht bei")

    # 2. CSV-Dateien
    tabellen: dict[str, list[dict]] = {}
    for t in amtlich:
        url = t["url"]
        if url not in export:
            b.f("datei_fehlt", url, "Datei fehlt")
            continue
        try:
            text = export[url].decode("utf-8-sig")
        except UnicodeDecodeError:
            b.f("kodierung", url, "kein UTF-8")
            continue
        saetze = list(csv.reader(io.StringIO(text, newline=""), delimiter=t["trenner"], quotechar=t["begrenzer"]))
        namen = [s[0] for s in t["spalten"]]
        if not saetze or saetze[0] != namen:
            b.f("kopfzeile", url, "Kopfzeile entspricht nicht der amtlichen Spaltenfolge", zeile=1)
            continue
        zeilen = []
        for nr, satz in enumerate(saetze[t["ab"] - 1:], start=t["ab"]):
            if not satz:
                continue
            if len(satz) != len(namen):
                b.f("spaltenanzahl", url, f"{len(satz)} Felder, erwartet {len(namen)}", zeile=nr)
                continue
            for (name, stellen, laenge), wert in zip(t["spalten"], satz):
                if not wert:
                    continue
                if stellen is not None:
                    muster = r"-?\d+" + (rf",\d{{{stellen}}}" if stellen else "")
                    if not re.fullmatch(muster, wert):
                        b.f("zahlformat", url, f"'{wert}' passt nicht zu {stellen} Nachkommastellen", nr, name)
                elif laenge and len(wert) > laenge:
                    b.f("laenge", url, f"laenger als {laenge}", nr, name)
            zeile = dict(zip(namen, satz))
            zeile["#"] = nr
            zeilen.append(zeile)
        tabellen[url] = zeilen
    if any(e["code"] in ("datei_fehlt", "kopfzeile") for e in b.fehler):
        return b

    # 3. Bezuege und Summen
    def schluessel(z: dict) -> tuple:
        return tuple(z[n] for n in LINK)

    abschluss = {schluessel(z): z for z in tabellen["cashpointclosing.csv"]}
    bons = {(schluessel(z), z["BON_ID"]): z for z in tabellen["transactions.csv"]}
    steuern = {(schluessel(z), z["UST_SCHLUESSEL"]) for z in tabellen["vat.csv"]}
    tses = {(schluessel(z), z["TSE_ID"]) for z in tabellen["tse.csv"]}
    for url, zeilen in tabellen.items():
        for z in zeilen:
            if url != "cashpointclosing.csv" and schluessel(z) not in abschluss:
                b.f("abschluss_fehlt", url, "kein Kassenabschluss zu Z_KASSE_ID/Z_ERSTELLUNG/Z_NR", z["#"], "Z_NR")
            for feld in ("UST_SCHLUESSEL", "ZI_UST_SCHLUESSEL"):
                if url != "vat.csv" and z.get(feld) and (schluessel(z), z[feld]) not in steuern:
                    b.f("ust_bezug", url, f"Steuerschluessel {z[feld]} nicht in vat.csv", z["#"], feld)
    for z in tabellen["transactions_tse.csv"]:
        if (schluessel(z), z["TSE_ID"]) not in tses:
            b.f("tse_bezug", "transactions_tse.csv", f"TSE_ID {z['TSE_ID']} nicht in tse.csv", z["#"], "TSE_ID")
    for url in ("payment.csv", "datapayment.csv"):
        for z in tabellen[url]:
            if z["ZAHLART_TYP"] and z["ZAHLART_TYP"] not in ZAHLARTEN:
                b.f("zahlart", url, f"unbekannte Zahlart {z['ZAHLART_TYP']}", z["#"], "ZAHLART_TYP")

    gezahlt: dict[tuple, Decimal] = defaultdict(Decimal)
    for z in tabellen["datapayment.csv"]:
        gezahlt[(schluessel(z), z["BON_ID"])] += _betrag(z["BASISWAEH_BETRAG"] or z["ZAHLWAEH_BETRAG"])
    besteuert: dict[tuple, Decimal] = defaultdict(Decimal)
    for z in tabellen["transactions_vat.csv"]:
        besteuert[(schluessel(z), z["BON_ID"])] += _betrag(z["BON_BRUTTO"])
    for k, bon in bons.items():
        brutto = _betrag(bon["UMS_BRUTTO"])
        for quelle, summe in (("datapayment.csv", gezahlt), ("transactions_vat.csv", besteuert)):
            if k in summe and abs(summe[k] - brutto) > Decimal("0.01"):
                b.f("summe", quelle, f"Bon {bon['BON_ID']}: {summe[k]} statt UMS_BRUTTO {brutto}", bon["#"],
                    "UMS_BRUTTO")
    zahlarten: dict[tuple, Decimal] = defaultdict(Decimal)
    for z in tabellen["payment.csv"]:
        zahlarten[schluessel(z)] += _betrag(z["Z_ZAHLART_BETRAG"])
    for k, z in abschluss.items():
        if abs(zahlarten[k] - _betrag(z["Z_SE_ZAHLUNGEN"])) > Decimal("0.01"):
            b.f("abschluss_summe", "cashpointclosing.csv", f"Z_SE_ZAHLUNGEN {z['Z_SE_ZAHLUNGEN']} ungleich Summe "
                f"der Zahlarten {zahlarten[k]}", z["#"], "Z_SE_ZAHLUNGEN")
    return b


# --- Kommandos ---------------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dsfinvk-check", description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="kommando", required=True)
    for name in ("validate", "read-index", "list-files"):
        p = unter.add_parser(name)
        p.add_argument("export")
        if name == "validate":
            p.add_argument("--index")
            p.add_argument("--sammlung")
    args = parser.parse_args(argv)
    try:
        export = export_lesen(args.export)
        if args.kommando == "list-files":
            ausgabe = {"tool": WERKZEUG_VERSION, "files": sorted(export)}
        elif args.kommando == "read-index":
            if "index.xml" not in export:
                raise Aufruffehler("Export enthaelt keine index.xml")
            ausgabe = {"tool": WERKZEUG_VERSION, "tables": [
                {"file": t["url"], "columns": [s[0] for s in t["spalten"]]} for t in beschreibung(export["index.xml"])]}
        else:
            amtlich = beschreibung(amtliche_index(args.index, args.sammlung))
            bericht = pruefen(export, amtlich)
            fehler = sorted(bericht.fehler, key=lambda e: (e["file"], e["line"] or 0, e["column"] or "", e["code"]))
            ausgabe = {"tool": WERKZEUG_VERSION, "valid": not fehler, "version": DSFINVK_VERSION,
                       "files": sum(1 for t in amtlich if t["url"] in export), "errors": fehler,
                       "warnings": bericht.warnungen}
    except (Aufruffehler, OSError, KeyError, ET.ParseError) as fehler:
        print(json.dumps({"tool": WERKZEUG_VERSION, "error": str(fehler)}, ensure_ascii=False))
        return 2
    print(json.dumps(ausgabe, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if ausgabe.get("valid", True) else 1


if __name__ == "__main__":
    sys.exit(main())
