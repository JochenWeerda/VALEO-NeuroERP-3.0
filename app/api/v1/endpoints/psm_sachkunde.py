"""PSM-Abgabe mit Sachkundepruefung: Register je Kunde und Pruefung je Beleg (Paragraf 23 Abs. 1 PflSchG; P1).

Zugaenge zum Dienst ``app.services.psm_sachkunde``; Maske Kundenakte (Register "PSM-Sachkunde"), Liste
"PSM Sachkunde" und Belegaktion "Sachkunde-Vorlage erfassen".
"""
from __future__ import annotations

import base64
from datetime import date, datetime
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import psm_sachkunde

router = APIRouter(tags=["PSM-Sachkunde"])

Rolle = Literal["betrieb", "dienstleister"]
Abholer = Literal["erwerber", "angehoerige_mitarbeiter", "beauftragter", "zustellung"]


class NachweisOut(BaseModel):
    id: str
    customer_id: str
    rolle: Rolle
    inhaber_name: str
    dienstleister_firma: Optional[str] = None
    nachweis_nr: str
    ausstellende_stelle: str
    vorgelegt_am: date
    ausweis_geprueft: bool
    geprueft_von: str
    wiedervorlage_am: date
    kopie_vorhanden: bool
    beendet_am: Optional[date] = None
    beendet_grund: Optional[str] = None
    angelegt_am: datetime
    status: Literal["gueltig", "wiedervorlage", "beendet"]
    kunde: Optional[str] = None
    kundennr: Optional[str] = None


class NachweisListeOut(BaseModel):
    items: list[NachweisOut]
    total: int


class NachweisIn(BaseModel):
    rolle: Rolle = "betrieb"
    inhaber_name: str = Field(..., max_length=200)
    dienstleister_firma: Optional[str] = Field(None, max_length=200)
    nachweis_nr: str = Field(..., max_length=60)
    ausstellende_stelle: str = Field(..., max_length=200)
    vorgelegt_am: date
    ausweis_geprueft: bool
    kopie: Optional[str] = Field(None, description="Kopie des Nachweises als PDF, Base64 (optional)")


class BeendenIn(BaseModel):
    grund: str = Field(..., max_length=300)


class PositionOut(BaseModel):
    position: int
    artikelnummer: Optional[str] = None
    kennnummer: str


class PruefungOut(BaseModel):
    id: str
    grundlage: Literal["register", "vorlage"]
    nachweis_id: Optional[str] = None
    inhaber_name: str
    nachweis_nr: str
    ausstellende_stelle: str
    ausweis_geprueft: bool
    abholer: Optional[Abholer] = None
    vollmacht_geprueft: bool
    kennnummern: list[str]
    geprueft_von: str
    geprueft_am: datetime


class BelegStatusOut(BaseModel):
    doc_type: str
    status: str
    erforderlich: bool
    sperrt: bool
    erfuellt: bool
    positionen: list[PositionOut]
    nachweis: Optional[NachweisOut] = None
    pruefung: Optional[PruefungOut] = None


class VorlageIn(BaseModel):
    inhaber_name: str = Field(..., max_length=200)
    nachweis_nr: str = Field(..., max_length=60)
    ausstellende_stelle: str = Field(..., max_length=200)
    ausweis_geprueft: bool
    abholer: Abholer = "erwerber"
    vollmacht_geprueft: bool = False


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


def _mit_status(zeile: Optional[dict]) -> Optional[dict]:
    if zeile is None or "status" in zeile:
        return zeile
    return {**zeile, "status": "gueltig"}


@router.get("/stammdaten/psm-sachkunde", response_model=NachweisListeOut, summary="Sachkundenachweise aller Kunden")
def alle(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    zeilen = psm_sachkunde.liste(db, tenant_id)
    return {"items": zeilen, "total": len(zeilen)}


@router.get("/crm/customers/{customer_id}/psm-sachkunde", response_model=list[NachweisOut],
            summary="Sachkundenachweise des Kunden")
def je_kunde(customer_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return psm_sachkunde.liste(db, tenant_id, customer_id)


@router.post("/crm/customers/{customer_id}/psm-sachkunde", response_model=NachweisOut, status_code=201,
             summary="Vorlage eines Sachkundenachweises hinterlegen", dependencies=SCHREIBEN["VERKAUF"],
             responses={404: {"description": "Kunde unbekannt"}, 409: {"description": "Vorlage abgelehnt"},
                        422: {"description": "Kopie kein gueltiges Base64"}})
def hinterlegen(customer_id: str, body: NachweisIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    daten = None
    if body.kopie:
        try:
            daten = base64.b64decode(body.kopie, validate=True)
        except ValueError as exc:  # binascii.Error ist ein ValueError
            raise HTTPException(status_code=422, detail="Kopie ist kein gueltiges Base64.") from exc
    try:
        zeile = psm_sachkunde.hinterlegen(
            db, tenant_id, customer_id, akteur, rolle=body.rolle, inhaber_name=body.inhaber_name,
            dienstleister_firma=body.dienstleister_firma, nachweis_nr=body.nachweis_nr,
            ausstellende_stelle=body.ausstellende_stelle, vorgelegt_am=body.vorgelegt_am,
            ausweis_geprueft=body.ausweis_geprueft, kopie=daten)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/stammdaten/psm-sachkunde/{nachweis_id}/actions/beenden", response_model=NachweisOut,
             summary="Sachkundenachweis beenden (entzogen, ausgeschieden)", dependencies=SCHREIBEN["VERKAUF"])
def beenden(nachweis_id: str, body: BeendenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    gepruefter_akteur_aus_request(request)
    try:
        psm_sachkunde.beenden(db, tenant_id, nachweis_id, body.grund)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return next(z for z in psm_sachkunde.liste(db, tenant_id) if z["id"] == nachweis_id)


@router.get("/stammdaten/psm-sachkunde/{nachweis_id}/kopie", response_class=Response,
            summary="Kopie des Sachkundenachweises (PDF)", responses={200: {"content": {"application/pdf": {}}}})
def kopie(nachweis_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> Response:
    try:
        daten, name = psm_sachkunde.kopie(db, tenant_id, nachweis_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return Response(content=daten, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.get("/docflow/{doc_id}/psm-sachkunde", response_model=BelegStatusOut,
            summary="Sachkundepruefung des Belegs: erforderlich, Nachweis, Pruefung")
def beleg_status(doc_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    try:
        status = psm_sachkunde.beleg_status(db, tenant_id, doc_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return {**status, "nachweis": _mit_status(status["nachweis"])}
