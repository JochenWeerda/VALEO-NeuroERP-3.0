"""Unterlagen der Kundenakte: ablegen, ansehen, entfernen (M4 CRM-Paritaet, 24.12.2026).

Fachlogik in ``app/services/kunden_unterlagen.py``. Die Datei kommt als Base64 aus dem Dateifeld der Maske
(``fileContent`` mit ``encoding: base64``); das Ansehen liefert sie im Downloadvertrag der Maske zurueck
(``contentField``/``filenameField``).
"""
from __future__ import annotations

import base64
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.endpoints.customer_master_profile import read_role
from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import kunden_unterlagen as unterlagen

router = APIRouter(tags=["crm", "customers"])

Art = Literal["vertrag", "nachweis", "schriftverkehr", "sonstiges"]
_BASE64_MAX = (unterlagen.MAX_BYTES + 2) // 3 * 4


class UnterlageIn(BaseModel):
    art: Art
    bezeichnung: str = Field(..., min_length=1, max_length=200)
    inhalt: str = Field(..., min_length=8, max_length=_BASE64_MAX, description="PDF als Base64")
    dateiname: Optional[str] = Field(None, max_length=255)


class UnterlageEntfernenIn(BaseModel):
    grund: str = Field(..., min_length=1, max_length=300)


class UnterlageOut(BaseModel):
    id: str
    art: str
    art_anzeige: str
    bezeichnung: str
    dateiname: str
    groesse: int
    groesse_kb: float
    sha256: str
    angelegt_von: str
    angelegt_am: datetime
    portal_sichtbar: bool = False
    im_portal: str = "Nein"


class UnterlageInhaltOut(BaseModel):
    pdf: str = Field(..., description="PDF, Base64-kodiert")
    dateiname: str


class UnterlageEntferntOut(BaseModel):
    id: str
    entfernt: bool = True


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/crm/customers/{customer_id}/unterlagen", response_model=list[UnterlageOut],
            summary="Unterlagen des Kunden", dependencies=[Depends(read_role)])
def liste(customer_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return unterlagen.liste(db, tenant_id, customer_id)


@router.post("/crm/customers/{customer_id}/unterlagen", response_model=UnterlageOut, status_code=201,
             summary="Unterlage in der Kundenakte ablegen", dependencies=SCHREIBEN["CRM"],
             responses={404: {"description": "Kunde unbekannt"}, 409: {"description": "Abgelehnt"},
                        422: {"description": "Datei kein gueltiges Base64"}})
def ablegen(customer_id: str, body: UnterlageIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        daten = base64.b64decode(body.inhalt, validate=True)
    except ValueError as exc:  # binascii.Error ist ein ValueError
        raise HTTPException(status_code=422, detail="Datei ist kein gueltiges Base64.") from exc
    try:
        zeile = unterlagen.ablegen(db, tenant_id, customer_id, akteur, art=body.art, bezeichnung=body.bezeichnung,
                                   inhalt=daten, wunsch_dateiname=body.dateiname)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.get("/crm/kunden-unterlagen/{unterlage_id}/inhalt", response_model=UnterlageInhaltOut,
            summary="Unterlage ansehen (PDF)", dependencies=[Depends(read_role)])
def ansehen(unterlage_id: str, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> UnterlageInhaltOut:
    try:
        daten, name = unterlagen.inhalt(db, tenant_id, unterlage_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return UnterlageInhaltOut(pdf=base64.b64encode(daten).decode("ascii"), dateiname=name)


@router.post("/crm/kunden-unterlagen/{unterlage_id}/actions/entfernen", response_model=UnterlageEntferntOut,
             summary="Unterlage aus der Akte entfernen (ausblenden, nicht loeschen)", dependencies=SCHREIBEN["CRM"])
def entfernen(unterlage_id: str, body: UnterlageEntfernenIn, request: Request,
              tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> UnterlageEntferntOut:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        unterlagen.entfernen(db, tenant_id, unterlage_id, akteur, body.grund)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return UnterlageEntferntOut(id=unterlage_id)
