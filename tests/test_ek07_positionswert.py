"""EK-07 Positionswert (26.12.2026): Einheit und Waehrung umrechnen, sonst "nicht pruefbar" mit Grund."""
from datetime import date
from decimal import Decimal

import pytest

from app.services.procurement_match_service import ProcurementMatchService

pytestmark = pytest.mark.unit


def _zeile(**ueber):
    zeile = {"bestellposition": 1, "bestellmenge": Decimal("10"), "bestellwert": Decimal("300"),
             "rechnungsmenge": Decimal("10"), "rechnungswert": Decimal("300"), "bestelleinheit": "dt",
             "rechnungseinheit": "dt", "bestellwaehrung": "EUR", "rechnungswaehrung": "EUR",
             "rechnungsdatum": date(2026, 12, 20)}
    return {**zeile, **ueber}


def _dienst():
    return ProcurementMatchService(db=None, tenant_id="t")


def test_gleiche_einheit_und_waehrung_bleibt_wie_bisher():
    wert = _dienst()._positionswert(_zeile())
    assert wert["abweichung"] is False and "umrechnung" not in wert and wert["status"] != "nicht_pruefbar"


def test_tonnen_gegen_dezitonnen_werden_umgerechnet():
    # 1 t zu 30 EUR/dt = 300 EUR: stimmt, nur die Einheit ist eine andere.
    wert = _dienst()._positionswert(_zeile(rechnungsmenge=Decimal("1"), rechnungseinheit="t"))
    assert wert["abweichung"] is False and wert["umrechnung"] == "Menge 1 t = 10 dt"
    teurer = _dienst()._positionswert(_zeile(rechnungsmenge=Decimal("1"), rechnungseinheit="t",
                                             rechnungswert=Decimal("330")))
    assert teurer["abweichung"] is True and float(teurer["abweichung_pct"]) == 10.0


def test_zaehleinheit_gegen_masse_bleibt_nicht_pruefbar_mit_grund():
    wert = _dienst()._positionswert(_zeile(rechnungseinheit="sack"))
    assert wert["status"] == "nicht_pruefbar" and wert["abweichung"] is False
    assert "sack" in wert["grund"] and "dt" in wert["grund"]


def test_ohne_positionsbezug_sagt_der_grund_was_zu_tun_ist():
    wert = _dienst()._positionswert(_zeile(bestellposition=None))
    assert wert["status"] == "nicht_pruefbar" and "Bestellung oder Wareneingang uebernehmen" in wert["grund"]


def test_fremdwaehrung_zum_ezb_kurs(monkeypatch):
    aufrufe = []

    def umrechnen(db, tenant_id, betrag, von, nach, stichtag):
        aufrufe.append((von, nach, stichtag))
        return (Decimal(betrag) / Decimal("1.0500")).quantize(Decimal("0.0001")), "EZB 1 EUR = 1,05 USD"

    monkeypatch.setattr("app.services.waehrungskurse.umrechnen", umrechnen)
    wert = _dienst()._positionswert(_zeile(rechnungswaehrung="USD", rechnungswert=Decimal("315")))
    assert aufrufe == [("USD", "EUR", date(2026, 12, 20))]
    assert wert["abweichung"] is False and "EZB" in wert["umrechnung"]


def test_fremdwaehrung_ohne_kurs_bleibt_nicht_pruefbar(monkeypatch):
    monkeypatch.setattr("app.services.waehrungskurse.umrechnen", lambda *a, **k: None)
    wert = _dienst()._positionswert(_zeile(rechnungswaehrung="USD"))
    assert wert["status"] == "nicht_pruefbar" and "Kein EZB-Kurs USD/EUR" in wert["grund"]
