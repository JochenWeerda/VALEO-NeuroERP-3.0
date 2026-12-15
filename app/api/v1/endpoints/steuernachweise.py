"""Steuerliche Nachweise (Gelangens-/Ausfuhrnachweis): offene Liste, Erfassung (Steuer-Wave C2)."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_read, finance_write
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/steuernachweise", tags=["finance", "steuer"])


class _Erfassung(BaseModel):
    referenz: Optional[str] = Field(None, max_length=64, description="z. B. MRN mit Ausgangsvermerk")
    erhalten_am: Optional[date] = None


@router.get("", response_model=TypedObjectOut, summary="Offene Nachweise, ueberfaellige zuerst",
            dependencies=[Depends(finance_read)])
def offene_nachweise(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.nachweise import offene

    return {"items": offene(db, tenant_id)}


@router.post("/{nachweis_id}/erfassen", response_model=TypedObjectOut, summary="Nachweis liegt vor",
             dependencies=[Depends(finance_write)])
def nachweis_erfassen(nachweis_id: str, daten: _Erfassung, tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.nachweise import erfassen

    ergebnis = erfassen(db, tenant_id, nachweis_id, daten.referenz, daten.erhalten_am)
    db.commit()
    return ergebnis
