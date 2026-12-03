"""Steuerart des Geschaeftspartners (Nutzervorgabe 03.12.2026).

Die Steuerart entscheidet, welcher Steuerschluessel in den Belegen dieses Partners gilt: Inland mit Regelsteuer,
innergemeinschaftlich (EU-Unternehmer mit USt-IdNr., steuerfreie Lieferung § 4 Nr. 1b / § 6a UStG), Drittland
(Ausfuhr § 4 Nr. 1a / § 6 UStG), Steuerschuld des Leistungsempfaengers (§ 13b UStG) und Landwirte, die nach
Durchschnittssaetzen besteuert werden (pauschalierend, § 24 UStG) oder zur Regelbesteuerung optiert haben.

Gespeichert in ``domain_crm.business_partners.tax_type``; der Altwert ``standard`` bedeutet Inland.
"""
from __future__ import annotations

STEUERARTEN: tuple[tuple[str, str], ...] = (
    ("inland", "Inland, Regelbesteuerung"),
    ("landwirt_pauschal", "Landwirt, pauschalierend (§ 24 UStG)"),
    ("landwirt_optierend", "Landwirt, optierend (Regelbesteuerung)"),
    ("eu_unternehmer", "EU-Unternehmer mit USt-IdNr. (innergemeinschaftlich)"),
    ("eu_privat", "EU ohne USt-IdNr."),
    ("drittland", "Drittland (Ausfuhr/Einfuhr)"),
    ("reverse_charge", "Leistungsempfänger schuldet die Steuer (§ 13b UStG)"),
)

#: Steuerarten, die eine USt-IdNr. verlangen.
MIT_UST_ID = frozenset({"eu_unternehmer", "reverse_charge"})


def steuerart(wert: str | None) -> str:
    """Steuerart eines gespeicherten Werts; leer und Altwert ``standard`` = Inland."""
    return "inland" if wert in (None, "", "standard") else wert
