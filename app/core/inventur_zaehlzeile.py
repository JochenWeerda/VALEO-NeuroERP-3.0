"""LG-07: Inventur anlegen und Zaehlzeilen erfassen - der Sollbestand kommt vom Server, nicht aus der Maske.

Der Zaehler nennt Artikel (Kennung oder Artikel-Nr.), gezaehlte Menge und Charge. Der Sollbestand ist der Buchbestand
des Artikels im Lager der Inventur (Bestandsbuch, ``current_stock``) im Moment der Erfassung; die Differenz bucht spaeter
``POST /inventory/counts/{id}/post``. Bis 25.12.2026 schickte der Client den Sollbestand mit (Vorgabe 0), und eine
Inventur liess sich gar nicht anlegen: ``counted_by`` ist Pflicht und wurde nie gesetzt.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.akteur import bekannter_nutzer
from app.core.uuid7 import uuid7
from app.infrastructure.models import InventoryCount, InventoryCountLine
from app.services.inventory_stock_balance import current_stock

#: Status, in denen eine Inventur Zaehlzeilen annimmt.
OFFEN = {"open", "draft", "in_progress"}


def _lager(db: Session, tenant_id: str, ref: str) -> str:
    zeile = db.execute(text(
        "SELECT id FROM domain_inventory.warehouses WHERE tenant_id = :t AND (id = :r OR warehouse_code = :r) "
        "ORDER BY (id = :r) DESC LIMIT 1"), {"t": tenant_id, "r": (ref or "").strip()}).first()
    if zeile is None:
        raise HTTPException(422, f"Lager {ref} ist in diesem Mandanten nicht bekannt")
    return str(zeile[0])


def _artikel(db: Session, tenant_id: str, ref: str) -> str:
    zeile = db.execute(text(
        "SELECT id FROM domain_inventory.articles WHERE tenant_id = :t AND (id = :r OR article_number = :r) "
        "ORDER BY (id = :r) DESC LIMIT 1"), {"t": tenant_id, "r": (ref or "").strip()}).first()
    if zeile is None:
        raise HTTPException(422, f"Artikel {ref} ist in diesem Mandanten nicht bekannt")
    return str(zeile[0])


def lege_inventur_an(db: Session, tenant_id: str, lager_ref: str, akteur: str) -> InventoryCount:
    """Inventurkopf im Lager des Mandanten; Zaehler ist der angemeldete, lokal bekannte Nutzer (sonst 403)."""
    inventur = InventoryCount(id=uuid7(), warehouse_id=_lager(db, tenant_id, lager_ref),
                              counted_by=bekannter_nutzer(db, akteur, tenant_id=tenant_id), status="open",
                              total_items=0, discrepancies_found=0, tenant_id=tenant_id)
    db.add(inventur)
    db.flush()
    return inventur


def erfasse_zaehlzeile(db: Session, tenant_id: str, count_id: str, artikel_ref: str, gezaehlt: Decimal,
                       charge: Optional[str] = None, lagerfach: Optional[str] = None) -> InventoryCountLine:
    """Zaehlzeile anlegen oder - gleicher Artikel und Charge - nachzaehlen (die Zaehlmenge wird ersetzt)."""
    if gezaehlt < 0:
        raise HTTPException(422, "Die gezaehlte Menge ist nicht negativ")
    inventur = db.query(InventoryCount).filter(InventoryCount.id == count_id,
                                               InventoryCount.tenant_id == tenant_id).with_for_update().first()
    if inventur is None:
        raise HTTPException(404, "Inventur nicht gefunden")
    if str(inventur.status) not in OFFEN:
        raise HTTPException(409, f"Inventur ist {inventur.status} und nimmt keine Zaehlzeilen mehr an")
    artikel = _artikel(db, tenant_id, artikel_ref)
    charge = (charge or "").strip() or None
    from app.services.bestandssperre import sperre_lager

    sperre_lager(db, tenant_id, [inventur.warehouse_id])  # Sollbestand unter der Lagersperre (LG-05)
    soll = Decimal(str(current_stock(db, tenant_id=tenant_id, article_id=artikel,
                                     warehouse_id=str(inventur.warehouse_id))))
    zeile = db.query(InventoryCountLine).filter(
        InventoryCountLine.inventory_count_id == count_id, InventoryCountLine.tenant_id == tenant_id,
        InventoryCountLine.article_id == artikel,
        (InventoryCountLine.batch_number == charge) if charge else InventoryCountLine.batch_number.is_(None),
    ).first()
    if zeile is None:
        zeile = InventoryCountLine(id=uuid7(), inventory_count_id=count_id, article_id=artikel, batch_number=charge,
                                   warehouse_id=str(inventur.warehouse_id), tenant_id=tenant_id)
        db.add(zeile)
        inventur.total_items = (inventur.total_items or 0) + 1
    zeile.expected_qty = float(soll)
    zeile.counted_qty = float(gezaehlt)
    zeile.difference = float(gezaehlt - soll)
    if lagerfach:
        zeile.bin_location_id = lagerfach
    db.flush()
    return zeile
