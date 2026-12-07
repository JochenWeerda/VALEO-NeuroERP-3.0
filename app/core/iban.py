"""IBAN pruefen (ISO 13616, Modulo 97) - die eine Pruefung fuer alle Wege (Konsolidierung 07.12.2026).

Bisher gab es drei gleichlautende Kopien (Bankkonten, Kreditoren, Hausbanken). Die Endpunkte delegieren hierher.
"""
from __future__ import annotations

from typing import Optional


def normalisiere(iban: Optional[str]) -> str:
    return (iban or "").replace(" ", "").replace("-", "").strip().upper()


def fehler(iban: Optional[str]) -> Optional[str]:
    """Fehlertext oder None (gueltig). Eine leere IBAN ist kein Fehler - ob sie Pflicht ist, entscheidet der Aufrufer."""
    raw = normalisiere(iban)
    if not raw:
        return None
    if len(raw) < 15 or len(raw) > 34:
        return "IBAN: ungültige Länge (15–34 Zeichen)."
    if not (raw[:2].isalpha() and raw[2:4].isdigit() and all(c.isalnum() for c in raw[4:])):
        return "IBAN: Format LL00… (2 Buchstaben, 2 Ziffern, alphanumerisch)."
    rest = 0
    for zeichen in raw[4:] + raw[:4]:
        for ziffer in (str(ord(zeichen) - 55) if zeichen.isalpha() else zeichen):
            rest = (rest * 10 + int(ziffer)) % 97
    return None if rest == 1 else "IBAN: Prüfziffer ungültig (Mod-97)."
