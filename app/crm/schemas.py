"""
CRM Pydantic Schemas
"""

import re

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import Optional
from datetime import datetime
from enum import Enum


class ContactType(str, Enum):
    customer = "customer"
    supplier = "supplier"
    lead = "lead"


class LeadPriority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class LeadStatus(str, Enum):
    new = "new"
    qualified = "qualified"
    converted = "converted"
    lost = "lost"


# --- Contact Schemas ---

class ContactBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    company: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    phone: Optional[str] = None
    type: ContactType = ContactType.customer
    address_street: Optional[str] = None
    address_zip: Optional[str] = None
    address_city: Optional[str] = None
    address_country: str = "Deutschland"
    notes: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    name: Optional[str] = None
    company: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    type: Optional[ContactType] = None
    address_street: Optional[str] = None
    address_zip: Optional[str] = None
    address_city: Optional[str] = None
    address_country: Optional[str] = None
    notes: Optional[str] = None


class Contact(ContactBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime


# --- Lead Schemas ---

class LeadBase(BaseModel):
    company: str = Field(..., min_length=1, max_length=255)
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    source: Optional[str] = None
    potential: float = 0
    priority: LeadPriority = LeadPriority.medium
    status: LeadStatus = LeadStatus.new
    assigned_to: Optional[str] = None
    expected_close_date: Optional[datetime] = None
    notes: Optional[str] = None


class LeadCreate(LeadBase):
    pass


class LeadAssignBody(BaseModel):
    assigned_to: str = Field(..., min_length=1)


class LeadUpdate(BaseModel):
    company: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    source: Optional[str] = None
    potential: Optional[float] = None
    priority: Optional[LeadPriority] = None
    status: Optional[LeadStatus] = None
    assigned_to: Optional[str] = None
    expected_close_date: Optional[datetime] = None
    notes: Optional[str] = None


class Lead(LeadBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime


# --- BetriebsProfil Schemas ---

#: Registriernummer nach Viehverkehrsverordnung: 12 Ziffern (Land, Kreis, Gemeinde, Betrieb), wahlweise mit 276 davor.
_VVVO = re.compile(r"^(276)?[0-9]{12}$")


def _vvvo_normalisiert(wert: Optional[str]) -> Optional[str]:
    """Leerzeichen, Punkte und Bindestriche entfernen; leer = keine Angabe. Falsches Format ist ein Fehler."""
    if wert is None:
        return None
    kompakt = re.sub(r"[\s.\-/]", "", str(wert))
    if not kompakt:
        return None
    if not _VVVO.fullmatch(kompakt):
        raise ValueError("VVVO-Nr. muss 12 Ziffern haben (wahlweise mit 276 davor)")
    return kompakt


class BetriebsProfilBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    vvvo_nr: Optional[str] = Field(None, description="Registriernummer nach ViehVerkV (Rueckverfolgung, QS)")
    betriebsform: Optional[str] = None
    flaeche_ha: Optional[float] = None
    tierbestand: Optional[int] = None
    contact_id: Optional[str] = None
    notes: Optional[str] = None


class BetriebsProfilCreate(BetriebsProfilBase):
    _vvvo = field_validator("vvvo_nr")(classmethod(lambda cls, v: _vvvo_normalisiert(v)))


class BetriebsProfilFachUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    vvvo_nr: Optional[str] = None
    betriebsform: Optional[str] = Field(None, max_length=100)
    flaeche_ha: Optional[float] = Field(None, ge=0, le=99999999.99)
    tierbestand: Optional[int] = Field(None, ge=0, le=2147483647)
    notes: Optional[str] = None

    _vvvo = field_validator("vvvo_nr")(classmethod(lambda cls, v: _vvvo_normalisiert(v)))

    @field_validator("name")
    @classmethod
    def name_nicht_leer(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError("Der Betriebsname darf nicht leer sein.")
        return value


class BetriebsProfilUpdate(BetriebsProfilFachUpdate):
    contact_id: Optional[str] = None


class BetriebsProfilMcpUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profil_id: str = Field(min_length=1, max_length=36)
    aenderungen: BetriebsProfilFachUpdate


class BetriebsProfil(BetriebsProfilBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    contact_name: Optional[str] = None


# --- Opportunity Schemas ---

class OpportunityStage(str, Enum):
    prospecting = "prospecting"
    qualification = "qualification"
    initial_contact = "initial_contact"
    needs_analysis = "needs_analysis"
    proposal = "proposal"
    negotiation = "negotiation"
    negotiation_review = "negotiation_review"
    closed_won = "closed_won"
    closed_lost = "closed_lost"


STAGE_PROBABILITY = {
    "prospecting": 10,
    "qualification": 20,
    "initial_contact": 30,
    "needs_analysis": 40,
    "proposal": 60,
    "negotiation": 75,
    "negotiation_review": 85,
    "closed_won": 100,
    "closed_lost": 0,
}


class OpportunityBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    customer_id: str
    description: Optional[str] = None
    product_category: Optional[str] = None
    estimated_value: Optional[float] = None
    estimated_quantity: Optional[float] = None
    currency: str = "EUR"
    stage: OpportunityStage = OpportunityStage.prospecting
    probability: Optional[int] = Field(None, ge=0, le=100)
    expected_close_date: Optional[datetime] = None
    assigned_to: Optional[str] = None
    source: Optional[str] = None
    competitors: Optional[list] = None


class OpportunityCreate(OpportunityBase):
    pass


class OpportunityLinkBody(BaseModel):
    sales_offer_id: Optional[str] = None
    sales_order_id: Optional[str] = None


class OpportunityUpdate(BaseModel):
    title: Optional[str] = None
    customer_id: Optional[str] = None
    description: Optional[str] = None
    product_category: Optional[str] = None
    estimated_value: Optional[float] = None
    estimated_quantity: Optional[float] = None
    currency: Optional[str] = None
    stage: Optional[OpportunityStage] = None
    probability: Optional[int] = Field(None, ge=0, le=100)
    expected_close_date: Optional[datetime] = None
    assigned_to: Optional[str] = None
    source: Optional[str] = None
    competitors: Optional[list] = None
    loss_reason: Optional[str] = None
    sales_offer_id: Optional[str] = None
    sales_order_id: Optional[str] = None


class Opportunity(OpportunityBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    status: str = "aktiv"
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None



class PipelineStageInfo(BaseModel):
    key: str
    label: str
    probability: int
    order: int


# --- Consent Schemas ---

class ConsentChannel(str, Enum):
    email = "email"
    phone = "phone"
    sms = "sms"
    post = "post"
    all = "all"


class ConsentBase(BaseModel):
    partner_id: str
    channel: ConsentChannel
    purpose: str = Field(..., min_length=1, max_length=200)
    granted: bool = True
    source: str = "manual"
    ip_address: Optional[str] = None
    notes: Optional[str] = None


class ConsentCreate(ConsentBase):
    pass


class ConsentResponse(ConsentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    granted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: Optional[datetime] = None



# --- Segment Schemas ---

class SegmentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    criteria: Optional[dict] = None
    segment_type: str = "static"


class SegmentCreate(SegmentBase):
    pass


class SegmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    criteria: Optional[dict] = None
    segment_type: Optional[str] = None


class Segment(SegmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    member_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


