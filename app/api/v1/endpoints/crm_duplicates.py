"""Kunden-Dubletten (DOM-CRM-004) — Erkennung wahrscheinlicher Doppelanlagen.

Read-only: gruppiert Kunden über E-Mail/Telefon/Name+PLZ zu Dubletten-Clustern.
Basis für die Zusammenführung (Folge-Slice).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.crm_duplicate_service import CrmDuplicateService
from app.services.crm_merge_service import CrmMergeService, MergeError
from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

router = APIRouter(prefix="/crm", tags=["crm", "dubletten"])


@router.get("/duplicates", response_model=TypedObjectOut, summary="Kunden-Dubletten-Cluster erkennen")
def duplicates(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return CrmDuplicateService(db, tenant_id).find_duplicates(limit_groups=limit)


class MergeIn(BaseModel):
    # Kein Bediener-Feld: wer zusammenfuehrt, steht im geprueften Token (CR-11). Ein mitgeschicktes "bediener"
    # ignoriert Pydantic als unbekanntes Feld.
    masterNr: str
    duplicateNr: str


@router.post("/duplicates/merge-preview", response_model=TypedObjectOut, summary="Zusammenführung vorschauen (read-only)", dependencies=SCHREIBEN["CRM"])
def merge_preview(
    body: MergeIn,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    try:
        return CrmMergeService(db, tenant_id).preview(body.masterNr, body.duplicateNr)
    except MergeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/duplicates/merge", response_model=TypedObjectOut, summary="Dublette in Master zusammenführen", dependencies=SCHREIBEN["CRM"])
def merge(
    body: MergeIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    try:
        bediener = gepruefter_akteur_aus_request(request)
        return CrmMergeService(db, tenant_id).merge(body.masterNr, body.duplicateNr, bediener)
    except MergeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
