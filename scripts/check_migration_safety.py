#!/usr/bin/env python3
"""Migrations-Gate: destruktive Schemaaenderungen nur mit Begruendung, gemergte Migrationen unveraenderlich.

Anlass (06.12.2026): Beim Nachziehen der Entwicklungsdatenbank ueber 45 Migrationen fanden sich vier Loeschungen
ganzer Tabellen, zwei nachtraegliche NOT-NULL-Regeln und Datenaenderungen - alle bewusst, aber erst beim Lesen
erkennbar. Dieses Gate macht solche Schritte im Pull Request sichtbar, bevor sie in eine Installation laufen.

Geprueft werden die gegenueber ``--base`` **neuen** Dateien in ``alembic/versions`` (nur ``upgrade()``):

* **destruktiv** - ``DROP TABLE``/``DROP COLUMN``/``DROP SCHEMA``, Typaenderung einer Spalte, ``SET NOT NULL``,
  ``DELETE FROM``, ``TRUNCATE``, ``RENAME``. Erlaubt nur mit einer Zeile ``# destruktiv: <Begruendung>`` in der Datei
  (mindestens 15 Zeichen: was geht verloren, warum ist das vertretbar, wie ist es abgesichert).
* **ohne Rueckweg** - ``downgrade()`` fehlt oder ist leer: nur mit ``# irreversibel: <Begruendung>``.
* **gemergte Migration geaendert** - eine Datei, die es in ``--base`` schon gibt, wurde veraendert. Installationen
  haben sie bereits ausgefuehrt; eine Aenderung erreicht sie nie. (Das Umhaengen von ``down_revision`` betrifft nur
  ungemergte Dateien und ist davon nicht beruehrt.) Ausnahme: ``# nachtrag-erlaubt: <Begruendung>``.

Aufruf: ``python scripts/check_migration_safety.py --base origin/main``
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
VERSIONEN = "alembic/versions"

DESTRUKTIV = {
    "DROP TABLE": re.compile(r"\bDROP\s+TABLE\b|\bop\.drop_table\(", re.I),
    "DROP COLUMN": re.compile(r"\bDROP\s+COLUMN\b|\bop\.drop_column\(", re.I),
    "DROP SCHEMA": re.compile(r"\bDROP\s+SCHEMA\b", re.I),
    "Spaltentyp aendern": re.compile(r"ALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE\b|alter_column\([^)]*\btype_\s*=", re.I | re.S),
    "SET NOT NULL": re.compile(r"\bSET\s+NOT\s+NULL\b|alter_column\([^)]*nullable\s*=\s*False", re.I | re.S),
    "DELETE": re.compile(r"\bDELETE\s+FROM\b", re.I),
    "TRUNCATE": re.compile(r"\bTRUNCATE\b", re.I),
    "RENAME": re.compile(r"\bRENAME\s+(TO|COLUMN)\b|\bop\.rename_table\(", re.I),
}
_BEGRUENDUNG = r"#\s*{marker}:\s*(.{{15,}})"


@dataclass
class Befund:
    datei: str
    fehler: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)


def _begruendet(quelle: str, marker: str) -> bool:
    return re.search(_BEGRUENDUNG.format(marker=marker), quelle) is not None


def _upgrade_und_downgrade(quelle: str) -> tuple[str, str]:
    teile = re.split(r"^def downgrade\b", quelle, maxsplit=1, flags=re.M)
    upgrade = teile[0].split("def upgrade", 1)[-1]
    return upgrade, teile[1] if len(teile) > 1 else ""


def _ohne_rueckweg(downgrade: str) -> bool:
    rumpf = [z.strip() for z in downgrade.splitlines()[1:] if z.strip() and not z.strip().startswith(("#", '"""'))]
    return not rumpf or all(z in ("pass", "...", "return", "return None") for z in rumpf)


def pruefe_neu(datei: str, quelle: str) -> Befund:
    befund = Befund(datei)
    upgrade, downgrade = _upgrade_und_downgrade(quelle)
    funde = sorted(name for name, muster in DESTRUKTIV.items() if muster.search(upgrade))
    if funde:
        if _begruendet(quelle, "destruktiv"):
            befund.hinweise.append("destruktiv (begruendet): " + ", ".join(funde))
        else:
            befund.fehler.append("destruktive Schritte ohne '# destruktiv: <Begruendung>': " + ", ".join(funde))
    if _ohne_rueckweg(downgrade) and not _begruendet(quelle, "irreversibel"):
        befund.fehler.append("downgrade() fehlt oder ist leer - ohne '# irreversibel: <Begruendung>'")
    return befund


def pruefe_geaendert(datei: str, quelle: str) -> Befund:
    befund = Befund(datei)
    if _begruendet(quelle, "nachtrag-erlaubt"):
        befund.hinweise.append("gemergte Migration geaendert (begruendet)")
    else:
        befund.fehler.append("gemergte Migration geaendert - Installationen fuehren sie nicht erneut aus; "
                             "neue Migration anlegen (oder '# nachtrag-erlaubt: <Begruendung>')")
    return befund


def geaenderte_migrationen(base: str, wurzel: Path = WURZEL, zweipunkt: bool = False) -> list[tuple[str, str]]:
    """(Status, Pfad) der Migrationsdateien, die sich gegenueber ``base`` geaendert haben (A = neu, M = geaendert)."""
    bereich = [base, "HEAD"] if zweipunkt else [f"{base}...HEAD"]
    ausgabe = subprocess.run(["git", "diff", "--name-status", "--no-renames", *bereich, "--", VERSIONEN],
                             cwd=wurzel, capture_output=True, text=True, check=True).stdout
    paare = []
    for zeile in ausgabe.splitlines():
        status, _, pfad = zeile.partition("\t")
        if pfad.endswith(".py") and "__pycache__" not in pfad and status[:1] in ("A", "M"):
            paare.append((status[:1], pfad))
    return paare


def pruefe(paare: list[tuple[str, str]], wurzel: Path = WURZEL) -> list[Befund]:
    befunde = []
    for status, pfad in paare:
        quelle = (wurzel / pfad).read_text(encoding="utf-8")
        befunde.append(pruefe_neu(pfad, quelle) if status == "A" else pruefe_geaendert(pfad, quelle))
    return befunde


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--zweipunkt", action="store_true",
                        help="Baum gegen Baum (CI: HEAD ist der Merge-Commit des Pull Requests, flacher Checkout)")
    args = parser.parse_args(argv)
    try:
        paare = geaenderte_migrationen(args.base, zweipunkt=args.zweipunkt)
    except subprocess.CalledProcessError as fehler:
        print(f"Abbruch: Vergleich mit {args.base} nicht moeglich ({fehler.stderr.strip()[:200]}).")
        return 2
    befunde = pruefe(paare)
    rot = [b for b in befunde if b.fehler]
    print(f"Migrations-Gate: {len(paare)} neue/geaenderte Migration(en) gegenueber {args.base}.")
    for b in befunde:
        for h in b.hinweise:
            print(f"  hinweis {b.datei}: {h}")
        for f in b.fehler:
            print(f"  FEHLER  {b.datei}: {f}")
    return 1 if rot else 0


if __name__ == "__main__":
    sys.exit(main())
