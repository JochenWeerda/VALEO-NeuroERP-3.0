"""Auswahlwege der Kontrakt-Anlage (KS-01): Partner und Artikel des eigenen Mandanten.

Eigener Router, weil ``kontrakte.py`` an der Godfile-Grenze steht; die Pfade ``/kontrakte/auswahl/...`` haben zwei
Segmente und kollidieren mit keinem Weg ``/kontrakte/{contract_id}/...``.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.deps import User, get_current_user
from app.core.database import get_db
from app.core.kontrakt_anlage import artikel_auswahl, partner_auswahl
from app.core.tenant import get_tenant_id
from app.services.kontrakte_service import KontraktSecurityService

router = APIRouter(prefix="/kontrakte/auswahl", tags=["kontrakte"])


def _darf_anlegen(user: User) -> None:
    rollen = user.get("roles") or []
    if not KontraktSecurityService.has_any_role(rollen, KontraktSecurityService.ROLE_BEARBEITEN,
                                                KontraktSecurityService.ROLE_ADMIN):
        raise HTTPException(status_code=403, detail="Kontrakt anlegen erfordert KONTRAKT_BEARBEITEN")


@router.get("/partner", response_model=TypedObjectOut, summary="Partnerauswahl fuer die Kontrakt-Anlage")
def kontrakt_partner_auswahl(
    q: str = Query("", max_length=120), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db), user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _darf_anlegen(user)
    return {"items": partner_auswahl(db, tenant_id, q, limit)}


@router.get("/artikel", response_model=TypedObjectOut, summary="Artikelauswahl fuer Kontraktpositionen")
def kontrakt_artikel_auswahl(
    q: str = Query("", max_length=120), limit: int = Query(25, ge=1, le=50),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db), user: User = Depends(get_current_user),
) -> dict[str, Any]:
    _darf_anlegen(user)
    return {"items": artikel_auswahl(db, tenant_id, q, limit)}
