"""DOM-INV-004.3 — Inventur-Differenzbeleg-Service."""
from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Dict, List
from collections.abc import Iterable

from sqlalchemy.orm import Session
from sqlalchemy import text

from app.domains.inventory.application.services.inventory_service import InventoryService
from app.infrastructure.models import Article

logger = logging.getLogger(__name__)


class CountCloseError(Exception):
    """Raised when count close constraints are violated."""


def count_units(db: Session, tenant_id: str, article_ids: Iterable[str]) -> dict[str, str]:
    """Zählmengen sind bereits in der Lagereinheit des Artikels erfasst."""
    ids = set(article_ids)
    if not ids:
        return {}
    rows = db.query(Article.id, Article.unit).filter(
        Article.tenant_id == tenant_id, Article.id.in_(ids)
    ).all()
    return {str(key): unit.strip() for key, unit in rows if unit and unit.strip()}


def differenz_buchen(
    db: Session,
    count_id: str,
    tenant_id: str,
    operator_id: str = "system",
) -> Dict[str, Any]:
    """Erzeuge automatische Bestandskorrekturen für alle Zähldifferenzen.

    Nur für Inventuren im Status 'posted'.
    Idempotent: Zeilen mit bestehendem Korrektur-Ref werden übersprungen.
    """
    count_row = db.execute(
        text("SELECT * FROM domain_inventory.inventory_counts WHERE id = :id AND tenant_id = :tenant_id FOR UPDATE"),
        {"id": count_id, "tenant_id": tenant_id},
    ).mappings().first()
    if not count_row:
        raise CountCloseError(f"Inventur {count_id} nicht gefunden")

    count = dict(count_row)
    if count.get("tenant_id") and count["tenant_id"] != tenant_id:
        raise CountCloseError(f"Inventur {count_id} gehört nicht zu Tenant {tenant_id}")

    status = (count.get("status") or "").lower()
    if status != "posted":
        raise CountCloseError(
            f"Differenzbeleg erfordert Status 'posted' (aktuell: {count.get('status')!r})"
        )

    lines = db.execute(
        text(
            "SELECT * FROM domain_inventory.inventory_count_lines "
            "WHERE inventory_count_id = :cid AND tenant_id = :tenant_id"
        ),
        {"cid": count_id, "tenant_id": tenant_id},
    ).mappings().all()

    units = count_units(db, tenant_id, (str(row["article_id"]) for row in lines))
    created: List[str] = []
    skipped: List[str] = []

    for line in lines:
        line_dict = dict(line)
        expected = Decimal(str(line_dict.get("expected_qty") or 0))
        counted = Decimal(str(line_dict.get("counted_qty") or 0))
        delta = counted - expected
        if not delta:
            continue

        line_id = str(line_dict["id"])
        key = f"inventur:{count_id}:{line_id}"
        # Older corrections have only a document reference. The regular count
        # posting route uses the shared booking key instead.
        existing = db.execute(
            text("""
                SELECT 1 FROM domain_inventory.inventory_stock_movements
                WHERE source_document_id = :ref AND source_document_type = 'INVENTUR_DIFFERENZ'
                  AND tenant_id = :tid
                UNION ALL
                SELECT 1 FROM domain_inventory.bestandsbuchung_schluessel
                WHERE tenant_id = :tid AND schluessel = :key AND bewegung_id IS NOT NULL
                LIMIT 1
            """),
            {"ref": line_id, "tid": tenant_id, "key": key},
        ).mappings().first()
        if existing:
            skipped.append(line_id)
            continue

        try:
            unit = units.get(str(line_dict["article_id"]))
            if not unit:
                raise ValueError("Lagereinheit fehlt")
            InventoryService(db).process_stock_movement(
                article_id=str(line_dict.get("article_id") or ""),
                warehouse_id=str(line_dict.get("warehouse_id") or count.get("warehouse_id") or ""),
                movement_type="adjustment", quantity=delta, unit=unit,
                charge=line_dict.get("batch_number"), booking_user="inventur", auto_created=True,
                source_document_type="INVENTUR_DIFFERENZ", source_document_id=line_id,
                notes=f"Inventur-Differenzbeleg {count_id}: delta={delta}",
                tenant_id=tenant_id, buchungsschluessel=key, commit=False,
            )
            created.append(line_id)
        except ValueError as exc:
            db.rollback()
            raise CountCloseError("Inventurdifferenz nicht buchbar. Bestand und Stammdaten prüfen.") from exc
        except Exception:
            db.rollback()
            raise

    db.commit()
    logger.info(
        "differenz_buchen: Inventur %s — %d Korrekturen angelegt, %d übersprungen",
        count_id,
        len(created),
        len(skipped),
    )
    return {
        "count_id": count_id,
        "corrections_created": len(created),
        "lines_skipped_idempotent": len(skipped),
        "correction_line_ids": created,
    }
