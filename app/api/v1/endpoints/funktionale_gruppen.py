"""Funktionale Gruppen des Artikels - Liste und Anlage (Plan 15.12.2026, Paket 2.2; ADR artikelmodell-20261210).

Gepflegt in der Listenmaske ``einkauf/funktionale-gruppen``; Bezeichnung aendern und deaktivieren laufen ueber die
Maskenaktionen in ``stammdaten_bearbeiten``. Fachlogik in ``app/services/funktionale_gruppen.py``.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.database import get_db
from app.core.exceptions import ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import funktionale_gruppen as dienst

router = APIRouter(prefix="/stammdaten/funktionale-gruppen", tags=["Stammdaten - Funktionale Gruppen"])

Gruppenart = Literal["kontenfindung", "rabatt", "statistik", "kalkulation", "qualitaet", "disposition"]


class FunktionaleGruppeIn(BaseModel):
    gruppenart: Gruppenart = "kontenfindung"
    schluessel: str = Field(..., min_length=1, max_length=80)
    bezeichnung: Optional[str] = Field(None, max_length=120)


class FunktionaleGruppeOut(BaseModel):
    id: str
    gruppenart: str
    schluessel: str
    bezeichnung: str
    aktiv: bool


@router.get("", response_model=list[FunktionaleGruppeOut], summary="Funktionale Gruppen auflisten")
def liste(gruppenart: Optional[Gruppenart] = Query(None), nur_aktive: bool = Query(False),
          tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return dienst.liste(db, tenant_id, gruppenart, nur_aktive)


@router.post("", response_model=FunktionaleGruppeOut, status_code=201, summary="Funktionale Gruppe anlegen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def anlegen(body: FunktionaleGruppeIn, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    try:
        zeile = dienst.anlegen(db, tenant_id, body.gruppenart, body.schluessel, body.bezeichnung)
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return zeile
