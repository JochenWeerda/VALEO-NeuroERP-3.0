#!/usr/bin/env python3
"""Schema-Drift-Gate: Regeln des rein migrierten Schemas als versionierter Schnappschuss.

``docs/admin/table-catalog.json`` haelt Tabellen und Spalten fest. Was dort fehlt, sind die **Regeln**: Primaer-
schluessel, Eindeutigkeiten, Fremdschluessel, CHECK-Bedingungen und Indizes. Gerade sie gingen in der gewachsenen
Entwicklungsdatenbank verloren (Befund 06.12.2026: 12 fehlende Eindeutigkeiten, 40 fehlende Fremdschluessel), und eine
Migration, die eine Regel entfernt oder abschwaecht, war im Pull Request bisher nicht als solche zu sehen.

Dieses Skript liest die Regeln aus einer **nur migrierten** Datenbank (CI: nach ``scripts/init_db.py
--nur-migrationen``; lokal: ``valeo_probe`` auf dem Kopf) und schreibt ``docs/admin/schema-constraints.json``.
``--check`` vergleicht und nennt die Unterschiede - jede Aenderung an Regeln erscheint damit im Diff.

Gegen eine gewachsene Datenbank vergleicht ``--gegen URL`` (Drift-Bericht, kein Gate): was dort fehlt oder anders ist.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
ZIEL = WURZEL / "docs" / "admin" / "schema-constraints.json"
AUSGESCHLOSSEN = ("pg_catalog", "information_schema", "pg_toast", "governance")
ART = {"p": "primaerschluessel", "u": "eindeutig", "f": "fremdschluessel", "c": "check", "x": "ausschluss"}

_REGELN = """
SELECT n.nspname AS schema, c.relname AS tabelle, con.conname AS name, con.contype AS art,
       pg_get_constraintdef(con.oid) AS definition
FROM pg_constraint con
JOIN pg_class c ON c.oid = con.conrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname <> ALL(:aus) AND n.nspname NOT LIKE 'pg_temp%' AND con.contype IN ('p', 'u', 'f', 'c', 'x')
"""
_INDIZES = """
SELECT schemaname AS schema, tablename AS tabelle, indexname AS name, indexdef AS definition
FROM pg_indexes WHERE schemaname <> ALL(:aus) AND schemaname NOT LIKE 'pg_temp%'
"""


def lesen(url: str) -> dict:
    from sqlalchemy import create_engine, text

    with create_engine(url).connect() as c:
        regeln = c.execute(text(_REGELN), {"aus": list(AUSGESCHLOSSEN)}).mappings().all()
        indizes = c.execute(text(_INDIZES), {"aus": list(AUSGESCHLOSSEN)}).mappings().all()
    tabellen: dict[str, dict[str, list]] = {}
    for r in regeln:
        eintrag = tabellen.setdefault(f"{r['schema']}.{r['tabelle']}", {"regeln": [], "indizes": []})
        eintrag["regeln"].append([ART[r["art"]], r["name"], r["definition"]])
    for i in indizes:
        eintrag = tabellen.setdefault(f"{i['schema']}.{i['tabelle']}", {"regeln": [], "indizes": []})
        eintrag["indizes"].append([i["name"], i["definition"]])
    for eintrag in tabellen.values():
        eintrag["regeln"].sort()
        eintrag["indizes"].sort()
    return {"_hinweis": "Generiert von scripts/generate_schema_constraints.py aus dem rein migrierten Schema; nicht "
                        "von Hand aendern.",
            "tabellen": dict(sorted(tabellen.items()))}


def unterschiede(alt: dict, neu: dict) -> list[str]:
    """Zeilen 'fehlt/neu/anders' je Tabelle und Regel - leer, wenn gleich."""
    aus = []
    a, n = alt.get("tabellen", {}), neu.get("tabellen", {})
    for tabelle in sorted(set(a) | set(n)):
        ra = {tuple(x[:2]): x[2] for x in a.get(tabelle, {}).get("regeln", [])}
        rn = {tuple(x[:2]): x[2] for x in n.get(tabelle, {}).get("regeln", [])}
        ia = {x[0]: x[1] for x in a.get(tabelle, {}).get("indizes", [])}
        ina = {x[0]: x[1] for x in n.get(tabelle, {}).get("indizes", [])}
        for schluessel in sorted(set(ra) | set(rn)):
            if schluessel not in rn:
                aus.append(f"weg   {tabelle}: {schluessel[0]} {schluessel[1]} ({ra[schluessel][:100]})")
            elif schluessel not in ra:
                aus.append(f"neu   {tabelle}: {schluessel[0]} {schluessel[1]} ({rn[schluessel][:100]})")
            elif ra[schluessel] != rn[schluessel]:
                aus.append(f"anders {tabelle}: {schluessel[0]} {schluessel[1]}: {ra[schluessel][:80]} -> "
                           f"{rn[schluessel][:80]}")
        for name in sorted(set(ia) | set(ina)):
            if name not in ina:
                aus.append(f"weg   {tabelle}: index {name}")
            elif name not in ia:
                aus.append(f"neu   {tabelle}: index {name}")
            elif ia[name] != ina[name]:
                aus.append(f"anders {tabelle}: index {name}")
    return aus


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--gegen", metavar="URL", help="gewachsene Datenbank gegen den Schnappschuss vergleichen")
    parser.add_argument("--url", default=os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL"))
    args = parser.parse_args(argv)
    if args.gegen:
        gespeichert = json.loads(ZIEL.read_text(encoding="utf-8"))
        befunde = [z for z in unterschiede(gespeichert, lesen(args.gegen)) if not z.startswith("neu ")]
        print(f"Drift-Bericht: {len(befunde)} Regeln fehlen oder weichen ab (zusaetzliche Regeln nicht gezaehlt).")
        for z in befunde[:200]:
            print("  " + z)
        return 0
    if not args.url:
        print("Abbruch: DATABASE_URL oder --url fehlt.")
        return 2
    neu = lesen(args.url)
    if args.check:
        alt = json.loads(ZIEL.read_text(encoding="utf-8")) if ZIEL.exists() else {}
        diff = unterschiede(alt, neu)
        if diff:
            print(f"DRIFT: {len(diff)} Regeln weichen vom Schnappschuss ab. "
                  "'python scripts/generate_schema_constraints.py' auf dem Pruefstand ausfuehren und den Diff pruefen:")
            for z in diff[:60]:
                print("  " + z)
            return 1
        print(f"OK: Schema-Regeln aktuell ({len(neu['tabellen'])} Tabellen).")
        return 0
    ZIEL.write_text(json.dumps(neu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Geschrieben: {ZIEL.relative_to(WURZEL)} ({len(neu['tabellen'])} Tabellen).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
