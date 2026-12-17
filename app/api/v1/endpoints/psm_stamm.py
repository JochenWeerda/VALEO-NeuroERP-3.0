"""Regulatorischer PSM-Stamm: Datenstaende, Zulassung zum Stichtag, wirkstoffgleiche Mittel, Import
(ADR artikelvarianten-katalogquellen-20261215, Punkt 33; Schritt A4a).

Fachlogik in ``app/services/psm_stamm.py``. Jede Antwort traegt den Datenstand und die Quellenangabe des BVL; ein
Stichtag liest den Stand, der an diesem Tag galt.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import psm_stamm

router = APIRouter(prefix="/stammdaten/psm-stamm", tags=["Stammdaten - Pflanzenschutz-Stamm"])


class DatenstandOut(BaseModel):
    id: str
    quelle: str
    stand: date
    synthetisch: bool
    anzahl_neu: int
    anzahl_geaendert: int
    anzahl_entfallen: int
    tabellen: list[str]
    angelegt_von: str
    angelegt_am: datetime


class ImportOut(DatenstandOut):
    unveraendert: bool


class ImportIn(BaseModel):
    """Echter Abruf beim BVL; nur mit freigeschalteter Quelle bvl_psm (synthetische Laeufe gibt es nur im Test)."""

    tabellen: Optional[list[str]] = Field(None, description="Teilmenge der BVL-Tabellen; Standard alle")


class MittelOut(BaseModel):
    kennr: str
    datenstand: DatenstandOut
    quellenangabe: str
    mittel: dict[str, Any]
    abgelaufen: bool
    aufbrauchfrist: Optional[str] = None
    wirkstoffe: list[dict[str, Any]]
    abpackungen: list[dict[str, Any]]
    vertrieb: list[dict[str, Any]]
    wirkungsbereiche: list[Optional[str]]
    kennzeichnung: dict[str, list[Optional[str]]]
    auflagen: list[dict[str, Any]]
    hinweise: list[Optional[str]]
    anwendungen: list[dict[str, Any]]


class GleichesMittelOut(BaseModel):
    kennr: str
    mittelname: Optional[str] = None
    zul_ende: Optional[str] = None
    abgelaufen: bool


class WirkstoffgleichOut(BaseModel):
    kennr: str
    wirknr: list[str]
    datenstand: DatenstandOut
    quellenangabe: str
    hinweis: str
    mittel: list[GleichesMittelOut]


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/datenstaende", response_model=list[DatenstandOut], summary="Datenstaende des PSM-Stamms")
def datenstaende(synthetisch: bool = Query(False), tenant_id: str = Depends(get_tenant_id),
                 db: Session = Depends(get_db)) -> list[dict]:
    return psm_stamm.datenstaende(db, tenant_id, synthetisch)


@router.get("/mittel/{kennr}", response_model=MittelOut, summary="Zulassung eines Mittels zum Datenstand")
def mittel(kennr: str, stichtag: Optional[date] = Query(None, description="Stand, der an diesem Tag galt"),
           synthetisch: bool = Query(False), tenant_id: str = Depends(get_tenant_id),
           db: Session = Depends(get_db)) -> dict:
    try:
        return psm_stamm.mittel(db, tenant_id, kennr, stichtag=stichtag, synthetisch=synthetisch)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc


@router.get("/mittel/{kennr}/wirkstoffgleich", response_model=WirkstoffgleichOut,
            summary="Mittel mit denselben Wirkstoffen (ohne Austauschbarkeit)")
def wirkstoffgleich(kennr: str, stichtag: Optional[date] = Query(None), synthetisch: bool = Query(False),
                    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    try:
        return psm_stamm.wirkstoffgleich(db, tenant_id, kennr, stichtag=stichtag, synthetisch=synthetisch)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc


@router.post("/actions/importieren", response_model=ImportOut, summary="BVL-Datenstand uebernehmen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def importieren(request: Request, body: ImportIn = Body(default_factory=ImportIn),
                tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        ergebnis = psm_stamm.importieren(db, tenant_id, akteur, tabellen=body.tabellen)
    except ValidationFailedError as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return ergebnis
