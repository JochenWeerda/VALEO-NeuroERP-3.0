"""Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (S1c).

Zugang zum Dienst ``app.services.saatgut_lizenzabrechnung``; Liste "Saatgut-Lizenzabrechnung" mit Festschreiben,
Zahlung vermerken und Verwerfen.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SAATGUT_AUFZEICHNUNG, SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import saatgut_lizenzabrechnung as dienst

router = APIRouter(prefix="/saatgut/lizenzabrechnung", tags=["Saatgut"])

_WJ = r"^\d{4}/\d{2}$"
_FEHLER: dict[int | str, dict[str, Any]] = {404: {"description": "Abrechnung unbekannt"},
                                            409: {"description": "Fachlich abgelehnt"}}


class LizenzZeileOut(BaseModel):
    id: str = Field(..., description="Zeilenschluessel: Abrechnung, vor dem Festschreiben die Sorte")
    sorte_id: str
    sorte: Optional[str] = None
    wirtschaftsjahr: str
    menge_kg: Decimal
    menge_dt: Decimal
    positionen: int
    ohne_gewicht: int
    gebuehr_eur_dt: Optional[Decimal] = None
    gebuehr_quelle: Optional[str] = None
    betrag: Optional[Decimal] = None
    stand: Literal["offen", "ohne_gebuehr", "ohne_menge", "festgeschrieben", "abweichend", "bezahlt"]
    abrechnung_id: Optional[str] = None
    festgeschrieben_betrag: Optional[Decimal] = None
    bezahlt_am: Optional[datetime] = None


class LizenzabrechnungOut(BaseModel):
    wirtschaftsjahr: str
    items: list[LizenzZeileOut]
    total: int
    summe_eur: Decimal
    offen: int
    ohne_sorte: int
    ohne_gewicht: int


class FestschreibenIn(BaseModel):
    wirtschaftsjahr: str = Field(..., pattern=_WJ)
    anzahl: int = Field(..., ge=1, description="Zahl der offenen Sorten aus der Vorschau (Bestaetigung)")


class BezahltIn(BaseModel):
    bezahlt_am: Optional[date] = Field(None, description="Ohne Angabe heute; nie in der Zukunft")


class ErgebnisOut(BaseModel):
    success: bool = True
    summary: str


def _fachlich(db: Session, fn: Any, *args: Any) -> Any:
    try:
        ergebnis = fn(*args)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(getattr(exc, "detail", exc))) from exc
    return ergebnis


@router.get("", response_model=LizenzabrechnungOut, dependencies=SAATGUT_AUFZEICHNUNG,
            summary="Lizenzabrechnung je Sorte (Vorschau und festgeschriebener Stand)", responses={409: _FEHLER[409]})
def lizenzabrechnung(wirtschaftsjahr: Optional[str] = Query(None, pattern=_WJ,
                                                             description="Ohne Angabe das zuletzt abgelaufene"),
                     tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return _fachlich(db, dienst.abrechnung, db, tenant_id, wirtschaftsjahr or dienst.abzurechnendes_wirtschaftsjahr())


@router.post("/festschreiben", response_model=LizenzabrechnungOut, dependencies=SCHREIBEN["AGRAR"],
             summary="Offene Sorten eines abgelaufenen Wirtschaftsjahres festschreiben", responses={409: _FEHLER[409]})
def festschreiben(body: FestschreibenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    ergebnis = _fachlich(db, dienst.festschreiben, db, tenant_id, body.wirtschaftsjahr, akteur, body.anzahl)
    db.commit()
    return ergebnis


@router.post("/{abrechnung_id}/bezahlt", response_model=ErgebnisOut, dependencies=SCHREIBEN["AGRAR"],
             summary="Zahlung der Lizenzabrechnung vermerken", responses=_FEHLER)
def bezahlt(abrechnung_id: str, body: BezahltIn, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    _fachlich(db, dienst.bezahlt, db, tenant_id, abrechnung_id, body.bezahlt_am)
    db.commit()
    return {"summary": "Zahlung vermerkt."}


@router.post("/{abrechnung_id}/verwerfen", response_model=ErgebnisOut, dependencies=SCHREIBEN["AGRAR"],
             summary="Unbezahlte Lizenzabrechnung verwerfen (Neuberechnung)", responses=_FEHLER)
def verwerfen(abrechnung_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    _fachlich(db, dienst.verwerfen, db, tenant_id, abrechnung_id)
    db.commit()
    return {"summary": "Abrechnung verworfen; die Sorte ist wieder offen."}
