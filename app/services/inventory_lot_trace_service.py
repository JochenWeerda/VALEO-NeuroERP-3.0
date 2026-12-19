"""DOM-INV-004.2 — Chargen-/MHD-Traceability Service (FEFO)."""
from __future__ import annotations

import logging
import math
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import text

logger = logging.getLogger(__name__)


class LotTraceError(Exception):
    """Raised when lot operations violate business rules."""


def create_lot(
    db: Session,
    tenant_id: str,
    article_id: str,
    warehouse_id: str,
    lot_number: str,
    initial_qty: float,
    unit: str = "kg",
    mhd: Optional[date] = None,
    herkunft: Optional[str] = None,
    sperrgrund: Optional[str] = None,
    qs_status: Optional[str] = None,
    received_at: Optional[date] = None,
) -> Dict[str, Any]:
    """Register a new inventory lot."""
    _validate_lot_quantity(initial_qty)
    lot_id = str(uuid.uuid4())
    db.execute(
        text("""
            INSERT INTO domain_inventory.inventory_lots
                (id, tenant_id, article_id, warehouse_id, lot_number, mhd,
                 initial_qty, current_qty, unit, status, herkunft, sperrgrund, qs_status, received_at)
            VALUES (:id, :tenant_id, :article_id, :warehouse_id, :lot_number,
                    :mhd, :initial_qty, :initial_qty, :unit, 'AKTIV',
                    :herkunft, :sperrgrund, :qs_status, COALESCE(:received_at, CURRENT_DATE))
        """),
        {
            "id": lot_id,
            "tenant_id": tenant_id,
            "article_id": article_id,
            "warehouse_id": warehouse_id,
            "lot_number": lot_number,
            "mhd": mhd,
            "initial_qty": initial_qty,
            "unit": unit,
            "herkunft": herkunft,
            "sperrgrund": sperrgrund,
            "qs_status": qs_status or "pending",
            "received_at": received_at,
        },
    )
    # record IN movement
    db.execute(
        text("""
            INSERT INTO domain_inventory.inventory_lot_movements
                (id, lot_id, tenant_id, movement_type, quantity)
            VALUES (:id, :lot_id, :tenant_id, 'IN', :quantity)
        """),
        {"id": str(uuid.uuid4()), "lot_id": lot_id, "tenant_id": tenant_id, "quantity": initial_qty},
    )
    db.commit()
    return {
        "id": lot_id,
        "tenant_id": tenant_id,
        "article_id": article_id,
        "warehouse_id": warehouse_id,
        "lot_number": lot_number,
        "mhd": mhd.isoformat() if mhd else None,
        "initial_qty": initial_qty,
        "current_qty": initial_qty,
        "unit": unit,
        "status": "AKTIV",
    }


def list_lots_fefo(
    db: Session,
    tenant_id: str,
    article_id: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    include_exhausted: bool = False,
) -> List[Dict[str, Any]]:
    """Return lots sorted FEFO (earliest MHD first; NULL MHD last)."""
    conditions = ["tenant_id = :tenant_id"]
    params: Dict[str, Any] = {"tenant_id": tenant_id}
    if article_id:
        conditions.append("article_id = :article_id")
        params["article_id"] = article_id
    if warehouse_id:
        conditions.append("warehouse_id = :warehouse_id")
        params["warehouse_id"] = warehouse_id
    if not include_exhausted:
        conditions.append("status = 'AKTIV'")
    where = " AND ".join(conditions)
    rows = db.execute(
        text(
            f"SELECT * FROM domain_inventory.inventory_lots "  # nosec B608  # reviewed-safe
            f"WHERE {where} ORDER BY mhd ASC NULLS LAST, created_at ASC"
        ),
        params,
    ).mappings().all()
    return [dict(r) for r in rows]


def _validate_lot_quantity(quantity: float) -> None:
    if not math.isfinite(quantity) or quantity <= 0:
        raise LotTraceError("Menge muss endlich und > 0 sein")
    amount = Decimal(str(quantity))
    if amount >= 100_000_000_000 or amount != round(amount, 3):
        raise LotTraceError("Menge außerhalb NUMERIC(14,3)")


