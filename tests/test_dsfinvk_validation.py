"""TSE-04 E2E: echter DSFinV-K-Export aus der TEST-Umgebung gegen die amtliche Strukturreferenz.

Laeuft nur mit einem echten Export: ``DSFINVK_EXPORT_DATEI`` (ZIP/TAR/Verzeichnis, in der CI aus dem geschuetzten
Workflow ``dsfinvk-validierung``). Ohne Export wird er mit Grund uebersprungen - ein Ueberspringen ist keine Abnahme
(TSE04-CI-01). Den Abruf bei fiskaly DSFINVK DE baut erst die Vertragsklaerung (eigenes, ggf. kostenpflichtiges
Produkt; Zugang nicht automatisch der SIGN-DE-Schluessel).

Bericht und normalisierte Zusammenfassung landen in ``DSFINVK_BERICHT_VERZEICHNIS`` (Artefakt, TSE04-E2E-03).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

EXPORT = os.getenv("DSFINVK_EXPORT_DATEI", "")
ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(not EXPORT, reason="TSE04-CI-01: kein echter DSFinV-K-Export (DSFINVK_EXPORT_DATEI)")


def test_e2e_01_02_echter_export_besteht_die_vorpruefung(tmp_path):
    ablage = Path(os.getenv("DSFINVK_BERICHT_VERZEICHNIS", tmp_path))
    ablage.mkdir(parents=True, exist_ok=True)
    bericht = ablage / "dsfinvk-pruefung.json"
    lauf = subprocess.run([sys.executable, str(ROOT / "scripts/dsfinvk_pruefen.py"), EXPORT, "--bericht", str(bericht)],
                          capture_output=True, text=True, check=False)
    (ablage / "dsfinvk-pruefung.log").write_text(lauf.stdout + lauf.stderr, encoding="utf-8")
    assert lauf.returncode != 2, lauf.stdout + lauf.stderr  # E2E-01: Export vollstaendig geladen
    ergebnis = json.loads(bericht.read_text(encoding="utf-8"))
    assert ergebnis["bestanden"], lauf.stdout  # E2E-02: keine Meldung mit Schwere "fehler"
    assert len(ergebnis["export"]["dateien"]) >= 20
