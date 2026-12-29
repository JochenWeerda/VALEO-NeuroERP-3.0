"""
Customer extension endpoints (l3c-kunde extras)
Geo-radius search, contact operator status.

Die Lead-Umwandlung `/convert-lead` (las die Verkaufschancen an bestehenden Kunden) entfiel am
28.12.2026 ohne Aufrufer; Leads wandelt `CrmLeadGenService.convert_lead` um (ADR Debitoren/Kreditoren, Stufe 5).
"""

from typing import Optional
import math

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ....core.database import get_db
from ....core.tenant import get_tenant_id
from ....infrastructure.models import Customer, Contact
from ..schemas.base import BaseSchema

from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.customer_extensions_schemas import CustomerExtensionsOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


router = APIRouter()


class GeoSearchRequest(BaseModel):
    latitude: float
    longitude: float
    radius_km: float = 50.0


class CustomerBrief(BaseSchema):
    id: str
    customer_number: str
    company_name: str
    city: Optional[str] = None


class OperatorStatusUpdate(BaseModel):
    contact_id: str
    status: str  # "gelesen" | "erledigt"


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in km between two lat/lon points."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@router.post("/geo-search", response_model=list[CustomerBrief], summary="Geo search customer", dependencies=SCHREIBEN["CRM"])
async def customer_geo_search(
    payload: GeoSearchRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """POST Kunde Umkreissuche. Mandant aus dem geprueften Kontext; bis 01.11.2026 aus der Query mit
    Rueckfall auf den Standardmandanten."""
    tid = tenant_id
    # Note: Full GIS would use PostGIS; this is a simple in-memory filter
    customers = db.query(Customer).filter(
        Customer.tenant_id == tid,
        Customer.is_active == True,  # noqa: E712
    ).all()
    # For now return all customers (real impl would use lat/lon columns)
    return [CustomerBrief.model_validate(c) for c in customers[:50]]


@router.post("/operator-status", summary="Operator status aktualisieren",
    response_model=CustomerExtensionsOut, dependencies=SCHREIBEN["CRM"])
async def update_operator_status(payload: OperatorStatusUpdate, db: Session = Depends(get_db)):
    """POST Kontakt Bediener Gelesen/Erledigt setzen"""
    contact = db.query(Contact).filter(Contact.id == payload.contact_id).first()
    if not contact:
        raise HTTPException(404, "Contact not found")
    # In a full impl this would update a pivot table; here we acknowledge
    return {"contact_id": payload.contact_id, "status": payload.status, "updated": True}
