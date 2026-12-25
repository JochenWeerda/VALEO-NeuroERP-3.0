"""Positionsmonitor und Kontraktvergleich EK/VK (KS-02).

Eigener Router vor ``kontrakte.py``: Dort fing ``GET /kontrakte/{contract_id}`` den Pfad ``/kontrakte/positionen`` ab
(bis 25.12.2026 "Contract not found"), und ``kontrakte.py`` steht an der Godfile-Grenze.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.deps import User, get_current_user
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.kontrakt_position_service import KontraktPositionService
from app.services.kontrakte_service import KontraktSecurityService

router = APIRouter(prefix="/kontrakte", tags=["kontrakte"])


def _darf_lesen(user: User) -> None:
    if not KontraktSecurityService.has_any_role(user.get("roles") or [], KontraktSecurityService.ROLE_LESEN,
                                                KontraktSecurityService.ROLE_BEARBEITEN,
                                                KontraktSecurityService.ROLE_ADMIN):
        raise HTTPException(status_code=403, detail="Kontrakte lesen erfordert KONTRAKT_LESEN")


class KontraktVergleichZeile(BaseModel):
    """Eine Zeile des Kontraktvergleichs je Artikel."""

    id: str
    article_id: str
    article_desc: str
    buy_contract_qty: float
    buy_moved_qty: float
    buy_rest_qty: float
    buy_avg_price: Optional[float] = None
    buy_contract_count: int
    sell_contract_qty: float
    sell_moved_qty: float
    sell_rest_qty: float
    sell_avg_price: Optional[float] = None
    sell_contract_count: int
    net_position: float
    signal: str
    spread: Optional[float] = None
    coverage_pct: Optional[float] = None


@router.get("/positionen", response_model=TypedObjectOut, summary="Positionen abrufen")
def get_positionen(
    article_ids: Optional[str] = Query(None, description="Komma-separierte Artikel-IDs"),
    include_done: bool = Query(False),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Rohwaren-Positionsmonitor: Long/Short pro Artikel mit Kennzahlen."""
    _darf_lesen(user)
    ids = [a.strip() for a in article_ids.split(",") if a.strip()] if article_ids else None
    return KontraktPositionService(db).compute_positions(tenant_id, article_ids=ids, include_done=include_done).to_dict()


@router.get("/positionen/artikel", response_model=list[KontraktVergleichZeile],
            summary="Kontraktvergleich EK/VK je Artikel (Long/Short, gewichteter Preis, Spread)")
def get_positionen_je_artikel(
    include_done: bool = Query(False),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Die Zeilen des Positionsmonitors fuer die Studio-Liste ``kontrakte/positionen``."""
    _darf_lesen(user)
    positionen = KontraktPositionService(db).compute_positions(tenant_id, include_done=include_done).positions
    return [{"id": p.article_id, **p.to_dict()} for p in positionen]
