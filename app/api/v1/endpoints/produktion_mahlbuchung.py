"""PM-08: Mahlbuchung - Rohwarencharge vermahlen, Erzeugnisse mit Ausbeute und Verpackung buchen, stornieren.

Fachlogik in ``app/services/mahlbuchung.py``; dieser Weg prueft Rechte und Eingaben, nennt den Akteur aus dem Token
und haelt die Transaktion.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.business_time import business_today
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import mahlbuchung as dienst

router = APIRouter(prefix="/produktion/mahlbuchungen", tags=["Produktion - Muehle"])


class PostenIn(BaseModel):
    artikel: str = Field(..., min_length=1, description="Artikel-ID oder Artikel-Nr.")
    menge: Decimal = Field(..., gt=0)
    einheit: Optional[str] = Field(None, max_length=10)


class MahlbuchungIn(BaseModel):
    lager: str = Field(..., min_length=1, description="Lager-ID oder Lagercode")
    rohware_artikel: str = Field(..., min_length=1)
    rohware_menge: Decimal = Field(..., gt=0)
    einheit: str = Field("t", pattern="^(kg|dt|t)$")
    rohware_charge: Optional[str] = Field(None, max_length=64, description="ohne Angabe FIFO auf die Chargen")
    erzeugnisse: list[PostenIn] = Field(..., min_length=1, max_length=20)
    verpackung: list[PostenIn] = Field(default_factory=list, max_length=20)
    buchungsdatum: Optional[date] = None
    bemerkung: Optional[str] = Field(None, max_length=1000)


@router.get("", response_model=list[TypedObjectOut], summary="Mahlbuchungen")
def liste(limit: int = Query(200, ge=1, le=500), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> list[dict]:
    return dienst.liste_mahlungen(db, tenant_id, limit)


@router.get("/{ref}", response_model=TypedObjectOut, summary="Mahlbuchung lesen")
def lesen(ref: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return dienst.lese_mahlung(db, tenant_id, ref)


@router.post("", response_model=TypedObjectOut, status_code=201, summary="Mahlbuchung buchen",
             dependencies=SCHREIBEN["PRODUKTION"])
def buchen(payload: MahlbuchungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
           db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        ergebnis = dienst.buche_mahlung(
            db, tenant_id, lager_ref=payload.lager,
            rohware=dienst.Posten(payload.rohware_artikel, payload.rohware_menge, payload.einheit),
            rohware_charge=payload.rohware_charge,
            erzeugnisse=[dienst.Posten(e.artikel, e.menge) for e in payload.erzeugnisse],
            verpackung=[dienst.Posten(v.artikel, v.menge, v.einheit) for v in payload.verpackung],
            datum=payload.buchungsdatum or business_today(), akteur=akteur, bemerkung=payload.bemerkung)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return ergebnis


@router.post("/{ref}/storno", response_model=TypedObjectOut, summary="Mahlbuchung stornieren",
             dependencies=SCHREIBEN["PRODUKTION"])
def stornieren(ref: str, request: Request, tenant_id: str = Depends(get_tenant_id),
               db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        ergebnis = dienst.storniere_mahlung(db, tenant_id, ref, akteur, business_today())
        db.commit()
    except Exception:
        db.rollback()
        raise
    return ergebnis
