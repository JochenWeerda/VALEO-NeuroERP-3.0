"""Order-to-Cash-Kette (DOM-SALES-004) — Angebot→Auftrag→Lieferschein→Rechnung (read-only)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.beleg_roles import rollen_fuer
from app.auth.deps import require_roles
from app.core.database import get_db
from app.core.exceptions import ConflictError
from app.core.tenant import get_tenant_id
from app.services.o2c_chain_service import O2CChainService

router = APIRouter(prefix="/sales", tags=["sales", "o2c"])
_db_session = Depends(get_db)
_invoice_editor = Depends(require_roles(*sorted(rollen_fuer("bearbeiten", "sales_invoice"))))


class OpenOrderPosition(BaseModel):
    id: str
    order_id: str
    order_number: str
    line_number: int
    article_number: str
    description: str | None
    unit: str | None
    ordered_quantity: float
    allocated_quantity: float
    open_quantity: float


class OpenOrderPositionsOut(BaseModel):
    items: list[OpenOrderPosition]


@router.get(
    "/o2c/open-positions",
    response_model=OpenOrderPositionsOut,
    summary="Offene Liefermengen freigegebener Auftragspositionen",
)
def list_open_positions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = _db_session,
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return {"items": O2CChainService(db, tenant_id).list_open_positions(skip=skip, limit=limit)}


@router.get("/o2c/orders", response_model=TypedObjectOut, summary="Aufträge mit O2C-Vollständigkeit (Picker)")
def list_orders(
    limit: int = Query(50, ge=1, le=500),
    db: Session = _db_session,
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return {"items": O2CChainService(db, tenant_id).list_orders(limit=limit)}


@router.get("/o2c", response_model=TypedObjectOut, summary="O2C-Kette je Auftrag (Angebot→Auftrag→Lieferschein→Rechnung)")
def o2c(
    auftrag: str = Query(..., description="Auftragsnummer oder -ID"),
    db: Session = _db_session,
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return O2CChainService(db, tenant_id).trace(auftrag)


class InvoiceControlFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    customer_id: str = Field(min_length=1, max_length=64)
    branch_number: int = Field(strict=True, ge=0, le=19)
    start: date
    end: date

    @field_validator("start", "end", mode="before")
    @classmethod
    def calendar_day(cls, value: Any) -> date:
        if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
            raise ValueError("Belegdatum im Format JJJJ-MM-TT erforderlich")
        return date.fromisoformat(value)


class InvoiceControlItem(BaseModel):
    delivery_id: str
    doc_number: str
    document_date: datetime
    version: int
    item_id: str
    line_number: int
    article_number: str
    description: str | None
    unit: str
    delivered_quantity: Decimal
    allocated_quantity: Decimal
    open_quantity: Decimal


class InvoiceControlGroup(BaseModel):
    customer_id: str
    branch_number: int
    currency: str
    items: list[InvoiceControlItem]
    quantities_by_unit: dict[str, Decimal]


class InvoiceSelectionRef(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    delivery_id: str = Field(min_length=1, max_length=64)
    expected_version: int = Field(strict=True, ge=1)


class InvoiceSelection(InvoiceControlFilter):
    deliveries: list[InvoiceSelectionRef] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_deliveries(self) -> "InvoiceSelection":
        ids = [delivery.delivery_id for delivery in self.deliveries]
        if len(ids) != len(set(ids)):
            raise ValueError("Lieferschein darf nur einmal ausgewaehlt werden")
        return self


@router.post(
    "/o2c/invoice-preview",
    response_model=list[InvoiceControlGroup],
    summary="Offene Lieferpositionen für die Sammelfakturierung prüfen",
)
def invoice_preview(
    selection: InvoiceControlFilter,
    response: Response,
    tenant_id: str = Depends(get_tenant_id),
    user: Any = _invoice_editor,
    db: Session = _db_session,
) -> list[dict[str, Any]]:
    """Nur Mengenkontrolle ohne Reservierung. Dezimalmengen werden als Zeichenketten übertragen."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return O2CChainService(db, tenant_id).invoice_preview(user=user, **selection.model_dump())
    except ValueError as exc:
        raise HTTPException(422, "Zeitraum oder Lieferpositionen nicht plausibel") from exc


@router.post(
    "/o2c/invoice-selection",
    response_model=InvoiceControlGroup,
    summary="Ausgewaehlte Lieferscheine vor der Sammelfakturierung erneut pruefen",
)
def invoice_selection(
    selection: InvoiceSelection,
    response: Response,
    tenant_id: str = Depends(get_tenant_id),
    user: Any = _invoice_editor,
    db: Session = _db_session,
) -> dict[str, Any]:
    """Exakte Auswahl und Versionen erneut lesen. Keine Reservierung oder Buchung."""
    response.headers["Cache-Control"] = "no-store"
    values = selection.model_dump()
    deliveries = values.pop("deliveries")
    try:
        return O2CChainService(db, tenant_id).invoice_selection(user=user, deliveries=deliveries, **values)
    except ConflictError as exc:
        raise HTTPException(409, "Auswahl ist nicht mehr aktuell") from exc
    except ValueError as exc:
        raise HTTPException(422, "Zeitraum oder Lieferpositionen nicht plausibel") from exc


class InvoiceRunIn(InvoiceSelection):
    idempotency_key: str = Field(min_length=8, max_length=120)


class InvoiceRunOut(BaseModel):
    invoice_id: str
    doc_number: str | None = None
    status: str | None = None
    deliveries: list[str]
    idempotent_hit: bool = False


@router.post(
    "/o2c/invoice-run",
    response_model=InvoiceRunOut,
    summary="Sammellauf: aus der geprueften Auswahl eine ungebuchte Rechnung erzeugen",
)
def invoice_run(
    selection: InvoiceRunIn,
    tenant_id: str = Depends(get_tenant_id),
    user: Any = _invoice_editor,
    db: Session = _db_session,
) -> dict[str, Any]:
    """Prueft die Auswahl erneut und erzeugt genau eine ungebuchte Rechnung. Derselbe Schluessel: dieselbe Rechnung."""
    from app.core.akteur import gepruefter_akteur
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError

    values = selection.model_dump()
    deliveries = values.pop("deliveries")
    schluessel = values.pop("idempotency_key")
    try:
        return O2CChainService(db, tenant_id).invoice_run(
            user=user, akteur=gepruefter_akteur(user), idempotency_key=schluessel, deliveries=deliveries, **values)
    except ConflictError as exc:
        db.rollback()
        raise HTTPException(409, "Auswahl ist nicht mehr aktuell - bitte Mengen erneut pruefen") from exc
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise HTTPException(422, exc.detail) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, "Zeitraum oder Lieferpositionen nicht plausibel") from exc


@router.post(
    "/o2c/invoice-control.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Unverbindlichen Probedruck der offenen Liefermengen abrufen",
)
def invoice_control_pdf(
    selection: InvoiceControlFilter,
    tenant_id: str = Depends(get_tenant_id),
    user: Any = _invoice_editor,
    db: Session = _db_session,
) -> Response:
    """Aktuelle Auswahl erneut lesen. Kein Rechnungsdruck und keine Buchung."""
    try:
        pdf = O2CChainService(db, tenant_id).invoice_control_pdf(user=user, **selection.model_dump())
    except ValueError as exc:
        raise HTTPException(422, "Zeitraum oder Lieferpositionen nicht plausibel") from exc
    return Response(pdf, media_type="application/pdf", headers={
        "Cache-Control": "no-store",
        "Content-Disposition": 'attachment; filename="mengenkontrolle.pdf"',
    })
