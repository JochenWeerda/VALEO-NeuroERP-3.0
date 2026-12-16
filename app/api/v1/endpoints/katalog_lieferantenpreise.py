"""Lieferantenpreislisten in die Einkaufskonditionen: Vorschau und Uebernahme (ADR Punkte 22, 28, 30; K3c).

Fachlogik in ``app/services/katalog/lieferantenpreise.py``. Einkaufspreise sieht nur, wer Marge sehen darf
(``MARGE_LESEN``); uebernehmen darf die Stammdatenpflege mit diesem Recht, und nur mit der bestaetigten Zahl der
Preisaenderungen.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import MARGE_LESEN, SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import lieferantenpreise

router = APIRouter(prefix="/stammdaten/katalog", tags=["Stammdaten - Katalogabgleich"])


class PreisZeileOut(BaseModel):
    id: str
    dateiquelle_id: str
    dateiquelle: str
    partner_id: str
    lieferant: Optional[str] = None
    externe_id: str
    bezeichnung: str
    artikel_id: Optional[str] = None
    artikelnummer: Optional[str] = None
    artikel: Optional[str] = None
    ek_alt: Optional[Decimal] = None
    ek_neu: Optional[Decimal] = None
    preiseinheit: Optional[Decimal] = None
    aenderung_prozent: Optional[float] = None
    gueltig_ab: Optional[date] = None
    synthetisch: bool
    quelle_stand: Optional[str] = None
    aktion: Literal["aendern", "neu", "gleich", "hinweis"]
    grund: Optional[str] = None


class PreiseUebernehmenIn(BaseModel):
    erwartet: int = Field(..., ge=0, description="Zahl der Preisaenderungen (aendern + neu) laut Vorschau")


class PreisUebernahmeOut(BaseModel):
    dateiquelle_id: str
    anzahl_geaendert: int
    anzahl_neu: int


@router.get("/lieferantenpreise", response_model=list[PreisZeileOut], dependencies=MARGE_LESEN,
            summary="Preisvorschau der Lieferantenpreislisten gegen die Einkaufskonditionen (schreibt nichts)")
def vorschau(dateiquelle_id: Optional[str] = Query(None, max_length=36), tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> list[dict]:
    return lieferantenpreise.vorschau(db, tenant_id, dateiquelle_id)


@router.post("/dateiquellen/{dateiquelle_id}/actions/preise-uebernehmen", response_model=PreisUebernahmeOut,
             summary="Preise einer Lieferantenpreisliste in die Einkaufskonditionen uebernehmen",
             dependencies=[*SCHREIBEN["STAMMDATEN"], *MARGE_LESEN])
def uebernehmen(dateiquelle_id: str, body: PreiseUebernehmenIn, request: Request,
                tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        ergebnis = lieferantenpreise.uebernehmen(db, tenant_id, dateiquelle_id, akteur, erwartet=body.erwartet)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return ergebnis
