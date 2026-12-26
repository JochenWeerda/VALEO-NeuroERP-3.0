"""Rueckforderung an den Lieferanten aus dem 3-Wege-Abgleich (EK-07, 26.12.2026) - reine Logik, ohne DB.

Ersetzt die ERS-Gutschrift aus dem Abgleich: sie addierte Ueberlieferung (Lieferant bekommt Geld) und
Rechnungsueberzahlung (Lieferant schuldet Geld). Belegweg und Prüfstand: tests/test_drei_wege_abgleich_docflow.py.
"""

from __future__ import annotations

import pytest

from app.services.procurement_match_service import rueckforderung_berechnen

pytestmark = pytest.mark.unit


def _zeile(**werte):
    basis = {"bestellposition": 1, "status": "abgeglichen", "abweichung": False, "rechnung": "PI-1",
             "rechnung_id": "r1", "rechnungsposition": 1, "rechnungsposition_id": "i1", "rechnungsmenge": 10,
             "rechnungseinheit": "dt", "rechnungspreis": 30, "rechnungspreiseinheit": 1, "rechnungsrabatt": 0,
             "bestelleinheit": "dt", "bestellpreis": 30, "bestellpreiseinheit": 1}
    return {**basis, **werte}


def test_ueberlieferung_ist_keine_rueckforderung():
    # 22 t erhalten, 22 t berechnet: die Mehrmenge kam und wird bezahlt.
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 22, "status": "ueberliefert"}],
                                        [_zeile(rechnungsmenge=22)])
    assert (ergebnis["berechtigt"], ergebnis["betrag_netto"], ergebnis["positionen"]) == (False, 0.0, [])


def test_mehr_berechnet_als_erhalten():
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}], [_zeile(rechnungsmenge=8)])
    (zeile,) = ergebnis["positionen"]
    assert (zeile["art"], zeile["menge"], zeile["preis"], ergebnis["betrag_netto"]) == ("menge", 2.0, 30.0, 60.0)
    assert zeile["text"] == "2 dt mehr berechnet als erhalten"


def test_erhaltene_menge_wird_ueber_mehrere_rechnungen_verteilt():
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 10}], [
        _zeile(rechnungsmenge=6), _zeile(rechnung="PI-2", rechnung_id="r2", rechnungsposition_id="i2",
                                         rechnungsmenge=6)])
    (zeile,) = ergebnis["positionen"]
    assert (zeile["rechnung"], zeile["menge"], ergebnis["betrag_netto"]) == ("PI-2", 2.0, 60.0)


def test_preisdifferenz_nur_ausserhalb_der_toleranz():
    innerhalb = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}],
                                         [_zeile(rechnungsmenge=6, rechnungspreis=30.1)])
    assert innerhalb["berechtigt"] is False
    ausserhalb = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}],
                                          [_zeile(rechnungsmenge=6, rechnungspreis=33, abweichung=True)])
    (zeile,) = ausserhalb["positionen"]
    assert (zeile["art"], zeile["menge"], zeile["preis"], ausserhalb["betrag_netto"]) == ("preis", 6.0, 3.0, 18.0)
    # Billiger als bestellt ist keine Forderung an den Lieferanten.
    billiger = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}],
                                        [_zeile(rechnungsmenge=6, rechnungspreis=27, abweichung=True)])
    assert billiger["berechtigt"] is False


def test_rabatt_und_preiseinheit_wie_die_rechnungsposition():
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}], [_zeile(
        rechnungsmenge=8, rechnungspreis=300, rechnungspreiseinheit=10, bestellpreis=300, bestellpreiseinheit=10,
        rechnungsrabatt=10)])
    assert ergebnis["betrag_netto"] == 54.0  # 2 dt * 300/10 EUR, 10 % Rabatt


@pytest.mark.parametrize("abweichend", [{"rechnungseinheit": "t"}, {"rechnungswaehrung": "USD"},
                                        {"rechnungspreiseinheit": 10}])
def test_abweichende_grundlage_nur_als_hinweis(abweichend):
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}], [_zeile(rechnungsmenge=8, **abweichend)])
    assert ergebnis["berechtigt"] is False
    assert ergebnis["hinweise"] and "selbst erfassen" in ergebnis["hinweise"][0]


def test_menge_und_preis_zugleich_nur_als_hinweis():
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 6}],
                                        [_zeile(rechnungsmenge=8, rechnungspreis=33, abweichung=True)])
    assert (ergebnis["berechtigt"], len(ergebnis["hinweise"])) == (False, 1)


def test_nicht_pruefbare_oder_bezuglose_position_zaehlt_nicht():
    ergebnis = rueckforderung_berechnen([{"pos_nr": 1, "geliefert": 0}], [
        _zeile(status="nicht_pruefbar"), _zeile(bestellposition=None)])
    assert (ergebnis["berechtigt"], ergebnis["hinweise"]) == (False, [])
