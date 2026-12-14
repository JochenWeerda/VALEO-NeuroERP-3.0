"""Preisnormierung, Einstand und Kennzahlen (Spec preisbezug-saatguteinheiten-20261210, Abschnitt 1.2/1.3)."""
from decimal import Decimal as D

import pytest

from app.core.agrar_units import ArtikelEinheiten, Gebinde
from app.core.preisbezug import (
    PREISBEZUG_VERSION,
    Herkunft,
    Nebenkosten,
    Preis,
    PreisbezugNichtRechenbar,
    einstandspreis,
    gerundet,
    kennzahlen,
    normiere,
)

pytestmark = pytest.mark.unit


def test_duenger_eur_je_t_auf_eur_je_dt():
    n = normiere(Preis(D("285"), "t"), "dt")
    assert n.ergebnis.betrag == D("28.5") and n.ergebnis.einheit == "dt" and n.faktor == D("0.1")
    assert n.rechenweg == "285 EUR/t x 0,1 t/dt = 28,5 EUR/dt"


def test_preisbezugsmenge_wird_aufgeloest():
    # 1.240 EUR je 1.000 kg (price_unit_quantity 1000) = 124 EUR/dt
    n = normiere(Preis(D("1240"), "kg", D("1000")), "dt")
    assert n.ergebnis.betrag == D("124")
    assert n.rechenweg.startswith("1240 EUR/1000 kg / 1000 x 100 kg/dt")


def test_spec_beispiel_einstand_und_kennzahlen():
    """Spec 1.3: EK 285 EUR/t, Fracht 15 EUR/t -> Einstand 30,00 EUR/dt; VK 33,50 -> RE 3,50, 10,45 %, 11,67 %."""
    einstand = einstandspreis(Preis(D("285"), "t"), "dt",
                              [Nebenkosten("fracht", Herkunft.TATSAECHLICH, preis=Preis(D("15"), "t"))])
    assert gerundet(einstand.preis.betrag) == D("30.00")
    assert einstand.herkunft is Herkunft.TATSAECHLICH

    k = kennzahlen(einstand.preis, Preis(D("33.50"), "dt"))
    assert gerundet(k.rohertrag) == D("3.50")
    assert gerundet(k.spanne_prozent) == D("10.45")
    assert gerundet(k.aufschlag_prozent) == D("11.67")
    # 10 t = 100 dt -> 350 EUR Rohertrag (35 EUR/t)
    assert k.rohertrag_position(D("100")) == D("350.00")


def test_vk_in_anderem_bezug_wird_vor_dem_vergleich_normiert():
    k = kennzahlen(Preis(D("30"), "dt"), Preis(D("335"), "t"))
    assert gerundet(k.vk) == D("33.50") and gerundet(k.rohertrag) == D("3.50")


def test_pauschale_nebenkosten_verteilen_sich_auf_die_menge():
    einstand = einstandspreis(Preis(D("28.50"), "dt"), "dt",
                              [Nebenkosten("fracht", Herkunft.TATSAECHLICH, pauschal=D("120")),
                               Nebenkosten("maut", Herkunft.KALKULATORISCH, preis=Preis(D("0.20"), "dt"))],
                              menge=D("240"))
    assert gerundet(einstand.preis.betrag) == D("29.20")  # 28,50 + 0,50 + 0,20
    assert einstand.herkunft is Herkunft.KALKULATORISCH


def test_pauschale_ohne_menge_wird_nicht_geraten():
    with pytest.raises(PreisbezugNichtRechenbar, match="pauschal"):
        einstandspreis(Preis(D("28.50"), "dt"), "dt", [Nebenkosten("fracht", Herkunft.TATSAECHLICH, pauschal=D("120"))])


def test_zaehleinheit_ohne_gebinde_ist_nicht_rechenbar():
    with pytest.raises(PreisbezugNichtRechenbar, match="kein Faktor"):
        normiere(Preis(D("21"), "sack"), "dt")


def test_sackpreis_ueber_die_gebindeleiter_des_artikels():
    profil = ArtikelEinheiten("kg", gebinde=(Gebinde("sack", D("25")),))
    n = normiere(Preis(D("8.75"), "sack"), "dt", profil)
    assert n.ergebnis.betrag == D("35")  # 8,75 EUR je 25 kg = 35 EUR/dt


def test_eh_saatgut_big_bag_auf_eur_je_eh():
    profil = ArtikelEinheiten("einheit", gebinde=(Gebinde("big_bag", D("11")),))
    n = normiere(Preis(D("1716"), "big_bag"), "eh", profil)
    assert n.ergebnis.betrag == D("156")


def test_abbild_traegt_version_und_rechenweg():
    abbild = einstandspreis(Preis(D("285"), "t"), "dt",
                            [Nebenkosten("fracht", Herkunft.TATSAECHLICH, preis=Preis(D("15"), "t"))]).abbild()
    assert abbild["version"] == PREISBEZUG_VERSION and abbild["einstand"] == "30.0000"
    assert abbild["ek"]["original"] == {"betrag": "285", "einheit": "t", "bezugsmenge": "1"}
    assert abbild["nebenkosten"][0]["rechenweg"] == "15 EUR/t x 0,1 t/dt = 1,5 EUR/dt"


def test_vk_null_liefert_keine_spanne():
    k = kennzahlen(Preis(D("30"), "dt"), Preis(D("0"), "dt"))
    assert k.spanne_prozent is None and k.aufschlag_prozent == D("-100")


def test_nebenkosten_brauchen_genau_eine_angabe():
    with pytest.raises(ValueError):
        Nebenkosten("fracht", Herkunft.TATSAECHLICH)
