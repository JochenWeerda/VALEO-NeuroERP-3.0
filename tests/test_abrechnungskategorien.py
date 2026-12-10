"""Generisches Mengen-/Qualitaetsabrechnungsmodell A-D (Nutzerentscheidung 08.12.2026)."""
from decimal import Decimal

import pytest

from app.core.abrechnungskategorien import Behandlung, Kategorie, lagerwirksam, pruefe

pytestmark = pytest.mark.unit


def test_nur_physische_bewegung_ist_lagerwirksam():
    assert lagerwirksam(Kategorie.PHYSISCH)
    assert not any(lagerwirksam(k) for k in (Kategorie.ABRECHNUNGSMENGE, Kategorie.PREISKORREKTUR,
                                              Kategorie.DIENSTLEISTUNG))


@pytest.mark.parametrize(("kategorie", "behandlung"), [
    ("B", "dienstleistung"), ("C", "menge"), ("D", "anschaffungspreiskorrektur"), ("A", "erloesschmaelerung")])
def test_behandlung_passt_zur_kategorie(kategorie, behandlung):
    with pytest.raises(ValueError, match="nicht zulaessig"):
        pruefe(kategorie, behandlung)
    pruefe(Kategorie.DIENSTLEISTUNG, Behandlung.ANSCHAFFUNGSNEBENKOSTEN)  # Eingangsfracht aktivierungsfaehig


def test_ernteabrechnung_traegt_kategorie_und_behandlung_je_position():
    from modules.agrar.services import harvest_calculator as calculator

    ergebnis = calculator.calculate_harvest_settlement(calculator.HarvestCalculationInput(
        delivered_quantity_kg=Decimal("30000"), impurities_pct=Decimal("2.5"), windage_pct=Decimal("0.5"),
        impurities_free_pct=Decimal("2"), unit_price_eur_per_ton=Decimal("220"),
        freight_costs=Decimal("150"), weighing_fees=Decimal("12")), vat_rate_percent=Decimal("0"))
    je_text = {p.description.split(" ")[0]: (p.kategorie, p.behandlung) for p in ergebnis.positions}
    assert je_text["Angelieferte"] == ("A", "menge")
    assert je_text["Besatz"] == ("B", "menge") and je_text["Nettogewicht"] == ("B", "menge")
    # Dem Landwirt abgezogen = Leistung an ihn (10.12.2026), nicht Anschaffungsnebenkosten.
    assert je_text["Frachtkosten"] == ("D", "dienstleistung")
    assert je_text["Wiegegebühren"] == ("D", "dienstleistung")
    assert je_text["Gutschriftsbetrag"] == (None, None)  # Summe, keine Kategorie
    # Abzuege sind rechnerisch: nur die angelieferte Menge ist lagerwirksam
    lagerwirksame = [p.description for p in ergebnis.positions if p.kategorie and lagerwirksam(p.kategorie)]
    assert lagerwirksame == ["Angelieferte Menge"]
