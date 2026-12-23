"""Geldtransit Kasse/Bank in der Fibu (ADR-FIN-CASH-001, GT-01 bis GT-04): offene Betraege und Bankbestaetigung."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_read, finance_write
from app.core.database import get_db
from app.core.exceptions import DomainError
from app.core.tenant import get_tenant_id
from app.services.pos_geldtransit import Geldtransit

router = APIRouter(prefix="/finance/geldtransit", tags=["finance"])


class TransitVorschlag(BaseModel):
    line_id: str
    betrag: Decimal
    buchungstag: Optional[date] = None


class TransitOut(BaseModel):
    id: str = Field(description="Zeilenkennung = Transitreferenz")
    bewegung_id: str
    transitreferenz: str = Field(description="GT-... - gehoert in den Verwendungszweck der Einzahlung")
    richtung: str = Field(description="zur_bank | von_der_bank")
    betrag: Decimal
    bestaetigt: Decimal
    offen: Decimal
    kasse: Optional[str] = None
    datum: Optional[date] = None
    grund: Optional[str] = None
    vorschlaege: list[TransitVorschlag] = Field(default_factory=list,
                                                description="Ungeklaerte Bankzeilen, deren Text die Referenz nennt")
    journal_id: Optional[str] = None


class TransitBestaetigung(BaseModel):
    line_id: Optional[str] = Field(default=None, min_length=1, max_length=64,
                                   description="Kontoauszugszeile; leer = die eine Bankzeile, die die Referenz nennt")


@router.get("/offen", response_model=list[TransitOut], summary="Offene Transitbetraege Kasse/Bank mit Vorschlaegen",
            dependencies=[Depends(finance_read)])
def offen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return Geldtransit(db, tenant_id, "lesen").offene()


@router.post("/{referenz}/bestaetigen", response_model=TransitOut,
             summary="Transitvorgang mit der Kontoauszugszeile bestaetigen (Bank gegen Geldtransit)",
             dependencies=[Depends(finance_write)])
def bestaetigen(referenz: str, body: Optional[TransitBestaetigung] = None, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db), user: dict = Depends(finance_write)) -> dict:
    try:
        ergebnis = Geldtransit(db, tenant_id, str(user.get("sub") or "bankabgleich")).bestaetigen(
            referenz, body.line_id if body else None)
        db.commit()
        return ergebnis
    except DomainError as abgelehnt:
        db.rollback()
        status = 404 if abgelehnt.__class__.__name__ == "EntityNotFoundError" else (
            409 if abgelehnt.__class__.__name__ == "ConflictError" else 422)
        raise HTTPException(status_code=status, detail=str(abgelehnt)) from abgelehnt
