"""Rollen eines Artikels, mehrfach (ADR artikelvarianten-katalogquellen-20261215, Punkt 12; Schritt A3).

Fester Wertebereich: Handelsware, Rohstoff, Produktionsartikel, Dienstleistung, Leergut/Pfand. ``standardrolle`` am
Artikel bleibt fuer Systemfunktionen (Fracht, Trocknung ...). Jede Aenderung geht ins Artikelprotokoll.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

ROLLEN: dict[str, str] = {
    "handelsware": "Handelsware",
    "rohstoff": "Rohstoff",
    "produktionsartikel": "Produktionsartikel",
    "dienstleistung": "Dienstleistung",
    "leergut_pfand": "Leergut/Pfand",
}

_SQL_LISTE = ("SELECT rolle, angelegt_von, angelegt_am FROM domain_inventory.artikel_rollen "
              "WHERE tenant_id = :t AND artikel_id = :a ORDER BY rolle")
_SQL_NEU = ("INSERT INTO domain_inventory.artikel_rollen (tenant_id, artikel_id, rolle, angelegt_von) "
            "VALUES (:t, :a, :r, :von) ON CONFLICT DO NOTHING")
_SQL_WEG = "DELETE FROM domain_inventory.artikel_rollen WHERE tenant_id = :t AND artikel_id = :a AND rolle = :r"


def rollen(db: Session, tenant_id: str, artikel_id: str) -> list[dict[str, Any]]:
    from app.services.artikel_kennungen import _artikel

    _artikel(db, tenant_id, artikel_id)
    return [{**dict(z), "id": z["rolle"], "bezeichnung": ROLLEN[z["rolle"]]}
            for z in db.execute(text(_SQL_LISTE), {"t": tenant_id, "a": artikel_id}).mappings()]


def setzen(db: Session, tenant_id: str, artikel_id: str, neue: list[str], akteur: str) -> list[dict[str, Any]]:
    """Setzt die Rollen des Artikels auf genau ``neue``; mindestens eine Rolle bleibt."""
    neue_menge = {r.strip() for r in neue if r and r.strip()}
    unbekannt = sorted(neue_menge - ROLLEN.keys())
    if unbekannt:
        raise ValidationFailedError(f"Unbekannte Rolle {', '.join(unbekannt)}. Erlaubt: {', '.join(ROLLEN)}")
    if not neue_menge:
        raise ValidationFailedError("Ein Artikel braucht mindestens eine Rolle.")
    alt = {z["rolle"] for z in rollen(db, tenant_id, artikel_id)}
    if alt == neue_menge:
        return rollen(db, tenant_id, artikel_id)
    for rolle in sorted(neue_menge - alt):
        db.execute(text(_SQL_NEU), {"t": tenant_id, "a": artikel_id, "r": rolle, "von": akteur})
    for rolle in sorted(alt - neue_menge):
        db.execute(text(_SQL_WEG), {"t": tenant_id, "a": artikel_id, "r": rolle})
    from app.services.artikel_protokoll import protokollieren
    protokollieren(db, tenant_id, "artikel", artikel_id, "rollen", sorted(alt), sorted(neue_menge), akteur,
                   grund="Artikelrollen gepflegt")
    return rollen(db, tenant_id, artikel_id)


__all__ = ["ROLLEN", "rollen", "setzen"]
