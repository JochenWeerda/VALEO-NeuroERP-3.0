"""Verladung — vollständiges CRUD."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import Response, APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.domains.operations.models import Verladung, VerladungStatus
from app.services.frachtbrief_service import frachtbrief_zur_verladung, generate_from_verladung

from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.verladung_schemas import VerladungOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter(prefix="/verladung", tags=["Verladung"])


def _to_dict(obj: Any) -> dict:
    from sqlalchemy.inspection import inspect as sa_inspect
    mapper = sa_inspect(obj.__class__)
    result = {}
    for col in mapper.columns:
        val = getattr(obj, col.key)
        if isinstance(val, datetime):
            val = val.isoformat()
        if isinstance(val, Decimal):
            val = float(val)
        result[col.key] = val
    return result


class VerladungPayload(BaseModel):
    kennzeichen: str = Field(..., min_length=2)
    fahrzeug_id: Optional[str] = None
    fahrer: Optional[str] = None
    artikel: str = Field(..., min_length=2)
    artikel_id: Optional[str] = None
    menge: float = Field(..., gt=0)
    einheit: str = "t"
    lieferschein_nr: Optional[str] = None
    lieferschein_id: Optional[str] = None
    kunde: Optional[str] = None
    kunde_id: Optional[str] = None
    ladeort: Optional[str] = None
    zielort: Optional[str] = None
    geplanter_zeitslot: Optional[datetime] = None
    datum: datetime
    status: str = VerladungStatus.GEPLANT.value
    notiz: Optional[str] = None


class VerladungPatch(BaseModel):
    kennzeichen: Optional[str] = Field(default=None, min_length=2)
    fahrer: Optional[str] = None
    menge: Optional[float] = Field(default=None, gt=0)
    # LO-07: nur der Wertebereich von VerladungStatus (vorher freier Text)
    status: Optional[Literal["geplant", "in-verladung", "verladen", "storniert"]] = None
    geplanter_zeitslot: Optional[datetime] = None
    beginn_verladung: Optional[datetime] = None
    ende_verladung: Optional[datetime] = None
    notiz: Optional[str] = None


@router.get("", summary="Verladungen auflisten",
    response_model=list[VerladungOut]
)
def list_verladungen(
    status: Optional[str] = None,
    datum_von: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, le=500),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    q = db.query(Verladung).filter(Verladung.tenant_id == tenant_id)
    if status:
        q = q.filter(Verladung.status == status)
    return [_to_dict(v) for v in q.order_by(Verladung.datum.desc()).offset(skip).limit(limit).all()]


@router.get("/{verladung_id}", summary="Verladung abrufen",
    response_model=VerladungOut
)
def get_verladung(verladung_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    obj = db.query(Verladung).filter(Verladung.tenant_id == tenant_id).filter(Verladung.id == verladung_id).first()
    if not obj:
        raise HTTPException(404, "Verladung nicht gefunden")
    return _to_dict(obj)


@router.post("", status_code=201, summary="Verladung anlegen",
    response_model=VerladungOut, dependencies=SCHREIBEN["LAGER"])
def create_verladung(
    payload: VerladungPayload,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = Verladung(**payload.model_dump(), tenant_id=tenant_id,
        created_by=gepruefter_akteur_aus_request(request))
    db.add(obj)
    db.flush()
    generate_from_verladung(db, obj, tenant_id)
    db.commit()
    db.refresh(obj)
    return _to_dict(obj)


@router.patch("/{verladung_id}", summary="Verladung aktualisieren",
    response_model=VerladungOut, dependencies=SCHREIBEN["LAGER"])
def update_verladung(
    verladung_id: str,
    payload: VerladungPatch,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    obj = db.query(Verladung).filter(Verladung.tenant_id == tenant_id).filter(Verladung.id == verladung_id).first()
    if not obj:
        raise HTTPException(404, "Verladung nicht gefunden")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)
    obj.updated_by = gepruefter_akteur_aus_request(request)
    obj.updated_at = datetime.utcnow()
    generate_from_verladung(db, obj, tenant_id)
    db.commit()
    db.refresh(obj)
    return _to_dict(obj)


@router.delete("/{verladung_id}", status_code=204, response_class=Response, response_model=None, summary="Verladung löschen", dependencies=SCHREIBEN["LAGER"])
def delete_verladung(verladung_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    obj = db.query(Verladung).filter(Verladung.tenant_id == tenant_id).filter(Verladung.id == verladung_id).first()
    if not obj:
        raise HTTPException(404, "Verladung nicht gefunden")
    # LO-07 (25.12.2026): Aus einer verladenen Verladung ist ein Frachtbrief entstanden - der Beleg verliert sonst
    # seine Quelle. Loeschen nur, solange kein Frachtbrief existiert.
    if frachtbrief_zur_verladung(db, obj, tenant_id):
        raise HTTPException(409, "Zur Verladung besteht ein Frachtbrief; sie kann nicht geloescht werden")
    db.delete(obj)
    db.commit()
