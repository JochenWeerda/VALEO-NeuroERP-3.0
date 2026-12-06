"""Niederlassungen: feste Nummernbereiche je Art (Nutzervorgabe 03.12.2026).

Jeder Beleg traegt im Kopf eine Niederlassung (Baustein ``organisation.niederlassung``); gespeichert wird die Nummer.
Die Nummer sagt, welche Art von Niederlassung es ist:

====  ==============================  =========================================
Nr.   Art                             Beispiel
====  ==============================  =========================================
0     Hauptgeschaeftsstelle (Standard) Hauptgeschaeftsstelle
1-9   Geschaeftsstelle                Geschaeftsstelle_01 ... Geschaeftsstelle_09
10    Strecke                         Streckengeschaefte
11    Vorkaeufe                       Vorkaeufe
12-15 Lieferantenlager                Lieferantenlager_01 ... _04
16-19 Bank/Warenterminboerse          Bank/Warenterminboerse_01 ... _04
====  ==============================  =========================================

Nummer 0, 10 und 11 legt das System je Mandant an; ein Beleg ohne Angabe gehoert zur Hauptgeschaeftsstelle (0).
"""
from __future__ import annotations

from typing import Optional

STANDARD = 0
HOECHSTE_NUMMER = 19

#: (von, bis, Schluessel, Anzeige)
BEREICHE: tuple[tuple[int, int, str, str], ...] = (
    (0, 0, "hauptgeschaeftsstelle", "Hauptgeschäftsstelle"),
    (1, 9, "geschaeftsstelle", "Geschäftsstelle"),
    (10, 10, "strecke", "Strecke"),
    (11, 11, "vorkauf", "Vorkäufe"),
    (12, 15, "lieferantenlager", "Lieferantenlager"),
    (16, 19, "bank_wtb", "Bank/Warenterminbörse"),
)

#: Vom System je Mandant angelegt: (Nummer, Name).
SYSTEMNIEDERLASSUNGEN: tuple[tuple[int, str], ...] = (
    (0, "Hauptgeschäftsstelle"), (10, "Strecke"), (11, "Vorkäufe"))


def art(nummer: int) -> Optional[tuple[str, str]]:
    """(Schluessel, Anzeige) der Art zu einer Nummer; ``None`` ausserhalb 0-19."""
    for von, bis, schluessel, anzeige in BEREICHE:
        if von <= nummer <= bis:
            return schluessel, anzeige
    return None


def vorschlagsname(nummer: int) -> str:
    """Name fuer eine neue Niederlassung, z. B. "Lieferantenlager_02" fuer Nummer 13."""
    for von, bis, _schluessel, anzeige in BEREICHE:
        if von <= nummer <= bis:
            return anzeige if von == bis else f"{anzeige}_{nummer - von + 1:02d}"
    raise ValueError(f"Niederlassung {nummer} liegt ausserhalb 0-{HOECHSTE_NUMMER}.")
