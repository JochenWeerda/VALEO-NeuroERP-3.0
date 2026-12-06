"""Genossenschaftliche Ergebnisverwendung - Rechenkern und Satzungsprofil (M3, ADR-087).

Reine Rechnung ohne Datenbank. Referenzfall aus dem M3-Auftrag vom 29.11.2026: Ergebnis vor Rückvergütung
1.000.000 EUR, Rückvergütung 200.000 EUR, Jahresueberschuss 800.000 EUR, 2.000.000 EUR dividendenberechtigtes
Guthaben, 4 % Dividende -> 400.000 / 210.000 / 80.000 / 110.000.
"""
from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal as D

import pytest

from app.finance.ergebnisverwendung import (Abschlusszahlen, Einzahlung, Steuerprofil, dividende_je_mitglied,
                                            dividendenbasis, schlage_verwendung_vor, steuerabzug, teile_gutschrift,
                                            verlustanteile)
from app.finance.satzungsprofil import ProfilFehler, lade_profil, referenzprofil_daten

pytestmark = pytest.mark.unit


@pytest.fixture
def profil():
    return lade_profil(referenzprofil_daten())


def _zahlen(**abweichend):
    werte = dict(jahresergebnis=D("800000"), bilanzsumme=D("50000000"), gesetzliche_ruecklage=D("2000000"),
                 rueckverguetung=D("200000"), dividendensatz=D("0.04"), dividendenbasis=D("2000000"))
    werte.update(abweichend)
    return Abschlusszahlen(**werte)


def test_referenzfall_musterjahr(profil):
    v = schlage_verwendung_vor(profil, _zahlen())
    assert v.basis == D("800000.00")
    assert v.gesetzliche == D("400000.00")
    assert v.andere == D("210000.00")
    assert v.dividende == D("80000.00")
    assert v.gewinnvortrag_neu == D("110000.00")
    assert v.verwendet == D("800000.00")
    assert v.beschlussfaehig


def test_referenzprofil_ist_das_der_satzung(profil):
    assert (profil.gj_beginn_monat, profil.gj_beginn_tag) == (7, 1)
    assert profil.geschaeftsjahr(2025) == (date(2025, 7, 1), date(2026, 6, 30))
    assert profil.anteil_nennwert == D("1000.00") and profil.anteile_hoechstzahl == 60
    assert profil.nachschusspflicht is False
    assert profil.dividende_beschluss == "GENERAL_ASSEMBLY"
    assert profil.rueckverguetung_beschluss == "BOARD_AND_SUPERVISORY_BOARD"


def test_profil_ohne_satz_ist_ungueltig():
    daten = referenzprofil_daten()
    del daten["legal_reserve"]["minimum_allocation_rate"]
    with pytest.raises(ProfilFehler, match="minimum_allocation_rate"):
        lade_profil(daten)


@pytest.mark.parametrize("pfad, wert, meldung", [
    (("legal_form",), "GmbH", "Rechtsform eG"),
    (("legal_reserve", "when_target_reached"), "IRGENDWIE", "erlaubt"),
    (("legal_reserve", "target_rate"), "1.5", "zwischen 0 und 1"),
    (("fiscal_year", "start_month"), 13, "Kalendertag"),
    (("share", "nominal_value"), "0", "groesser 0"),
    (("other_revenue_reserves", "minimum_allocation_rate"), "0.6", "100 %"),
    (("member_rebate", "enabled"), "ja", "true oder false"),
])
def test_profil_prueft_seine_werte(pfad, wert, meldung):
    daten = copy.deepcopy(referenzprofil_daten())
    ziel = daten
    for teil in pfad[:-1]:
        ziel = ziel[teil]
    ziel[pfad[-1]] = wert
    with pytest.raises(ProfilFehler, match=meldung):
        lade_profil(daten)


