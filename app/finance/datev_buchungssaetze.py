"""Buchungssaetze fuer den DATEV-Buchungsstapel: jeder Beleg als Folge von Konto/Gegenkonto-Paaren (M3, Schnitt 9).

DATEV kennt keinen mehrzeiligen Beleg, sondern nur Saetze "Umsatz, Soll/Haben, Konto, Gegenkonto". Ein Beleg mit
mehreren Soll- und Habenzeilen (Verwendung des Bilanzgewinns, Mitgliederabrechnung, Saldenvortrag) wird deshalb
zerlegt: Soll- und Habenzeilen werden der Reihe nach gegeneinander verrechnet, jeder Satz traegt den kleineren der
beiden Restbetraege. Das ergibt hoechstens ``Soll + Haben - 1`` Saetze, jede Zeile ist mit ihrem vollen Betrag
enthalten, und kein Satz braucht ein Hilfskonto. Ein unausgeglichener Beleg wird nicht exportiert.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

CENT = Decimal("0.01")
NULL = Decimal("0.00")


@dataclass(frozen=True)
class Belegzeile:
    konto: str
    soll: Decimal
    haben: Decimal
    kostenstelle: str | None = None
    text: str | None = None


@dataclass(frozen=True)
class Buchungssatz:
    """Ein DATEV-Satz: ``betrag`` im Soll auf ``konto``, im Haben auf ``gegenkonto``."""

    betrag: Decimal
    konto: str
    gegenkonto: str
    kostenstelle: str | None
    text: str | None


class BelegNichtAusgeglichen(ValueError):
    pass


def buchungssaetze(zeilen: list[Belegzeile]) -> list[Buchungssatz]:
    """Zerlegt einen Beleg in DATEV-Saetze; die Reihenfolge der Zeilen bleibt erhalten."""
    soll: list[list] = []
    haben: list[list] = []
    for zeile in zeilen:
        netto = (Decimal(str(zeile.soll or 0)) - Decimal(str(zeile.haben or 0))).quantize(CENT)
        if netto > NULL:
            soll.append([zeile, netto])
        elif netto < NULL:
            haben.append([zeile, -netto])
    summe_soll = sum((rest for _, rest in soll), NULL)
    summe_haben = sum((rest for _, rest in haben), NULL)
    if summe_soll != summe_haben:
        raise BelegNichtAusgeglichen(f"Soll {summe_soll:.2f} und Haben {summe_haben:.2f} weichen ab.")
    saetze: list[Buchungssatz] = []
    i = j = 0
    while i < len(soll) and j < len(haben):
        s_zeile, s_rest = soll[i]
        h_zeile, h_rest = haben[j]
        betrag = min(s_rest, h_rest)
        saetze.append(Buchungssatz(
            betrag=betrag, konto=s_zeile.konto, gegenkonto=h_zeile.konto,
            # Die Kostenstelle haengt an der Erfolgszeile; steht sie nur auf der Habenseite, gilt sie dort.
            kostenstelle=s_zeile.kostenstelle or h_zeile.kostenstelle,
            text=s_zeile.text or h_zeile.text))
        soll[i][1] -= betrag
        haben[j][1] -= betrag
        if soll[i][1] == NULL:
            i += 1
        if haben[j][1] == NULL:
            j += 1
    return saetze
