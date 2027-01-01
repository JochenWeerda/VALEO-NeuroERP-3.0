"""Die Modelle des Inventar-Dienstes passen zum Schema der Backend-Kette (31.12.2026).

Der Dienst hat keine eigene Migrationskette mehr (Nutzerentscheidung 31.12.2026). Vorher legten zwei Ketten
dieselben Tabellen an - der Dienst ``inventory_0001``-``0003``, das Backend wortgleiche Kopien -, und
``test_inventory_service_shape`` hielt sie per AST-Vergleich zusammen; jede Aenderung war doppelt zu schreiben,
und der Dienst legte im Start zusaetzlich per ``create_all`` an, was keine Migration kannte. Jetzt gibt es eine
Quelle, und hier wird geprueft, dass die Modelle des Dienstes zu ihr passen: jede Spalte eines Modells
existiert, und jede Pflichtspalte ohne Vorgabe kennt das Modell.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import sqlalchemy as sa

from test_dienst_mandantenbindung import _lade_inventar

pytestmark = pytest.mark.integration

URL = os.environ.get("TEST_DATABASE_URL", "")
DIENST = Path(__file__).resolve().parents[1] / "services" / "inventory"


def _tabellen():
    return _lade_inventar().models.Base.metadata.sorted_tables


@pytest.fixture(scope="module")
def spalten():
    if not URL.startswith("postgresql"):
        pytest.skip("TEST_DATABASE_URL (Pruefstand) nicht gesetzt")
    engine = sa.create_engine(URL)
    try:
        with engine.connect() as conn:
            zeilen = conn.execute(sa.text(
                "SELECT table_name, column_name, is_nullable = 'YES', column_default IS NOT NULL "
                "FROM information_schema.columns WHERE table_schema = 'public' AND table_name LIKE 'inventory\\_%'"
            )).all()
    finally:
        engine.dispose()
    ergebnis: dict[str, dict[str, tuple[bool, bool]]] = {}
    for tabelle, spalte, nullbar, vorgabe in zeilen:
        ergebnis.setdefault(tabelle, {})[spalte] = (nullbar, vorgabe)
    return ergebnis


@pytest.mark.parametrize("tabelle", [t.name for t in _tabellen()])
def test_modell_passt_zum_migrierten_schema(spalten, tabelle):
    modell = next(t for t in _tabellen() if t.name == tabelle)
    assert tabelle in spalten, f"{tabelle}: legt die Backend-Kette nicht an"
    fehlend = sorted(c.name for c in modell.columns if c.name not in spalten[tabelle])
    assert fehlend == [], f"{tabelle}: Modellspalten ohne Migration {fehlend}"
    unbekannt = sorted(
        name for name, (nullbar, vorgabe) in spalten[tabelle].items()
        if not nullbar and not vorgabe and name not in modell.columns
    )
    assert unbekannt == [], f"{tabelle}: Pflichtspalten, die das Modell nie setzt {unbekannt}"


def test_dienst_legt_kein_schema_an():
    assert not (DIENST / "alembic").exists()
    assert not (DIENST / "alembic.ini").exists()
    quellen = [DIENST / "main.py", DIENST / "docker-entrypoint.sh", *sorted((DIENST / "app").rglob("*.py"))]
    treffer = [str(p.relative_to(DIENST)) for p in quellen
               if any(m in p.read_text(encoding="utf-8") for m in ("create_all(", "alembic "))]
    assert treffer == [], "Schema ausserhalb der Backend-Kette: " + ", ".join(treffer)