def test_abweichendes_geschaeftsjahr_ueber_den_jahreswechsel():
    daten = referenzprofil_daten()
    daten["fiscal_year"] = {"start_month": 10, "start_day": 1}
    assert lade_profil(daten).geschaeftsjahr(2025) == (date(2025, 10, 1), date(2026, 9, 30))
    daten["fiscal_year"] = {"start_month": 1, "start_day": 1}
    assert lade_profil(daten).geschaeftsjahr(2026) == (date(2026, 1, 1), date(2026, 12, 31))


def test_gewinnvortrag_erhoeht_die_basis(profil):
    v = schlage_verwendung_vor(profil, _zahlen(gewinnvortrag=D("100000")))
    assert v.basis == D("900000.00")
    assert (v.gesetzliche, v.andere) == (D("450000.00"), D("235000.00"))
    assert v.gewinnvortrag_neu == D("135000.00") and v.verwendet == v.basis


def test_verlustvortrag_mindert_die_basis(profil):
    v = schlage_verwendung_vor(profil, _zahlen(verlustvortrag=D("200000"), dividendensatz=None))
    assert v.basis == D("600000.00")
    assert (v.gesetzliche, v.andere, v.dividende) == (D("300000.00"), D("160000.00"), D("0.00"))
    assert v.gewinnvortrag_neu == D("140000.00")


def test_verlustjahr_verteilt_nichts(profil):
    v = schlage_verwendung_vor(profil, _zahlen(jahresergebnis=D("-150000"), rueckverguetung=D("0"),
                                                dividendensatz=None))
    assert v.bilanzverlust == D("150000.00")
    assert v.verwendet == D("0.00")
    assert not v.beschlussfaehig  # Verlustdeckung fehlt noch


def test_verlustjahr_mit_dividende_ist_nicht_beschlussfaehig(profil):
    v = schlage_verwendung_vor(profil, _zahlen(jahresergebnis=D("-1")))
    assert v.dividende == D("0.00")
    assert any(k.name.startswith("Dividende") and not k.erfuellt for k in v.kontrollen)


def test_nullergebnis(profil):
    v = schlage_verwendung_vor(profil, _zahlen(jahresergebnis=D("0"), rueckverguetung=D("0"), dividendensatz=None))
    assert (v.basis, v.verwendet, v.bilanzverlust) == (D("0.00"), D("0.00"), D("0.00"))
    assert v.beschlussfaehig


def test_gesetzliche_ruecklage_auf_zielhoehe_braucht_keine_mindestzufuehrung(profil):
    # Ziel 20 % von 10 Mio = 2 Mio, Bestand 2 Mio.
    v = schlage_verwendung_vor(profil, _zahlen(bilanzsumme=D("10000000"), gesetzliche_ruecklage=D("2000000")))
    assert v.gesetzliche == D("0.00")
    assert v.andere == D("210000.00")
    assert v.gewinnvortrag_neu == D("510000.00")


def test_knapp_unter_dem_ziel_gilt_der_volle_satz_oder_die_kappung():
    daten = referenzprofil_daten()
    zahlen = _zahlen(bilanzsumme=D("10000000"), gesetzliche_ruecklage=D("1900000"))
    assert schlage_verwendung_vor(lade_profil(daten), zahlen).gesetzliche == D("400000.00")
    daten["legal_reserve"]["when_target_reached"] = "CAP_AT_TARGET"
    assert schlage_verwendung_vor(lade_profil(daten), zahlen).gesetzliche == D("100000.00")


def test_zu_hohe_dividende_ist_nicht_beschlussfaehig(profil):
    v = schlage_verwendung_vor(profil, _zahlen(dividendensatz=D("0.10")))  # 200.000 > 190.000 Rest
    assert not v.beschlussfaehig
    assert v.gewinnvortrag_neu == D("0.00")
    assert any("uebersteigen" in k.hinweis for k in v.kontrollen)


