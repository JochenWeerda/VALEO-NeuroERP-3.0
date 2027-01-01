"""Lohnvorschau je Parameterjahr: Tarif, Soli, SV-Rechengroessen und Herkunft der Werte.

Bis 01.01.2027 rechnete die Vorschau mit den Tarifzonen 2023 und dem Grundfreibetrag 2025, zog den Grundfreibetrag
doppelt ab, erhob den Soli ab 18,33 EUR Lohnsteuer und kannte kein Jahr 2027.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.services import lohn_service as ls

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("params", [ls.PARAMS_2025, ls.PARAMS_2026], ids=["2025", "2026"])
def test_tarif_ist_an_den_zonengrenzen_stetig(params):
    for grenze in (params.tarif_zone2_bis, params.tarif_zone3_bis, params.tarif_zone4_bis):
        davor = ls._einkommensteuer_jahr(grenze, params)
        danach = ls._einkommensteuer_jahr(grenze + 1, params)
        assert Decimal("0") <= danach - davor <= Decimal("1"), (params.year, grenze)


def test_grundfreibetrag_2026_ist_steuerfrei_und_nur_einmal_abgezogen():
    p = ls.PARAMS_2026
    assert p.grundfreibetrag_year == Decimal("12348.00")
    assert ls._einkommensteuer_jahr(p.grundfreibetrag_year, p) == 0
    assert ls._einkommensteuer_jahr(p.grundfreibetrag_year + 100, p) > 0
    # 4.000 EUR SK I: Lohnsteuer nach Tarif 2026 (Naeherung), nicht mehr durch doppelten Grundfreibetrag halbiert
    r = ls.berechne_netto(4000, 1, hat_kinder=True, kirchensteuersatz=0, zusatzbeitrag_kv=0.029, year=2026)
    assert Decimal("450") < r.lohnsteuer < Decimal("600")


def test_steuerklasse_drei_splittet_und_fuenf_ohne_grundfreibetrag():
    sk1, sk3, sk5 = (ls.berechne_netto(4000, sk, hat_kinder=True, kirchensteuersatz=0, year=2026) for sk in (1, 3, 5))
    assert sk3.lohnsteuer < sk1.lohnsteuer < sk5.lohnsteuer


def test_soli_erst_ueber_der_freigrenze_und_gemildert():
    p = ls.PARAMS_2026
    frei = p.soli_freigrenze_year / 12
    assert ls._solidarity_surcharge(Decimal("500.00"), p) == 0
    assert ls._solidarity_surcharge(frei, p) == 0
    knapp = ls._solidarity_surcharge(frei + 10, p)
    assert knapp == ls._money(Decimal("10") * Decimal("0.119"))
    assert ls._solidarity_surcharge(Decimal("10000"), p) == ls._money(Decimal("10000") * Decimal("0.055"))


def test_2027_sv_rechengroessen_aus_der_verordnung():
    p = ls.get_parameter_set(2027)
    assert (p.bbg_kv_pv_month, p.bbg_rv_alv_month, p.bbg_knappschaft_month) == (
        Decimal("6375.00"), Decimal("8850.00"), Decimal("10900.00"))
    assert p.bezugsgroesse_month == Decimal("4130.00")
    assert (p.jaeg_year, p.jaeg_6_7_year, p.jaeg_6_8_year) == (Decimal("84150"), Decimal("72900"), Decimal("80550"))
    assert p.status_je_block() == {"sozialversicherung": "enacted", "lohnsteuer": "transitional",
                                   "beitragssaetze": "unverified"}


def test_2027_lohnsteuer_im_uebergang_nach_tarif_2026_mit_korrekturhinweis():
    r26 = ls.berechne_netto(4000, 1, kirchensteuersatz=0, zusatzbeitrag_kv=0.029, year=2026)
    r27 = ls.berechne_netto(4000, 1, kirchensteuersatz=0, zusatzbeitrag_kv=0.029, year=2027)
    assert r27.parameter_version == "DE-PAYROLL-2027-PREVIEW-1"
    assert "LOHNSTEUER_UEBERGANG_KORREKTUR_41C" in r27.external_gates
    assert "BEITRAGSSAETZE_PRUEFEN" in r27.external_gates
    assert r27.as_dict()["parameter_status"]["lohnsteuer"] == "transitional"
    # unterhalb beider Beitragsbemessungsgrenzen: gleiche SV, gleicher Tarif
    assert r27.lohnsteuer == r26.lohnsteuer


def test_entwurf_nur_als_gewaehltes_szenario_und_nie_im_abschluss():
    entwurf = ls.berechne_netto(4000, 1, kirchensteuersatz=0, year=2027, szenario=ls.SZENARIO_ENTWURF)
    verbindlich = ls.berechne_netto(4000, 1, kirchensteuersatz=0, year=2027)
    assert entwurf.parameter_version == "DE-PAYROLL-2027-ENTWURF-1"
    assert "ENTWURF_NICHT_ABRECHENBAR" in entwurf.external_gates
    assert entwurf.lohnsteuer < verbindlich.lohnsteuer
    with pytest.raises(ValueError):
        ls.get_parameter_set(2026, ls.SZENARIO_ENTWURF)
    with pytest.raises(ValueError):
        ls.get_parameter_set(2027, "geraten")
    abschluss = ls.build_payroll_closeout("2027-01", [ls.PayrollEmployeeInput(
        employee_ref="E1", gross=Decimal("4000"), tax_class=1)])
    assert abschluss.parameter_version == "DE-PAYROLL-2027-PREVIEW-1"
    assert "LOHNSTEUER_UEBERGANG_KORREKTUR_41C" in abschluss.as_dict()["externalGates"]


def test_vorgabejahr_ist_das_neueste_parameterjahr():
    assert ls.NEUESTES_PARAMETERJAHR == 2027
    assert ls.berechne_netto(3000, 1).parameter_version == "DE-PAYROLL-2027-PREVIEW-1"
