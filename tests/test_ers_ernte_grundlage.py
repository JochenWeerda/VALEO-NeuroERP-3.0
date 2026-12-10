"""ERS-Grundlage ohne Datenbank: Fehlerwege, bevor die Erntefreigabe etwas schreibt (10.12.2026)."""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.exceptions import ConflictError, ValidationFailedError
from app.services import ers_ernte

D = Decimal


class _Stamm:
    """Fake-Session: liefert Leistungsartikel als (Standardrolle, Nummer, Verkaufs-Steuerschluessel)."""

    def __init__(self, zeilen):
        self.zeilen = zeilen

    def execute(self, *_args, **_kwargs):
        return SimpleNamespace(all=lambda: self.zeilen)


def _pos(nr, beschreibung, *, kg=None, betrag=None, kategorie=None):
    return SimpleNamespace(position_number=nr, description=beschreibung, quantity_kg=kg, amount_eur=betrag,
                           kategorie=kategorie, behandlung="dienstleistung" if kategorie == "D" else None)


def _grundlage(db, positionen, *, preis="220", netto="5415.50"):
    return ers_ernte.ermittle_grundlage(db, "t", positionen=positionen,
                                       trace={"inputs": {"unit_price_eur_per_ton": preis}},
                                       gutschrift_netto=D(netto), regelversion="r v1", nachweis_hash="h" * 64)


BASIS = [_pos(65, "Nettogewicht", kg=D("24625"))]


def test_ohne_leistungen_ist_warenwert_gleich_saldo():
    g = _grundlage(_Stamm([]), BASIS, netto="5417.50")
    assert g.warenwert == D("5417.50") and g.menge_dt == D("246.250") and not g.leistungen
    assert ers_ernte.lege_leistungsrechnung_an(None, "t", partner_id="p", grundlage=g, acceptance_id="a",
                                               acceptance_number="1", akteur="x") is None
    ware = ers_ernte.warenposition(g, artikel_nr="W", bezeichnung="Weizen")
    assert ware["price_unit_quantity"] == 10 and ware["metadata"]["qualitaet"]["nachweis_hash"] == "h" * 64


def test_leistung_mit_stammartikel():
    pos = BASIS + [_pos(80, "Wiegegebühren", betrag=D("2.00"), kategorie="D")]
    g = _grundlage(_Stamm([("ernte.wiegen", "WG-01", "3")]), pos)
    (leistung,) = g.leistungen
    assert leistung.artikel_nr == "WG-01" and leistung.steuerschluessel == "3"


@pytest.mark.parametrize("positionen, preis, fehler", [
    ([], "220", "Nettogewicht"),
    ([_pos(65, "Nettogewicht", kg=D("0"))], "220", "Nettogewicht"),
    (BASIS, None, "Preis je t"),
    (BASIS + [_pos(90, "Reinigung", betrag=D("5"), kategorie="D")], "220", "kein Leistungsartikel"),
    (BASIS + [_pos(80, "Wiegegebühren", betrag=D("2"), kategorie="D")], "220", "fehlt im Artikelstamm"),
])
def test_fehlende_angaben_sind_klaerfaelle(positionen, preis, fehler):
    with pytest.raises(ValidationFailedError, match=fehler):
        _grundlage(_Stamm([]), positionen, preis=preis)


def test_leistungsartikel_ohne_steuerschluessel():
    pos = BASIS + [_pos(80, "Wiegegebühren", betrag=D("2"), kategorie="D")]
    with pytest.raises(ValidationFailedError, match="keinen Verkaufs-Steuerschluessel"):
        _grundlage(_Stamm([("ernte.wiegen", "WG-01", None)]), pos)


def test_widerspruechliche_berechnung_wird_nicht_abgerechnet():
    with pytest.raises(ConflictError, match="passen nicht zusammen"):
        _grundlage(_Stamm([]), BASIS, netto="5000.00")


def test_nachweis_aus_rechenweg_ist_reproduzierbar():
    a = ers_ernte.nachweis_aus_rechenweg({"x": D("1")}, {"y": 2})
    assert a == ers_ernte.nachweis_aus_rechenweg({"x": D("1")}, {"y": 2}) and len(a) == 64
    assert a != ers_ernte.nachweis_aus_rechenweg({"x": D("2")}, {"y": 2})
