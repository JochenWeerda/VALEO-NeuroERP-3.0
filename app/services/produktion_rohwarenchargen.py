"""PM-12: Rohwarenchargen der Produktion - welche Wareneingangscharge ist ins Erzeugnis gegangen.

Die Freigabe teilt den Verbrauch jeder Komponente nach FIFO auf die Chargen auf, die im Lager noch Bestand haben
(aeltester Zugang zuerst); die Abbuchung traegt die Charge. Was keiner Charge zuzuordnen ist (Bestand ohne Charge),
bleibt ein Teil ohne Charge und wird so ausgewiesen - erfunden wird keine. Die Fertigmeldung verknuepft jede
verbrauchte Charge mit der Fertigcharge (``charge_lineage_links``, process_type ``mix``); die Chargenkette
(``app/core/chargen_kette.py``) liest diese Verknuepfung rueckwaerts und vorwaerts bis zu Lieferschein und Kunde.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.uuid7 import uuid7
from app.services.inventory_movement_direction import signed_quantity

GENAU = Decimal("0.000001")


def chargen_bestand(db: Session, tenant_id: str, article_id: str, warehouse_id: str) -> list[tuple[str, Decimal]]:
    """Chargen mit Restbestand im Lager, aeltester Zugang zuerst."""
    zeilen = db.execute(text(
        "SELECT charge, movement_type, quantity, movement_date, created_at "
        "FROM domain_inventory.inventory_stock_movements "
        "WHERE tenant_id::text = :t AND article_id::text = :a AND warehouse_id::text = :w AND charge IS NOT NULL "
        "AND COALESCE(ownership_type, 'owned') = 'owned' ORDER BY movement_date, created_at, id"),
        {"t": tenant_id, "a": article_id, "w": warehouse_id}).mappings().all()
    rest: dict[str, Decimal] = {}
    for z in zeilen:
        rest[z["charge"]] = rest.get(z["charge"], Decimal("0")) + Decimal(
            str(signed_quantity(z["movement_type"], float(z["quantity"] or 0))))
    return [(charge, menge.quantize(GENAU)) for charge, menge in rest.items() if menge > 0]


def zuteilen(bestand: list[tuple[str, Decimal]], menge: Decimal) -> list[dict[str, Any]]:
    """FIFO-Zuteilung; ein ungedeckter Rest bleibt ``charge: None``."""
    offen = Decimal(str(menge))
    teile: list[dict[str, Any]] = []
    for charge, verfuegbar in bestand:
        if offen <= 0:
            break
        nimm = min(offen, verfuegbar)
        teile.append({"charge": charge, "menge_t": float(nimm)})
        offen -= nimm
    if offen > 0:
        teile.append({"charge": None, "menge_t": float(offen)})
    return teile


def verknuepfe_mit_fertigcharge(db: Session, tenant_id: str, snapshot: list[dict] | None, fertigcharge: str,
                                ziel_bewegung: Optional[str], akteur: Optional[str]) -> int:
    """Je verbrauchter Rohwarencharge eine Verknuepfung zur Fertigcharge; idempotent je Quelle und Ziel."""
    teile = [(zeile, teil) for zeile in snapshot or [] for teil in zeile.get("chargen") or [] if teil.get("charge")]
    gesamt = sum((Decimal(str(t["menge_t"])) for _, t in teile), Decimal("0"))
    angelegt = 0
    for zeile, teil in teile:
        vorhanden = db.execute(text(
            "SELECT 1 FROM domain_inventory.charge_lineage_links WHERE tenant_id = :t AND from_charge = :von "
            "AND to_charge = :nach AND process_type = 'mix' LIMIT 1"),
            {"t": tenant_id, "von": teil["charge"], "nach": fertigcharge}).first()
        if vorhanden:
            continue
        menge = Decimal(str(teil["menge_t"]))
        db.execute(text(
            "INSERT INTO domain_inventory.charge_lineage_links (id, tenant_id, article_id, from_charge, to_charge, "
            "process_type, quantity_share, share_percent, source_movement_id, target_movement_id, notes, created_by, "
            "created_at) VALUES (:id, :t, :a, :von, :nach, 'mix', :m, :p, :q, :z, :n, :wer, NOW())"),
            {"id": str(uuid7()), "t": tenant_id, "a": str(zeile.get("artikel_id") or zeile.get("einzelfutter_id")),
             "von": teil["charge"], "nach": fertigcharge, "m": menge,
             "p": (menge / gesamt * 100).quantize(Decimal("0.01")) if gesamt > 0 else None,
             "q": teil.get("movement_id"), "z": ziel_bewegung,
             "n": f"Produktion: {zeile.get('name') or ''}"[:200], "wer": akteur})
        angelegt += 1
    return angelegt
