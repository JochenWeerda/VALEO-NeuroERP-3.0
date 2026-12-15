#!/usr/bin/env python3
"""Vorabpruefung der Coverage-Berichte fuer Sonar (CI-Haertung 04.12.2026, PR #281).

Sonar meldete "Cannot resolve the file path 'agrar/__init__.py' ... ambiguity" und "Could not resolve 24 file paths in
lcov.info". Diese Pruefung macht solche Befunde vor dem Scan sichtbar und unterscheidet:

- **fehlend** - ein Bericht nennt eine Datei, die es nicht gibt: Messung zeigt ins Leere -> Fehler.
- **mehrdeutig** (Python) - ``coverage.xml`` schreibt Pfade relativ zu jeder ``--cov``-Quelle (app, modules,
  services); gibt es denselben relativen Pfad unter mehreren Quellen, kann Sonar ihn nicht zuordnen. Erlaubt sind nur
  die in ``config/sonar_coverage_mehrdeutig.json`` begruendeten Faelle; jeder neue ist ein Fehler.
- **ausgeschlossen** (Frontend) - Dateien, die Sonar ueber ``sonar.exclusions`` bewusst nicht analysiert
  (z. B. ``src/components/ui/*.tsx``): gezaehlt, kein Fehler.

Aufruf: python scripts/sonar_coverage_preflight.py coverage.xml packages/frontend-web/coverage/lcov.info
"""
from __future__ import annotations

import fnmatch
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
ERLAUBT = WURZEL / "config" / "sonar_coverage_mehrdeutig.json"
FRONTEND = "packages/frontend-web"


def _sonar_ausschluesse(wurzel: Path) -> list[str]:
    text = (wurzel / "sonar-project.properties").read_text(encoding="utf-8")
    zeilen, sammeln, wert = text.splitlines(), False, ""
    for zeile in zeilen:
        if zeile.startswith("sonar.exclusions="):
            sammeln, wert = True, zeile.split("=", 1)[1]
        elif sammeln:
            wert += zeile.strip()
        if sammeln and not zeile.rstrip().endswith("\\"):
            break
    return [m.strip().rstrip("\\").strip() for m in wert.replace("\\", ",").split(",") if m.strip()]


def python_befunde(coverage_xml: Path, wurzel: Path) -> tuple[list[str], list[str]]:
    """(fehlend, mehrdeutig) fuer coverage.xml."""
    baum = ET.parse(coverage_xml).getroot()
    quellen = [Path(q.text).name if q.text else "" for q in baum.iter("source")]
    quellen = [q for q in quellen if (wurzel / q).is_dir()] or ["app", "modules", "services"]
    fehlend, mehrdeutig = [], []
    for name in sorted({k.attrib.get("filename", "") for k in baum.iter("class")}):
        treffer = [q for q in quellen if (wurzel / q / name).is_file()]
        if not treffer and not (wurzel / name).is_file():
            fehlend.append(name)
        elif len(treffer) > 1:
            mehrdeutig.append(name)
    return fehlend, mehrdeutig


def frontend_befunde(lcov: Path, wurzel: Path) -> tuple[list[str], list[str]]:
    """(fehlend, ausgeschlossen) fuer lcov.info (Pfade relativ zu packages/frontend-web)."""
    muster = _sonar_ausschluesse(wurzel)
    fehlend, ausgeschlossen = [], []
    for zeile in lcov.read_text(encoding="utf-8").splitlines():
        if not zeile.startswith("SF:"):
            continue
        roh = zeile[3:].strip().replace("\\", "/")
        if FRONTEND + "/" in roh:  # absolut oder relativ zur Repo-Wurzel
            pfad = FRONTEND + "/" + roh.split(FRONTEND + "/", 1)[1]
        else:  # relativ zu packages/frontend-web (vitest im Paketordner)
            pfad = f"{FRONTEND}/{roh.lstrip('./')}"
        if not (wurzel / pfad).is_file():
            fehlend.append(pfad)
        elif any(fnmatch.fnmatch(pfad, m) for m in muster):
            ausgeschlossen.append(pfad)
    return fehlend, ausgeschlossen


def pruefe(coverage_xml: Path, lcov: Path, wurzel: Path = WURZEL) -> tuple[list[str], dict[str, int]]:
    """(Fehler, Zahlen). Leere Fehlerliste = Berichte passen zum Analysebereich."""
    erlaubt = set(json.loads(ERLAUBT.read_text(encoding="utf-8")).get("pfade", {})) if ERLAUBT.exists() else set()
    py_fehlend, mehrdeutig = python_befunde(coverage_xml, wurzel)
    fe_fehlend, ausgeschlossen = frontend_befunde(lcov, wurzel)
    neu_mehrdeutig = sorted(set(mehrdeutig) - erlaubt)
    fehler = ([f"coverage.xml nennt fehlende Datei: {p}" for p in py_fehlend]
              + [f"coverage.xml mehrdeutig (nicht begruendet in {ERLAUBT.name}): {p}" for p in neu_mehrdeutig]
              + [f"lcov.info nennt fehlende Datei: {p}" for p in fe_fehlend])
    return fehler, {"python_mehrdeutig": len(mehrdeutig), "frontend_ausgeschlossen": len(ausgeschlossen)}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    fehler, zahlen = pruefe(Path(argv[1]), Path(argv[2]))
    print(f"Coverage-Vorabpruefung: {zahlen['python_mehrdeutig']} mehrdeutige Python-Pfade (begruendet), "
          f"{zahlen['frontend_ausgeschlossen']} bewusst ausgeschlossene Frontend-Dateien.")
    for f in fehler:
        print(f"::error::{f}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
