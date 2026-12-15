"""Produktivmarke: schuetzt Mandanten im Produktivbetrieb vor destruktiven Testdaten-Bereinigungen (ADR 08.12.2026).

Solange VALEO in Entwicklung ist, entfernen Folgemigrationen fachlich falsche Testdaten. Ab Go-live traegt jeder
produktive Mandant ``domain_shared.system_properties`` mit dem Schluessel ``produktivstart`` (Datum). Eine
Bereinigung prueft die Marke **vor** dem Loeschen und bricht ab, statt einen produktiven Mandanten anzufassen.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import text

SCHLUESSEL = "produktivstart"


class ProduktivmarkeGesetzt(RuntimeError):
    """Destruktive Bereinigung abgebrochen: mindestens ein betroffener Mandant ist produktiv."""


def produktive_mandanten(verbindung: Any) -> set[str]:
    return {str(r[0]) for r in verbindung.execute(text(
        "SELECT DISTINCT tenant_id FROM domain_shared.system_properties WHERE property_key = :k "
        "AND coalesce(trim(property_value), '') <> ''"), {"k": SCHLUESSEL})}


def verlange_keine_produktivmarke(verbindung: Any, betroffene: Optional[Iterable[str]] = None, *,
                                  zweck: str) -> None:
    """Bricht ab, wenn ein betroffener Mandant (ohne Angabe: irgendein Mandant) die Produktivmarke traegt."""
    produktiv = produktive_mandanten(verbindung)
    treffer = produktiv if betroffene is None else produktiv & {str(t) for t in betroffene}
    if treffer:
        raise ProduktivmarkeGesetzt(
            f"{zweck}: abgebrochen - Mandant(en) im Produktivbetrieb: {', '.join(sorted(treffer)[:5])}")
