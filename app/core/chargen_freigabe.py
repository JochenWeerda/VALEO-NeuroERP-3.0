"""Chargenfreigabe mit Prueflauf (PM-11): wer, warum, mit welchem Bezug - und nie an der Pruefung vorbei.

Der Qualitaetsstatus einer Charge entsteht nur aus der Freigabeentscheidung (``/quality-lots/{lot}/release-decision``,
Pruefprotokoll als Laborbezug, Grund, Akteur aus dem Token). Die Massenfreigabe setzt danach den Status und verlangt
eine zweite Person (Vier-Augen). Allgemeines Aendern (PATCH/PUT) darf keines der Freigabefelder setzen, und Loeschen
ist nur ohne Lagerbewegung, Beleg oder Laborauftrag erlaubt - jeweils mit Spur in ``ops_chargen_audit``.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import text

from app.core.uuid7 import uuid7

#: Felder, die nur die Freigabeentscheidung bzw. die Massenfreigabe setzt.
FREIGABE_FELDER = ("qualitaetsstatus", "freigabe_datum")
FREIGEGEBEN = "freigegeben"
QUALITAETSENTSCHEID = "quality_decision"

#: Tabellen, deren Eintraege eine Charge als benutzt ausweisen (Schema.Tabelle, Chargenspalte, Grund).
BEZUEGE: tuple[tuple[str, str, str], ...] = (
    ("domain_inventory.inventory_stock_movements", "charge", "Lagerbewegung"),
    ("domain_docflow.document_items", "charge", "Belegposition"),
    ("public.einkauf_lieferschein_positionen", "charge", "Wareneingang"),
    ("domain_ops.ops_labor_auftraege", "chargen_id", "Laborauftrag"),
)


def pruefe_aenderung(payload: dict[str, Any]) -> None:
    """PATCH/PUT: Freigabefelder und Status ``freigegeben`` laufen nur ueber den Prueflauf (409)."""
    gesperrt = [feld for feld in FREIGABE_FELDER if feld in payload]
    if payload.get("status") == FREIGEGEBEN:
        gesperrt.append("status")
    if gesperrt:
        raise HTTPException(status_code=409, detail={
            "message": "Freigabe nur ueber die Freigabeentscheidung mit Pruefprotokoll und die Massenfreigabe",
            "felder": gesperrt,
        })


def schreibe_audit(db: Any, *, tenant_id: str, charge_id: str, aktion: str, alt: str | None,
                   neu: str | None, akteur: str, grund: str) -> None:
    db.execute(
        text("""INSERT INTO domain_ops.ops_chargen_audit
            (id, tenant_id, charge_id, action, old_value, new_value, actor, reason)
            VALUES (:id, :tid, :charge_id, :action, :old_value, :new_value, :actor, :reason)"""),
        {"id": str(uuid7()), "tid": tenant_id, "charge_id": charge_id, "action": aktion,
         "old_value": alt, "new_value": neu, "actor": akteur, "reason": grund},
    )


def qualitaetsentscheider(db: Any, *, tenant_id: str, charge_ids: list[str]) -> dict[str, str]:
    """Letzter Akteur der Qualitaetsentscheidung je Charge (fuer die Vier-Augen-Pruefung der Massenfreigabe)."""
    if not charge_ids:
        return {}
    rows = db.execute(
        text("""SELECT DISTINCT ON (charge_id) charge_id, actor FROM domain_ops.ops_chargen_audit
                WHERE tenant_id = :tid AND action = :action AND charge_id = ANY(:ids)
                ORDER BY charge_id, created_at DESC"""),
        {"tid": tenant_id, "action": QUALITAETSENTSCHEID, "ids": list(charge_ids)},
    ).fetchall()
    return {str(row[0]): str(row[1]) for row in rows}


def bezuege(db: Any, *, tenant_id: str, chargen_id: str) -> list[str]:
    """Gruende, warum die Charge benutzt ist (leer = loeschbar). Fehlende Tabellen zaehlen nicht."""
    gruende: list[str] = []
    for tabelle, spalte, grund in BEZUEGE:
        if db.execute(text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is None:
            continue
        treffer = db.execute(
            text(f"SELECT 1 FROM {tabelle} WHERE tenant_id = :tid AND {spalte} = :cid LIMIT 1"),  # nosec B608 - Tabelle/Spalte aus fester Liste
            {"tid": tenant_id, "cid": chargen_id},
        ).first()
        if treffer:
            gruende.append(grund)
    return gruende
