"""
CRM SQLAlchemy Models
"""

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Numeric, Integer, Enum, select
from sqlalchemy.orm import column_property
from sqlalchemy.sql import func
from app.core.database import Base
import enum


class ContactType(str, enum.Enum):
    CUSTOMER = "customer"
    SUPPLIER = "supplier"
    LEAD = "lead"


class LeadPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class LeadStatus(str, enum.Enum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    LOST = "lost"


class Contact(Base):
    __tablename__ = "crm_contacts"

    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(50))
    type = Column(Enum(ContactType), nullable=False, default=ContactType.CUSTOMER)
    
    # Address
    address_street = Column(String(255))
    address_zip = Column(String(10))
    address_city = Column(String(100))
    address_country = Column(String(100), default="Deutschland")
    
    notes = Column(Text)
    
    # Audit
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    tenant_id = Column(String(36), nullable=False, index=True)


class Lead(Base):
    __tablename__ = "crm_leads"
    __table_args__ = {"schema": "domain_crm"}

    id = Column(String(36), primary_key=True)
    company = Column(String(255), nullable=False, index=True)
    contact_person = Column(String(255))
    email = Column(String(255))
    phone = Column(String(50))
    source = Column(String(100))
    potential = Column(Numeric(12, 2), default=0)
    priority = Column(Enum(LeadPriority), default=LeadPriority.MEDIUM)
    status = Column(Enum(LeadStatus), default=LeadStatus.NEW, index=True)
    assigned_to = Column(String(100))
    expected_close_date = Column(DateTime(timezone=True))
    notes = Column(Text)
    
    # Audit
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    tenant_id = Column(String(36), nullable=False, index=True)


class BetriebsProfil(Base):
    __tablename__ = "crm_betriebsprofile"

    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False, index=True)
    # Registriernummer nach ViehVerkV: Kennung des Tierhaltungsbetriebs fuer Futtermittellieferung, Rueckruf, QS.
    vvvo_nr = Column(String(15))
    betriebsform = Column(String(100))
    flaeche_ha = Column(Numeric(10, 2))
    tierbestand = Column(Integer)
    contact_id = Column(String(36), ForeignKey("crm_contacts.id"), nullable=True)
    notes = Column(Text)
    
    # Audit
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    tenant_id = Column(String(36), nullable=False, index=True)
    # Lesbares Gegenstueck zum Bezug: der Kontaktname, je Zeile ueber den Primaerschluessel (gleicher Mandant).
    contact_name = column_property(
        select(Contact.name).where(Contact.id == contact_id, Contact.tenant_id == tenant_id).scalar_subquery()
    )

