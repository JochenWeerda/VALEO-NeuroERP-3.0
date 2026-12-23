#!/usr/bin/env python3
"""DSFinV-K-Export gegen die amtliche Strukturreferenz pruefen (TSE-04).

    python scripts/dsfinvk_pruefen.py EXPORT [--bericht pruefung.json]

EXPORT ist ein Verzeichnis, ZIP oder TAR. Schreibt die normalisierte Ergebnisdatei (gleicher Export -> gleiche
Datei) und endet mit 0 (bestanden), 1 (Fehler im Export) oder 2 (Export nicht lesbar). Eine bestandene Vorpruefung
ist keine steuerliche Abnahme; ein amtliches Pruefwerkzeug fuer DSFinV-K veroeffentlicht die Finanzverwaltung nicht.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.fiscalization.dsfinvk_vorpruefung import lade_referenz, lies_export, pruefe  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export")
    parser.add_argument("--bericht")
    args = parser.parse_args()
    quelle = Path(args.export)
    try:
        dateien = lies_export(quelle)
    except Exception as fehler:  # noqa: BLE001  # Datei fehlt, kein Archiv, kaputtes TAR/ZIP: Exit 2, kein Absturz
        print(f"Export nicht lesbar: {type(fehler).__name__}: {fehler}")
        return 2
    referenz = lade_referenz()
    ergebnis = pruefe(dateien, referenz)
    bericht = ergebnis.als_dict()
    bericht["export"] = {"name": quelle.name, "sha256": hashlib.sha256(quelle.read_bytes()).hexdigest()
                         if quelle.is_file() else None, "dateien": sorted(dateien)}
    bericht["referenz"] = {"version": referenz["version"], "sammlung_sha256": referenz["sammlung_sha256"],
                           "index_sha256": referenz["index_sha256"]}
    text = json.dumps(bericht, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.bericht:
        Path(args.bericht).write_text(text, encoding="utf-8")
    zusammenfassung = ", ".join(f"{k} {v}" for k, v in bericht["je_klasse"].items() if v) or "keine Meldungen"
    print(f"DSFinV-K {referenz['version']}: {'BESTANDEN' if ergebnis.bestanden else 'FEHLER'} ({zusammenfassung})")
    for meldung in bericht["meldungen"][:50]:
        ort = meldung["datei"] + (f":{meldung['zeile']}" if meldung["zeile"] else "") + (
            f" [{meldung['spalte']}]" if meldung["spalte"] else "")
        print(f"  {meldung['klasse']:<16} {ort}: {meldung['text']}")
    return 0 if ergebnis.bestanden else 1


if __name__ == "__main__":
    sys.exit(main())
