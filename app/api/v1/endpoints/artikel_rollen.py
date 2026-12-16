"""Artikelrollen (ADR artikelvarianten-katalogquellen-20261215, Punkt 12; Schritt A3).

Fachlogik in ``app/services/artikel_rollen.py``.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import artikel_rollen

router = APIRouter(prefix="/articles", tags=["inventory", "articles"])

Rolle = Literal["handelsware", "rohstoff", "produktionsartikel", "dienstleistung", "leergut_pfand"]


class RollenIn(BaseModel):
    rollen: list[Rolle] = Field(..., min_length=1, description="Alle Rollen des Artikels (ersetzt die bisherigen)")


class RolleOut(BaseModel):
    id: str
    rolle: str
    bezeichnung: str
    angelegt_von: str
    angelegt_am: datetime


@router.get("/{artikel_id}/rollen", response_model=list[RolleOut], summary="Rollen des Artikels")
def liste(artikel_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    try:
        return artikel_rollen.rollen(db, tenant_id, artikel_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/{artikel_id}/rollen", response_model=list[RolleOut], summary="Rollen des Artikels setzen",
            dependencies=SCHREIBEN["STAMMDATEN"])
def setzen(artikel_id: str, body: RollenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
           db: Session = Depends(get_db)) -> list[dict]:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        ergebnis = artikel_rollen.setzen(db, tenant_id, artikel_id, list(body.rollen), akteur)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return ergebnis
