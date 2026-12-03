"""Steuerart des Geschaeftspartners (Nutzervorgabe 03.12.2026).

Die Steuerart ist **ein** Merkmal der Steuerfindung (``app/finance/steuerfindung``), nie allein entscheidend: Inland
mit Regelsteuer, Landwirte pauschalierend (§ 24 UStG) oder optierend, EU-Unternehmer mit USt-IdNr., EU ohne USt-IdNr.,
Drittland. Reverse Charge (§ 13b UStG) ist **keine** Partnerart - er haengt am Tatbestand des Umsatzes
(Vorgabe 03.12.2026, Abschnitt 8).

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
)

#: Steuerarten, die eine USt-IdNr. verlangen.
MIT_UST_ID = frozenset({"eu_unternehmer"})


def steuerart(wert: str | None) -> str:
    """Steuerart eines gespeicherten Werts; leer und Altwert ``standard`` = Inland."""
    return "inland" if wert in (None, "", "standard") else wert
