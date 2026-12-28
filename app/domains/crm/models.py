"""
CRM-Verkaufschancen (domain_crm.crm_opportunities).

Die frueheren Modelle CrmCustomer, CrmContact, CrmActivity und VisitReport sind entfallen (28.12.2026): ein
zweiter Kundenspeicher neben dem Kundenstamm, ohne Weg und ohne Migration. Kunden fuehrt ``domain_crm.customers``
bzw. der Geschaeftspartner, Aktivitaeten und Besuche ``domain_crm.activities``.
"""

from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey, DECIMAL
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.uuid7 import uuid7

from app.core.database import Base


class Opportunity(Base):
    """Sales opportunities and pipeline management"""
    __tablename__ = "crm_opportunities"
    __table_args__ = {"schema": "domain_crm", "extend_existing": True}

    id = Column(String, primary_key=True, default=uuid7)
    customer_id = Column(String, nullable=False)  # Kunde im Kundenstamm (domain_crm.customers / Geschaeftspartner)

    # Opportunity details
    title = Column(String(200), nullable=False)
    description = Column(Text)

    # Product/Service
    product_category = Column(String(100))
    estimated_value = Column(DECIMAL(12, 2))
    estimated_quantity = Column(DECIMAL(10, 2))
    currency = Column(String(3), default="EUR")

    # Pipeline
    stage = Column(String(50), default="prospecting")  # prospecting, qualification, proposal, negotiation, closed_won, closed_lost
    probability = Column(Integer, default=0)  # 0-100%
    expected_close_date = Column(DateTime(timezone=True))

    # Assignment
    assigned_to = Column(String, nullable=False)  # User ID
    source = Column(String(100))  # How was this opportunity created?

    # Status and tracking
    status = Column(String(20), default="aktiv")
    is_active = Column(Boolean, default=True)

    # Competition
    competitors = Column(JSONB)  # Array of competitor information
    loss_reason = Column(String(200))  # Win/Loss: reason when closed_lost

    # CRM-OPP-04: Document links (Belegkette)
    sales_offer_id = Column(String(64))
    sales_order_id = Column(String(64))

    # Metadata
    tenant_id = Column(String, ForeignKey("domain_shared.tenants.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

