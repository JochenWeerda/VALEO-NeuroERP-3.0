"""DATEV-Buchungssaetze aus mehrzeiligen Belegen (M3, ADR-087, Schnitt 9)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from app.finance.datev_buchungssaetze import BelegNichtAusgeglichen, Belegzeile, Buchungssatz, buchungssaetze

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
