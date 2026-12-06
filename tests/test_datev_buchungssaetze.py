"""DATEV-Buchungssaetze aus mehrzeiligen Belegen (M3, ADR-087, Schnitt 9)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from app.finance.datev_buchungssaetze import (
    BelegNichtAusgeglichen,
    Belegzeile,
    Buchungssatz,
    Steuerkonto,
    SteuerNichtKonsistent,
    buchungssaetze,
)

pytestmark = pytest.mark.unit


def z(konto: str, soll: str = "0", haben: str = "0", kst: str | None = None) -> Belegzeile:
    return Belegzeile(konto=konto, soll=D(soll), haben=D(haben), kostenstelle=kst)


def test_einfacher_beleg_ist_ein_satz():
    assert buchungssaetze([z("1200", soll="100"), z("8400", haben="100")]) == [
        Buchungssatz(D("100.00"), "1200", "8400", None, None)]


def test_verwendung_des_bilanzgewinns_wird_ohne_hilfskonto_zerlegt():
    """Referenzfall Schnitt 3: Gewinnvortrag vor Verwendung an gesetzliche, andere Ruecklage, Dividende, Vortrag."""
    beleg = [z("0860", soll="800000"), z("0855", haben="610000"), z("1745", haben="80000"), z("0861", haben="110000")]
    saetze = buchungssaetze(beleg)
    assert [(s.konto, s.gegenkonto, s.betrag) for s in saetze] == [
        ("0860", "0855", D("610000.00")), ("0860", "1745", D("80000.00")), ("0860", "0861", D("110000.00"))]


def test_mehrere_soll_und_habenzeilen_bleiben_je_konto_vollstaendig():
    beleg = [z("1200", soll="70"), z("1400", soll="49"), z("8400", haben="100"), z("1776", haben="19")]
    saetze = buchungssaetze(beleg)
    assert len(saetze) <= 3
    for konto in ("1200", "1400"):
        assert sum(s.betrag for s in saetze if s.konto == konto) == next(x.soll for x in beleg if x.konto == konto)
    for konto in ("8400", "1776"):
        assert sum(s.betrag for s in saetze if s.gegenkonto == konto) == next(x.haben for x in beleg if x.konto == konto)
    assert all(s.betrag > 0 for s in saetze)


def test_zeile_mit_soll_und_haben_zaehlt_netto_und_nullzeilen_fallen_weg():
    saetze = buchungssaetze([z("1200", soll="100", haben="40"), z("8400", haben="60"), z("4120")])
    assert [(s.konto, s.gegenkonto, s.betrag) for s in saetze] == [("1200", "8400", D("60.00"))]


def test_kostenstelle_der_erfolgszeile_geht_mit():
    saetze = buchungssaetze([z("1200", soll="50"), z("8400", haben="50", kst="KST-1")])
    assert saetze[0].kostenstelle == "KST-1"


def test_unausgeglichener_beleg_wird_nicht_exportiert():
    with pytest.raises(BelegNichtAusgeglichen, match="weichen ab"):
        buchungssaetze([z("1200", soll="100"), z("8400", haben="99.99")])


# --- Umsatz- und Vorsteuer: Automatikkonten, BU-Schluessel, Steuer nach der Zerlegung (01.12.2026) -----------------

USt19 = Steuerkonto(code="3", satz=D("19"), basiskonto="8400")
USt7 = Steuerkonto(code="2", satz=D("7"), basiskonto="8300")
VSt19 = Steuerkonto(code="9", satz=D("19"), basiskonto="3400")
SKR03 = {"1776": [USt19], "1771": [USt7], "1576": [VSt19]}


def test_ausgangsrechnung_wird_ein_bruttosatz_mit_bu_schluessel():
    saetze = buchungssaetze([z("1400", soll="119"), z("8400", haben="100"), z("1776", haben="19")], SKR03)
    assert saetze == [Buchungssatz(D("119.00"), "1400", "8400", None, None, bu="3")]


def test_zwei_steuersaetze_zwei_saetze_und_kein_satz_auf_das_automatikkonto():
    beleg = [z("1400", soll="226.00"), z("8400", haben="100"), z("1776", haben="19"), z("8300", haben="100"),
             z("1771", haben="7")]
    saetze = buchungssaetze(beleg, SKR03)
    assert [(s.konto, s.gegenkonto, s.betrag, s.bu) for s in saetze] == [
        ("1400", "8400", D("119.00"), "3"), ("1400", "8300", D("107.00"), "2")]
    assert not {"1776", "1771"} & {k for s in saetze for k in (s.konto, s.gegenkonto)}
    assert sum(s.betrag for s in saetze) == D("226.00")  # Betrag unveraendert


def test_eingangsrechnung_und_gutschrift_auf_der_jeweils_richtigen_seite():
    eingang = buchungssaetze([z("3400", soll="100"), z("1576", soll="19"), z("1600", haben="119")], SKR03)
    assert [(s.konto, s.gegenkonto, s.betrag, s.bu) for s in eingang] == [("3400", "1600", D("119.00"), "9")]
    gutschrift = buchungssaetze([z("8400", soll="50"), z("1776", soll="9.50"), z("1400", haben="59.50")], SKR03)
    assert [(s.konto, s.gegenkonto, s.betrag, s.bu) for s in gutschrift] == [("8400", "1400", D("59.50"), "3")]


def test_grundlage_auf_mehreren_erloeszeilen_wird_anteilig_verteilt():
    beleg = [z("1400", soll="238.01"), z("8400", haben="100.00", kst="A"), z("8400", haben="100.01", kst="B"),
             z("1776", haben="38.00")]
    saetze = buchungssaetze(beleg, SKR03)
    assert [(s.gegenkonto, s.kostenstelle, s.bu) for s in saetze] == [("8400", "A", "3"), ("8400", "B", "3")]
    assert sum(s.betrag for s in saetze) == D("238.01")


def test_steuer_passt_nicht_zur_grundlage():
    with pytest.raises(SteuerNichtKonsistent, match="keine passende Bemessungsgrundlage"):
        buchungssaetze([z("1400", soll="120"), z("8400", haben="100"), z("1776", haben="20")], SKR03)


def test_mehrdeutige_grundlage_wird_nicht_geraten():
    """19 EUR Steuer, zwei Zeilen zu je 100 EUR auf fremden Konten: Welche ist steuerpflichtig?"""
    with pytest.raises(SteuerNichtKonsistent, match="keine eindeutige"):
        buchungssaetze([z("1400", soll="219"), z("8100", haben="100"), z("8120", haben="100"),
                        z("1776", haben="19")], SKR03)


def test_steuer_nach_der_zerlegung_wird_nachgerechnet():
    """Wird ein Bruttosatz auf mehrere Gegenkonten verteilt, rechnet DATEV die Steuer je Satz heraus.

    1,19 brutto als 0,40 + 0,40 + 0,39: DATEV rechnet 3 x 0,06 = 0,18 heraus, gebucht sind 0,19 - kein Export.
    Als 0,60 + 0,59 ergibt es 0,10 + 0,09 = 0,19 und passt.
    """
    ok = buchungssaetze([z("1400", soll="0.60"), z("1410", soll="0.59"), z("8400", haben="1.00"),
                         z("1776", haben="0.19")], SKR03)
    assert [(s.konto, s.betrag, s.bu) for s in ok] == [("1400", D("0.60"), "3"), ("1410", D("0.59"), "3")]
    with pytest.raises(SteuerNichtKonsistent, match="rechnet DATEV 0.18 Steuer heraus, gebucht sind 0.19"):
        buchungssaetze([z("1400", soll="0.40"), z("1410", soll="0.40"), z("1420", soll="0.39"),
                        z("8400", haben="1.00"), z("1776", haben="0.19")], SKR03)


def test_ohne_steuerkonten_bleibt_alles_wie_bisher():
    assert buchungssaetze([z("1400", soll="119"), z("8400", haben="100"), z("1776", haben="19")]) == [
        Buchungssatz(D("100.00"), "1400", "8400", None, None), Buchungssatz(D("19.00"), "1400", "1776", None, None)]


def test_saldenvortrag_und_zahllast_ohne_steuerfall_mit_bu_40():
    """Kein Erloes-/Aufwandskonto im Beleg: direkte Buchung auf das Steuerkonto mit "Aufhebung der Automatik"."""
    vortrag = buchungssaetze([z("9000", soll="2793.00"), z("1776", haben="2793.00")], SKR03)
    assert [(s.konto, s.gegenkonto, s.betrag, s.bu) for s in vortrag] == [("9000", "1776", D("2793.00"), "40")]
    zahllast = buchungssaetze([z("1776", soll="19"), z("1576", haben="9.50"), z("1780", haben="9.50")], SKR03)
    assert {(s.konto, s.gegenkonto, s.bu) for s in zahllast} == {("1776", "1576", "40"), ("1776", "1780", "40")}


def test_erloeskonto_im_beleg_und_falsche_steuer_bleibt_ein_fehler():
    with pytest.raises(SteuerNichtKonsistent, match="keine passende"):
        buchungssaetze([z("1400", soll="125"), z("8400", haben="100"), z("1776", haben="25")], SKR03)


# --- DATEV-Automatikkonten (Kennzeichen der Kanzlei am Sachkonto, 01.12.2026) ------------------------------------

def test_automatikkonto_brutto_ohne_bu_schluessel():
    saetze = buchungssaetze([z("1400", soll="119"), z("8400", haben="100"), z("1776", haben="19")], SKR03,
                            automatikkonten={"8400"})
    assert saetze == [Buchungssatz(D("119.00"), "1400", "8400", None, None, bu=None)]


def test_nur_das_automatikkonto_verliert_den_schluessel():
    beleg = [z("1400", soll="226.00"), z("8400", haben="100"), z("1776", haben="19"), z("8300", haben="100"),
             z("1771", haben="7")]
    saetze = buchungssaetze(beleg, SKR03, automatikkonten={"8400"})
    assert [(s.gegenkonto, s.betrag, s.bu) for s in saetze] == [("8400", D("119.00"), None),
                                                                 ("8300", D("107.00"), "2")]


def test_automatikkonto_bei_eingangsrechnung_und_gutschrift():
    eingang = buchungssaetze([z("3400", soll="100"), z("1576", soll="19"), z("1600", haben="119")], SKR03,
                             automatikkonten={"3400"})
    assert [(s.konto, s.gegenkonto, s.betrag, s.bu) for s in eingang] == [("3400", "1600", D("119.00"), None)]
    gutschrift = buchungssaetze([z("8400", soll="50"), z("1776", soll="9.50"), z("1400", haben="59.50")], SKR03,
                                automatikkonten={"8400"})
    assert [(s.konto, s.betrag, s.bu) for s in gutschrift] == [("8400", D("59.50"), None)]


def test_buchung_ohne_steuer_auf_automatikkonto_hebt_die_automatik_auf():
    """Umbuchung zwischen zwei Erloeskonten ohne Steuerzeile: sonst rechnete DATEV eine Steuer heraus."""
    saetze = buchungssaetze([z("8400", soll="100"), z("8300", haben="100")], SKR03, automatikkonten={"8400"})
    assert saetze == [Buchungssatz(D("100.00"), "8400", "8300", None, None, bu="40")]


def test_automatikkonto_aendert_die_steuerpruefung_nicht():
    with pytest.raises(SteuerNichtKonsistent):
        buchungssaetze([z("1400", soll="120"), z("8400", haben="100"), z("1776", haben="20")], SKR03,
                       automatikkonten={"8400"})