def test_zu_hohe_rueckverguetung_reisst_die_mindestzufuehrungen(profil):
    # Basis 100, Mindest 50 + 25 + 5 % von 1000 = 125 > 100.
    v = schlage_verwendung_vor(profil, _zahlen(jahresergebnis=D("100"), rueckverguetung=D("1000"),
                                                dividendensatz=None))
    assert not v.beschlussfaehig
    assert any(k.name == "Mindestzufuehrungen gedeckt" and not k.erfuellt for k in v.kontrollen)


def test_mindestzufuehrung_wird_aufgerundet(profil):
    v = schlage_verwendung_vor(profil, _zahlen(jahresergebnis=D("0.03"), rueckverguetung=D("0"),
                                                dividendensatz=None))
    assert v.gesetzliche == D("0.02") and v.andere == D("0.01")
    assert v.gewinnvortrag_neu == D("0.00")


def test_dividendenbasis_quartalsregel(profil):
    beginn, ende = profil.geschaeftsjahr(2025)  # 01.07.2025 - 30.06.2026
    basis = dividendenbasis(profil, beginn, ende, D("5000"), [
        Einzahlung(date(2025, 8, 15), D("1200")),   # ab 01.10.: 9 Monate -> 900
        Einzahlung(date(2025, 10, 1), D("1200")),   # ab 01.01. (folgendes Quartal): 6 Monate -> 600
        Einzahlung(date(2026, 5, 2), D("1000")),    # ab 01.07.2026 - nach dem Jahresende -> 0
        Einzahlung(date(2025, 6, 30), D("999")),    # Vorjahr - steckt im Guthaben zum Vorjahresende
    ])
    assert basis == D("6500.00")


def test_dividendenbasis_ohne_nachzahlungsregel():
    daten = referenzprofil_daten()
    daten["dividend"]["additional_payments"] = "NONE"
    p = lade_profil(daten)
    beginn, ende = p.geschaeftsjahr(2025)
    assert dividendenbasis(p, beginn, ende, D("5000"), [Einzahlung(date(2025, 8, 15), D("1200"))]) == D("5000.00")


def test_unterjaehriger_eintritt_zaehlt_ab_dem_folgequartal(profil):
    beginn, ende = profil.geschaeftsjahr(2025)
    assert dividendenbasis(profil, beginn, ende, D("0"), [Einzahlung(date(2026, 2, 10), D("1000"))]) == D("250.00")


def test_dividende_je_mitglied_rundet_und_summiert(profil):
    je = dividende_je_mitglied(D("0.04"), {"A": D("333.33"), "B": D("333.33"), "C": D("333.34")})
    assert je == {"A": D("13.33"), "B": D("13.33"), "C": D("13.33")}
    assert sum(je.values()) == D("39.99")


def test_gutschrift_bis_zur_volleinzahlung():
    g = teile_gutschrift(D("80"), offene_einzahlung=D("50"), bis_volleinzahlung=True, wiederauffuellung=True)
    assert (g.zuschreibung, g.auszahlung) == (D("50.00"), D("30.00"))
    voll = teile_gutschrift(D("80"), bis_volleinzahlung=True, wiederauffuellung=True)
    assert (voll.zuschreibung, voll.auszahlung) == (D("0.00"), D("80.00"))


def test_wiederauffuellung_nach_verlustabschreibung():
    g = teile_gutschrift(D("80"), verlustminderung=D("120"), bis_volleinzahlung=True, wiederauffuellung=True)
    assert (g.zuschreibung, g.auszahlung) == (D("80.00"), D("0.00"))
    ohne = teile_gutschrift(D("80"), verlustminderung=D("120"), bis_volleinzahlung=True, wiederauffuellung=False)
    assert ohne.zuschreibung == D("0.00")


