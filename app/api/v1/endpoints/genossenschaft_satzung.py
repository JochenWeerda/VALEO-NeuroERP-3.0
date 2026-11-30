"""Genossenschaft - Satzungsprofile und Kontenrollen der Ergebnisverwendung (M3, ADR-087).

Lesen mit Finanz-Leserecht, Schreiben nur mit Finanz-Administration: Ein Satzungsprofil bestimmt, wie viel des
Ergebnisses in die Ruecklagen geht, und eine Kontenrolle, auf welches Konto gebucht wird.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_admin, finance_read
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance.satzungsprofil import referenzprofil_daten
from app.services import genossenschaft_satzung_service as dienst

router = APIRouter(prefix="/genossenschaft", tags=["Genossenschaft - Ergebnisverwendung"])


class SatzungsprofilOut(BaseModel):
    version: int
    gueltig_ab: date
    beschluss_datum: Optional[date] = None
    beschluss_organ: Optional[str] = None
    quelle: str
    erfasst_von: str
    profil: dict[str, Any]


class SatzungsprofilIn(BaseModel):
    gueltig_ab: date
    quelle: str = Field(..., min_length=1, description="Satzungsfassung bzw. Beschluss, aus dem die Regeln stammen")
    beschluss_datum: Optional[date] = None
    beschluss_organ: Optional[str] = Field(None, pattern="^(GENERAL_ASSEMBLY|BOARD_AND_SUPERVISORY_BOARD)$")
    profil: Optional[dict[str, Any]] = Field(None, description="Satzungsprofil (Schema app/finance/satzungsprofil.py)")
    referenzprofil_uebernehmen: bool = Field(
        False, description="Das Referenzprofil Agrar-eG uebernehmen - nur auf ausdruecklichen Auftrag, statt profil")


class KontenrolleOut(BaseModel):
    id: str = Field(..., description="Rolle als Kennung der Listenzeile")
    rolle: str
    bezeichnung: str
    kontoart: str
    account_number: Optional[str] = None


class KontenrolleIn(BaseModel):
    account_number: str = Field(..., min_length=1, max_length=20)


def _aus(v: dienst.Profilversion) -> SatzungsprofilOut:
    return SatzungsprofilOut(version=v.version, gueltig_ab=v.gueltig_ab, beschluss_datum=v.beschluss_datum,
                             beschluss_organ=v.beschluss_organ, quelle=v.quelle, erfasst_von=v.erfasst_von,
                             profil=v.daten)


def _nicht_lesbar(db: Session, exc: Exception) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=503, detail=f"Satzungsdaten nicht verfuegbar: {exc.__class__.__name__}")


@router.get("/satzungsprofile", response_model=list[SatzungsprofilOut], summary="Satzungsprofil-Versionen",
            dependencies=[Depends(finance_read)])
def liste_satzungsprofile(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        return [_aus(v) for v in dienst.profilversionen(db, tenant_id)]
    except SQLAlchemyError as exc:
        raise _nicht_lesbar(db, exc) from exc


@router.get("/satzungsprofile/gueltig", response_model=SatzungsprofilOut, summary="Am Stichtag gueltiges Profil",
            dependencies=[Depends(finance_read)])
def gueltiges_satzungsprofil(stichtag: date = Query(...), tenant_id: str = Depends(get_tenant_id),
                             db: Session = Depends(get_db)):
    try:
        return _aus(dienst.profil_am(db, tenant_id, stichtag))
    except SQLAlchemyError as exc:
        raise _nicht_lesbar(db, exc) from exc


@router.get("/satzungsprofile/referenz", response_model=TypedObjectOut, summary="Referenzprofil Agrar-eG (Vorlage)",
            dependencies=[Depends(finance_read)])
def referenzprofil():
    return referenzprofil_daten()


@router.post("/satzungsprofile", response_model=SatzungsprofilOut, status_code=201,
             summary="Neue Satzungsprofil-Version anlegen", dependencies=[Depends(finance_admin)])
def lege_satzungsprofil_an(body: SatzungsprofilIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                           db: Session = Depends(get_db)):
    if (body.profil is None) == (not body.referenzprofil_uebernehmen):
        raise HTTPException(status_code=400, detail="Entweder ein Profil angeben oder das Referenzprofil "
                                                    "ausdruecklich uebernehmen - nicht beides, nicht keins.")
    daten = referenzprofil_daten() if body.referenzprofil_uebernehmen else body.profil
    try:
        return _aus(dienst.lege_profil_an(db, tenant_id, daten, gueltig_ab=body.gueltig_ab, quelle=body.quelle,
                                          akteur=gepruefter_akteur_aus_request(request),
                                          beschluss_datum=body.beschluss_datum,
                                          beschluss_organ=body.beschluss_organ))
    except SQLAlchemyError as exc:
        raise _nicht_lesbar(db, exc) from exc


@router.get("/kontenrollen", response_model=list[KontenrolleOut], summary="Kontenrollen der Ergebnisverwendung",
            dependencies=[Depends(finance_read)])
def liste_kontenrollen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        zugeordnet = dienst.kontenrollen(db, tenant_id)
    except SQLAlchemyError as exc:
        raise _nicht_lesbar(db, exc) from exc
    return [KontenrolleOut(id=r, rolle=r, bezeichnung=name, kontoart=art, account_number=zugeordnet.get(r))
            for r, (name, art) in dienst.KONTENROLLEN.items()]


@router.put("/kontenrollen/{rolle}", response_model=list[KontenrolleOut], summary="Kontenrolle zuordnen",
            dependencies=[Depends(finance_admin)])
def setze_kontenrolle(rolle: str, body: KontenrolleIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)):
    try:
        dienst.setze_kontenrolle(db, tenant_id, rolle, body.account_number,
                                 akteur=gepruefter_akteur_aus_request(request))
    except SQLAlchemyError as exc:
        raise _nicht_lesbar(db, exc) from exc
    return liste_kontenrollen(tenant_id=tenant_id, db=db)
