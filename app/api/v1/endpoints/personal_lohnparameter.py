"""Lohnparameter pflegen: Liste, erfassen, durch eine zweite Person freigeben (Nutzerentscheidung 01.01.2027).

Die Parameter gelten fuer alle Mandanten: Erfassen und Freigeben sind Plattformrecht (``admin``), die Datenbank
haelt Vier Augen fest. Lesen darf das Personalwesen. Die Rechnung nimmt nur freigegebene Zeilen.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import PERSONAL, PLATTFORM
from app.auth.deps import require_roles
from app.core.database import get_db
from app.services import lohn_parameter_pflege as pflege

router = APIRouter(prefix="/personal/lohn/parameter", tags=["personal", "hr", "lohn"])

_lesen = require_roles(*PERSONAL, "PERSONAL_LESEN", *PLATTFORM)
_pflegen = require_roles(*PLATTFORM)

Stand = Literal["offen", "gueltig", "abgeloest"]


class LohnParameterOut(BaseModel):
    id: str
    schluessel: str
    block: str
    wert: Decimal
    einheit: str
    gueltig_ab: date
    gueltig_bis: Optional[date] = None
    anwendbar_ab_periode: date = Field(description="Abrechnungsmonat, ab dem die Software den Wert anwendet")
    veroeffentlicht_am: Optional[date] = None
    status: str = Field(description="enacted | transitional | draft | unverified")
    szenario: str = Field(description="verbindlich | entwurf")
    quelle_fundstelle: str
    quelle_url: Optional[str] = None
    rueckrechnung_grundlage: Optional[str] = None
    ersetzt_id: Optional[str] = None
    erfasst_von: str
    erfasst_am: datetime
    freigegeben_von: Optional[str] = None
    freigegeben_am: Optional[datetime] = None
    stand: Stand = Field(description="offen (nicht freigegeben) | gueltig | abgeloest")


class LohnParameterIn(BaseModel):
    schluessel: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    wert: Decimal
    gueltig_ab: date
    gueltig_bis: Optional[date] = None
    anwendbar_ab_periode: Optional[date] = Field(
        None, description="Monatserster; ohne Angabe der Monat des Gueltigkeitsbeginns")
    veroeffentlicht_am: Optional[date] = None
    status: Literal["enacted", "transitional", "draft", "unverified"]
    szenario: Literal["verbindlich", "entwurf"] = "verbindlich"
    quelle_fundstelle: str = Field(min_length=3, max_length=500)
    quelle_url: Optional[str] = Field(None, max_length=1000)
    quelle_abgerufen_am: Optional[date] = None
    rueckrechnung_grundlage: Optional[str] = Field(None, max_length=500)
    ersetzt_id: Optional[UUID] = Field(None, description="Zeile, die dieser Wert abloest")


def _person(user: dict) -> str:
    kennung = str(user.get("sub") or "").strip()
    if not kennung:
        raise HTTPException(status_code=403, detail="Gepruefte Anmeldung erforderlich")
    return kennung


def _abgelehnt(fehler: pflege.PflegeAbgelehnt) -> HTTPException:
    return HTTPException(status_code=409 if fehler.konflikt else 422, detail=str(fehler))


@router.get("", response_model=list[LohnParameterOut], summary="Lohnparameter mit Gueltigkeit, Herkunft und Freigabe")
def parameter_liste(
    schluessel: Optional[str] = Query(None, max_length=64),
    stand: Optional[Stand] = Query(None),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    _user: dict = Depends(_lesen),
) -> list[dict]:
    return pflege.liste(db, schluessel=schluessel, stand=stand, limit=limit)


@router.post("", response_model=LohnParameterOut, status_code=201,
             summary="Lohnparameter erfassen (gilt erst nach Freigabe durch eine zweite Person)")
def parameter_erfassen(payload: LohnParameterIn, db: Session = Depends(get_db),
                       user: dict = Depends(_pflegen)) -> dict:
    try:
        zeile = pflege.erfassen(db, payload.model_dump(), _person(user))
        db.commit()
        return zeile
    except pflege.PflegeAbgelehnt as fehler:
        db.rollback()
        raise _abgelehnt(fehler) from None


@router.post("/{zeile_id}/freigeben", response_model=LohnParameterOut,
             summary="Lohnparameter freigeben (Vier Augen: nicht durch die erfassende Person)")
def parameter_freigeben(zeile_id: UUID, db: Session = Depends(get_db), user: dict = Depends(_pflegen)) -> dict:
    try:
        zeile = pflege.freigeben(db, str(zeile_id), _person(user))
        db.commit()
        return zeile
    except pflege.PflegeAbgelehnt as fehler:
        db.rollback()
        if str(fehler) == pflege.NICHT_GEFUNDEN:
            raise HTTPException(status_code=404, detail=str(fehler)) from None
        raise _abgelehnt(fehler) from None
