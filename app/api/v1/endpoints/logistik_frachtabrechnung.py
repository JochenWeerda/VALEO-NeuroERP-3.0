"""LO-10: Sammelabrechnung ueber mehrere Touren und Gutschrift an den Spediteur.

Fachlogik in ``app/services/frachtabrechnung.py``; der Weg prueft Rechte und Eingaben und haelt die Transaktion.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import frachtabrechnung as dienst

router = APIRouter(prefix="/logistik", tags=["logistik", "frachtkosten"])


class TourAnteilIn(BaseModel):
    tour_id: str = Field(..., min_length=1)
    net_amount_eur: Decimal = Field(..., gt=0)


class FrachtabrechnungIn(BaseModel):
    belegart: Literal["rechnung", "gutschrift"]
    carrier_id: str = Field(..., min_length=1, description="Spediteur (Lieferanten-Nr.)")
    invoice_number: Optional[str] = Field(None, max_length=60, description="nur bei Rechnung: Nummer des Spediteurs")
    invoice_date: date
    steuersatz: Decimal = Field(Decimal("19"), ge=0, le=100)
    touren: list[TourAnteilIn] = Field(..., min_length=1, max_length=200)
    bemerkung: Optional[str] = Field(None, max_length=1000)
    debit_account: str = "4820"
    credit_account: str = "1600"
    tax_account: str = "1576"


@router.post("/freight-cost/abrechnung", response_model=TypedObjectOut, status_code=201,
             summary="Sammelabrechnung oder Gutschrift an den Spediteur (LO-10)", dependencies=SCHREIBEN["LOGISTIK"])
def abrechnen(body: FrachtabrechnungIn, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    try:
        beleg = dienst.rechne_ab(
            db, tenant_id, belegart=body.belegart, carrier_id=body.carrier_id,
            touren=[(t.tour_id, t.net_amount_eur) for t in body.touren], datum=body.invoice_date,
            steuersatz=body.steuersatz, nummer=(body.invoice_number or "").strip() or None, bemerkung=body.bemerkung,
            konten=dienst.Konten(body.debit_account, body.credit_account, body.tax_account))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return beleg


@router.get("/freight-cost/abrechnung/{beleg_id}", response_model=TypedObjectOut,
            summary="Frachtbeleg mit Touren (Druckdaten der Gutschrift)")
def lesen(beleg_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return dienst.lese_abrechnung(db, tenant_id, beleg_id)
