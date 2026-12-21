"""Kennungen des Artikels: GTIN je Verpackung, Herstellernummer, BVL-Kennnummer, STV-Zahlencode, Sonstige.

ADR artikelvarianten-katalogquellen-20261215, Punkt 8 (Schritt A1); Fachlogik in ``app/services/artikel_kennungen.py``.
Kennungen werden nicht geloescht, sondern beendet.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import artikel_kennungen as kennungen

router = APIRouter(prefix="/articles", tags=["inventory", "articles"])

Typ = Literal["gtin", "herstellernummer", "bvl_kennnummer", "stv_zahlencode", "sonstige"]


class KennungIn(BaseModel):
    typ: Typ
    code: str = Field(..., min_length=1, max_length=80)
    mengeneinheit: Optional[str] = Field(None, max_length=20, description="Verpackungseinheit der GTIN, z. B. Sack")
    aussteller_nr: Optional[str] = Field(None, max_length=40, description="Partnernummer des Ausstellers")
    hauptkennung: bool = Field(False, description="Haupt-GTIN des Artikels")
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    bemerkung: Optional[str] = Field(None, max_length=500)


class KennungBeendenIn(BaseModel):
    code: str = Field(..., min_length=1, max_length=80)
    typ: Optional[Typ] = None
    gueltig_bis: Optional[date] = Field(None, description="Letzter Gueltigkeitstag; Standard heute")


class KennungOut(BaseModel):
    id: str
    artikel_id: str
    typ: str
    typ_anzeige: Optional[str] = None
    code: str
    mengeneinheit: Optional[str] = None
    aussteller_nr: Optional[str] = None
    hauptkennung: bool
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    bemerkung: Optional[str] = None
    angelegt_von: str
    angelegt_am: datetime


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/{artikel_id}/kennungen", response_model=list[KennungOut], summary="Kennungen des Artikels")
def liste(artikel_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    try:
        zeilen = kennungen.liste(db, tenant_id, artikel_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return [{**z, "typ_anzeige": kennungen.TYP_ANZEIGE.get(z["typ"], z["typ"])} for z in zeilen]


@router.post("/{artikel_id}/kennungen", response_model=KennungOut, status_code=201,
             summary="Kennung am Artikel anlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def anlegen(artikel_id: str, body: KennungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = kennungen.anlegen(db, tenant_id, artikel_id, body.typ, body.code, akteur,
                                  mengeneinheit=body.mengeneinheit, aussteller_nr=body.aussteller_nr,
                                  hauptkennung=body.hauptkennung, gueltig_ab=body.gueltig_ab,
                                  gueltig_bis=body.gueltig_bis, bemerkung=body.bemerkung)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/{artikel_id}/kennungen/actions/beenden", response_model=KennungOut,
             summary="Kennung des Artikels beenden", dependencies=SCHREIBEN["STAMMDATEN"])
def beenden(artikel_id: str, body: KennungBeendenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    gepruefter_akteur_aus_request(request)
    try:
        treffer = [k for k in kennungen.liste(db, tenant_id, artikel_id)
                   if k["code"] == body.code.strip() and (body.typ is None or k["typ"] == body.typ)
                   and k["gueltig_bis"] is None]
        if not treffer:
            raise ValidationFailedError(f"Keine laufende Kennung {body.code.strip()} am Artikel.")
        if len(treffer) > 1:
            raise ValidationFailedError(f"Die Kennung {body.code.strip()} gibt es mehrfach; bitte die Art angeben.")
        zeile = kennungen.beenden(db, tenant_id, treffer[0]["id"], body.gueltig_bis)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile
