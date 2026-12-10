#!/usr/bin/env python3
"""Standardartikel fuer einen Mandanten uebernehmen - Vorschlaege an- oder abwaehlen (Ersteinrichtung).

    python scripts/standardartikel_einrichten.py --tenant <id>                       # Katalog mit Vorauswahl zeigen
    python scripts/standardartikel_einrichten.py --tenant <id> --apply               # Vorauswahl uebernehmen
    python scripts/standardartikel_einrichten.py --tenant <id> --apply --mit lohn.maehdrusch --ohne pfand.gitterbox
    python scripts/standardartikel_einrichten.py --tenant <id> --apply --nur ernte.trocknung ernte.lagergeld

Nummer, Bezeichnung, Einheit und Steuerschluessel aendert man danach in der Artikelmaske (oder vor der Uebernahme
ueber ``POST /api/v1/stammdaten/standardartikel/uebernehmen``). Wiederholbar: Vorhandenes bleibt unberuehrt.
Voraussetzung: Kontenrahmen mit Steuerschluesseln ist eingerichtet.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.services import standardartikel  # noqa: E402


def auswahl(*, nur: list[str], mit: list[str], ohne: list[str]) -> list[dict[str, str]]:
    rollen = list(nur) if nur else [e["rolle"] for e in standardartikel.vorauswahl()] + list(mit)
    return [{"rolle": r} for r in dict.fromkeys(rollen) if r not in set(ohne)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--apply", action="store_true", help="uebernehmen (sonst nur anzeigen)")
    parser.add_argument("--nur", nargs="*", default=[], help="genau diese Rollen statt der Vorauswahl")
    parser.add_argument("--mit", nargs="*", default=[], help="zusaetzlich zur Vorauswahl")
    parser.add_argument("--ohne", nargs="*", default=[], help="abwaehlen")
    args = parser.parse_args(argv)
    gewaehlt = {e["rolle"] for e in auswahl(nur=args.nur, mit=args.mit, ohne=args.ohne)}
    with SessionLocal() as db:
        for v in standardartikel.vorschlaege(db, args.tenant):
            marke = "vorhanden" if v["vorhanden"] else ("[x]" if v["rolle"] in gewaehlt else "[ ]")
            print(f"{marke:9} {v['rolle']:28} {v['artikel_nr']:28} {v['bezeichnung']} ({v['gruppe']})")
        if not args.apply:
            print("\nNur angezeigt - mit --apply uebernehmen.")
            return 0
        bericht = standardartikel.uebernehme(db, args.tenant, [{"rolle": r} for r in gewaehlt])
        db.commit()
    print(f"\nAngelegt: {len(bericht['angelegt'])}, schon vorhanden: {len(bericht['vorhanden'])}")
    for eintrag in bericht["nummer_belegt"]:
        print(f"Nummer belegt (nicht angelegt): {eintrag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
