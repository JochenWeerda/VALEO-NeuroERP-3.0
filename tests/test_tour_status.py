"""Stopp- und Tourstatus (Abnahme LO-04, 25.12.2026): Wertebereich, Uebergaenge, Tour zieht aus den Stopps nach."""
from __future__ import annotations

import pytest

from app.core import tour_status as ts

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("alt, neu, ziel", [
    ("GEPLANT", "ANGEFAHREN", "ANGEFAHREN"),
    ("ANGEFAHREN", "abgeliefert", "ABGELIEFERT"),
    ("ANGEFAHREN", "GELIEFERT", "ABGELIEFERT"),  # Altwert des Kettenspecs
    ("PROBLEM", "ANGEFAHREN", "ANGEFAHREN"),
    (None, "ANGEFAHREN", "ANGEFAHREN"),
    ("ABGELIEFERT", "ABGELIEFERT", "ABGELIEFERT"),  # gleich bleibt erlaubt
])
def test_erlaubte_wechsel(alt, neu, ziel) -> None:
    assert ts.pruefe_stoppwechsel(alt, neu) == ziel


@pytest.mark.parametrize("alt, neu", [("ABGELIEFERT", "GEPLANT"), ("STORNIERT", "ANGEFAHREN"), ("GELIEFERT", "PROBLEM")])
def test_endzustaende_wechseln_nicht(alt, neu) -> None:
    with pytest.raises(ts.StoppWechselVerboten):
        ts.pruefe_stoppwechsel(alt, neu)


@pytest.mark.parametrize("neu", ["UNTERWEGS", "irgendwas", "", "STORNIERT"])
def test_unbekannt_oder_storno_per_patch_abgewiesen(neu) -> None:
    with pytest.raises(ts.StoppStatusUngueltig):
        ts.pruefe_stoppwechsel("GEPLANT", neu)


@pytest.mark.parametrize("tour, stopps, ziel", [
    ("GEPLANT", ["GEPLANT", "GEPLANT"], None),
    ("GEPLANT", ["ANGEFAHREN", "GEPLANT"], "UNTERWEGS"),
    ("UNTERWEGS", ["ABGELIEFERT", "STORNIERT", "GELIEFERT"], "ABGESCHLOSSEN"),
    ("GEPLANT", ["ABGELIEFERT"], "ABGESCHLOSSEN"),
    ("UNTERWEGS", ["ABGELIEFERT", "PROBLEM"], None),
    ("STORNIERT", ["ABGELIEFERT"], None),
    ("ABGESCHLOSSEN", ["ABGELIEFERT"], None),
    ("GEPLANT", ["STORNIERT"], None),
])
def test_tour_zieht_aus_den_stopps_nach(tour, stopps, ziel) -> None:
    assert ts.tourstatus_aus_stopps(tour, stopps) == ziel
