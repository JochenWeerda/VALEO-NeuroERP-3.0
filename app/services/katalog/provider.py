"""Provider-Schnittstelle fuer externe Katalogquellen (ADR artikelvarianten-katalogquellen-20261215, Punkt 19).

Ein Provider ruft die Rohsaetze seiner Quelle ab (``abrufen``) und normalisiert jeden Rohsatz zu einem
``KatalogSatz``. Die Pruefsumme des Laufs bildet ``rohdaten_pruefsumme`` ueber die kanonische JSON-Form aller
Rohsaetze - unabhaengig von Reihenfolge und Formatierung der Quelle.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional, Protocol

EINTRAGSTYPEN = ("psm_mittel", "sorte", "produkt", "preis", "sorteneigenschaft")
STATUS = ("aktiv", "abgelaufen", "widerrufen", "entfallen")


@dataclass(frozen=True)
class Rohstand:
    """Ergebnis eines Abrufs: Stand der Quelle (falls gemeldet) und die Rohsaetze."""

    stand: Optional[str]
    saetze: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class KatalogSatz:
    eintragstyp: str
    externe_id: str
    bezeichnung: str
    daten: dict[str, Any]
    gueltig_bis: Optional[date] = None
    status: str = "aktiv"

    def __post_init__(self) -> None:
        if self.eintragstyp not in EINTRAGSTYPEN:
            raise ValueError(f"Eintragstyp {self.eintragstyp!r} unbekannt")
        if self.status not in STATUS:
            raise ValueError(f"Status {self.status!r} unbekannt")
        if not self.externe_id.strip():
            raise ValueError("Externe ID fehlt")


class Provider(Protocol):
    quelle: str

    def abrufen(self) -> Rohstand: ...

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]: ...


def kanonisch(wert: Any) -> str:
    return json.dumps(wert, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def pruefsumme(wert: Any) -> str:
    return hashlib.sha256(kanonisch(wert).encode("utf-8")).hexdigest()


def rohdaten_pruefsumme(saetze: list[dict[str, Any]]) -> str:
    """SHA-256 ueber die sortierte kanonische Form - gleiche Daten in anderer Reihenfolge ergeben dieselbe Summe."""
    return pruefsumme(sorted(kanonisch(s) for s in saetze))
