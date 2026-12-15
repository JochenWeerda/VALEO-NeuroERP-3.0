"""DATEV-Export (DOM-FIN-004.5)."""

from __future__ import annotations

from app.auth.finance_roles import finance_read, finance_write
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.finance_datev_service import FinanceDatevService
from app.api.v1.schemas.base import TypedObjectOut

router = APIRouter(prefix="/finance", tags=["finance", "fibu", "datev"])


@router.get("/datev-export", response_model=TypedObjectOut, summary="Offene Posten als DATEV-Buchungsstapel-CSV (vereinfacht)", dependencies=[Depends(finance_read)])
def datev_export(
    typ: str = Query("alle", description="debitor | kreditor | alle"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return FinanceDatevService(db, tenant_id).export_open_items(typ=typ)


@router.get("/datev-journal", response_model=TypedObjectOut, summary="Vorschau des DATEV-Journalstapels mit KOST1/KOST2", dependencies=[Depends(finance_read)])
def datev_journal_export(
    periode_von: str = Query(..., examples=["2026-01"], description="Von-Periode YYYY-MM"),
    periode_bis: str = Query(..., examples=["2026-06"], description="Bis-Periode YYYY-MM"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    """Exportiert gebuchte Journal-Einträge als DATEV-kompatibler Buchungsstapel.
    Enthält Konto, Betrag, Soll/Haben, Belegdatum, Belegfeld1, KOST1 (KST).
    """
    return FinanceDatevService(db, tenant_id).export_journal(periode_von, periode_bis)

_PERIODE = r"^\d{4}-(0[1-9]|1[0-2])$"


class DatevJournalexport(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    periode_von: str = Field(pattern=_PERIODE)
    periode_bis: str = Field(pattern=_PERIODE)
    abrufschluessel: str = Field(min_length=8, max_length=100)


@router.post("/datev-journal", response_model=TypedObjectOut, summary="DATEV-Journalstapel festschreiben",
             dependencies=[Depends(finance_write)])
def datev_journal_festschreiben(daten: DatevJournalexport, request: Request,
                                db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> dict[str, Any]:
    bearbeiter = gepruefter_akteur_aus_request(request)
    export = FinanceDatevService(db, tenant_id).journalexport_festschreiben(
        daten.periode_von, daten.periode_bis, daten.abrufschluessel, bearbeiter)
    db.commit()
    return export
