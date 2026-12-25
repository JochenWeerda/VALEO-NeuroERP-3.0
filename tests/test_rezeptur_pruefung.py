"""Rezeptur produzierbar nur aktiv, gueltig und mit Anteilsumme 100 % (Abnahme PM-01/PM-04, 25.12.2026)."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from app.core.rezeptur_pruefung import hinderungsgruende, summenfehler

pytestmark = pytest.mark.unit


def _rezept(*anteile: float, aktiv: bool = True, ab: date | None = None, bis: date | None = None):
    return SimpleNamespace(
        aktiv=aktiv, gueltig_ab=ab, gueltig_bis=bis,
        komponenten=[SimpleNamespace(anteil=a) for a in anteile],
    )


def test_vollstaendiges_rezept_ist_produzierbar() -> None:
    assert hinderungsgruende(_rezept(0.6, 0.4), date(2026, 12, 25)) == []


def test_summe_ungleich_eins_nennt_die_differenz() -> None:
    (grund,) = hinderungsgruende(_rezept(0.6, 0.3), date(2026, 12, 25))
    assert "90.000 % statt 100 %" in grund and "-10.000" in grund


def test_inaktiv_ungueltig_und_leer_werden_genannt() -> None:
    gruende = hinderungsgruende(_rezept(aktiv=False, ab=date(2027, 1, 1)), date(2026, 12, 25))
    assert gruende == ["Rezept ist nicht aktiv", "Rezept gilt erst ab 2027-01-01", "Rezept hat keine Komponenten"]
    assert hinderungsgruende(_rezept(1.0, bis=date(2026, 12, 1)), date(2026, 12, 25)) == [
        "Rezept galt nur bis 2026-12-01"
    ]


def test_toleranz_fuer_rundung() -> None:
    assert summenfehler([0.3333, 0.3333, 0.3333]) is None
    assert summenfehler([0.333, 0.333, 0.333]) is None
    assert summenfehler([0.33, 0.33, 0.33]) is not None
    assert summenfehler([]) is None
