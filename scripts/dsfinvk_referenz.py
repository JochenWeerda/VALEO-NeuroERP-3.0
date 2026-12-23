#!/usr/bin/env python3
"""Amtliche Strukturreferenz der DSFinV-K aus der Dateisammlung des BMF (TSE-04, 23.12.2026).

Die Finanzverwaltung veroeffentlicht **kein Pruefwerkzeug** fuer DSFinV-K-Exporte. Verbindlich und maschinenlesbar
ist die ``index.xml`` der Dateisammlung (Beschreibungsstandard GDPdU, DTD ``gdpdu-01-09-2004.dtd``): sie legt die
20 Dateien, ihre Spalten, Datentypen, Nachkommastellen, Laengen und das CSV-Format fest.

Dieses Skript laedt die Sammlung von der festen BZSt-Adresse, prueft die SHA-256-Pruefsumme und schreibt daraus
``config/dsfinvk/v2_4/referenz.json``. Die Sammlung selbst liegt nicht im Repository. Eine neue Version (3.0 gilt fuer
Aufzeichnungen nach dem 31.12.2027 bzw. 2028) wird bewusst als eigene Referenz angelegt, nie durch Aktualisierung.

    python scripts/dsfinvk_referenz.py            # laden, pruefen, Referenz schreiben
    python scripts/dsfinvk_referenz.py --check    # Referenz gegen die amtliche Sammlung abgleichen (Netz)
    python scripts/dsfinvk_referenz.py --zip PFAD  # vorhandene Sammlung statt Download verwenden
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET  # nosec B405  # amtliche Datei mit fester Pruefsumme, keine fremde Eingabe
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

VERSIONEN = {
    "2.4": {
        "url": "https://www.bzst.de/SharedDocs/Downloads/DE/Aussenpruefung/dsfinv_k_v_2_4.zip?__blob=publicationFile&v=19",
        "sha256": "efd6816f95d86d773015c38e8a80fd0c9eca1bc2bba9968b900cfd9564e7b1a7",
        "stand": "Januar 2024 (Beschreibung 20231215_DSFinV_K_2_4.pdf)",
        "index": "02_index.xml/index.xml",
        "dtd": "02_index.xml/gdpdu-01-09-2004.dtd",
        "ziel": ROOT / "config/dsfinvk/v2_4/referenz.json",
    },
}


def laden(version: str, zip_pfad: str | None) -> bytes:
    quelle = VERSIONEN[version]
    if zip_pfad:
        daten = Path(zip_pfad).read_bytes()
    else:
        anfrage = urllib.request.Request(quelle["url"], headers={"User-Agent": "dsfinvk-referenz"})
        with urllib.request.urlopen(anfrage, timeout=60) as antwort:  # nosec B310  # feste https-Adresse des BZSt
            daten = antwort.read()
    pruefsumme = hashlib.sha256(daten).hexdigest()
    if pruefsumme != quelle["sha256"]:
        raise SystemExit(f"Pruefsumme der DSFinV-K-Sammlung {version} weicht ab: {pruefsumme} (erwartet "
                         f"{quelle['sha256']}). Neue Veroeffentlichung? Bewusst pruefen, nicht ueberschreiben.")
    return daten


def _spalte(element: ET.Element) -> dict:
    spalte: dict = {"name": element.findtext("Name"), "beschreibung": (element.findtext("Description") or "").strip()}
    numerisch = element.find("Numeric")
    if numerisch is not None:
        spalte["typ"] = "numerisch"
        spalte["nachkommastellen"] = int(numerisch.findtext("Accuracy") or 0)
    elif element.find("Date") is not None:
        spalte["typ"] = "datum"
    else:
        spalte["typ"] = "text"
        laenge = element.findtext("MaxLength")
        if laenge:
            spalte["max_laenge"] = int(laenge)
    return spalte


def referenz(version: str, daten: bytes) -> dict:
    quelle = VERSIONEN[version]
    with zipfile.ZipFile(io.BytesIO(daten)) as sammlung:
        index = sammlung.read(quelle["index"])
        dtd = sammlung.read(quelle["dtd"])
    wurzel = ET.fromstring(index.decode("utf-8-sig"))  # nosec B314  # amtliche Datei, Pruefsumme oben geprueft
    tabellen = []
    for tabelle in wurzel.iter("Table"):
        laenge = tabelle.find("VariableLength")
        tabellen.append({
            "datei": tabelle.findtext("URL"),
            "name": tabelle.findtext("Name"),
            "utf8": tabelle.find("UTF8") is not None,
            "dezimalzeichen": tabelle.findtext("DecimalSymbol"),
            "tausenderzeichen": tabelle.findtext("DigitGroupingSymbol"),
            "erste_datenzeile": int(tabelle.find("Range").findtext("From")),
            "spaltentrenner": laenge.findtext("ColumnDelimiter"),
            "satztrenner": laenge.findtext("RecordDelimiter"),
            "textbegrenzer": laenge.findtext("TextEncapsulator"),
            "spalten": [_spalte(spalte) for spalte in laenge.iter("VariableColumn")],
        })
    return {
        "version": version,
        "quelle": quelle["url"].split("?")[0],
        "stand": quelle["stand"],
        "sammlung_sha256": quelle["sha256"],
        "index_sha256": hashlib.sha256(index).hexdigest(),
        "dtd_sha256": hashlib.sha256(dtd).hexdigest(),
        "hinweis": "Erzeugt von scripts/dsfinvk_referenz.py aus der amtlichen index.xml; nicht von Hand aendern.",
        "tabellen": tabellen,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default="2.4", choices=sorted(VERSIONEN))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--zip")
    args = parser.parse_args()
    neu = referenz(args.version, laden(args.version, args.zip))
    ziel: Path = VERSIONEN[args.version]["ziel"]
    text = json.dumps(neu, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not ziel.exists() or ziel.read_text(encoding="utf-8") != text:
            print(f"DRIFT: {ziel.relative_to(ROOT)} weicht von der amtlichen index.xml ab.")
            return 1
        print(f"OK: {ziel.relative_to(ROOT)} entspricht der amtlichen DSFinV-K {args.version} "
              f"({len(neu['tabellen'])} Dateien).")
        return 0
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8", newline="\n")
    print(f"Geschrieben: {ziel.relative_to(ROOT)} ({len(neu['tabellen'])} Dateien, Sammlung {neu['sammlung_sha256'][:12]}...)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
