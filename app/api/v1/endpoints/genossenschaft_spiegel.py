"""Genossenschaft - Ruecklagen- und Mitgliederkapitalspiegel je Geschaeftsjahr (M3, ADR-087, Schnitt 9).

Nur lesend, mit Finanz-Leserecht. Beide Spiegel kommen aus Hauptbuch und Mitglieder-Nebenbuch; gebucht wird nichts.
"""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_read
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import genossenschaft_spiegel_service as dienst

router = APIRouter(prefix="/genossenschaft/spiegel", tags=["Genossenschaft - Ergebnisverwendung"])


class RuecklagenzeileOut(BaseModel):
    id: str
    rolle: str
    bezeichnung: str
    konto: str
    anfang: Decimal
    vorwegzuweisung: Decimal
    verwendung_vorjahr: Decimal
    verlustdeckung: Decimal
    sonstige: Decimal
    ende: Decimal
    stimmt: bool


class MitgliederkapitalOut(BaseModel):
    geschaeftsjahr: int
    mitglieder_anfang: int
    mitglieder_zugang: int
    mitglieder_abgang: int
    mitglieder_ende: int
    anteile_anfang: int
    anteile_ende: int
    guthaben_anfang: Decimal
    bewegungen: dict[str, Decimal]
    guthaben_ende: Decimal
    hauptbuch_ende: Decimal
    abgestimmt: bool


def _nicht_verfuegbar(db: Session, exc: Exception) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=503, detail=f"Spiegel nicht verfuegbar: {exc.__class__.__name__}")


@router.get("/{jahr}/ruecklagen", response_model=list[RuecklagenzeileOut], summary="Ruecklagenspiegel",
            dependencies=[Depends(finance_read)])
def ruecklagen(jahr: int, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        return [RuecklagenzeileOut(id=z.rolle, rolle=z.rolle, bezeichnung=z.bezeichnung, konto=z.konto, **z.werte,
                                   ende=z.ende, stimmt=z.stimmt)
                for z in dienst.ruecklagenspiegel(db, tenant_id, jahr)]
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc


@router.get("/{jahr}/mitgliederkapital", response_model=MitgliederkapitalOut, summary="Mitgliederkapitalspiegel",
            dependencies=[Depends(finance_read)])
def mitgliederkapital(jahr: int, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        s = dienst.mitgliederkapitalspiegel(db, tenant_id, jahr)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return MitgliederkapitalOut(**{k: getattr(s, k) for k in MitgliederkapitalOut.model_fields if k != "abgestimmt"},
                                abgestimmt=s.abgestimmt)
