"""Portalunterlagen pflegen (Innendienst): Zertifikate, Merkblaetter und Rundschreiben fuer alle Kunden im Portal
ablegen, ansehen, zurueckziehen; Unterlagen der Kundenakte im Portal freigeben (Auftrag 27.12.2026).

Fachlogik in ``app/services/portal_unterlagen.py``. Die Datei kommt wie in der Kundenakte als Base64 aus dem
Dateifeld der Maske; das Ansehen liefert sie im Downloadvertrag der Maske (``contentField``/``filenameField``).
Was der Kunde davon sieht, liefert ``/portal/dokumente`` und ``/portal/zertifikate`` (portal_kundenwege.py).
"""
from __future__ import annotations

import base64
from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import portal_unterlagen as unterlagen
from app.services.kunden_unterlagen import MAX_BYTES

router = APIRouter(tags=["portal", "unterlagen"])

Art = Literal["zertifikat", "merkblatt", "rundschreiben"]
_BASE64_MAX = (MAX_BYTES + 2) // 3 * 4


class PortalUnterlageIn(BaseModel):
    art: Art
    bezeichnung: str = Field(..., min_length=1, max_length=200)
    inhalt: str = Field(..., min_length=8, max_length=_BASE64_MAX, description="PDF als Base64")
    system: Optional[str] = Field(None, max_length=80, description="z. B. QS, REDcert-EU, VLOG (Pflicht beim Zertifikat)")
    nummer: Optional[str] = Field(None, max_length=80)
    aussteller: Optional[str] = Field(None, max_length=200, description="Zertifizierungsstelle")
    gueltig_von: Optional[date] = None
    gueltig_bis: Optional[date] = Field(None, description="Pflicht beim Zertifikat")
    erntejahr: Optional[int] = Field(None, ge=2000, le=2100)
    dateiname: Optional[str] = Field(None, max_length=255)


class UnterlageZurueckziehenIn(BaseModel):
    grund: str = Field(..., min_length=1, max_length=300)


class PortalUnterlageOut(BaseModel):
    id: str
    art: str
    art_anzeige: str
    bezeichnung: str
    system: Optional[str] = None
    nummer: Optional[str] = None
    aussteller: Optional[str] = None
    gueltig_von: Optional[date] = None
    gueltig_bis: Optional[date] = None
    erntejahr: Optional[int] = None
    stand: Optional[str] = None
    stand_anzeige: Optional[str] = None
    dateiname: str
    groesse: int
    groesse_kb: float
    sha256: str
    angelegt_von: str
    angelegt_am: datetime
    zurueckgezogen_am: Optional[datetime] = None
    zurueckgezogen_von: Optional[str] = None
    zurueckgezogen_grund: Optional[str] = None


class PortalUnterlageDateiOut(BaseModel):
    pdf: str = Field(..., description="PDF, Base64-kodiert")
    dateiname: str


class UnterlageErledigtOut(BaseModel):
    id: str
    ok: bool = True


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/portal-unterlagen", response_model=list[PortalUnterlageOut],
            summary="Unterlagen fuer alle Kunden im Portal", dependencies=SCHREIBEN["BERECHNEN"])
def liste(auch_zurueckgezogene: bool = Query(False), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> list[dict]:
    return unterlagen.liste(db, tenant_id, auch_zurueckgezogene=auch_zurueckgezogene)


@router.post("/portal-unterlagen", response_model=PortalUnterlageOut, status_code=201,
             summary="Unterlage ins Portal stellen (Zertifikat, Merkblatt, Rundschreiben)",
             dependencies=SCHREIBEN["QUALITAET"],
             responses={409: {"description": "Abgelehnt"}, 422: {"description": "Datei kein gueltiges Base64"}})
def ablegen(body: PortalUnterlageIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        daten = base64.b64decode(body.inhalt, validate=True)
    except ValueError as exc:  # binascii.Error ist ein ValueError
        raise HTTPException(status_code=422, detail="Datei ist kein gueltiges Base64.") from exc
    try:
        zeile = unterlagen.ablegen(db, tenant_id, akteur, art=body.art, bezeichnung=body.bezeichnung, inhalt=daten,
                                   system=body.system, nummer=body.nummer, aussteller=body.aussteller,
                                   gueltig_von=body.gueltig_von, gueltig_bis=body.gueltig_bis,
                                   erntejahr=body.erntejahr, wunsch_dateiname=body.dateiname)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.get("/portal-unterlagen/{unterlage_id}/inhalt", response_model=PortalUnterlageDateiOut,
            summary="Portalunterlage ansehen (PDF)", dependencies=SCHREIBEN["BERECHNEN"])
def ansehen(unterlage_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> PortalUnterlageDateiOut:
    try:
        daten, name = unterlagen.inhalt_intern(db, tenant_id, unterlage_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return PortalUnterlageDateiOut(pdf=base64.b64encode(daten).decode("ascii"), dateiname=name)


@router.post("/portal-unterlagen/{unterlage_id}/actions/zurueckziehen", response_model=UnterlageErledigtOut,
             summary="Portalunterlage zurueckziehen (im Portal ausblenden, nicht loeschen)",
             dependencies=SCHREIBEN["QUALITAET"])
def zurueckziehen(unterlage_id: str, body: UnterlageZurueckziehenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> UnterlageErledigtOut:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        unterlagen.zurueckziehen(db, tenant_id, unterlage_id, akteur, body.grund)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return UnterlageErledigtOut(id=unterlage_id)


def _freigabe(unterlage_id: str, sichtbar: bool, request: Request, tenant_id: str, db: Session) -> UnterlageErledigtOut:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        unterlagen.kunden_unterlage_freigeben(db, tenant_id, unterlage_id, akteur, sichtbar)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return UnterlageErledigtOut(id=unterlage_id)


@router.post("/crm/kunden-unterlagen/{unterlage_id}/actions/portal-zeigen", response_model=UnterlageErledigtOut,
             summary="Unterlage der Kundenakte im Kundenportal zeigen", dependencies=SCHREIBEN["CRM"])
def portal_zeigen(unterlage_id: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> UnterlageErledigtOut:
    return _freigabe(unterlage_id, True, request, tenant_id, db)


@router.post("/crm/kunden-unterlagen/{unterlage_id}/actions/portal-verbergen", response_model=UnterlageErledigtOut,
             summary="Unterlage der Kundenakte im Kundenportal wieder verbergen", dependencies=SCHREIBEN["CRM"])
def portal_verbergen(unterlage_id: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> UnterlageErledigtOut:
    return _freigabe(unterlage_id, False, request, tenant_id, db)
