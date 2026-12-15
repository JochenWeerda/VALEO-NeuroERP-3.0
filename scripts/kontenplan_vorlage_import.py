#!/usr/bin/env python3
"""Branchenvorlage Kontenrahmen: Probelauf, Import, Freigabe, Uebernahme in einen Testmandanten (Finanz-Wave D4a).

Der betriebliche Kontenplan gehoert nicht ins oeffentliche Repository. Dieses Werkzeug des Betreibers

* liest nur Dateien **ausserhalb** des Repositorys,
* gibt nur **Zahlen** aus (keine Kontobezeichnungen) - die Ausgabe darf in Protokolle,
* schreibt nur mit ausdruecklichem Schalter.

Aufrufe:
    # Probelauf (Standard, schreibt nichts)
    python scripts/kontenplan_vorlage_import.py --datei C:/privat/Bilanz-Zuordnungen.ods
    # neue Version der Branchenvorlage anlegen (Entwurf)
    python scripts/kontenplan_vorlage_import.py --datei ... --schreiben --stand 2019-01-29
    # alle konfliktfreien Konten in einen Testmandanten uebernehmen (Entwurf der Vorlage nur dorthin)
    python scripts/kontenplan_vorlage_import.py --uebernehmen <vorlage_id> --mandant <id> --ab 2026-01-01
    # Branchenvorlage fachlich freigeben
    python scripts/kontenplan_vorlage_import.py --freigeben <vorlage_id> --grund "..."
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

SCHLUESSEL = "agrarhandel_genossenschaften"
NAME = "Agrarhandel und Agrargenossenschaften"


def ausserhalb_des_repositorys(pfad: Path, wurzel: Path = WURZEL) -> bool:
    try:
        pfad.resolve().relative_to(wurzel.resolve())
    except ValueError:
        return True
    return False


def _sitzung():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    return Session(create_engine(os.environ["DATABASE_URL"]))


def _ausgabe(daten: dict) -> int:
    print(json.dumps(daten, ensure_ascii=False, indent=2, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    from app.finance import kontenplan_vorlage as kv

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--datei", type=Path)
    parser.add_argument("--kontolaenge", type=int, default=4)
    parser.add_argument("--schreiben", action="store_true")
    parser.add_argument("--schluessel", default=SCHLUESSEL)
    parser.add_argument("--name", default=NAME)
    parser.add_argument("--kontenrahmen", default="SKR03")
    parser.add_argument("--stand", type=date.fromisoformat)
    parser.add_argument("--freigeben", metavar="VORLAGE_ID")
    parser.add_argument("--grund")
    parser.add_argument("--uebernehmen", metavar="VORLAGE_ID")
    parser.add_argument("--mandant")
    parser.add_argument("--ab", type=date.fromisoformat)
    args = parser.parse_args(argv)

    if args.freigeben:
        with _sitzung() as db:
            kv.vorlage_freigeben(db, args.freigeben, "kontenplan_vorlage_import", args.grund or "")
            db.commit()
        return _ausgabe({"freigegeben": args.freigeben})

    if args.uebernehmen:
        if not (args.mandant and args.ab):
            print("Abbruch: --uebernehmen braucht --mandant und --ab.")
            return 2
        with _sitzung() as db:
            konten = [z["konto"] for z in kv.vergleich(db, args.mandant, args.uebernehmen, args.ab)
                      if z["pruefstatus"] != "konflikt"]
            ergebnis = kv.uebernehmen(db, args.mandant, args.uebernehmen, konten, args.ab, "kontenplan_vorlage_import")
            db.commit()
        return _ausgabe({"protokoll_id": ergebnis["protokoll_id"], "konten_angelegt": len(ergebnis["konten_angelegt"]),
                         "zuordnungen": len(ergebnis["zuordnungen"]), "uebersprungen": len(ergebnis["uebersprungen"])})

    if args.datei is None:
        print("Abbruch: --datei, --uebernehmen oder --freigeben angeben.")
        return 2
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
        return _ausgabe({"probelauf": bericht})
    with _sitzung() as db:
        ergebnis = kv.importieren(db, zeilen, schluessel=args.schluessel, name=args.name,
                                  kontenrahmen=args.kontenrahmen, quelle=args.datei.name, summe=bericht["pruefsumme"],
                                  quelle_stand=args.stand)
        db.commit()
    return _ausgabe({"import": ergebnis, "probelauf": bericht})


if __name__ == "__main__":
    sys.exit(main())
