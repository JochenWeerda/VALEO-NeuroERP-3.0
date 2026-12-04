#!/usr/bin/env python3
"""Privater Kontenplan-Import: Probelauf (Standard) oder Import als Vorlage eines Mandanten (Finanz-Wave D4a).

Der betriebliche Kontenplan gehoert nicht ins oeffentliche Repository. Dieses Werkzeug

* liest nur Dateien **ausserhalb** des Repositorys,
* gibt nur **Zahlen** aus (keine Kontobezeichnungen) - die Ausgabe darf in Protokolle,
* schreibt nur mit ``--schreiben`` und ``--mandant``, und dann nur eine Vorlage (Vorschlag), keine Zuordnung.

Aufrufe:
    python scripts/kontenplan_vorlage_import.py --datei C:/privat/Bilanz-Zuordnungen.ods
    python scripts/kontenplan_vorlage_import.py --datei C:/privat/Bilanz-Zuordnungen.ods --mandant <id> --schreiben \
        --name "L3 Bilanz-Zuordnungen" --stand 2019-01-29
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL))


def ausserhalb_des_repositorys(pfad: Path, wurzel: Path = WURZEL) -> bool:
    try:
        pfad.resolve().relative_to(wurzel.resolve())
    except ValueError:
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    from app.finance import kontenplan_vorlage as kv

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datei", required=True, type=Path)
    parser.add_argument("--kontolaenge", type=int, default=4)
    parser.add_argument("--mandant")
    parser.add_argument("--schreiben", action="store_true")
    parser.add_argument("--name", default="Kontenplan-Vorlage")
    parser.add_argument("--kontenrahmen", default="SKR03")
    parser.add_argument("--stand", type=date.fromisoformat)
    args = parser.parse_args(argv)

    if not ausserhalb_des_repositorys(args.datei):
        print("Abbruch: Die Datei liegt im Repository. Betriebliche Kontenplaene gehoeren nicht hinein.")
        return 2
    if not args.datei.is_file():
        print(f"Abbruch: Datei nicht gefunden ({args.datei.name}).")
        return 2
    inhalt = args.datei.read_bytes()
    zeilen = kv.zeilen_lesen(kv.tabellenzeilen(args.datei.name, inhalt), args.kontolaenge)
    bericht = {"pruefsumme": kv.pruefsumme(inhalt), **kv.probelauf(zeilen)}
    if not args.schreiben:
        print(json.dumps({"probelauf": bericht}, ensure_ascii=False, indent=2))
        return 0
    if not args.mandant:
        print("Abbruch: --schreiben braucht --mandant.")
        return 2

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    with Session(create_engine(os.environ["DATABASE_URL"])) as db:
        ergebnis = kv.importieren(db, args.mandant, zeilen, name=args.name, kontenrahmen=args.kontenrahmen,
                                  quelle=args.datei.name, summe=bericht["pruefsumme"], quelle_stand=args.stand,
                                  wer="kontenplan_vorlage_import")
        db.commit()
    print(json.dumps({"import": ergebnis, "probelauf": bericht}, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
