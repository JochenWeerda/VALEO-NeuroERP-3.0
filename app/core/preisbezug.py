"""Preisnormierung, Einstandspreis und Kennzahlen im Kalkulationspreisbezug (Spec preisbezug-saatguteinheiten, PR 2).

Fachgrundlage: ``docs/specs/stammdaten/preisbezug-saatguteinheiten-20261210.md`` Abschnitt 1.

Ein Preis gilt immer **je Bezugsmenge einer Einheit** - so steht er am Beleg (``unit_price`` je
``price_unit_quantity`` x ``unit``): 285 EUR je 1 t, 12,40 EUR je 100 kg, 3,10 EUR je 1 EH. Damit EK, Einstand und
VK vergleichbar sind, werden sie auf den **Kalkulationspreisbezug** des Artikels gebracht (Duenger EUR/dt, Getreide
EUR/t, EH-Saatgut EUR/EH). Die Umrechnung kommt aus ``agrar_units``: global fuer Masse und Volumen, ueber die
Gebindeleiter des Artikels oder der Partie fuer Zaehleinheiten. **Keine Umrechnung ohne belegten Faktor** - fehlt
er, wird nicht geraten, sondern ``PreisbezugNichtRechenbar`` gemeldet.

Reine Rechnung ohne Datenbank. Gerechnet wird exakt; gerundet wird nur fuer Anzeige und Abbild (``gerundet``).
Jede Normierung traegt ihren Rechenweg und die Version dieser Logik, damit ein gebuchter Beleg auch nach spaeteren
Stammdaten- oder Logikaenderungen nachvollziehbar bleibt (Spec 1.7, Unveraenderbarkeit).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any, Optional, Protocol, Sequence

from app.core.agrar_units import globaler_faktor, normalisiere

#: Version der Preisbezugslogik; steht in jedem Belegabbild. Bei jeder fachlichen Aenderung erhoehen.
PREISBEZUG_VERSION = "preisbezug-1"

CENT = Decimal("0.01")
PROZENT = Decimal("0.01")
#: Genauigkeit gespeicherter Preise im Abbild (Preise je dt/EH haben oft mehr als zwei Stellen).
PREIS_STELLEN = Decimal("0.0001")


class PreisbezugNichtRechenbar(ValueError):
    """Der Preis laesst sich ohne belegten Faktor nicht in den Zielbezug umrechnen."""


class Umrechnung(Protocol):
    """``ArtikelEinheiten`` oder ``ChargenEinheiten``: wie viele ``ziel`` sind eine ``quelle``."""

    def faktor(self, quelle: str, ziel: str) -> Optional[Decimal]: ...


def _faktor(quelle: str, ziel: str, profil: Optional[Umrechnung]) -> Optional[Decimal]:
    return profil.faktor(quelle, ziel) if profil is not None else globaler_faktor(quelle, ziel)


def _zahl(wert: Decimal) -> str:
    """Deutsche Schreibweise ohne ueberfluessige Nullen: 0,1 / 28,5 / 1000."""
    text = format(wert.normalize(), "f")
    return text.replace(".", ",")


@dataclass(frozen=True)
class Preis:
    """Ein Betrag je ``bezugsmenge`` x ``einheit`` (EUR)."""

    betrag: Decimal
    einheit: str
    bezugsmenge: Decimal = Decimal(1)

    def __post_init__(self) -> None:
        if self.bezugsmenge <= 0:
            raise ValueError("Preisbezugsmenge muss positiv sein")
        if not (self.einheit or "").strip():
            raise ValueError("Preis ohne Einheit")

    @property
    def je_einheit(self) -> Decimal:
        """Preis je **einer** Einheit."""
        return self.betrag / self.bezugsmenge

    def text(self) -> str:
        menge = "" if self.bezugsmenge == 1 else f"{_zahl(self.bezugsmenge)} "
        return f"{_zahl(self.betrag)} EUR/{menge}{self.einheit}"

    def abbild(self) -> dict[str, str]:
        return {"betrag": str(self.betrag), "einheit": self.einheit, "bezugsmenge": str(self.bezugsmenge)}


@dataclass(frozen=True)
class Normierung:
    """Ein Preis im Zielbezug mit dem Weg dorthin.

    ``faktor`` ist die Menge der Originaleinheit in **einer** Zieleinheit (t je dt = 0,1); der normierte Preis ist
    Originalpreis je Einheit mal ``faktor``.
    """

    original: Preis
    ergebnis: Preis
    faktor: Decimal

    @property
    def rechenweg(self) -> str:
        z, q = self.ergebnis.einheit, self.original.einheit
        if self.original.bezugsmenge == 1 and self.faktor == 1:
            return f"{self.original.text()} = {_zahl(gerundet(self.ergebnis.betrag, PREIS_STELLEN))} EUR/{z}"
        schritt = "" if self.original.bezugsmenge == 1 else f" / {_zahl(self.original.bezugsmenge)}"
        return (f"{self.original.text()}{schritt} x {_zahl(self.faktor)} {q}/{z} = "
                f"{_zahl(gerundet(self.ergebnis.betrag, PREIS_STELLEN))} EUR/{z}")

    def abbild(self) -> dict[str, Any]:
        return {"version": PREISBEZUG_VERSION, "original": self.original.abbild(),
                "kalkulation": {"betrag": str(gerundet(self.ergebnis.betrag, PREIS_STELLEN)),
                                "einheit": self.ergebnis.einheit},
                "faktor": str(self.faktor), "rechenweg": self.rechenweg}


def normiere(preis: Preis, ziel_einheit: str, profil: Optional[Umrechnung] = None) -> Normierung:
    """``preis`` auf je **eine** ``ziel_einheit`` bringen (Lieferantenbezug -> Kalkulationsbezug)."""
    ziel = normalisiere(ziel_einheit)
    faktor = _faktor(ziel, preis.einheit, profil)
    if faktor is None:
        raise PreisbezugNichtRechenbar(
            f"{preis.text()} laesst sich nicht in EUR/{ziel_einheit} umrechnen: zwischen {preis.einheit} und "
            f"{ziel_einheit} ist kein Faktor hinterlegt.")
    return Normierung(preis, Preis(preis.je_einheit * faktor, ziel_einheit), faktor)


class Herkunft(str, Enum):
    """Spec 1.2: tatsaechlich aus Belegen, kalkulatorisch aus Vorgaben."""

    TATSAECHLICH = "tatsaechlich"
    KALKULATORISCH = "kalkulatorisch"


@dataclass(frozen=True)
class Nebenkosten:
    """Beschaffungsnebenkosten (Fracht, Maut, Energiezuschlag ...) - je Menge **oder** pauschal je Position."""

    art: str
    herkunft: Herkunft
    preis: Optional[Preis] = None
    pauschal: Optional[Decimal] = None

    def __post_init__(self) -> None:
        if (self.preis is None) == (self.pauschal is None):
            raise ValueError(f"Nebenkosten {self.art!r}: entweder Preis je Menge oder Pauschalbetrag angeben")


@dataclass(frozen=True)
class Bestandteil:
    nebenkosten: Nebenkosten
    je_einheit: Decimal  # im Zielbezug
    rechenweg: str


@dataclass(frozen=True)
class Einstand:
    """Einstandspreis = normierter EK + Nebenkosten, alles je einer Kalkulationseinheit."""

    ek: Normierung
    bestandteile: tuple[Bestandteil, ...]

    @property
    def einheit(self) -> str:
        return self.ek.ergebnis.einheit

    @property
    def preis(self) -> Preis:
        return Preis(self.ek.ergebnis.betrag + sum((b.je_einheit for b in self.bestandteile), Decimal(0)),
                     self.einheit)

    @property
    def herkunft(self) -> Herkunft:
        """Kalkulatorisch, sobald ein Bestandteil aus einer Vorgabe stammt."""
        if any(b.nebenkosten.herkunft is Herkunft.KALKULATORISCH for b in self.bestandteile):
            return Herkunft.KALKULATORISCH
        return Herkunft.TATSAECHLICH

    def abbild(self) -> dict[str, Any]:
        return {"version": PREISBEZUG_VERSION, "einheit": self.einheit, "herkunft": self.herkunft.value,
                "ek": self.ek.abbild(),
                "nebenkosten": [{"art": b.nebenkosten.art, "herkunft": b.nebenkosten.herkunft.value,
                                 "je_einheit": str(gerundet(b.je_einheit, PREIS_STELLEN)), "rechenweg": b.rechenweg}
                                for b in self.bestandteile],
                "einstand": str(gerundet(self.preis.betrag, PREIS_STELLEN))}


def einstandspreis(ek: Preis, ziel_einheit: str, nebenkosten: Sequence[Nebenkosten] = (), *,
                   menge: Optional[Decimal] = None, profil: Optional[Umrechnung] = None) -> Einstand:
    """Einstandspreis je ``ziel_einheit``.

    ``menge`` ist die Positionsmenge **in der Zieleinheit**; sie wird nur gebraucht, um Pauschalbetraege (z. B.
    Fracht 120 EUR fuer die Lieferung) auf die Einheit zu verteilen.
    """
    normiert = normiere(ek, ziel_einheit, profil)
    teile = []
    for nk in nebenkosten:
        if nk.preis is not None:
            n = normiere(nk.preis, ziel_einheit, profil)
            teile.append(Bestandteil(nk, n.ergebnis.betrag, n.rechenweg))
            continue
        if menge is None or menge <= 0:
            raise PreisbezugNichtRechenbar(
                f"Nebenkosten {nk.art!r} sind pauschal ({_zahl(nk.pauschal)} EUR); ohne Positionsmenge in "
                f"{ziel_einheit} lassen sie sich nicht je Einheit verteilen.")
        je = nk.pauschal / menge
        teile.append(Bestandteil(nk, je, f"{_zahl(nk.pauschal)} EUR / {_zahl(menge)} {ziel_einheit} = "
                                         f"{_zahl(gerundet(je, PREIS_STELLEN))} EUR/{ziel_einheit}"))
    return Einstand(normiert, tuple(teile))


@dataclass(frozen=True)
class Kennzahlen:
    """Spec 1.3 - je Kalkulationseinheit; ``None``, wo durch null geteilt wuerde."""

    einheit: str
    einstand: Decimal
    vk: Decimal
    rohertrag: Decimal
    spanne_prozent: Optional[Decimal]  # Rohertrag in % vom VK
    aufschlag_prozent: Optional[Decimal]  # Rohertrag in % vom Einstand

    def rohertrag_position(self, menge: Decimal) -> Decimal:
        """Rohertrag der Position; ``menge`` in der Kalkulationseinheit."""
        return gerundet(self.rohertrag * menge, CENT)

    def abbild(self) -> dict[str, Any]:
        def p(w: Optional[Decimal]) -> Optional[str]:
            return None if w is None else str(gerundet(w, PROZENT))

        return {"version": PREISBEZUG_VERSION, "einheit": self.einheit,
                "einstand": str(gerundet(self.einstand, PREIS_STELLEN)), "vk": str(gerundet(self.vk, PREIS_STELLEN)),
                "rohertrag": str(gerundet(self.rohertrag, PREIS_STELLEN)),
                "spanne_prozent": p(self.spanne_prozent), "aufschlag_prozent": p(self.aufschlag_prozent)}


def kennzahlen(einstand: Preis, vk: Preis, profil: Optional[Umrechnung] = None) -> Kennzahlen:
    """Rohertrag, Spanne und Aufschlag; der VK wird in den Bezug des Einstands gebracht."""
    e = normiere(einstand, einstand.einheit, profil).ergebnis.betrag
    v = normiere(vk, einstand.einheit, profil).ergebnis.betrag
    roh = v - e
    return Kennzahlen(einstand.einheit, e, v, roh,
                      roh / v * 100 if v else None,
                      roh / e * 100 if e else None)


def gerundet(wert: Decimal, stellen: Decimal = CENT) -> Decimal:
    """Kaufmaennisch runden - nur fuer Anzeige und Abbild, nie fuer Zwischenwerte."""
    return wert.quantize(stellen, rounding=ROUND_HALF_UP)
