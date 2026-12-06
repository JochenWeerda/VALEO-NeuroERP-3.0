"""Fachliche Bestätigung und Vorschau zur Zusammenfassenden Meldung."""
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_admin, finance_read
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance.steuerfindung import zusammenfassende_meldung as zm

router = APIRouter(prefix="/finance/zusammenfassende-meldung", tags=["finance", "tax"])


class ZmBestaetigt(BaseModel):
    position_id: str
    meldemonat: str


class ZmVorschau(BaseModel):
    zeitraum: str
    zeilen: list[zm.ZmZeile]


@router.post("/belegnachweise", status_code=201, response_model=ZmBestaetigt,
             dependencies=[Depends(finance_admin)], summary="Gebuchte Position für die ZM bestätigen")
def bestaetigen(daten: zm.ZmBestaetigung, request: Request,
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ZmBestaetigt:
    monat = zm.bestaetigen(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ZmBestaetigt(position_id=daten.position_id, meldemonat=monat)


@router.get("/vorschau", response_model=ZmVorschau, dependencies=[Depends(finance_read)],
            summary="Bestätigte ZM-Beträge je USt-IdNr. und Meldeart")
def vorschau(zeitraum: str = Query(...), tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> ZmVorschau:
    return ZmVorschau(zeitraum=zeitraum, zeilen=zm.vorschau(db, tenant_id, zeitraum))
