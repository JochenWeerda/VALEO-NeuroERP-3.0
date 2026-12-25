"""Frueher Platzhalter-Listen zeigen Felder, die ihr Endpunkt wirklich liefert (Fahrplan M4).

``app/core/listen_spalten_aus_antwort.py`` ersetzt Kennung/Name/Status/Datum durch Spalten der deklarierten Zeile.
Der Test haelt beides fest: jede Spalte steht in der Zeile des Endpunkts, und die Maske zaehlt in der
Domaenenabnahme nicht mehr als Platzhalter.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.core.listen_spalten_aus_antwort import SPALTEN_AUS_ANTWORT

pytestmark = pytest.mark.unit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture(scope="module")
def umgebung():
    import app.main  # noqa: F401
    from app.core.stamm_object_page_parent import ensure_stamm_screen_registry

    ensure_stamm_screen_registry()
    import check_field_contracts as vertrag
    import mask_studio_inventory as inventar

    return vertrag, vertrag._spec(), inventar._definitions()


@pytest.mark.parametrize("screen_id", sorted(SPALTEN_AUS_ANTWORT))
def test_spalten_stehen_in_der_zeile_des_endpunkts(umgebung, screen_id: str) -> None:
    vertrag, spec, definitionen = umgebung
    definition = definitionen[screen_id]
    (tabelle,) = [t for t in definition["tables"] if t.get("columns")][:1]
    quelle = next(q for q in definition["dataSources"] if q.get("key") == tabelle.get("dataSourceKey"))
    zeile = vertrag._zeilenform(spec, vertrag._operation(spec, quelle["endpoint"].split("?")[0]))
    assert zeile, f"{screen_id}: Endpunkt {quelle['endpoint']} ohne deklarierte Zeile"
    spalten = [spalte["key"] for spalte in tabelle["columns"]]
    assert spalten == [feld for feld, _, _ in SPALTEN_AUS_ANTWORT[screen_id]]
    assert set(spalten) <= zeile, f"{screen_id}: {sorted(set(spalten) - zeile)} nicht in der Antwort"


@pytest.mark.parametrize("screen_id", sorted(SPALTEN_AUS_ANTWORT))
def test_maske_ist_keine_platzhalterliste_mehr(umgebung, screen_id: str) -> None:
    import domaenen_abnahme

    _, _, definitionen = umgebung
    assert not domaenen_abnahme.ist_platzhalter(definitionen[screen_id])
