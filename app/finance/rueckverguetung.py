"""Genossenschaftliche Rückvergütung - der Rechenkern (M3, ADR-087, Schnitt 5).

Rechnet, bucht nicht. Grundlage sind gebuchte Umsaetze je Mitglied, Sparte und Steuersatz (aus dem Hauptbuch, siehe
``genossenschaft_rueckverguetung_service``). Vorstand und Aufsichtsrat beschliessen **einen** Satz je Sparte - innerhalb
einer Sparte gilt fuer alle Mitglieder derselbe Prozentsatz (R 22 KStR).

* **Bezugsgeschaeft** (Mitglied kauft bei der eG): Die Rückvergütung mindert nachtraeglich das Entgelt; die Umsatzsteuer
  der eG sinkt zum urspruenglichen Satz (§ 17 Abs. 1 UStG). Buchung: Erloesschmaelerung + Umsatzsteuer im Soll.
* **Absatzgeschaeft** (Mitglied liefert an die eG): Die Rückvergütung erhoeht nachtraeglich den Kaufpreis; die eG zieht
  Vorsteuer zum urspruenglichen Satz (auch Durchschnittssatz § 24 UStG). Buchung: Wareneinsatz + Vorsteuer im Soll.
* **Hoechstbetrag** (§ 22 KStG): abziehbar ist die Rückvergütung nur bis zum Ueberschuss aus dem Mitgliedergeschaeft -
  hier vereinfacht der Ueberschuss vor Rückvergütung im Verhaeltnis der Mitglieder- zu den Gesamtumsaetzen der
  begünstigten Sparten. Der Rest ist handelsrechtlich Aufwand, steuerlich nicht abziehbar (fachlicher Pruefpunkt).

Rundung: je Mitglied und Steuersatz kaufmaennisch auf den Cent, Steuer ebenso; Summen sind Summen der Zeilen.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

NULL = Decimal("0.00")
CENT = Decimal("0.01")
ARTEN = ("BEZUG", "ABSATZ")


def _cent(betrag: Decimal) -> Decimal:
    return betrag.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Sparte:
    name: str
    art: str
    konten: tuple[str, ...]
    satz: Decimal

    def __post_init__(self) -> None:
        if self.art not in ARTEN:
            raise ValueError(f"Sparte {self.name}: Art {self.art!r}; erlaubt {', '.join(ARTEN)}")
        if not self.konten:
            raise ValueError(f"Sparte {self.name}: keine Konten")
        if not Decimal("0") <= Decimal(str(self.satz)) <= Decimal("1"):
            raise ValueError(f"Sparte {self.name}: Satz muss zwischen 0 und 1 liegen")


def pruefe_sparten(sparten: list[Sparte]) -> None:
    """Ein Konto gehoert zu hoechstens einer Sparte - sonst waere ein Umsatz doppelt verguetet."""
    gesehen: dict[str, str] = {}
    for s in sparten:
        for konto in s.konten:
            if konto in gesehen:
                raise ValueError(f"Konto {konto} steht in den Sparten {gesehen[konto]} und {s.name}")
            gesehen[konto] = s.name
    namen = [s.name for s in sparten]
    if len(set(namen)) != len(namen):
        raise ValueError("Spartennamen muessen eindeutig sein")


@dataclass(frozen=True)
class Umsatz:
    """Gebuchter Nettoumsatz (Gutschriften und Stornos eingerechnet) auf einem Konto."""

    mitglied: str | None        # None = Nichtmitgliedergeschaeft
    konto: str
    netto: Decimal
    steuersatz: Decimal         # in Prozent, z. B. 19


@dataclass(frozen=True)
class Position:
    mitglied: str
    sparte: str
    art: str
    steuersatz: Decimal
    bemessung: Decimal
    satz: Decimal
    netto: Decimal
    steuer: Decimal

    @property
    def brutto(self) -> Decimal:
        return self.netto + self.steuer


@dataclass
class Rueckverguetung:
    positionen: list[Position] = field(default_factory=list)
    #: je Sparte: (Mitgliederumsatz, Gesamtumsatz)
    umsaetze: dict[str, tuple[Decimal, Decimal]] = field(default_factory=dict)

    @property
    def netto(self) -> Decimal:
        return sum((p.netto for p in self.positionen), NULL)

    @property
    def steuer(self) -> Decimal:
        return sum((p.steuer for p in self.positionen), NULL)

    @property
    def brutto(self) -> Decimal:
        return self.netto + self.steuer

    def je_mitglied(self) -> dict[str, Decimal]:
        summen: dict[str, Decimal] = defaultdict(lambda: NULL)
        for p in self.positionen:
            summen[p.mitglied] += p.brutto
        return dict(summen)

    @property
    def mitgliederumsatz(self) -> Decimal:
        return sum((m for m, _g in self.umsaetze.values()), NULL)

    @property
    def gesamtumsatz(self) -> Decimal:
        return sum((g for _m, g in self.umsaetze.values()), NULL)


def berechne(sparten: list[Sparte], umsaetze: list[Umsatz]) -> Rueckverguetung:
    """Rückvergütung je Mitglied, Sparte und Steuersatz. Nur positive Bemessung wird verguetet."""
    pruefe_sparten(sparten)
    zu_sparte = {konto: s for s in sparten for konto in s.konten}
    basis: dict[tuple[str, str, Decimal], Decimal] = defaultdict(lambda: NULL)
    ergebnis = Rueckverguetung(umsaetze={s.name: (NULL, NULL) for s in sparten})
    for u in umsaetze:
        sparte = zu_sparte.get(u.konto)
        if sparte is None:
            continue
        mitglieder, gesamt = ergebnis.umsaetze[sparte.name]
        netto = Decimal(str(u.netto))
        ergebnis.umsaetze[sparte.name] = (mitglieder + (netto if u.mitglied else NULL), gesamt + netto)
        if u.mitglied:
            basis[(u.mitglied, sparte.name, Decimal(str(u.steuersatz)))] += netto
    for (mitglied, name, steuersatz), bemessung in sorted(basis.items()):
        if bemessung <= NULL:
            continue
        sparte = next(s for s in sparten if s.name == name)
        netto = _cent(bemessung * Decimal(str(sparte.satz)))
        if netto == NULL:
            continue
        ergebnis.positionen.append(Position(
            mitglied=mitglied, sparte=name, art=sparte.art, steuersatz=steuersatz, bemessung=_cent(bemessung),
            satz=Decimal(str(sparte.satz)), netto=netto, steuer=_cent(netto * steuersatz / 100)))
    return ergebnis


@dataclass(frozen=True)
class Hoechstbetrag:
    ueberschuss_vor_rueckverguetung: Decimal
    mitgliederanteil: Decimal
    hoechstbetrag: Decimal
    rueckverguetung: Decimal

    @property
    def abziehbar(self) -> Decimal:
        return min(self.rueckverguetung, max(self.hoechstbetrag, NULL))

    @property
    def nicht_abziehbar(self) -> Decimal:
        return self.rueckverguetung - self.abziehbar


def hoechstbetrag(ueberschuss_vor_rueckverguetung: Decimal, rv: Rueckverguetung) -> Hoechstbetrag:
    """Steuerlicher Hoechstbetrag der Rückvergütung (§ 22 KStG, vereinfacht nach Umsatzverhaeltnis)."""
    ueberschuss = Decimal(str(ueberschuss_vor_rueckverguetung))
    anteil = (rv.mitgliederumsatz / rv.gesamtumsatz) if rv.gesamtumsatz > NULL else NULL
    return Hoechstbetrag(ueberschuss_vor_rueckverguetung=_cent(ueberschuss), mitgliederanteil=anteil,
                         hoechstbetrag=_cent(max(ueberschuss, NULL) * anteil), rueckverguetung=rv.netto)
