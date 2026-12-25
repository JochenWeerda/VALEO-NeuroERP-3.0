"""LOG-FRACHTBRIEF-001 — GET/POST /api/v1/logistik/frachtbriefe."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import BaseSchema
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

router = APIRouter(tags=["logistik", "frachtbriefe"])

RELATION = "domain_logistics.frachtbriefe"


def _db_unavailable(exc: SQLAlchemyError, db: Session) -> HTTPException:
    """503 mit der echten Ursache statt einer durchgereichten Ausnahme."""
    db.rollback()
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "message": f"{RELATION} nicht verfuegbar",
            "cause": str(getattr(exc, "orig", None) or exc),
        },
    )


# ── Schemas ──────────────────────────────────────────────────────────────────

class FrachtbriefOut(BaseSchema):
    """Transportbeleg. Der Lieferschein bleibt der Warenbeleg und steht nur als Referenz."""

    id: str
    nummer: str = Field(description="Frachtbrief-Nr.")
    kennzeichen: Optional[str] = Field(default=None, description="Kennzeichen der Zugmaschine")
    artikel: Optional[str] = Field(default=None, description="Transportgut")
    menge: Optional[Decimal] = Field(default=None, description="Transportierte Menge; nach Ausgangswägung das Netto")
    absender: Optional[str] = Field(default=None, description="Absender / Übernahmeort")
    empfaenger: Optional[str] = Field(default=None, description="Empfänger der Beförderung")
    datum: date
    status: str
    tour_id: Optional[str] = Field(default=None, description="Transportauftrag, sofern eine Tour führt")
    lieferschein_ref: Optional[str] = Field(default=None, description="Referenz auf den Lieferschein, nicht der Frachtbrief selbst")


class FrachtbriefCreate(BaseSchema):
    nummer: str = Field(min_length=1, max_length=60)
    kennzeichen: Optional[str] = Field(default=None, max_length=20)
    artikel: Optional[str] = Field(default=None, max_length=120)
    menge: Optional[Decimal] = Field(default=None, ge=0)
    absender: Optional[str] = Field(default=None, max_length=120)
    empfaenger: Optional[str] = Field(default=None, max_length=120)
    datum: date
    tour_id: Optional[str] = Field(default=None, max_length=36)
    lieferschein_ref: Optional[str] = Field(default=None, max_length=60)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get(
    "/frachtbriefe",
    response_model=list[FrachtbriefOut],
    summary="Frachtbriefe auflisten",
)
def list_frachtbriefe(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    tour_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> list[FrachtbriefOut]:
    where = "tenant_id = :tenant_id"
    params: dict = {"tenant_id": tenant_id}
    if status_filter:
        where += " AND status = :status"
        params["status"] = status_filter
    if tour_id:
        where += " AND tour_id = :tour_id"
        params["tour_id"] = tour_id
    try:
        rows = db.execute(
            text(
                f"SELECT * FROM domain_logistics.frachtbriefe"  # nosec B608  # column names code-controlled, values parameterized
                f" WHERE {where} ORDER BY datum DESC, created_at DESC LIMIT :limit"
            ),
            {**params, "limit": limit},
        ).mappings().all()
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc, db) from exc
    return [FrachtbriefOut.model_validate(dict(r)) for r in rows]


class FrachtbriefDruckOut(BaseSchema):
    dateiname: str
    pdf: str = Field(description="PDF base64-kodiert")


@router.get(
    "/frachtbriefe/{frachtbrief_id}/druck",
    response_model=FrachtbriefDruckOut,
    summary="Frachtbrief als PDF (LO-06)",
)
def drucke_frachtbrief(
    frachtbrief_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> FrachtbriefDruckOut:
    """Frachtbrief nach Kennung oder Nummer im Mandanten als PDF; fremd oder unbekannt 404."""
    import base64

    from app.core.frachtbrief_druck import dateiname, frachtbrief_pdf

    try:
        zeile = db.execute(
            text("SELECT * FROM domain_logistics.frachtbriefe WHERE tenant_id = :t AND (id::text = :r OR nummer = :r) "
                 "ORDER BY (id::text = :r) DESC LIMIT 1"),
            {"t": tenant_id, "r": frachtbrief_id},
        ).mappings().first()
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc, db) from exc
    if zeile is None:
        raise HTTPException(status_code=404, detail=f"Frachtbrief {frachtbrief_id} nicht gefunden")
    frachtbrief = dict(zeile)
    return FrachtbriefDruckOut(dateiname=dateiname(frachtbrief),
                               pdf=base64.b64encode(frachtbrief_pdf(frachtbrief)).decode("ascii"))


@router.post(
    "/frachtbriefe",
    response_model=FrachtbriefOut,
    status_code=status.HTTP_201_CREATED,
    summary="Frachtbrief anlegen", dependencies=SCHREIBEN["LOGISTIK"])
def create_frachtbrief(
    payload: FrachtbriefCreate,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> FrachtbriefOut:
    fb_id = str(uuid.uuid4())
    try:
        db.execute(
            text(
                "INSERT INTO domain_logistics.frachtbriefe"
                " (id, tenant_id, nummer, kennzeichen, artikel, menge, absender, empfaenger,"
                "  datum, status, tour_id, lieferschein_ref)"
                " VALUES (:id, :tenant_id, :nummer, :kennzeichen, :artikel, :menge, :absender,"
                "         :empfaenger, :datum, 'erstellt', :tour_id, :lieferschein_ref)"
            ),
            {
                "id": fb_id,
                "tenant_id": tenant_id,
                **payload.model_dump(),
            },
        )
        db.commit()
    except IntegrityError as exc:
        # Belegnummern sind je Mandant eindeutig; ein Zweitanlauf ist ein
        # Konflikt des Aufrufers, kein Serverfehler.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": f"Frachtbriefnummer '{payload.nummer}' existiert bereits",
                "nummer": payload.nummer,
            },
        ) from exc
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc, db) from exc

    row = db.execute(
        text("SELECT * FROM domain_logistics.frachtbriefe WHERE id = :id"),
        {"id": fb_id},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=500, detail="Frachtbrief konnte nicht gespeichert werden")
    return FrachtbriefOut.model_validate(dict(row))


@router.patch(
    "/frachtbriefe/{fb_id}/status",
    response_model=FrachtbriefOut,
    summary="Frachtbrief-Status aktualisieren", dependencies=SCHREIBEN["LOGISTIK"])
def update_frachtbrief_status(
    fb_id: str,
    new_status: str = Query(..., alias="status", pattern="^(erstellt|unterwegs|zugestellt|storniert)$"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> FrachtbriefOut:
    try:
        result = db.execute(
            text(
                "UPDATE domain_logistics.frachtbriefe SET status = :status,"
                " updated_at = :now WHERE id = :id AND tenant_id = :tenant_id RETURNING *"
            ),
            {"status": new_status, "now": datetime.now(timezone.utc), "id": fb_id, "tenant_id": tenant_id},
        ).mappings().first()
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc, db) from exc
    if not result:
        raise HTTPException(status_code=404, detail="Frachtbrief nicht gefunden")
    db.commit()
    return FrachtbriefOut.model_validate(dict(result))
