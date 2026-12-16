"""Sorte als Referenz aus dem Bundessortenamt und Gebuehren je Wirtschaftsjahr (ADR Punkte 24, 32; Schritt K4b).

Fachlogik in ``app/services/katalog/sorten.py``. Lesen darf jede Rolle mit Zugang; Sorten uebernehmen und Gebuehren
setzen darf der Agrarbereich (wie das Anlegen von Sorten).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import sorten

router = APIRouter(tags=["Stammdaten - Sorten"])

WIRTSCHAFTSJAHR = r"^[0-9]{4}/[0-9]{2}$"


class SorteOut(BaseModel):
    id: str
    variety_number: str
    name: str
    crop_type: Optional[str] = None
    zulassungsjahr: Optional[int] = None
    reifezahl: Optional[str] = None
    qualitaetsgruppe: Optional[str] = None
    bsa_kennung: Optional[str] = None
    bsa_nr: Optional[str] = None
    upov_code: Optional[str] = None
    art_botanisch: Optional[str] = None
    eu_katalog_kennung: Optional[str] = None
    stv_zahlencode: Optional[str] = None
    sortenschutz_art: Optional[str] = None
    schutzinhaber: Optional[str] = None
    bsa_status: Optional[str] = None
    bsa_gueltig_bis: Optional[date] = None
    bsa_quelle_stand: Optional[str] = None
    katalog_eintrag_id: Optional[str] = None
    aktiv: Optional[bool] = None


class SorteUebernehmenIn(BaseModel):
    sortennummer: Optional[str] = Field(None, max_length=20,
                                        description="Nummer einer neuen Sorte; leer = BSA-Antragsnummer")


class EigenschaftOut(BaseModel):
    merkmal: str
    wert: str
    skala: Optional[str] = None
    art: Optional[str] = None
    region: Optional[str] = None
    jahr: Optional[int] = None
    quelle: str
    neu: bool = False
    synthetisch: bool = False
    stand: Optional[datetime] = None


class GebuehrIn(BaseModel):
    wirtschaftsjahr: str = Field(..., pattern=WIRTSCHAFTSJAHR)
    lizenzgebuehr_eur_dt: Optional[Decimal] = Field(None, ge=0)
    nachbaugebuehr_eur_dt: Optional[Decimal] = Field(None, ge=0)
    ust_satz: Optional[Decimal] = Field(None, ge=0, lt=100)
    quelle: str = Field(..., min_length=3, max_length=200)


class GebuehrNeuIn(GebuehrIn):
    sorte_id: str = Field(..., max_length=64)


class GebuehrOut(BaseModel):
    id: str
    sorte_id: str
    sorte: str
    variety_number: str
    wirtschaftsjahr: str
    lizenzgebuehr_eur_dt: Optional[Decimal] = None
    nachbaugebuehr_eur_dt: Optional[Decimal] = None
    ust_satz: Optional[Decimal] = None
    quelle: str
    angelegt_von: str
    angelegt_am: datetime


def _fachlich(db: Session, fn: Any, *args: Any, schreibend: bool = False, **kwargs: Any) -> Any:
    try:
        ergebnis = fn(*args, **kwargs)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if schreibend:
        db.commit()
    return ergebnis


@router.post("/stammdaten/katalog/eintraege/{eintrag_id}/actions/sorte-uebernehmen", response_model=SorteOut,
             summary="BSA-Eintrag als Sorte uebernehmen (amtliche Identitaet anlegen oder fortschreiben)",
             dependencies=SCHREIBEN["AGRAR"])
def sorte_uebernehmen(eintrag_id: str, body: SorteUebernehmenIn, request: Request,
                      tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, sorten.sorte_uebernehmen, db, tenant_id, eintrag_id, akteur, schreibend=True,
                     sortennummer=body.sortennummer)


@router.get("/stammdaten/sorten/gebuehren", response_model=list[GebuehrOut],
            summary="Lizenz- und Nachbaugebuehren je Sorte und Wirtschaftsjahr")
def gebuehren(sorte_id: Optional[str] = Query(None, max_length=64), limit: int = Query(200, ge=1, le=1000),
              tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return sorten.gebuehren(db, tenant_id, sorte_id, limit)


@router.post("/stammdaten/sorten/gebuehren", response_model=GebuehrOut, status_code=201,
             summary="Gebuehren einer Sorte fuer ein Wirtschaftsjahr setzen", dependencies=SCHREIBEN["AGRAR"])
def gebuehr_setzen(body: GebuehrNeuIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                   db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    werte = body.model_dump(exclude={"sorte_id", "wirtschaftsjahr"})
    return _fachlich(db, sorten.gebuehr_setzen, db, tenant_id, body.sorte_id, body.wirtschaftsjahr, akteur,
                     schreibend=True, **werte)


@router.get("/stammdaten/sorten/{sorte_id}/gebuehr-am", response_model=Optional[GebuehrOut],
            summary="Gebuehren, die am Liefertag gelten (Wirtschaftsjahr ab 1. Juli)")
def gebuehr_am(sorte_id: str, tag: date = Query(...), tenant_id: str = Depends(get_tenant_id),
               db: Session = Depends(get_db)) -> Optional[dict]:
    def lesen() -> Optional[dict]:
        sorten.sorte(db, tenant_id, sorte_id)
        return sorten.gebuehr_am(db, tenant_id, sorte_id, tag)

    return _fachlich(db, lesen)


@router.get("/stammdaten/sorten/{sorte_id}/eigenschaften", response_model=list[EigenschaftOut],
            summary="Agronomische Merkmale der Sorte aus den Sortenlisten (Noten 1-9, je Merkmal eine Zeile)")
def eigenschaften(sorte_id: str, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> list[dict]:
    return _fachlich(db, sorten.eigenschaften, db, tenant_id, sorte_id)
