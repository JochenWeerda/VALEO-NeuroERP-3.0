"""Suchbegriff (Matchcode) und Suchschluessel - eine Regel fuer das ganze System (Nutzervorgabe 02.12.2026).

Gesucht wird nach **Suchbegriff**, nicht nach Name. Bei Geschaeftspartnern bildet er sich aus Name und Vorname bzw.
aus der Gesellschaftsbezeichnung (Mueller KG, OHG, GbR ...). Bei gleichen Namen darf der Bearbeiter ihn bei der Anlage
und spaeter anpassen, um Verwechslungen zu vermeiden - er ist deshalb ein gespeichertes Feld, keine Ableitung.

Der **Suchschluessel** ist die normalisierte Form fuer die Suche: klein, Umlaute aufgeloest, nur Buchstaben und
Ziffern. Die Datenbank fuehrt ihn als generierte Spalte mit demselben Ausdruck (``SUCHSCHLUESSEL_SQL``) und sucht per
Praefix ueber einen Index - Geschwindigkeit geht vor (Nutzervorgabe).
"""
from __future__ import annotations

import re
from typing import Optional

_UMLAUTE = (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))
_RECHTSFORMEN = re.compile(r"\b(gmbh|ag|kg|ohg|gbr|eg|ug|e\.?\s?k\.?|e\.?\s?v\.?|kgaa|se|mbh)\b", re.IGNORECASE)


def suchschluessel(wert: Optional[str]) -> str:
    """Normalisierte Suchform: 'Müller KG' -> 'muellerkg'. Gleiche Regel wie ``SUCHSCHLUESSEL_SQL``."""
    text = (wert or "").lower()
    for umlaut, ersatz in _UMLAUTE:
        text = text.replace(umlaut, ersatz)
    return re.sub(r"[^a-z0-9]", "", text)


def sql_suchschluessel(spalte: str) -> str:
    """Derselbe Ausdruck in SQL (IMMUTABLE, fuer generierte Spalten). ``spalte`` ist ein Code-Bezeichner."""
    ausdruck = f"lower(coalesce({spalte}, ''))"
    for umlaut, ersatz in _UMLAUTE:
        ausdruck = f"replace({ausdruck}, '{umlaut}', '{ersatz}')"
    return f"regexp_replace({ausdruck}, '[^a-z0-9]', '', 'g')"


def bilde_suchbegriff(name: Optional[str], *, vorname: Optional[str] = None, nachname: Optional[str] = None,
                      rechtsform: Optional[str] = None) -> str:
    """Vorschlag bei der Anlage: Person 'Nachname Vorname', Gesellschaft 'Name Rechtsform' (ohne doppelte Form).

    Der Bearbeiter darf den Vorschlag aendern; die Funktion wird nur fuer leere Suchbegriffe gerufen.
    """
    if (nachname or "").strip():
        return " ".join(t for t in ((nachname or "").strip(), (vorname or "").strip()) if t)[:120]
    basis = " ".join((name or "").split())
    form = (rechtsform or "").strip()
    if form and not _RECHTSFORMEN.search(basis) and form.lower() not in basis.lower():
        basis = f"{basis} {form}"
    return basis[:120]


def suchmuster(eingabe: Optional[str]) -> Optional[str]:
    """LIKE-Praefix fuer den Suchschluessel ('Mül' -> 'muel%'); ``None`` ohne verwertbare Zeichen."""
    schluessel = suchschluessel(eingabe)
    return f"{schluessel}%" if schluessel else None