def test_rueckverguetung_mit_zuschreibungssatz():
    g = teile_gutschrift(D("100"), offene_einzahlung=D("500"), bis_volleinzahlung=True, wiederauffuellung=False,
                         zuschreibungssatz=D("0.5"))
    assert (g.zuschreibung, g.auszahlung) == (D("50.00"), D("50.00"))


def test_kapitalertragsteuer_ohne_kirchensteuer():
    s = steuerabzug(D("1000"), Steuerprofil())
    assert (s.kapitalertragsteuer, s.solidaritaetszuschlag, s.kirchensteuer) == (D("250.00"), D("13.75"), D("0.00"))
    assert s.netto == D("736.25")


def test_kapitalertragsteuer_mit_kirchensteuer_9_prozent():
    s = steuerabzug(D("100"), Steuerprofil(kirchensteuersatz=D("0.09")))
    assert (s.kapitalertragsteuer, s.solidaritaetszuschlag, s.kirchensteuer) == (D("24.44"), D("1.34"), D("2.19"))


def test_freistellungsauftrag_und_nv_bescheinigung():
    teil = steuerabzug(D("1500"), Steuerprofil(freistellung_rest=D("1000")))
    assert (teil.freigestellt, teil.kapitalertragsteuer) == (D("1000.00"), D("125.00"))
    nv = steuerabzug(D("1500"), Steuerprofil(nv_bescheinigung=True))
    assert nv.abzug == D("0.00") and nv.netto == D("1500.00")


def test_kirchensteuersatz_wird_geprueft():
    with pytest.raises(ValueError, match="Kirchensteuersatz"):
        steuerabzug(D("100"), Steuerprofil(kirchensteuersatz=D("0.07")))


def test_verlustanteile_nach_anteilen_centgenau():
    v = verlustanteile(D("100.00"), {"A": 1, "B": 1, "C": 1}, {"A": D("1000"), "B": D("1000"), "C": D("1000")})
    assert sum(v.anteile.values()) == D("100.00")
    assert sorted(v.anteile.values()) == [D("33.33"), D("33.33"), D("33.34")]
    assert v.ungedeckt == D("0.00")


def test_verlustanteil_macht_kein_guthaben_negativ():
    v = verlustanteile(D("3000"), {"A": 2, "B": 1}, {"A": D("2000"), "B": D("400")})
    assert v.anteile == {"A": D("2000.00"), "B": D("400.00")}
    assert v.ungedeckt == D("600.00")


def test_zufluss_der_dividende_nach_paragraf_44_absatz_2_estg():
    from app.services.genossenschaft_ergebnisverwendung_service import zuflusstag

    # Ohne bestimmten Auszahlungstag: Tag nach der Beschlussfassung - am Jahreswechsel schon das neue Kalenderjahr
    # (Freistellungsauftrag und Abfuehrung richten sich danach).
    assert zuflusstag({"datum": "2026-12-31"}) == date(2027, 1, 1)
    assert zuflusstag({"datum": "2026-12-10", "auszahlungstag": None}) == date(2026, 12, 11)
    assert zuflusstag({"datum": "2026-12-10", "auszahlungstag": "2027-01-15"}) == date(2027, 1, 15)


def test_beispiel_der_vorgabe_nettozuschreibung_400_euro():
    """Vorgabe 30.11.2026: 400,00 brutto -> 100,00 KapESt, 5,50 SolZ, 294,50 Zuschreibung, 0,00 Auszahlung."""
    abzug = steuerabzug(D("400"), Steuerprofil())
    teil = teile_gutschrift(abzug.netto, offene_einzahlung=D("1000"), bis_volleinzahlung=True, wiederauffuellung=True)
    assert (abzug.kapitalertragsteuer, abzug.solidaritaetszuschlag, abzug.netto) == (
        D("100.00"), D("5.50"), D("294.50"))
    assert (teil.zuschreibung, teil.auszahlung) == (D("294.50"), D("0.00"))
    assert teil.zuschreibung + teil.auszahlung + abzug.abzug == D("400.00")
