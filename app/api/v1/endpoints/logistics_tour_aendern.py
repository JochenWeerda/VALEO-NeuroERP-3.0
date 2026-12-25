"""Tour aendern - PATCH /logistik/tours/{tour_id} (Abnahme LO-03).

Eigener Router, weil ``logistics_tours.py`` an der Grenze der Dateigroesse steht; die Regeln stehen in
``app.core.tour_aendern``.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.v1.endpoints.logistics_tours import LogisticsTourOut
from app.auth.bereich_roles import SCHREIBEN
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.core.tour_aendern import aendere_tour

router = APIRouter(prefix="/logistik", tags=["logistik", "tourenplanung"])


class TourPatch(BaseModel):
    """Aenderbare Felder einer offenen Tour; nicht genannte Felder bleiben unveraendert."""

    model_config = ConfigDict(extra="forbid")

    date: Optional[datetime] = None
    vehicle_id: Optional[str] = Field(default=None, max_length=120)
    driver_id: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=2000)
    stopp_reihenfolge: Optional[list[str]] = Field(
        default=None, description="Kennungen der offenen Stopps in der neuen Reihenfolge")


@router.patch("/tours/{tour_id}", summary="Tour aendern", response_model=LogisticsTourOut,
              dependencies=SCHREIBEN["LOGISTIK"])
def patch_tour(
    tour_id: str,
    body: TourPatch,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Fahrzeug, Fahrer, Datum, Notiz und Stoppreihenfolge einer offenen Tour aendern."""
    return aendere_tour(db, tour_id, tenant_id, body.model_dump(exclude_unset=True))
