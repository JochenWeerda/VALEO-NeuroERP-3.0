"""Pflanzenschutz-Fristen: Erfassung aus Bescheid, Arbeitsliste, Pruefung eines Verkaufsbelegs.

ADR artikelvarianten-katalogquellen-20261215, Punkt 23 (Schritt K2); Fachlogik in ``app/services/psm_fristen.py``.
Die Sperre selbst sitzt in der Belegfreigabe (``DocflowService.release``).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import psm_fristen

router = APIRouter(prefix="/stammdaten/psm-fristen", tags=["Stammdaten - Pflanzenschutz-Fristen"])

Stufe = Literal["ok", "hinweis", "klaerfall", "sperre"]


class FristIn(BaseModel):
    kennnummer: str = Field(..., min_length=1, max_length=20, description="BVL-Kennnummer, z. B. 024567-00")
    quelle: Literal["bvl", "bescheid", "manuell"]
    abverkauf_bis: Optional[date] = None
    aufbrauch_bis: Optional[date] = None
    widerrufen_am: Optional[date] = None
    fundstelle: Optional[str] = Field(None, max_length=500, description="Aktenzeichen oder Link des Bescheids")
    bemerkung: Optional[str] = Field(None, max_length=1000)


class FristOut(BaseModel):
    id: Optional[str] = None
    kennnummer: str
    mittel: Optional[str] = None
    zulassung_bis: Optional[date] = None
    abverkauf_bis: Optional[date] = None
    aufbrauch_bis: Optional[date] = None
    widerrufen_am: Optional[date] = None
    quelle: str
    fundstelle: Optional[str] = None
    bemerkung: Optional[str] = None
    erfasst_von: str
    erfasst_am: datetime


class BewertungOut(BaseModel):
    id: Optional[str] = None
    position: Optional[int] = None
    artikelnummer: Optional[str] = None
    artikel: Optional[str] = None
    artikel_id: str
    kennnummer: str
    mittel: Optional[str] = None
    zulassung_bis: Optional[date] = None
    abverkauf_bis: Optional[date] = None
    aufbrauch_bis: Optional[date] = None
    widerrufen_am: Optional[date] = None
    frist_quelle: Optional[str] = None
    stichtag: date
    abgabe_aus: Optional[str] = None
    stufe: Stufe
    meldung: str


@router.get("", response_model=list[FristOut], summary="Erfasste Pflanzenschutz-Fristen")
def liste(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return psm_fristen.fristen(db, tenant_id)


@router.post("", response_model=FristOut, status_code=201, summary="Frist erfassen oder ersetzen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def erfassen(body: FristIn, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = psm_fristen.frist_erfassen(
            db, tenant_id, body.kennnummer, akteur, quelle=body.quelle, abverkauf_bis=body.abverkauf_bis,
            aufbrauch_bis=body.aufbrauch_bis, widerrufen_am=body.widerrufen_am, fundstelle=body.fundstelle,
            bemerkung=body.bemerkung)
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    db.commit()
    return {**zeile, "id": zeile["kennnummer"]}


@router.get("/faellig", response_model=list[BewertungOut],
            summary="Artikel mit Pflanzenschutz-Hinweis, Klaerfall oder Sperre")
def faellig(stichtag: Optional[date] = Query(None), tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> list[dict]:
    return psm_fristen.faellige(db, tenant_id, stichtag)


@router.get("/belege/{doc_id}", response_model=list[BewertungOut],
            summary="Pflanzenschutz-Pruefung der Positionen eines Verkaufsbelegs")
def beleg(doc_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return psm_fristen.beleg_pruefen(db, tenant_id, doc_id)
