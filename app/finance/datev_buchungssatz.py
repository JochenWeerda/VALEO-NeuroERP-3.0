"""Journalbeleg -> DATEV-Buchungssaetze (M3, 30.11.2026). Rein, ohne Datenbank.

Ein DATEV-Buchungssatz hat genau ein Konto und ein Gegenkonto. Ein Journalbeleg hat beliebig viele Zeilen. Bis
30.11.2026 exportierte der Journalexport jede Zeile einzeln, mit der Konto-UUID statt der Nummer und ohne Gegenkonto -
nicht importierbar - und Erloes und Umsatzsteuer getrennt: Auf einem DATEV-Automatikkonto (SKR03 8400) haette DATEV die
Steuer ein zweites Mal gerechnet.

Jetzt, je Beleg:

1. **Personenkonto statt Sammelkonto**: Traegt eine Zeile ein Personenkonto (Debitor/Kreditor), steht es als Konto -
   DATEV bucht das Sammelkonto selbst.
2. **Steuer einrechnen**: Eine Zeile auf einem Steuerkonto (Umsatz- oder Vorsteuer eines Steuerschluessels) wird in die
   Bemessungszeilen desselben Schluessels auf derselben Seite eingerechnet; die Bemessungszeile geht brutto hinaus,
   mit dem Steuerschluessel als BU-Schluessel - auf einem Automatikkonto ohne BU-Schluessel (DATEV rechnet selbst).
   Die Steuer verteilt sich bei mehreren Bemessungszeilen nach deren Anteil, der Rundungsrest auf die letzte.
   Findet eine Steuerzeile keine Bemessung, bleibt sie eine eigene Zeile und wird gemeldet.
3. **Paaren**: Soll- und Habenzeilen werden der Reihe nach gegeneinander aufgeloest; die Summe je Konto bleibt gleich.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal

NULL = Decimal("0.00")
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Zeile:
    konto: str
    soll: Decimal
    haben: Decimal
    partner_konto: str | None = None
    tax_code: str | None = None
    text: str = ""
    kostenstelle: str | None = None


@dataclass(frozen=True)
class Steuerschluessel:
    code: str
    satz: Decimal                   # Prozent
    steuerkonto: str | None         # Umsatzsteuer- bzw. Vorsteuerkonto
    bemessungskonto: str | None     # Erloes- bzw. Aufwandskonto


@dataclass(frozen=True)
class Buchungssatz:
    umsatz: Decimal
    soll_konto: str
    haben_konto: str
    bu: str = ""
    text: str = ""
    kost1: str = ""


@dataclass
class Ergebnis:
    saetze: list[Buchungssatz] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)


@dataclass
class _Posten:
    konto: str
    seite: str          # "S" oder "H"
    betrag: Decimal
    bu: str = ""
    text: str = ""
    code: str | None = None
    kost: str = ""


def _cent(betrag: Decimal) -> Decimal:
    return betrag.quantize(CENT, rounding=ROUND_HALF_UP)


def zerlege(zeilen: list[Zeile], schluessel: list[Steuerschluessel], automatik: set[str],
            belegtext: str = "") -> Ergebnis:
    """Die Buchungssaetze eines ausgeglichenen Belegs."""
    ergebnis = Ergebnis()
    steuerkonten = {s.steuerkonto: s for s in schluessel if s.steuerkonto}
    bemessung_zu = {s.bemessungskonto: s.code for s in schluessel if s.bemessungskonto}
    posten: list[_Posten] = []
    steuer: list[tuple[_Posten, Steuerschluessel]] = []
    for z in zeilen:
        betrag = Decimal(str(z.soll)) - Decimal(str(z.haben))
        if betrag == 0:
            continue
        p = _Posten(konto=z.partner_konto or z.konto, seite="S" if betrag > 0 else "H", betrag=abs(betrag),
                    text=z.text or belegtext, code=z.tax_code or bemessung_zu.get(z.konto),
                    kost=z.kostenstelle or "")
        key = steuerkonten.get(z.konto)
        if key is not None and not z.partner_konto:
            steuer.append((p, key))
        else:
            posten.append(p)
    for st, key in steuer:
        basis = [p for p in posten if p.code == key.code and p.seite == st.seite and p.konto not in steuerkonten]
        if not basis:
            ergebnis.hinweise.append(f"Steuerzeile {st.konto} ({st.betrag}) ohne Bemessungszeile - einzeln exportiert")
            posten.append(st)
            continue
        summe = sum((p.betrag for p in basis), NULL)
        rest = st.betrag
        for i, p in enumerate(basis):
            anteil = rest if i == len(basis) - 1 else _cent(st.betrag * p.betrag / summe)
            rest -= anteil
            p.betrag += anteil
            p.bu = "" if p.konto in automatik else key.code
    soll = [replace(p) for p in posten if p.seite == "S"]
    haben = [replace(p) for p in posten if p.seite == "H"]
    if sum((p.betrag for p in soll), NULL) != sum((p.betrag for p in haben), NULL):
        ergebnis.hinweise.append("Beleg nicht ausgeglichen - nicht exportiert")
        return ergebnis
    i = j = 0
    while i < len(soll) and j < len(haben):
        s, h = soll[i], haben[j]
        menge = min(s.betrag, h.betrag)
        ergebnis.saetze.append(Buchungssatz(umsatz=menge, soll_konto=s.konto, haben_konto=h.konto,
                                            bu=s.bu or h.bu, text=(s.text or h.text)[:60], kost1=s.kost or h.kost))
        s.betrag -= menge
        h.betrag -= menge
        if s.betrag == 0:
            i += 1
        if h.betrag == 0:
            j += 1
    return ergebnis
