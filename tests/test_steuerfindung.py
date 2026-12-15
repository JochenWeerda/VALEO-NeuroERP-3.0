"""Steuerfindung je Position - Faelle der Vorgabe 03.12.2026, Abschnitt 16 (Entscheidungsebene).

Jeder Fall nennt Eingabe, erwartete Kategorie, Satz und Rechtsgrundlage. Buchung und UStVA folgen in Wave D.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.finance.steuerfindung import Steuerfall, bestimme, status_am

TAG = date(2026, 12, 3)
#: Versionierte Saetze wie domain_erp.steuersaetze: (Satzart, gueltig_von, Satz).
SAETZE = [("regel", date(2007, 1, 1), "19"), ("ermaessigt", date(1983, 7, 1), "7"), ("null", date(2023, 1, 1), "0"),
          ("pauschal_24", date(2025, 1, 1), "7.8"), ("forst_24", date(2025, 1, 1), "5.5")]


def saetze(satzart: str, am: date):
    passend = [(von, wert) for art, von, wert in SAETZE if art == satzart and von <= am]
    return Decimal(max(passend)[1]) if passend else None


def steuer(entscheidung, netto="1000.00") -> Decimal:
    return (Decimal(netto) * entscheidung.satz / 100).quantize(Decimal("0.01"))


def fall(**werte) -> Steuerfall:
    return Steuerfall(**{"richtung": "verkauf", "leistungsdatum": TAG, **werte})


def test_01_duenger_an_pauschalierer_19_prozent():
    e = bestimme(fall(warenklasse="regel", partnerstatus="pauschal_24"), saetze)
    assert (e.kategorie, e.satz, steuer(e)) == ("DE_DOMESTIC_STANDARD", Decimal("19"), Decimal("190.00"))
    assert e.rechtsgrundlage == "§ 1 Abs. 1 Nr. 1, § 12 Abs. 1 UStG"


def test_02_beguenstigtes_futter_an_pauschalierer_7_prozent():
    e = bestimme(fall(warenklasse="ermaessigt", partnerstatus="pauschal_24"), saetze)
    assert (e.kategorie, steuer(e)) == ("DE_DOMESTIC_REDUCED", Decimal("70.00"))


def test_03_eigenes_getreide_vom_pauschalierer_7_8_prozent():
    e = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", partnerstatus="pauschal_24", eigenerzeugnis=True),
                 saetze)
    assert (e.kategorie, e.satz, steuer(e)) == ("DE_AGRICULTURE_FLAT_RATE", Decimal("7.8"), Decimal("78.00"))
    assert e.rechtsgrundlage == "§ 24 Abs. 1 Satz 1 Nr. 3 UStG" and e.vorsteuerabzug == "voll"


def test_03b_forstliches_erzeugnis_5_5_prozent():
    e = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", partnerstatus="pauschal_24", eigenerzeugnis=True,
                      forstwirtschaftlich=True), saetze)
    assert (e.kategorie, e.satz) == ("DE_FORESTRY_FLAT_RATE", Decimal("5.5"))


def test_04_getreide_vom_optierenden_landwirt_7_prozent():
    e = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", partnerstatus="regel", eigenerzeugnis=True), saetze)
    assert (e.kategorie, steuer(e)) == ("DE_DOMESTIC_REDUCED", Decimal("70.00"))


def test_05_handelsware_eines_pauschalierers_ohne_paragraf_24():
    e = bestimme(fall(richtung="einkauf", warenklasse="regel", partnerstatus="pauschal_24", eigenerzeugnis=False),
                 saetze)
    assert e.kategorie == "DE_DOMESTIC_STANDARD" and "§ 24 nicht anwendbar" in e.begruendung


def test_06_statuswechsel_zum_jahreswechsel():
    stati = [("pauschal_24", date(2020, 1, 1), date(2026, 12, 31)), ("regel", date(2027, 1, 1), None)]
    assert status_am(stati, date(2026, 12, 31)) == "pauschal_24"
    assert status_am(stati, date(2027, 1, 1)) == "regel"
    assert status_am(stati, date(2019, 6, 1)) == "unbekannt"
    vorher = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", eigenerzeugnis=True,
                           partnerstatus=status_am(stati, date(2026, 12, 31))), saetze)
    nachher = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", eigenerzeugnis=True,
                            leistungsdatum=date(2027, 1, 2), partnerstatus=status_am(stati, date(2027, 1, 2))), saetze)
    assert (vorher.satz, nachher.satz) == (Decimal("7.8"), Decimal("7"))


def test_07_gemischte_saetze_je_position():
    positionen = [fall(warenklasse="ermaessigt"), fall(warenklasse="regel")]
    assert [bestimme(p, saetze).satz for p in positionen] == [Decimal("7"), Decimal("19")]


def test_08_steuerfreie_lieferung_nach_nl_mit_voraussetzungen():
    e = bestimme(fall(warenklasse="ermaessigt", partner_land="NL", partner_unternehmer=True, bestimmungsland="NL",
                      ust_id_status="VALID", nachweis="liegt_vor"), saetze)
    assert (e.kategorie, e.satz, e.steuerschuldner) == ("EU_INTRA_COMMUNITY_SUPPLY", Decimal("0"), None)
    assert e.rechtsgrundlage == "§ 4 Nr. 1b, § 6a UStG" and e.wiedervorlage is None


def test_09_nl_kunde_ohne_grenzueberschreitende_warenbewegung():
    e = bestimme(fall(warenklasse="ermaessigt", partner_land="NL", partner_unternehmer=True, ust_id_status="VALID"),
                 saetze)
    assert e.kategorie == "DE_DOMESTIC_REDUCED"  # Anschrift allein loest keine Steuerfreiheit aus


def test_10_ungueltige_ust_id_keine_steuerfreiheit():
    e = bestimme(fall(warenklasse="regel", partner_land="NL", partner_unternehmer=True, bestimmungsland="NL",
                      ust_id_status="INVALID"), saetze)
    assert e.kategorie == "DE_DOMESTIC_STANDARD" and "INVALID" in e.hinweise[0]


def test_11_vies_ausfall_weder_steuerfrei_noch_automatisch_deutsche_steuer():
    e = bestimme(fall(warenklasse="regel", partner_land="NL", partner_unternehmer=True, bestimmungsland="NL",
                      ust_id_status="SERVICE_UNAVAILABLE"), saetze)
    assert e.pruefung_noetig and e.satz is None


def test_12_fehlender_gelangensnachweis_ist_wiedervorlage_keine_sperre():
    e = bestimme(fall(warenklasse="regel", partner_land="NL", partner_unternehmer=True, bestimmungsland="NL",
                      ust_id_status="QUALIFIED_MATCH", nachweis="ausstehend"), saetze)
    assert e.kategorie == "EU_INTRA_COMMUNITY_SUPPLY" and e.wiedervorlage == "gelangensnachweis"
    assert any("Gelangensnachweis ausstehend" in h for h in e.hinweise)


def test_13_eu_erwerb_19_prozent_erwerbsteuer_und_vorsteuer():
    e = bestimme(fall(richtung="einkauf", warenklasse="regel", partner_land="NL", partner_unternehmer=True,
                      abgangsland="NL"), saetze)
    assert (e.kategorie, steuer(e), e.steuerschuldner, e.vorsteuerabzug) == (
        "EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", Decimal("190.00"), "empfaenger", "voll")


def test_14_eu_erwerb_7_prozent():
    e = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", partner_land="FR", partner_unternehmer=True,
                      abgangsland="FR"), saetze)
    assert (e.kategorie, steuer(e)) == ("EU_INTRA_COMMUNITY_ACQUISITION_REDUCED", Decimal("70.00"))


def test_15_eu_erwerb_mit_eingeschraenktem_vorsteuerabzug():
    e = bestimme(fall(richtung="einkauf", warenklasse="regel", partner_land="NL", partner_unternehmer=True,
                      abgangsland="NL", vorsteuerabzug="eingeschraenkt"), saetze)
    assert (e.kategorie, e.vorsteuerabzug) == ("EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", "eingeschraenkt")


def test_16_eu_dienstleistung_reverse_charge():
    e = bestimme(fall(richtung="einkauf", leistungsart="dienstleistung", warenklasse="regel", partner_land="AT",
                      partner_unternehmer=True, rc_tatbestand="13b_abs1", leistungsort_3a_abs2_land="DE",
                      leistungsempfaenger_qualifiziert=True), saetze)
    assert (e.kategorie, e.satz, e.steuerschuldner) == ("EU_REVERSE_CHARGE_SERVICES", Decimal("19"), "empfaenger")
    # Ohne ausdruecklichen Tatbestand keine Reverse-Charge-Annahme.
    assert bestimme(fall(richtung="einkauf", leistungsart="dienstleistung", warenklasse="regel", partner_land="AT"),
                    saetze).pruefung_noetig


@pytest.mark.parametrize("abweichung", [
    {"leistungsart": "ware"},
    {"richtung": "verkauf"},
    {"partner_land": "DE"},
    {"partner_land": "CH"},
    {"partner_unternehmer": None},
    {"leistungsort_3a_abs2_land": None},
    {"leistungsort_3a_abs2_land": "AT"},
    {"leistungsempfaenger_qualifiziert": None},
    {"leistungsempfaenger_qualifiziert": False},
    {"rc_tatbestand": "13b_abs2_nr4"},
    {"rc_tatbestand": "13b_abs2_nr11"},
    {"rc_tatbestand": "13b_abs1_unbekannt"},
])
def test_reverse_charge_auswahl_ohne_passende_voraussetzungen_bleibt_pruefbedarf(abweichung):
    nachgewiesen = fall(richtung="einkauf", leistungsart="dienstleistung", warenklasse="regel", partner_land="AT",
                       partner_unternehmer=True, rc_tatbestand="13b_abs1", leistungsort_3a_abs2_land="DE",
                       leistungsempfaenger_qualifiziert=True)
    e = bestimme(replace(nachgewiesen, **abweichung), saetze)
    assert e.kategorie == "TAX_REVIEW_REQUIRED"
    assert e.satz is None and e.steuerschuldner is None


def test_17_inlaendischer_getreidehandel_ohne_reverse_charge():
    e = bestimme(fall(warenklasse="ermaessigt", partner_unternehmer=True), saetze)
    assert e.kategorie == "DE_DOMESTIC_REDUCED" and e.steuerschuldner == "leistender"


def test_18_drittlandsausfuhr():
    e = bestimme(fall(warenklasse="regel", partner_land="CH", bestimmungsland="CH", nachweis="ausstehend"), saetze)
    assert (e.kategorie, e.rechtsgrundlage, e.wiedervorlage) == ("THIRD_COUNTRY_EXPORT", "§ 4 Nr. 1a, § 6 UStG",
                                                                 "ausfuhrnachweis")


def test_19_einfuhr():
    e = bestimme(fall(richtung="einkauf", warenklasse="regel", partner_land="UA", abgangsland="UA"), saetze)
    assert e.kategorie == "THIRD_COUNTRY_IMPORT" and "EUSt getrennt" in e.hinweise[0]


@pytest.mark.parametrize("werte, grund", [
    ({"warenklasse": "unbekannt"}, "Steuerklasse des Artikels unbekannt"),
    ({"richtung": "einkauf", "warenklasse": "ermaessigt", "eigenerzeugnis": True}, "unbekanntem Steuerstatus"),
])
def test_keine_stille_annahme(werte, grund):
    e = bestimme(fall(**werte), saetze)
    assert e.pruefung_noetig and grund in e.begruendung


def test_satz_ist_versioniert_kein_fester_paragraf_24_wert():
    e = bestimme(fall(richtung="einkauf", warenklasse="ermaessigt", partnerstatus="pauschal_24", eigenerzeugnis=True,
                      leistungsdatum=date(2024, 6, 1)), saetze)
    assert e.pruefung_noetig and "pauschal_24" in e.begruendung  # kein freigegebener Satz fuer 2024 hinterlegt


def test_entscheidung_dokumentiert_parameter():
    e = bestimme(fall(warenklasse="regel"), saetze)
    assert e.parameter["leistungsdatum"] == "2026-12-03" and e.parameter["warenklasse"] == "regel"


@pytest.mark.parametrize(("abgang", "ziel", "partner", "erkannt"), [
    ("FR", "IT", "IT", True),   # wir als mittlerer Unternehmer: Ware FR -> IT, Deutschland nicht beruehrt
    ("DE", "IT", "AT", True),   # wir als erster Lieferer: Kunde in AT, Ware nach IT
    ("DE", "NL", "NL", False),  # gewoehnliche innergemeinschaftliche Lieferung
    ("FR", "IT", "DE", False),  # Kunde im Inland: keine drei Staaten
])
def test_dreiecksgeschaeft_wird_erkannt_und_nur_als_hinweis_gemeldet(abgang, ziel, partner, erkannt):
    """Vorgabe 14.12.2026: Dreiecksgeschaeft nur auf Verlangen oder bei Erkennung - Hinweis statt Pflichtfeld."""
    e = bestimme(fall(warenklasse="ermaessigt", abgangsland=abgang, bestimmungsland=ziel, partner_land=partner,
                      partner_unternehmer=True, ust_id_status="VALID", nachweis="liegt_vor"), saetze)
    hinweis = [h for h in e.hinweise if "Dreiecksgeschaeft" in h]
    assert bool(hinweis) is erkannt
    assert e.kategorie != "TAX_REVIEW_REQUIRED"  # nie eine Sperre aus der blossen Vermutung
