"""Fachliche Steuerkategorien (Vorgabe 03.12.2026, Abschnitt 2).

Eine Kategorie sagt, *was* steuerlich vorliegt - nicht, auf welches Konto gebucht oder in welche UStVA-Kennzahl
gemeldet wird (das sind eigene, versionierte Zuordnungen, Wave D). Steuerfrei, nicht steuerbar, 0 % und Reverse Charge
sind verschiedene Arten und werden nie zu einem allgemeinen "0 %" zusammengefasst.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Art(str, Enum):
    STEUERPFLICHTIG = "steuerpflichtig"
    NULLSATZ = "nullsatz"
    PAUSCHAL = "pauschal"  # § 24 UStG (Durchschnittssatz des Landwirts)
    KLEINUNTERNEHMER = "kleinunternehmer"
    STEUERFREI = "steuerfrei"
    NICHT_STEUERBAR = "nicht_steuerbar"
    ERWERB = "erwerb"  # innergemeinschaftlicher Erwerb: Erwerbsteuer und Vorsteuer getrennt
    REVERSE_CHARGE = "reverse_charge"
    EINFUHR = "einfuhr"  # Einfuhrumsatzsteuer ueber den Zoll
    PRUEFUNG = "pruefung"


@dataclass(frozen=True)
class Kategorie:
    key: str
    art: Art
    satzart: Optional[str]  # Schluessel in domain_erp.steuersaetze; None = ohne Satz oder Satz der Ware
    rechtsgrundlage: str


_K = (
    Kategorie("DE_DOMESTIC_STANDARD", Art.STEUERPFLICHTIG, "regel", "§ 1 Abs. 1 Nr. 1, § 12 Abs. 1 UStG"),
    Kategorie("DE_DOMESTIC_REDUCED", Art.STEUERPFLICHTIG, "ermaessigt", "§ 1 Abs. 1 Nr. 1, § 12 Abs. 2 UStG"),
    Kategorie("DE_DOMESTIC_ZERO_RATE", Art.NULLSATZ, "null", "§ 12 Abs. 3 UStG"),
    Kategorie("DE_AGRICULTURE_FLAT_RATE", Art.PAUSCHAL, "pauschal_24", "§ 24 Abs. 1 Satz 1 Nr. 3 UStG"),
    Kategorie("DE_FORESTRY_FLAT_RATE", Art.PAUSCHAL, "forst_24", "§ 24 Abs. 1 Satz 1 Nr. 1 UStG"),
    Kategorie("DE_SMALL_BUSINESS", Art.KLEINUNTERNEHMER, None, "§ 19 UStG"),
    Kategorie("EU_INTRA_COMMUNITY_SUPPLY", Art.STEUERFREI, None, "§ 4 Nr. 1b, § 6a UStG"),
    Kategorie("EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", Art.ERWERB, "regel", "§ 1 Abs. 1 Nr. 5, § 1a UStG"),
    Kategorie("EU_INTRA_COMMUNITY_ACQUISITION_REDUCED", Art.ERWERB, "ermaessigt", "§ 1 Abs. 1 Nr. 5, § 1a UStG"),
    Kategorie("EU_INTRA_COMMUNITY_TRANSFER", Art.STEUERFREI, None, "§ 3 Abs. 1a, § 6a Abs. 2 UStG"),
    Kategorie("EU_REVERSE_CHARGE_SERVICES", Art.REVERSE_CHARGE, None, "§ 13b Abs. 1 UStG"),
    Kategorie("DE_REVERSE_CHARGE", Art.REVERSE_CHARGE, None, "§ 13b Abs. 2 UStG"),
    # Dreiecksgeschaeft (§ 25b UStG, Vorgabe 06.12.2026): rollenbezogen; der erste Lieferer bleibt regulaere ig.
    # Lieferung (EU_INTRA_COMMUNITY_SUPPLY). Nur ueber geprueften Baustein ``dreiecksgeschaeft`` (dreieck.py).
    Kategorie("EU_TRIANGULAR_INTERMEDIARY_SALE", Art.NICHT_STEUERBAR, None,
              "§ 25b Abs. 2, § 3 Abs. 7 Satz 2 Nr. 2 UStG (Lieferort im Bestimmungsland)"),
    Kategorie("EU_TRIANGULAR_INTERMEDIARY_PURCHASE", Art.NICHT_STEUERBAR, None,
              "§ 25b Abs. 3 UStG (Erwerb gilt als besteuert)"),
    Kategorie("EU_TRIANGULAR_FINAL_CUSTOMER", Art.REVERSE_CHARGE, None, "§ 25b Abs. 2, § 13a Abs. 1 Nr. 5 UStG"),
    Kategorie("THIRD_COUNTRY_EXPORT", Art.STEUERFREI, None, "§ 4 Nr. 1a, § 6 UStG"),
    Kategorie("THIRD_COUNTRY_IMPORT", Art.EINFUHR, None, "§ 1 Abs. 1 Nr. 4 UStG"),
    Kategorie("NON_TAXABLE_IN_GERMANY", Art.NICHT_STEUERBAR, None, "§ 3 Abs. 6-8, § 3a UStG (Leistungsort)"),
    Kategorie("TAX_REVIEW_REQUIRED", Art.PRUEFUNG, None, "-"),
)

KATEGORIEN: dict[str, Kategorie] = {k.key: k for k in _K}


def kategorie(key: str) -> Kategorie:
    return KATEGORIEN[key]


#: § 13b UStG - Tatbestaende, nach denen der Leistungsempfaenger die Steuer schuldet (Auswahl an der Position; nie aus
#: dem Partner abgeleitet, Vorgabe 03.12.2026 Abschnitt 8). Normaler inlaendischer Getreidehandel gehoert nicht dazu.
RC_TATBESTAENDE: tuple[tuple[str, str], ...] = (
    ("13b_abs1", "§ 13b Abs. 1: sonstige Leistung eines EU-Unternehmers"),
    ("13b_abs2_nr1", "§ 13b Abs. 2 Nr. 1: Werklieferung/Leistung eines im Ausland ansaessigen Unternehmers"),
    ("13b_abs2_nr2", "§ 13b Abs. 2 Nr. 2: Lieferung sicherungsuebereigneter Gegenstaende"),
    ("13b_abs2_nr3", "§ 13b Abs. 2 Nr. 3: Umsaetze unter das Grunderwerbsteuergesetz"),
    ("13b_abs2_nr4", "§ 13b Abs. 2 Nr. 4: Bauleistungen"),
    ("13b_abs2_nr5", "§ 13b Abs. 2 Nr. 5: Gas, Elektrizitaet, Waerme, Kaelte"),
    ("13b_abs2_nr6", "§ 13b Abs. 2 Nr. 6: Treibhausgas-Emissionszertifikate"),
    ("13b_abs2_nr7", "§ 13b Abs. 2 Nr. 7: Gegenstaende der Anlage 3 (z. B. Schrott, Altmetalle)"),
    ("13b_abs2_nr8", "§ 13b Abs. 2 Nr. 8: Gebaeudereinigung"),
    ("13b_abs2_nr9", "§ 13b Abs. 2 Nr. 9: Gold"),
    ("13b_abs2_nr10", "§ 13b Abs. 2 Nr. 10: Mobilfunkgeraete, Tablets, Schaltkreise (ab 5.000 EUR)"),
    ("13b_abs2_nr11", "§ 13b Abs. 2 Nr. 11: Metalle der Anlage 4 (ab 5.000 EUR)"),
    ("13b_abs2_nr12", "§ 13b Abs. 2 Nr. 12: Telekommunikation an Wiederverkaeufer"),
)