def pick_lots_fefo(
    db: Session,
    tenant_id: str,
    article_id: str,
    warehouse_id: str,
    quantity: float,
    reference_id: str | None = None,
    reference_type: str | None = None,
) -> list[dict[str, Any]]:
    """Allocate quantity across lots using FEFO (MHD ascending, then created_at)."""
    _validate_lot_quantity(quantity)

    try:
        lots = db.execute(text("""
            SELECT id, current_qty FROM domain_inventory.inventory_lots
            WHERE tenant_id = :tenant_id AND article_id = :article_id
              AND warehouse_id = :warehouse_id AND status = 'AKTIV'
              AND NULLIF(BTRIM(sperrgrund), '') IS NULL
              AND current_qty > 0 AND (mhd IS NULL OR mhd >= CURRENT_DATE)
            ORDER BY mhd ASC NULLS LAST, created_at ASC, id ASC
            FOR UPDATE
        """), {"tenant_id": tenant_id, "article_id": article_id,
               "warehouse_id": warehouse_id}).mappings().all()
        remaining = Decimal(str(quantity))
        plan = []
        for lot in lots:
            take = min(remaining, Decimal(str(lot["current_qty"])))
            plan.append((str(lot["id"]), take))
            remaining -= take
            if not remaining:
                break
        if remaining:
            raise LotTraceError(f"FEFO-Unterdeckung: {remaining} Einheiten fehlen für Artikel {article_id}")

        allocations = [
            consume_lot(db, lot_id, tenant_id, float(take), reference_id=reference_id,
                        reference_type=reference_type, commit=False)
            for lot_id, take in plan
        ]
        db.commit()
        return allocations
    except Exception:
        db.rollback()
        raise


def consume_lot(
    db: Session,
    lot_id: str,
    tenant_id: str,
    quantity: float,
    reference_id: Optional[str] = None,
    reference_type: Optional[str] = None,
    *, commit: bool = True,
) -> Dict[str, Any]:
    """Consume quantity from a lot (FEFO-safe, fail-closed).

    Raises LotTraceError for: lot not found, wrong tenant, expired, insufficient stock.
    """
    _validate_lot_quantity(quantity)
    row = db.execute(
        text("SELECT * FROM domain_inventory.inventory_lots WHERE id = :id AND tenant_id = :tid FOR UPDATE"),
        {"id": lot_id, "tid": tenant_id},
    ).mappings().first()
    if not row:
        raise LotTraceError(f"Lot {lot_id} nicht gefunden")
    lot = dict(row)

    if lot.get("tenant_id") and lot["tenant_id"] != tenant_id:
        raise LotTraceError(f"Lot {lot_id} gehört nicht zu Tenant {tenant_id}")

    if lot.get("status") != "AKTIV" or (lot.get("sperrgrund") or "").strip(" "):
        raise LotTraceError(f"Lot {lot_id} gesperrt oder inaktiv")

    # expiry check (fail-closed)
    mhd = lot.get("mhd")
    if mhd is not None:
        if isinstance(mhd, str):
            mhd = date.fromisoformat(mhd)
        if mhd < date.today():
            # mark lot as expired
            db.execute(
                text("UPDATE domain_inventory.inventory_lots SET status = 'ABGELAUFEN' WHERE id = :id"),
                {"id": lot_id},
            )
            if commit:
                db.commit()
            raise LotTraceError(
                f"Lot {lot_id} ist abgelaufen (MHD {mhd}) — Verbrauch nicht erlaubt"
            )

    current_qty = float(lot.get("current_qty") or 0)
    if quantity > current_qty:
        raise LotTraceError(
            f"Unterdeckung: angefordert {quantity}, verfügbar {current_qty} im Lot {lot_id}"
        )

    new_qty = current_qty - quantity
    new_status = "ERSCHÖPFT" if new_qty <= 0 else "AKTIV"

    db.execute(
        text(
            "UPDATE domain_inventory.inventory_lots "
            "SET current_qty = :qty, status = :status WHERE id = :id"
        ),
        {"qty": round(new_qty, 3), "status": new_status, "id": lot_id},
    )
    db.execute(
        text("""
            INSERT INTO domain_inventory.inventory_lot_movements
                (id, lot_id, tenant_id, movement_type, quantity, reference_id, reference_type)
            VALUES (:id, :lot_id, :tenant_id, 'OUT', :quantity, :ref_id, :ref_type)
        """),
        {
            "id": str(uuid.uuid4()),
            "lot_id": lot_id,
            "tenant_id": tenant_id,
            "quantity": quantity,
            "ref_id": reference_id,
            "ref_type": reference_type,
        },
    )
    if commit:
        db.commit()
    return {
        "lot_id": lot_id,
        "consumed_qty": quantity,
        "remaining_qty": round(new_qty, 3),
        "status": new_status,
    }
