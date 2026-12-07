"""Zahlungseingang / OP-Auszifferung (DOM-FIN-004.3)."""

from __future__ import annotations

from app.auth.finance_roles import finance_read, finance_write
from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services.finance_clearing_service import ClearingError, FinanceClearingService
from app.documents.router_helpers import eigener_beleg, get_repository, save_to_store
from app.api.v1.schemas.base import TypedObjectOut

router = APIRouter(prefix="/finance", tags=["finance", "fibu", "op"])


@router.get("/zahlungseingang/clearings", response_model=TypedObjectOut, summary="Auszifferungen je OP", dependencies=[Depends(finance_read)])
def clearings(
    rechnungsnr: str = Query(..., description="Rechnungsnummer des OP"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return {"items": FinanceClearingService(db, tenant_id).clearings(rechnungsnr)}


class PaymentIn(BaseModel):
    rechnungsnr: str
    betrag: float
    skontoBetrag: Optional[float] = 0.0
    zahlungsdatum: Optional[str] = None      # ISO; Default heute
    zahlungsart: Optional[str] = None
    bediener: Optional[str] = None
    bankkontoId: Optional[str] = None  # ohne Angabe: das einzige aktive Bankkonto mit Sachkonto


@router.post("/zahlungseingang", response_model=TypedObjectOut, summary="Zahlungseingang erfassen (OP ausziffern)", dependencies=[Depends(finance_write)])
def record_payment(
    body: PaymentIn,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    zd: Optional[date] = None
    if body.zahlungsdatum:
        try:
            zd = date.fromisoformat(body.zahlungsdatum[:10])
        except ValueError:
            raise HTTPException(status_code=422, detail="Ungültiges Datum (erwartet ISO YYYY-MM-DD).")
    try:
        result = FinanceClearingService(db, tenant_id).record_payment(
            rechnungsnr=body.rechnungsnr, betrag=body.betrag, skonto_betrag=body.skontoBetrag or 0.0,
            zahlungsdatum=zd, zahlungsart=body.zahlungsart or "ueberweisung", bediener=body.bediener or "KIM",
            bank_account_id=body.bankkontoId,
        )
    except ClearingError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Belegbruch schließen: Rechnung auf BEZAHLT setzen wenn vollständig ausgeziffert
    if result.get("voll_ausgeziffert"):
        try:
            repo = get_repository(db)
            # Nur die eigene Rechnung: die Nummer ist im Speicher systemweit eindeutig, ein fremder Beleg gleicher Nummer
            # wurde bis 14.10.2026 mit auf BEZAHLT gesetzt.
            inv = eigener_beleg("sales_invoice", body.rechnungsnr, tenant_id, repo)
            if inv and inv.get("status") not in ("BEZAHLT", "STORNIERT"):
                inv["status"] = "BEZAHLT"
                save_to_store("sales_invoice", body.rechnungsnr, inv, repo)
        except Exception:  # noqa: BLE001 — invoice status update is non-blocking
            pass

    return result
