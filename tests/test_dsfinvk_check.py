"""TSE-04: zweite Pruefstrecke ``tools/dsfinvk_check`` und Vorpruefung des ERP gegen dieselben Golden Fixtures.

Jede Fixture traegt ihr erwartetes Ergebnis (``erwartet.json``, von Hand im Generator). Beide Pruefstrecken muessen es
treffen; wo sie sich bewusst unterscheiden, steht das als ``hinweis`` in der Fixture.
"""
import ast
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from app.services.fiscalization.dsfinvk_vorpruefung import lies_export, pruefe

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[1]
WERKZEUG = ROOT / "tools/dsfinvk_check/dsfinvk_check.py"
FIXTURES = ROOT / "tests/fixtures/dsfinvk"
AMTLICH = FIXTURES / "amtlich/index.xml"
FAELLE = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir() and p.name != "amtlich")


def _check(*argumente):
    lauf = subprocess.run([sys.executable, str(WERKZEUG), *map(str, argumente)], capture_output=True, text=True,
                          check=False)
    return lauf.returncode, json.loads(lauf.stdout)


def test_alle_faelle_aus_dem_auftrag_sind_als_fixture_vorhanden():
    assert set(FAELLE) == {"gueltig", "fehlende_datei", "falsche_kopfzeile", "falsche_spaltenanzahl",
                           "unbekannte_zahlart", "falscher_ust_bezug", "unaufgeloeste_tse", "fehlerhafte_summe",
                           "fehlender_kassenabschluss", "inkonsistente_index"}


def test_fixtures_sind_aktuell():
    lauf = subprocess.run([sys.executable, str(FIXTURES / "erzeuge.py"), "--check"], capture_output=True, text=True,
                          check=False)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr


@pytest.mark.parametrize("fall", FAELLE)
def test_dsfinvk_check_trifft_die_erwartung(fall):
    erwartet = json.loads((FIXTURES / fall / "erwartet.json").read_text(encoding="utf-8"))["dsfinvk_check"]
    code, ausgabe = _check("validate", FIXTURES / fall, "--index", AMTLICH)
    assert code == (0 if erwartet["valid"] else 1)
    assert ausgabe["valid"] is erwartet["valid"]
    assert sorted({fehler["code"] for fehler in ausgabe["errors"]}) == erwartet["codes"]


@pytest.mark.parametrize("fall", FAELLE)
def test_vorpruefung_trifft_die_erwartung(fall):
    erwartet = json.loads((FIXTURES / fall / "erwartet.json").read_text(encoding="utf-8"))["vorpruefung"]
    ergebnis = pruefe(lies_export(FIXTURES / fall))
    assert ergebnis.bestanden is erwartet["bestanden"]
    assert sorted({m.klasse for m in ergebnis.meldungen}) == erwartet["klassen"]


def test_ausgabe_hat_die_vereinbarte_form():
    code, ausgabe = _check("validate", FIXTURES / "fehlerhafte_summe", "--index", AMTLICH)
    assert code == 1
    assert set(ausgabe) == {"tool", "valid", "version", "files", "errors", "warnings"}
    assert ausgabe["version"] == "2.4" and ausgabe["files"] == 20
    assert all(set(fehler) == {"code", "file", "line", "column", "message"} for fehler in ausgabe["errors"])


def test_zip_variante_und_wiederholung_liefern_dasselbe(tmp_path):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        for datei in sorted((FIXTURES / "fehlerhafte_summe").iterdir()):
            archiv.writestr(f"export/{datei.name}", datei.read_bytes())
    archiv_pfad = tmp_path / "export.zip"
    archiv_pfad.write_bytes(puffer.getvalue())
    verzeichnis = _check("validate", FIXTURES / "fehlerhafte_summe", "--index", AMTLICH)
    als_zip = _check("validate", archiv_pfad, "--index", AMTLICH)
    assert verzeichnis == als_zip == _check("validate", archiv_pfad, "--index", AMTLICH)


def test_read_index_und_list_files():
    code, index = _check("read-index", FIXTURES / "gueltig")
    assert code == 0 and len(index["tables"]) == 20
    assert index["tables"][0]["file"] == "cashpointclosing.csv"
    code, dateien = _check("list-files", FIXTURES / "gueltig")
    assert code == 0 and {"index.xml", "gdpdu-01-09-2004.dtd", "transactions.csv"} <= set(dateien["files"])


def test_fremde_amtliche_index_und_unlesbarer_export_enden_mit_2(tmp_path):
    falsch = tmp_path / "index.xml"
    falsch.write_bytes(AMTLICH.read_bytes().replace(b"BON_NOTIZ", b"BON_NOTIX", 1))
    code, ausgabe = _check("validate", FIXTURES / "gueltig", "--index", falsch)
    assert code == 2 and "Pruefsumme" in ausgabe["error"]
    kaputt = tmp_path / "kaputt.zip"
    kaputt.write_bytes(b"PK\x03\x04kaputt")
    assert _check("validate", kaputt, "--index", AMTLICH)[0] == 2
    assert _check("validate", FIXTURES / "gueltig")[0] == 2  # ohne amtliche Beschreibung keine Pruefung


def test_werkzeug_ist_unabhaengig_vom_erp():
    """Zweite Pruefstrecke: nur Standardbibliothek, kein Import aus app/ und nicht die abgeleitete referenz.json."""
    quelle = WERKZEUG.read_text(encoding="utf-8")
    module = {name.name.split(".")[0] for knoten in ast.walk(ast.parse(quelle))
              if isinstance(knoten, (ast.Import, ast.ImportFrom))
              for name in (knoten.names if isinstance(knoten, ast.Import) else [ast.alias(knoten.module or "")])}
    assert module <= set(sys.stdlib_module_names) | {"__future__"}
    assert "referenz.json" not in quelle and "app." not in quelle
