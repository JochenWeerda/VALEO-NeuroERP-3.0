#!/usr/bin/env python3
"""Migrations-Roundtrip: neue Migrationen muessen sich auf frischer Datenbank zurueck- und wieder einspielen lassen.

Neu sind die Dateien in ``alembic/versions``, die es in ``--base`` nicht gibt. Erwartet wird eine Datenbank auf dem
Kopf (``alembic upgrade head``). Ablauf: ``downgrade`` auf die letzte Revision vor den neuen, dann ``upgrade head``.
Ein fehlerhaftes ``downgrade()`` faellt so im Pull Request auf und nicht erst beim Zuruecknehmen im Betrieb.

Migrationen mit ``# irreversibel: <Begruendung>`` (siehe ``check_migration_safety.py``) werden nicht zurueckgerollt;
liegt eine solche unter den neuen, endet der Roundtrip vor ihr.

Aufruf (CI, nach ``scripts/init_db.py --nur-migrationen``):
    python scripts/check_migration_roundtrip.py --base origin/main
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
VERSIONEN = "alembic/versions"


def neue_dateien(base: str, wurzel: Path = WURZEL, zweipunkt: bool = False) -> list[str]:
    bereich = [base, "HEAD"] if zweipunkt else [f"{base}...HEAD"]
    ausgabe = subprocess.run(["git", "diff", "--name-status", "--no-renames", *bereich, "--", VERSIONEN],
                             cwd=wurzel, capture_output=True, text=True, check=True).stdout
    return [z.split("\t", 1)[1] for z in ausgabe.splitlines()
            if z.startswith("A\t") and z.endswith(".py") and "__pycache__" not in z]


def rueckweg(neu: set[str], kette: list[tuple[str, str]]) -> str | None:
    """Ziel des Downgrades: die juengste Revision der Kette (Kopf zuerst), die nicht neu ist.

    ``kette`` = [(revision, down_revision), ...] vom Kopf abwaerts. None, wenn nichts Neues in der Kette liegt.
    """
    if not kette or kette[0][0] not in neu:
        return None
    for revision, _vorher in kette:
        if revision not in neu:
            return revision
    return None


def main(argv: list[str] | None = None) -> int:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--zweipunkt", action="store_true",
                        help="Baum gegen Baum (CI: HEAD ist der Merge-Commit des Pull Requests, flacher Checkout)")
    args = parser.parse_args(argv)
    dateien = neue_dateien(args.base, zweipunkt=args.zweipunkt)
    if not dateien:
        print("Migrations-Roundtrip: keine neuen Migrationen.")
        return 0
    skript = ScriptDirectory.from_config(Config(str(WURZEL / "alembic.ini")))
    neu, irreversibel = set(), set()
    for d in dateien:
        quelle = (WURZEL / d).read_text(encoding="utf-8")
        treffer = re.search(r'^revision\s*=\s*["\']([^"\']+)["\']', quelle, re.M)
        if treffer:
            neu.add(treffer.group(1))
            if re.search(r"#\s*irreversibel:\s*.{15,}", quelle):
                irreversibel.add(treffer.group(1))
    kette = [(r.revision, r.down_revision) for r in skript.walk_revisions()]
    # Nur bis zur ersten irreversiblen Migration (von oben) zurueckrollen.
    erlaubt = set()
    for revision, _ in kette:
        if revision not in neu or revision in irreversibel:
            break
        erlaubt.add(revision)
    ziel = rueckweg(erlaubt, kette)
    if ziel is None:
        print(f"Migrations-Roundtrip: {len(neu)} neue Migration(en), keine zuruecknehmbar (irreversibel oder nicht "
              "am Kopf).")
        return 0
    print(f"Migrations-Roundtrip: {len(erlaubt)} neue Migration(en) - downgrade auf {ziel}, dann upgrade head.")
    for schritt in (["downgrade", ziel], ["upgrade", "head"]):
        lauf = subprocess.run([sys.executable, "-m", "alembic", *schritt], cwd=WURZEL, capture_output=True, text=True)
        if lauf.returncode != 0:
            print(f"  FEHLER alembic {' '.join(schritt)}:\n{(lauf.stderr or lauf.stdout)[-1500:]}")
            return 1
        print(f"  OK alembic {' '.join(schritt)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
