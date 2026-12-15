"""Buchungssaetze fuer den DATEV-Buchungsstapel: jeder Beleg als Folge von Konto/Gegenkonto-Paaren (M3, Schnitt 9).

DATEV kennt keinen mehrzeiligen Beleg, sondern nur Saetze "Umsatz, Soll/Haben, Konto, Gegenkonto, BU-Schluessel". Ein
Beleg mit mehreren Soll- und Habenzeilen (Verwendung des Bilanzgewinns, Mitgliederabrechnung, Saldenvortrag) wird
deshalb zerlegt: Soll- und Habenzeilen werden der Reihe nach gegeneinander verrechnet, jeder Satz traegt den kleineren
der beiden Restbetraege. Jede Zeile ist mit ihrem vollen Betrag enthalten, kein Satz braucht ein Hilfskonto, und ein
unausgeglichener Beleg wird nicht exportiert.

**Umsatz- und Vorsteuer** (01.12.2026): Das Steuerkonto eines Steuerschluessels (SKR03 1776, 1771, 1576, 1571) ist in
DATEV ein Automatikkonto - direkt darauf gebucht wird nicht; DATEV rechnet die Steuer aus dem Bruttobetrag des
Erloes- oder Aufwandskontos und dem BU-Schluessel heraus. Eine Steuerzeile wird deshalb mit ihrer Bemessungsgrundlage
auf derselben Seite zum Bruttobetrag zusammengefasst und traegt den Code des Steuerschluessels als BU-Schluessel.
Geprueft wird zweimal: vorher, dass Satz mal Grundlage die gebuchte Steuer ergibt; nachher, dass die Steuer, die DATEV
aus den zerlegten Saetzen herausrechnet, centgenau die gebuchte ist. Sonst wird der Beleg nicht exportiert.

**Automatikkonten** (Erloes-/Aufwandskonten, auf denen DATEV die Steuer selbst rechnet, z. B. SKR03 8400): welche das
sind, entscheidet die Kanzlei (``chart_of_accounts.datev_automatikkonto``). Dorthin geht der Bruttobetrag **ohne**
BU-Schluessel - mit Schluessel rechnete DATEV die Steuer doppelt bzw. lehnte den Satz ab. Eine Buchung ohne Steuer auf
einem Automatikkonto (Umbuchung, Storno ohne Steuer) traegt BU 40, sonst erfaende DATEV eine Steuer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
NULL = Decimal("0.00")
HUNDERT = Decimal("100")
#: DATEV-BU-Schluessel "Aufhebung der Automatik": direkte Buchung auf ein Steuerkonto ohne Steuerfall (Saldenvortrag,
#: Umbuchung der Zahllast, Zahlung an das Finanzamt).
AUFHEBUNG_DER_AUTOMATIK = "40"


@dataclass(frozen=True)
class Belegzeile:
    konto: str
    soll: Decimal
    haben: Decimal
    kostenstelle: str | None = None
    text: str | None = None


@dataclass(frozen=True)
class Steuerkonto:
    """Ein Steuerkonto und der Schluessel, zu dem es gehoert (``tax_keys``): Code = BU-Schluessel."""
    code: str
    satz: Decimal
    basiskonto: str | None = None  # Erloes- bzw. Aufwandskonto des Schluessels
    freigegebener_bu: str | None = None


@dataclass(frozen=True)
class Buchungssatz:
    """Ein DATEV-Satz: ``betrag`` im Soll auf ``konto``, im Haben auf ``gegenkonto``; ``bu`` = BU-Schluessel."""

    betrag: Decimal
    konto: str
    gegenkonto: str
    kostenstelle: str | None
    text: str | None
    bu: str | None = None


class BelegNichtAusgeglichen(ValueError):
    pass


class SteuerNichtKonsistent(ValueError):
    """Die Steuer eines Belegs laesst sich nicht als DATEV-Satz mit BU-Schluessel abbilden."""


@dataclass
class _Posten:
    zeile: Belegzeile
    betrag: Decimal
    steuerkonto: list[Steuerkonto] = field(default_factory=list)
    bu: str | None = None
    satz: Decimal | None = None
    steuer: Decimal = NULL
    teile: list[Decimal] = field(default_factory=list)


def _cent(wert: Decimal) -> Decimal:
    return wert.quantize(CENT, rounding=ROUND_HALF_UP)


def _herausgerechnet(brutto: Decimal, satz: Decimal) -> Decimal:
    """Die Steuer, die DATEV aus einem Bruttobetrag mit BU-Schluessel herausrechnet."""
    return _cent(brutto * satz / (HUNDERT + satz))


def _verteile(steuer: Decimal, grundlagen: list[Decimal]) -> list[Decimal]:
    """Steuer nach dem Verhaeltnis der Grundlagen, Restcent nach groesstem Rest."""
    summe = sum(grundlagen, NULL)
    roh = [steuer * g / summe for g in grundlagen]
    anteile = [r.quantize(CENT, rounding="ROUND_DOWN") for r in roh]
    rest = int((steuer - sum(anteile, NULL)) / CENT)
    for i in sorted(range(len(roh)), key=lambda k: roh[k] - anteile[k], reverse=True)[:rest]:
        anteile[i] += CENT
    return anteile


def _passt(grundlage: Decimal, steuer: Decimal, satz: Decimal, zeilen: int) -> bool:
    # Je Position gerundet: hoechstens ein Cent Abweichung je Grundlagenzeile.
    return abs(_cent(grundlage * satz / HUNDERT) - steuer) <= CENT * zeilen


def _fasse_steuer_zusammen(seite: list[_Posten], konten_des_belegs: set[str]) -> list[_Posten]:
    """Steuerzeilen einer Seite in ihre Bemessungsgrundlage einrechnen.

    Beruehrt der Beleg kein Erloes- oder Aufwandskonto der Schluessel des Steuerkontos, ist er kein Steuerfall: Die
    Steuerzeile bleibt ein eigener Satz mit BU 40. Beruehrt er eines und die Steuer passt nicht, wird nicht exportiert.
    """
    grundlagen = [p for p in seite if not p.steuerkonto]
    for posten in [p for p in seite if p.steuerkonto]:
        frei = [p for p in grundlagen if p.bu is None]
        irgendeine = any(_passt(sum((p.betrag for p in k), NULL), posten.betrag, s.satz, len(k))
                         for s in posten.steuerkonto for k in [[p] for p in frei] + ([frei] if frei else []))
        if not {s.basiskonto for s in posten.steuerkonto} & konten_des_belegs and not irgendeine:
            posten.bu = AUFHEBUNG_DER_AUTOMATIK
            grundlagen.append(posten)
            continue
        treffer: list[tuple[Steuerkonto, list[_Posten]]] = []
        for schluessel in posten.steuerkonto:
            frei = [p for p in grundlagen if p.bu is None]

            def passt(kandidat: list[_Posten], s: Steuerkonto = schluessel) -> bool:
                return bool(kandidat) and _passt(sum((p.betrag for p in kandidat), NULL), posten.betrag, s.satz,
                                                 len(kandidat))

            # Vorrang: das Erloes-/Aufwandskonto des Schluessels; dann genau eine passende Zeile; dann alle zusammen.
            # Passen mehrere einzelne Zeilen, ist die Grundlage mehrdeutig - geraten wird nicht.
            basis = [p for p in frei if p.zeile.konto == schluessel.basiskonto]
            einzeln = [[p] for p in frei if passt([p])]
            if passt(basis):
                treffer.append((schluessel, basis))
            elif len(einzeln) == 1:
                treffer.append((schluessel, einzeln[0]))
            elif len(einzeln) > 1:
                treffer.extend((schluessel, k) for k in einzeln)
            elif passt(frei):
                treffer.append((schluessel, frei))
        if len({(s.code, tuple(id(p) for p in k)) for s, k in treffer}) != 1:
            grund = "keine passende" if not treffer else "keine eindeutige"
            raise SteuerNichtKonsistent(
                f"Steuerzeile {posten.zeile.konto} ({posten.betrag:.2f}): {grund} Bemessungsgrundlage auf derselben "
                "Seite - Steuer und Grundlage passen nicht zum Satz des Steuerschluessels.")
        schluessel, kandidat = treffer[0]
        for p, anteil in zip(kandidat, _verteile(posten.betrag, [p.betrag for p in kandidat]), strict=True):
            p.betrag += anteil
            bu = schluessel.freigegebener_bu if p.zeile.konto == schluessel.basiskonto else None
            p.bu, p.satz, p.steuer = bu or schluessel.code, schluessel.satz, anteil
    return grundlagen


def _ausgabe_bu(posten: _Posten, automatikkonten: frozenset[str] | set[str]) -> str | None:
    """Auf einem Automatikkonto rechnet DATEV die Steuer selbst - der Steuerschluessel geht dann nicht mit."""
    if posten.satz is not None and posten.zeile.konto in automatikkonten:
        return None
    return posten.bu


def buchungssaetze(zeilen: list[Belegzeile],
                   steuerkonten: dict[str, list[Steuerkonto]] | None = None,
                   automatikkonten: frozenset[str] | set[str] = frozenset()) -> list[Buchungssatz]:
    """Zerlegt einen Beleg in DATEV-Saetze; die Reihenfolge der Zeilen bleibt erhalten.

    ``steuerkonten``: Kontonummer -> Steuerschluessel, zu denen das Konto als Umsatz- oder Vorsteuerkonto gehoert.
    ``automatikkonten``: Kontonummern der DATEV-Automatikkonten des Mandanten.
    """
    steuerkonten = steuerkonten or {}
    soll: list[_Posten] = []
    haben: list[_Posten] = []
    for zeile in zeilen:
        netto = (Decimal(str(zeile.soll or 0)) - Decimal(str(zeile.haben or 0))).quantize(CENT)
        if netto:
            ziel = soll if netto > NULL else haben
            ziel.append(_Posten(zeile, abs(netto), list(steuerkonten.get(zeile.konto, ()))))
    summe_soll = sum((p.betrag for p in soll), NULL)
    summe_haben = sum((p.betrag for p in haben), NULL)
    if summe_soll != summe_haben:
        raise BelegNichtAusgeglichen(f"Soll {summe_soll:.2f} und Haben {summe_haben:.2f} weichen ab.")
    konten = {z.konto for z in zeilen}
    soll, haben = _fasse_steuer_zusammen(soll, konten), _fasse_steuer_zusammen(haben, konten)
    for p in soll + haben:
        if p.zeile.konto in automatikkonten and p.bu is None:
            p.bu = AUFHEBUNG_DER_AUTOMATIK  # keine Steuer gebucht - DATEV darf keine herausrechnen

    saetze: list[Buchungssatz] = []
    rest_soll = [p.betrag for p in soll]
    rest_haben = [p.betrag for p in haben]
    i = j = 0
    while i < len(soll) and j < len(haben):
        s, h = soll[i], haben[j]
        if s.bu and h.bu and (s.bu != h.bu or s.satz is not None):
            raise SteuerNichtKonsistent(f"Ein Satz {s.zeile.konto} an {h.zeile.konto} traefe zwei BU-Schluessel "
                                        f"({s.bu}, {h.bu}) - DATEV kennt je Satz nur einen.")
        betrag = min(rest_soll[i], rest_haben[j])
        saetze.append(Buchungssatz(
            betrag=betrag, konto=s.zeile.konto, gegenkonto=h.zeile.konto,
            # Die Kostenstelle haengt an der Erfolgszeile; steht sie nur auf der Habenseite, gilt sie dort.
            kostenstelle=s.zeile.kostenstelle or h.zeile.kostenstelle,
            text=s.zeile.text or h.zeile.text, bu=_ausgabe_bu(s, automatikkonten) or _ausgabe_bu(h, automatikkonten)))
        if s.bu or h.bu:
            (s if s.bu else h).teile.append(betrag)
        rest_soll[i] -= betrag
        rest_haben[j] -= betrag
        if rest_soll[i] == NULL:
            i += 1
        if rest_haben[j] == NULL:
            j += 1
    for p in soll + haben:
        if p.bu and p.satz is not None:
            datev = sum((_herausgerechnet(t, p.satz) for t in p.teile), NULL)
            if datev != p.steuer:
                raise SteuerNichtKonsistent(
                    f"{p.zeile.konto} mit BU {p.bu}: nach der Zerlegung rechnet DATEV {datev:.2f} Steuer heraus, "
                    f"gebucht sind {p.steuer:.2f}.")
    return saetze
