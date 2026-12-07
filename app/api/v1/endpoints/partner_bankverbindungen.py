"""Partner-Bankverbindungen (Z1, 07.12.2026): erfassen, mit Vier Augen freigeben, sperren - die eine Quelle fuer
Zahlungsempfaenger. Zahlungslaeufe zahlen nur an freigegebene, gueltige Verbindungen."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance import bankverbindungen as bv

router = APIRouter(prefix="/finance/partner-bankverbindungen", tags=["finance", "zahlungsverkehr"])


class Sperrgrund(BaseModel):
    grund: str = Field(min_length=5, max_length=300)


@router.get("", response_model=list[bv.Bankverbindung], dependencies=[Depends(finance_read)],
            summary="Bankverbindungen eines Geschaeftspartners")
def liste(partner_id: str = Query(..., min_length=1, max_length=36), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> list[bv.Bankverbindung]:
    return bv.liste(db, tenant_id, partner_id)


@router.post("", status_code=201, response_model=bv.Bankverbindung, dependencies=[Depends(finance_write)],
             summary="Bankverbindung erfassen (Entwurf, Freigabe durch eine zweite Person noetig)")
def erfassen(daten: bv.BankverbindungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> bv.Bankverbindung:
    ergebnis = bv.erfassen(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ergebnis


@router.post("/{verbindung_id}/freigeben", response_model=bv.Bankverbindung, dependencies=[Depends(finance_admin)],
             summary="Bankverbindung freigeben (Vier Augen)")
def freigeben(verbindung_id: str, request: Request, tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)) -> bv.Bankverbindung:
    ergebnis = bv.freigeben(db, tenant_id, verbindung_id, gepruefter_akteur_aus_request(request))
    db.commit()
    return ergebnis


@router.post("/{verbindung_id}/sperren", response_model=bv.Bankverbindung, dependencies=[Depends(finance_admin)],
             summary="Bankverbindung sperren")
def sperren(verbindung_id: str, daten: Sperrgrund, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> bv.Bankverbindung:
    ergebnis = bv.sperren(db, tenant_id, verbindung_id, daten.grund, gepruefter_akteur_aus_request(request))
    db.commit()
    return ergebnis
