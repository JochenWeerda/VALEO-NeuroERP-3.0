"""TSE-04: Kommandozeile der DSFinV-K-Vorpruefung - Exit-Codes und normalisierter Bericht (TSE04-CI-02, -03)."""
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from dsfinvk_testdaten import als_dateien, zeilen

pytestmark = pytest.mark.unit
SKRIPT = Path(__file__).resolve().parents[1] / "scripts/dsfinvk_pruefen.py"


def _zip(dateien, ziel):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        for name, inhalt in dateien.items():
            archiv.writestr(name, inhalt)
    ziel.write_bytes(puffer.getvalue())
    return ziel


def _lauf(*argumente):
    return subprocess.run([sys.executable, str(SKRIPT), *map(str, argumente)], capture_output=True, text=True,
                          check=False)


def test_gueltiger_export_endet_mit_0_und_schreibt_den_bericht(tmp_path):
    bericht = tmp_path / "b.json"
    lauf = _lauf(_zip(als_dateien(), tmp_path / "ok.zip"), "--bericht", bericht)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    daten = json.loads(bericht.read_text(encoding="utf-8"))
    assert daten["bestanden"] and daten["referenz"]["version"] == "2.4" and len(daten["export"]["sha256"]) == 64


def test_ci_02_fehlerhafter_export_endet_mit_1(tmp_path):
    daten = zeilen()
    daten["payment.csv"][0]["Z_ZAHLART_BETRAG"] = "50,00"
    lauf = _lauf(_zip(als_dateien(daten), tmp_path / "falsch.zip"))
    assert lauf.returncode == 1
    assert "kassenabschluss" in lauf.stdout and "cashpointclosing.csv" in lauf.stdout


def test_unlesbarer_export_endet_mit_2(tmp_path):
    kaputt = tmp_path / "kaputt.zip"
    kaputt.write_bytes(b"kein Archiv")
    assert _lauf(kaputt).returncode == 2
    assert _lauf(tmp_path / "fehlt.zip").returncode == 2
