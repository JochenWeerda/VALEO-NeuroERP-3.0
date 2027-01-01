"""Feste Parametersaetze fuer Rechentests ohne Datenbank.

Die geltenden Werte stehen in ``domain_hr.lohn_parameter`` (Startwerte: Migration ``lohn_parameter_tabelle_20270101``);
``tests/test_lohn_parameter_jahre.py`` prueft sie dort. Diese Saetze sind nur Rechengrundlage der Einheitstests.
"""
from __future__ import annotations

from decimal import Decimal as D

from app.services.lohn_service import PayrollParameterSet

_GEMEINSAM = dict(kv_general_rate=D("0.146"), rv_rate=D("0.186"), alv_rate=D("0.026"), pv_rate=D("0.036"),
                  pv_childless_surcharge_employee=D("0.006"), arbeitnehmer_pauschbetrag_year=D("1230.00"),
                  tarif_zone4_bis=D("277825"))

BEISPIEL_2025 = PayrollParameterSet(
    version="TEST-2025", year=2025, bbg_kv_pv_month=D("5512.50"), bbg_rv_alv_month=D("8050.00"),
    kv_additional_rate_avg=D("0.025"), grundfreibetrag_year=D("12096.00"), tarif_zone2_bis=D("17443"),
    tarif_zone2_faktor=D("932.30"), tarif_zone3_bis=D("68480"), tarif_zone3_faktor=D("176.64"),
    tarif_zone3_sockel=D("1015.13"), tarif_zone4_abzug=D("10911.92"), tarif_zone5_abzug=D("19246.67"),
    soli_freigrenze_year=D("19950"), **_GEMEINSAM)

BEISPIEL_2026 = PayrollParameterSet(
    version="TEST-2026", year=2026, bbg_kv_pv_month=D("5812.50"), bbg_rv_alv_month=D("8450.00"),
    kv_additional_rate_avg=D("0.029"), grundfreibetrag_year=D("12348.00"), tarif_zone2_bis=D("17799"),
    tarif_zone2_faktor=D("914.51"), tarif_zone3_bis=D("69878"), tarif_zone3_faktor=D("173.10"),
    tarif_zone3_sockel=D("1034.87"), tarif_zone4_abzug=D("11135.63"), tarif_zone5_abzug=D("19470.38"),
    soli_freigrenze_year=D("20350"), **_GEMEINSAM)
