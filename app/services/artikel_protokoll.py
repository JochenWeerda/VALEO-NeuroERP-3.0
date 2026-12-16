"""Aenderungsprotokoll des Artikelstamms (ADR artikelvarianten-katalogquellen-20261215, Punkt 15; A2a).

Jede Aenderung an Vorlage, Handelsartikel, Kennung, Umrechnung und Katalogübernahme: Feld, alter und neuer Wert,
Akteur, Zeitpunkt, Grund, Quelle. Die Tabelle nimmt nur Anfuegungen an (Trigger); der Artikel selbst ist ueber das
Protokoll versioniert.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

OBJEKTE = ("artikel", "vorlage", "kennung", "umrechnung", "katalog")
QUELLEN = ("hand", "import", "katalog", "vorlage")


def _json(wert: Any) -> Optional[str]:
    if wert is None:
        return None

    def einfach(w: Any) -> Any:
        if isinstance(w, Decimal):
            return float(w) if w != w.to_integral_value() else int(w)
        if isinstance(w, (date, datetime)):
            return w.isoformat()
        return str(w)

    return json.dumps(wert, ensure_ascii=False, default=einfach, sort_keys=True)


def protokollieren(db: Session, tenant_id: str, objekt_typ: str, objekt_id: str, feld: str, alt: Any, neu: Any,
                   akteur: str, *, quelle: str = "hand", grund: Optional[str] = None) -> None:
    if objekt_typ not in OBJEKTE or quelle not in QUELLEN:
        raise ValueError(f"Protokoll: Objekt {objekt_typ!r} oder Quelle {quelle!r} unbekannt")
    db.execute(text(
        "INSERT INTO domain_inventory.artikel_aenderungen (tenant_id, objekt_typ, objekt_id, feld, alt, neu, grund, "
        "quelle, akteur) VALUES (:t, :o, :id, :f, CAST(:alt AS jsonb), CAST(:neu AS jsonb), :g, :q, :a)"),
        {"t": tenant_id, "o": objekt_typ, "id": objekt_id, "f": feld, "alt": _json(alt), "neu": _json(neu),
         "g": grund, "q": quelle, "a": akteur})


def aenderungen_protokollieren(db: Session, tenant_id: str, objekt_typ: str, objekt_id: str, vorher: dict[str, Any],
                               nachher: dict[str, Any], akteur: str, *, quelle: str = "hand",
                               grund: Optional[str] = None) -> int:
    """Protokolliert je Feld, dessen Wert sich geaendert hat; gibt die Zahl der Eintraege zurueck."""
    anzahl = 0
    for feld, neu in nachher.items():
        alt = vorher.get(feld)
        if _json(alt) != _json(neu):
            protokollieren(db, tenant_id, objekt_typ, objekt_id, feld, alt, neu, akteur, quelle=quelle, grund=grund)
            anzahl += 1
    return anzahl


def verlauf(db: Session, tenant_id: str, objekt_typ: str, objekt_id: str, limit: int = 200) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(
        "SELECT id, objekt_typ, objekt_id, feld, alt, neu, grund, quelle, akteur, zeitpunkt "
        "FROM domain_inventory.artikel_aenderungen WHERE tenant_id = :t AND objekt_typ = :o AND objekt_id = :id "
        "ORDER BY zeitpunkt DESC, id LIMIT :l"), {"t": tenant_id, "o": objekt_typ, "id": objekt_id, "l": limit}
    ).mappings()]
