"""Aufzeichnungen nach der Saatgutaufzeichnungsverordnung (SaatAufzV): Ein- und Ausgaenge von Saatgut (S1a).

Zugang zum Dienst ``app.services.saatgut_aufzeichnungen``; Liste "Saatgut-Aufzeichnungen" und Ausgabe als CSV fuer
die Saatgutverkehrskontrolle.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SAATGUT_AUFZEICHNUNG
from app.core.business_time import business_today
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import saatgut_aufzeichnungen

router = APIRouter(prefix="/saatgut/aufzeichnungen", tags=["Saatgut"])

Richtung = Literal["eingang", "ausgang"]


class AufzeichnungOut(BaseModel):
    beleg_id: str
    beleg_nr: Optional[str] = None
    doc_type: str
    datum: Optional[date] = None
    richtung: Richtung
    partner: Optional[str] = None
    partner_nr: Optional[str] = None
    position: int
    artikelnummer: Optional[str] = None
    bezeichnung: Optional[str] = None
    menge: Optional[Decimal] = None
    einheit: Optional[str] = None
    kg: Optional[Decimal] = None
    art: Optional[str] = None
    kategorie: Optional[str] = None
    sortenbezeichnung: Optional[str] = None
    nummer: Optional[str] = None
    charge: Optional[str] = None
    storniert: bool
    fehlt: list[str]


class AufzeichnungListeOut(BaseModel):
    items: list[AufzeichnungOut]
    total: int
    unvollstaendig: int


def _lesen(db: Session, tenant_id: str, von: date, bis: date, richtung: Optional[str]) -> list[dict]:
    try:
        return saatgut_aufzeichnungen.aufzeichnungen(db, tenant_id, von, bis, richtung)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _zeitraum(von: Optional[date], bis: Optional[date]) -> tuple[date, date]:
    heute = business_today()
    return von or date(heute.year, 1, 1), bis or heute


@router.get("", response_model=AufzeichnungListeOut, summary="Ein- und Ausgaenge von Saatgut (SaatAufzV)",
            dependencies=SAATGUT_AUFZEICHNUNG, responses={422: {"description": "Zeitraum oder Richtung ungueltig"}})
def liste(von: Optional[date] = Query(None, description="Beginn, Vorgabe 1. Januar"),
          bis: Optional[date] = Query(None, description="Ende, Vorgabe heute"),
          richtung: Optional[Richtung] = None, tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> dict:
    zeilen = _lesen(db, tenant_id, *_zeitraum(von, bis), richtung)
    return {"items": zeilen, "total": len(zeilen), "unvollstaendig": sum(1 for z in zeilen if z["fehlt"])}


class ExportOut(BaseModel):
    csv: str
    filename: str


@router.get("/export", response_model=ExportOut, summary="Aufzeichnungen als CSV (Saatgutverkehrskontrolle)",
            dependencies=SAATGUT_AUFZEICHNUNG, responses={422: {"description": "Zeitraum oder Richtung ungueltig"}})
def export(von: Optional[date] = Query(None), bis: Optional[date] = Query(None), richtung: Optional[Richtung] = None,
           tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    anfang, ende = _zeitraum(von, bis)
    inhalt = saatgut_aufzeichnungen.als_csv(_lesen(db, tenant_id, anfang, ende, richtung))
    return {"csv": inhalt, "filename": f"saatgut-aufzeichnungen-{anfang.isoformat()}-{ende.isoformat()}.csv"}
