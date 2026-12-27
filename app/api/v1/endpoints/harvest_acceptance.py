"""
Harvest Acceptance (Ernte-Annahme) API endpoints.
Handles delivery, weighing, quality checks, and settlement for agricultural harvests.
"""

from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import Response, APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.nuts2_utils import derive_nuts2_from_postal_code, validate_nuts2_code
from app.core.business_time import business_today
from app.core.tenant import get_tenant_id
from app.auth.finance_roles import beleg_read, beleg_write
from app.auth.deps import get_current_user
from app.api.v1.endpoints.harvest_rules import (
    router as controls_router, ControlledSettlementOut, SafeHarvestRoute, controlled_service, execute, verified_principal,
)
from modules.agrar.contracts.harvest_control_v1 import ContextCommandIn, FinancialReleaseIn
from app.services.harvest_acceptance_service import (
    HarvestAcceptanceService,
    _quality_protocol_to_qualitaetsprotokoll,
)
from app.infrastructure.models import (
    HarvestAcceptance,
    HarvestAcceptancePosition,
    Article,
)
from app.domains.inventory.api.inventory_auth import require_inventory_admin

from app.api.v1.schemas.base import BaseSchema, TypedObjectOut
from app.api.v1.schemas.agrar_schemas import (
    HarvestSettlementOut,
    Nuts2DeriveOut,
    QualityProtocolOut,
    QualityProtocolCreateOut,
    FrachtkostenCalculateOut,
    FrachtkostenOut,
)


router = APIRouter(dependencies=[Depends(beleg_read)], route_class=SafeHarvestRoute)
router.include_router(controls_router, prefix="/settlement-controls")

ReleaseStatus = Literal["draft", "provisional", "final", "credit_note_created", "paid", "disputed", "cancelled"]
PricingMode = Literal["fixed_contract", "spot_daily", "exchange_fix_later"]
AcceptanceMode = Literal["STORAGE_ONLY", "PURCHASE_AT_DELIVERY_PTBF", "ADVANCE_ON_STORAGE"]
OwnershipType = Literal["THIRD_PARTY_STOCK", "OWN_STOCK"]
VatEvent = Literal["NO_INVOICE", "PROVISIONAL_CREDIT_NOTE_CREATED", "FINAL_CREDIT_NOTE_CREATED", "CORRECTION_ISSUED"]


# ── Pydantic Models ────────────────────────────────────────────────────────

class HarvestAcceptancePositionIn(BaseModel):
    """Position für Harvest Acceptance (Abrechnungs-Grid)."""
    position_number: int = Field(..., ge=10, description="Positionsnummer (10, 15, 20, ...)")
    description: str = Field(..., min_length=1, max_length=200, description="Bezeichnung")
    is_printable: bool = Field(True, description="Soll auf Druckausgabe?")
    is_calculable: bool = Field(True, description="Soll berechnet werden?")
    lab_value_pct: Optional[float] = Field(None, ge=0, le=100, description="Laborwert (Prozent)")
    quantity_kg: Optional[float] = Field(None, ge=0, description="Menge (kg)")
    unit: Optional[str] = Field(None, max_length=20, description="Einheit")
    price_per_unit_eur: Optional[float] = Field(None, ge=0, description="Preis EUR pro Einheit")
    amount_eur: Optional[float] = Field(None, description="Betrag EUR")
    calculation_formula: Optional[str] = Field(None, description="Berechnungsformel")
    
    # NUTS-2 pro Position (für Mischladungen)
    origin_nuts2_code: Optional[str] = Field(None, max_length=10, description="NUTS-2-Code der Herkunft")
    nuts_version: Optional[str] = Field(default="NUTS 2024", max_length=20, description="NUTS-Version")
    origin_postal_code: Optional[str] = Field(None, max_length=10, description="PLZ der Herkunft")
    origin_city: Optional[str] = Field(None, max_length=100, description="Ort der Herkunft")
    origin_country_code: Optional[str] = Field(default="DE", max_length=2, description="Ländercode")
    
    # Artikel/Sorte (falls Position-spezifisch)
    article_id: Optional[str] = Field(None, description="Artikel-Nr. (falls abweichend)")
    variety_id: Optional[str] = Field(None, max_length=64, description="Sorte (falls abweichend)")
    
    @field_validator("origin_nuts2_code")
    @classmethod
    def validate_nuts2(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return validate_nuts2_code(v)
        return v


class HarvestAcceptanceCreate(BaseModel):
    """Ernte-Annahme anlegen."""
    acceptance_number: Optional[str] = Field(None, max_length=50, description="Annahmeschein-Nummer (auto-generiert wenn leer)")
    branch_id: Optional[str] = Field(None, description="Niederlassung")
    warehouse_id: Optional[str] = Field(None, description="Lagerhalle")
    delivery_date: date = Field(..., description="Liefer-Datum")
    delivery_time: Optional[str] = Field(None, max_length=8, description="Uhrzeit (HH:MM)")
    sales_rep_id: Optional[str] = Field(None, max_length=64, description="VB (Vertreter)")
    weighing_ticket_id: Optional[str] = Field(None, description="Wiegesch.-Nr.")
    cost_center_id: Optional[str] = Field(None, max_length=64, description="Kostenstelle")
    
    # Kunden-Bereich
    customer_id: str = Field(..., description="Debitor-Kto.")
    contract_id: Optional[str] = Field(None, description="Kontrakt-Nr.")
    forwarder_id: Optional[str] = Field(None, description="Spediteur-Kto.")
    intermediate_dealer_id: Optional[str] = Field(None, description="Zw-Händler-Kto.")
    deviating_vat_id: Optional[str] = Field(None, max_length=20, description="Abweichende USTID")
    
    # ANLIEFERUNG Tab
    article_id: Optional[str] = Field(None, description="Artikel-Nr.")
    variety_id: Optional[str] = Field(None, max_length=64, description="Sorte")
    vehicle_plate: Optional[str] = Field(None, max_length=20, description="Fahrzeug-Kennzeichen")
    
    # NUTS-2 (Herkunft/Region der Erzeugung)
    origin_nuts2_code: Optional[str] = Field(None, max_length=10, description="NUTS-2-Code der Herkunft")
    nuts_version: Optional[str] = Field(default="NUTS 2024", max_length=20, description="NUTS-Version")
    origin_postal_code: Optional[str] = Field(None, max_length=10, description="PLZ der Herkunft (für Ableitung)")
    origin_city: Optional[str] = Field(None, max_length=100, description="Ort der Herkunft (für Ableitung)")
    origin_country_code: Optional[str] = Field(default="DE", max_length=2, description="Ländercode")
    is_sustainable_biomass: bool = Field(False, description="Nachhaltige Biomasse (für RED-II/ISCC/REDcert)")
    
    # Preisermittlung
    pricing_mode: Optional[PricingMode] = Field("spot_daily", description="Preismodell: fixed_contract / spot_daily / exchange_fix_later")
    price_source_id: Optional[str] = Field(None, description="Referenz auf DailyPrice oder Preisquelle")
    
    # VAT / Geschäftsmodell (praxisnahe Defaults)
    acceptance_mode: Optional[AcceptanceMode] = Field("PURCHASE_AT_DELIVERY_PTBF", description="STORAGE_ONLY / PURCHASE_AT_DELIVERY_PTBF / ADVANCE_ON_STORAGE")
    ownership_type: Optional[OwnershipType] = Field("OWN_STOCK", description="THIRD_PARTY_STOCK / OWN_STOCK")
    vat_event: Optional[VatEvent] = Field("NO_INVOICE", description="VAT-Ereignis: NO_INVOICE / PROVISIONAL_CREDIT_NOTE_CREATED / ...")
    advance_payment_amount_eur: Optional[float] = Field(None, ge=0, description="Anzahlungsbetrag (EUR) - für ADVANCE_ON_STORAGE")
    advance_payment_date: Optional[date] = Field(None, description="Anzahlungsdatum - für ADVANCE_ON_STORAGE")
    
    # Bemerkungen
    remarks: Optional[str] = Field(None, description="Bemerkungen")
    print_remarks_on_acceptance_note: bool = Field(False, description="Auf Annahmeschein drucken")
    print_remarks_on_settlement: bool = Field(False, description="Auf Abrechnung drucken")
    
    # Positionen (optional, für Mischladungen)
    positions: Optional[list[HarvestAcceptancePositionIn]] = Field(None, description="Abrechnungs-Positionen")
    
    @field_validator("origin_nuts2_code")
    @classmethod
    def validate_nuts2(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return validate_nuts2_code(v)
        return v
    
    @model_validator(mode="after")
    def derive_nuts2_if_missing(self):
        """Leitet NUTS-2-Code aus PLZ ab, falls nicht angegeben."""
        if not self.origin_nuts2_code and self.origin_postal_code:
            derived = derive_nuts2_from_postal_code(self.origin_postal_code, self.origin_country_code or "DE")
            if derived:
                self.origin_nuts2_code = derived
        return self
    
    @model_validator(mode="after")
    def validate_pricing_mode(self):
        """
        Validiert pricing_mode gemäß praxisnahen Default-Entscheidungen:
        - fixed_contract ⇒ contract_id required
        - spot_daily ⇒ price_source_id required (oder daily_price_id)
        - exchange_fix_later ⇒ pricing_fixation_status + Referenz auf Börsen/Indexdaten
        """
        if self.pricing_mode == "fixed_contract" and not self.contract_id:
            raise ValueError("pricing_mode 'fixed_contract' erfordert contract_id")
        if self.pricing_mode == "spot_daily" and not self.price_source_id:
            # Warnung, aber nicht zwingend (kann auch aus daily_prices Tabelle geladen werden)
            pass
        if self.pricing_mode == "exchange_fix_later":
            # Optional: pricing_fixation_status und Börsen/Index-Referenz prüfen (Preismodul)
            pass
        return self


class HarvestAcceptanceUpdate(BaseModel):
    """Ernte-Annahme aktualisieren."""
    branch_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    delivery_date: Optional[date] = None
    delivery_time: Optional[str] = Field(None, max_length=8)
    sales_rep_id: Optional[str] = Field(None, max_length=64)
    weighing_ticket_id: Optional[str] = None
    cost_center_id: Optional[str] = Field(None, max_length=64)
    contract_id: Optional[str] = None
    forwarder_id: Optional[str] = None
    intermediate_dealer_id: Optional[str] = None
    deviating_vat_id: Optional[str] = Field(None, max_length=20)
    article_id: Optional[str] = None
    variety_id: Optional[str] = Field(None, max_length=64)
    vehicle_plate: Optional[str] = Field(None, max_length=20)
    origin_nuts2_code: Optional[str] = Field(None, max_length=10)
    nuts_version: Optional[str] = Field(default=None, max_length=20)
    origin_postal_code: Optional[str] = Field(None, max_length=10)
    origin_city: Optional[str] = Field(None, max_length=100)
    origin_country_code: Optional[str] = Field(None, max_length=2)
    is_sustainable_biomass: Optional[bool] = None
    pricing_mode: Optional[PricingMode] = None
    price_source_id: Optional[str] = None
    acceptance_mode: Optional[AcceptanceMode] = None
    ownership_type: Optional[OwnershipType] = None
    vat_event: Optional[VatEvent] = None
    advance_payment_amount_eur: Optional[float] = None
    advance_payment_date: Optional[date] = None
    remarks: Optional[str] = None
    print_remarks_on_acceptance_note: Optional[bool] = None
    print_remarks_on_settlement: Optional[bool] = None
    
    @field_validator("origin_nuts2_code")
    @classmethod
    def validate_nuts2(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return validate_nuts2_code(v)
        return v


class HarvestAcceptanceOut(BaseModel):
    """Ernte-Annahme Ausgabe."""
    model_config = {"from_attributes": True}

    id: str
    erklaerungshinweise: list[str] = Field(
        default_factory=list, description="Fehlende Kundenerklaerungen fuer das Erntejahr (Anlegen und Einzelabruf)")
    acceptance_number: str
    tenant_id: str
    branch_id: Optional[str]
    warehouse_id: Optional[str]
    delivery_date: date
    delivery_time: Optional[str]
    sales_rep_id: Optional[str]
    operator_id: str
    weighing_ticket_id: Optional[str]
    cost_center_id: Optional[str]
    customer_id: str
    contract_id: Optional[str]
    forwarder_id: Optional[str]
    intermediate_dealer_id: Optional[str]
    deviating_vat_id: Optional[str]
    article_id: Optional[str]
    variety_id: Optional[str]
    vehicle_plate: Optional[str]
    origin_nuts2_code: Optional[str]
    nuts_version: Optional[str]
    origin_postal_code: Optional[str]
    origin_city: Optional[str]
    origin_country_code: Optional[str]
    is_sustainable_biomass: bool = False
    release_status: str = "draft"
    pricing_mode: str = "spot_daily"
    price_source_id: Optional[str]
    acceptance_mode: Optional[str]
    ownership_type: Optional[str]
    vat_event: Optional[str]
    advance_payment_amount_eur: Optional[float]
    advance_payment_date: Optional[date]
    provisional_invoice_number: Optional[str]
    invoice_id: Optional[str]
    invoice_number: Optional[str]
    stock_movement_id: Optional[str]
    quality_protocol_id: Optional[str]
    remarks: Optional[str]
    print_remarks_on_acceptance_note: bool = False
    print_remarks_on_settlement: bool = False
    total_net_amount_eur: Optional[float]
    total_vat_amount_eur: Optional[float]
    total_gross_amount_eur: Optional[float]
    vat_rate_percent: Optional[float]
    created_at: Optional[datetime] = None
    created_by: Optional[str] = None
    updated_at: Optional[datetime]
    updated_by: Optional[str]


# ── API Endpoints ────────────────────────────────────────────────────────────

def _harvest_acceptance_to_dict_with_positions(acceptance: HarvestAcceptance, db: Session) -> dict:
    """Konvertiert HarvestAcceptance zu dict mit Positionen und optional article_name."""
    # Lade Positionen
    positions = db.query(HarvestAcceptancePosition).filter(
        HarvestAcceptancePosition.harvest_acceptance_id == acceptance.id
    ).order_by(HarvestAcceptancePosition.position_number).all()

    # Optional: Artikelnamen für Frontend mitschicken
    article_name: Optional[str] = None
    if acceptance.article_id:
        article = db.query(Article).filter(Article.id == acceptance.article_id).first()
        if article:
            article_name = article.name or (article.description[:100] if article.description else None)

    # Erstelle Response mit Positionen
    result = HarvestAcceptanceOut.model_validate(acceptance)
    result_dict = result.model_dump()
    result_dict["positions"] = [
        {
            "id": pos.id,
            "harvest_acceptance_id": pos.harvest_acceptance_id,
            "position_number": pos.position_number,
            "description": pos.description,
            "is_printable": pos.is_printable,
            "is_calculable": pos.is_calculable,
            "lab_value_pct": float(pos.lab_value_pct) if pos.lab_value_pct else None,
            "quantity_kg": float(pos.quantity_kg) if pos.quantity_kg else None,
            "unit": pos.unit,
            "price_per_unit_eur": float(pos.price_per_unit_eur) if pos.price_per_unit_eur else None,
            "amount_eur": float(pos.amount_eur) if pos.amount_eur else None,
            "calculation_formula": pos.calculation_formula,
        }
        for pos in positions
    ]
    if article_name is not None:
        result_dict["article_name"] = article_name
    return result_dict

def _get_user_id_from_request(request: Optional[Request]) -> str:
    """Only the verified token subject is an audit author."""
    if request is None or not getattr(request.state, "tenant_verified", False):
        raise HTTPException(403, "Verified harvest actor required")
    subject = (getattr(request.state, "token_claims", None) or {}).get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(403, "Verified harvest actor required")
    return subject.strip()


def _svc(db: Session, tenant_id: str) -> HarvestAcceptanceService:
    return HarvestAcceptanceService(db, tenant_id)


@router.post("/", dependencies=[Depends(beleg_write)], response_model=HarvestAcceptanceOut, status_code=201, summary="Harvest acceptance anlegen")
async def create_harvest_acceptance(
    payload: HarvestAcceptanceCreate,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Ernte-Annahme anlegen."""
    user_id = _get_user_id_from_request(request)
    try:
        return _svc(db, tenant_id).create_acceptance(payload, user_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)


class RohwareAcceptanceCreate(BaseModel):
    """Wizard-/MCP-Payload der Rohware-Annahme (Paritaet zur Touch-Maske)."""
    acceptance_mode: Optional[AcceptanceMode] = "STORAGE_ONLY"
    artikel: str = Field(..., min_length=1)
    brutto_kg: float = Field(..., ge=0)
    tara_kg: float = Field(..., ge=0)
    netto_kg: float = Field(..., ge=0)
    feuchte_pct: Optional[float] = None
    besatz_pct: Optional[float] = None
    fallzahl: Optional[float] = None
    lieferant: str = Field(..., min_length=1)
    kennzeichen: str = Field(..., min_length=1)
    lieferschein_nr: Optional[str] = None
    lager_ziel: str = Field(..., min_length=1)
    datum: Optional[str] = None
    is_rohware: bool = True
    customer_id: Optional[str] = None


@router.post(
    "/rohware",
    dependencies=[Depends(beleg_write)],
    response_model=HarvestAcceptanceOut,
    status_code=201,
    summary="Rohware-Annahme (Wizard-Compat)",
)
async def create_rohware_acceptance(
    payload: RohwareAcceptanceCreate,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Mappt Wizard-Felder auf HarvestAcceptanceCreate (Human/CI/MCP gleicher Kanal)."""
    from app.services.business_partner_service import BusinessPartnerService

    user_id = _get_user_id_from_request(request)
    customer_id = (payload.customer_id or "").strip() or None
    if not customer_id:
        customer_id = BusinessPartnerService(db, tenant_id).find_customer_id_by_name(payload.lieferant)
    if not customer_id:
        raise HTTPException(
            status_code=422,
            detail=(
                "Kein Debitor zu Lieferant "
                f"'{payload.lieferant}' gefunden — customer_id setzen oder Kundenstamm pflegen."
            ),
        )

    article_id: Optional[str] = None
    article = (
        db.query(Article)
        .filter(Article.tenant_id == tenant_id, Article.name == payload.artikel)
        .first()
    )
    if article is not None:
        article_id = str(article.id)

    delivery_date = business_today()
    delivery_time: Optional[str] = None
    if payload.datum:
        raw = payload.datum.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(raw)
            delivery_date = dt.date()
            delivery_time = dt.strftime("%H:%M")
        except ValueError:
            try:
                delivery_date = date.fromisoformat(payload.datum[:10])
            except ValueError:
                pass

    remarks_parts = [
        f"Rohware-Annahme STORAGE_ONLY",
        f"Lieferant={payload.lieferant}",
        f"Artikel={payload.artikel}",
        f"Brutto={payload.brutto_kg}kg",
        f"Tara={payload.tara_kg}kg",
        f"Netto={payload.netto_kg}kg",
        f"Lagerziel={payload.lager_ziel}",
    ]
    if payload.lieferschein_nr:
        remarks_parts.append(f"Lieferschein={payload.lieferschein_nr}")
    if payload.feuchte_pct is not None:
        remarks_parts.append(f"Feuchte={payload.feuchte_pct}%")
    if payload.besatz_pct is not None:
        remarks_parts.append(f"Besatz={payload.besatz_pct}%")
    if payload.fallzahl is not None:
        remarks_parts.append(f"Fallzahl={payload.fallzahl}")

    mapped = HarvestAcceptanceCreate(
        delivery_date=delivery_date,
        delivery_time=delivery_time,
        customer_id=customer_id,
        vehicle_plate=payload.kennzeichen[:20],
        article_id=article_id,
        acceptance_mode=payload.acceptance_mode or "STORAGE_ONLY",
        ownership_type="OWN_STOCK",
        vat_event="NO_INVOICE",
        pricing_mode="spot_daily",
        remarks="; ".join(remarks_parts),
        print_remarks_on_acceptance_note=True,
    )
    try:
        return _svc(db, tenant_id).create_acceptance(mapped, user_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)


@router.get("/", response_model=list[HarvestAcceptanceOut], summary="Harvest acceptances auflisten")
async def list_harvest_acceptances(
    customer_id: Optional[str] = Query(None, description="Filter nach Kunde"),
    contract_id: Optional[str] = Query(None, description="Filter nach Vertrag"),
    release_status: Optional[ReleaseStatus] = Query(None, description="Filter nach Freigabe-Status"),
    origin_nuts2_code: Optional[str] = Query(None, description="Filter nach NUTS-2-Code"),
    missing_quality: bool = Query(False, description="Nur unterbrochene Annahmen ohne Qualitätsprotokoll (Labor-Nachtrag ausstehend)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Ernte-Annahmen auflisten."""
    return _svc(db, tenant_id).list_acceptances(
        customer_id=customer_id,
        contract_id=contract_id,
        release_status=release_status,
        origin_nuts2_code=origin_nuts2_code,
        missing_quality=missing_quality,
    )


@router.get("/last", response_model=Optional[HarvestAcceptanceOut], summary="Last harvest acceptance abrufen")
async def get_last_harvest_acceptance(
    operator_id: Optional[str] = Query(None, description="Filter nach Operator-ID (Benutzer, der die Ernte-Annahme erstellt hat)"),
    customer_id: Optional[str] = Query(None, description="Filter nach Kunde"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Holt die letzte Ernte-Annahme für einen Benutzer/Kunde (für 'Wie vorheriger AS' Funktionalität)."""
    return _svc(db, tenant_id).get_last_acceptance(operator_id=operator_id, customer_id=customer_id)


@router.get("/{acceptance_id}", response_model=HarvestAcceptanceOut, summary="Harvest acceptance abrufen")
async def get_harvest_acceptance(
    acceptance_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Ernte-Annahme abrufen inkl. Quality Protocol und Self-Billing Invoice."""
    try:
        return _svc(db, tenant_id).get_acceptance(acceptance_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)


@router.put("/{acceptance_id}", dependencies=[Depends(beleg_write)], response_model=HarvestAcceptanceOut, summary="Harvest acceptance aktualisieren")
async def update_harvest_acceptance(
    acceptance_id: str,
    payload: HarvestAcceptanceUpdate,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Ernte-Annahme aktualisieren (nur im Status 'draft' oder 'provisional')."""
    user_id = _get_user_id_from_request(request)
    try:
        return _svc(db, tenant_id).update_acceptance(acceptance_id, payload.model_dump(exclude_unset=True), user_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)


@router.delete("/{acceptance_id}", status_code=204, response_class=Response, dependencies=[Depends(beleg_write)], response_model=None, summary="Harvest acceptance löschen")
async def delete_harvest_acceptance(
    acceptance_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    _: str = Depends(require_inventory_admin),
):
    """Ernte-Annahme löschen (nur Admin, nur im Status 'draft')."""
    try:
        _svc(db, tenant_id).delete_acceptance(acceptance_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


@router.post("/{acceptance_id}/calculate", dependencies=[Depends(beleg_write)], response_model=ControlledSettlementOut, summary="Harvest settlement endpoint berechnen")
async def calculate_harvest_settlement_endpoint(
    acceptance_id: str,
    payload: ContextCommandIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """Berechnet alle Abrechnungs-Positionen für Ernte-Annahme."""
    try:
        service, _ = controlled_service(db, tenant_id, verified_principal(request, user))
        return execute(lambda: service.calculate_settlement(acceptance_id, command=payload))
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


@router.post("/{acceptance_id}/derive-nuts2", dependencies=[Depends(beleg_write)], response_model=Nuts2DeriveOut, summary="Nuts2 from postal code endpoint derive")
async def derive_nuts2_from_postal_code_endpoint(
    acceptance_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Leitet NUTS-2-Code aus PLZ ab (für bestehende Ernte-Annahme)."""
    try:
        return _svc(db, tenant_id).derive_nuts2(acceptance_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


@router.post("/{acceptance_id}/release", dependencies=[Depends(beleg_write)], response_model=HarvestAcceptanceOut, summary="Harvest acceptance freigeben")
async def release_harvest_acceptance(
    acceptance_id: str,
    release_status: ReleaseStatus = Query(..., description="Neuer Freigabe-Status: provisional oder final"),
    create_stock_movement: bool = Query(True, description="Wareneingang automatisch erstellen?"),
    create_credit_note: bool = Query(False, description="Self-Billing Gutschrift automatisch erstellen (nur bei final)?"),
    request: Request = None,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    payload: FinancialReleaseIn | None = None,
    user: dict = Depends(get_current_user),
):
    """Ernte-Annahme freigeben (vorläufig oder endgültig)."""
    user_id = _get_user_id_from_request(request)
    try:
        if create_credit_note and release_status == "final":
            if payload is None:
                raise HTTPException(422, "Idempotenter Auftrag mit konkreter Berechnungsfassung erforderlich.")
            service, _ = controlled_service(db, tenant_id, verified_principal(request, user))
            return execute(lambda: service.release_acceptance(acceptance_id, release_status,
                create_stock_movement, create_credit_note, user_id, command=payload))
        return _svc(db, tenant_id).release_acceptance(
            acceptance_id, release_status, create_stock_movement, create_credit_note, user_id
        )
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


@router.post("/{acceptance_id}/cancel", dependencies=[Depends(beleg_write)], response_model=HarvestAcceptanceOut, summary="Harvest acceptance stornieren")
async def cancel_harvest_acceptance(
    acceptance_id: str,
    reason: str = Query(..., min_length=1, description="Pflichtbegründung für Stornierung"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Ernte-Annahme stornieren. Blockiert wenn bereits endgültig freigegeben."""
    try:
        return _svc(db, tenant_id).cancel(acceptance_id, reason)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


# ============================================================================
# QUALITÄTSPROTOKOLL-INTEGRATION
# ============================================================================

@router.post("/{acceptance_id}/qualitaetsprotokoll", dependencies=[Depends(beleg_write)], response_model=QualityProtocolCreateOut, summary="Qualitaetsprotokoll anlegen")
async def create_qualitaetsprotokoll(
    acceptance_id: str,
    data: dict,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Erstelle Qualitätsprotokoll für Ernte-Annahme."""
    try:
        return _svc(db, tenant_id).create_quality_protocol_for_acceptance(acceptance_id, data)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=422, detail=exc.detail)



@router.get("/{acceptance_id}/qualitaetsprotokoll", response_model=QualityProtocolOut, summary="Qualitaetsprotokoll abrufen")
async def get_qualitaetsprotokoll(
    acceptance_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Hole Qualitätsprotokoll für Ernte-Annahme."""
    try:
        return _svc(db, tenant_id).get_quality_protocol(acceptance_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)


# ============================================================================
# QUALITÄTS-NACHTRAG (BATCH) — Laborbuch-Werte für unterbrochene Annahmen
# ============================================================================

class QualityBatchRowIn(BaseModel):
    """Eine Laborbuch-Zeile für den Qualitäts-Nachtrag."""
    acceptance_id: str
    feuchte_prozent: Optional[float] = Field(None, ge=0, le=100)
    hektolitergewicht_kg_hl: Optional[float] = Field(None, ge=0, le=120)
    besatz: Optional[float] = Field(None, ge=0, le=100, description="Besatz (Prozent)")
    protein_prozent: Optional[float] = Field(None, ge=0, le=100)
    fallzahl: Optional[float] = Field(None, ge=0)
    bemerkungen: Optional[str] = None


class QualityBatchIn(BaseModel):
    """Batch-Nachtrag: mehrere Annahmescheine mit Laborwerten aus dem Laborbuch.

    ``rows`` darf eine JSON-Zeichenkette sein (NativeListPage-Textarea / MCP).
    """
    rows: list[QualityBatchRowIn] = Field(..., min_length=1)
    labor_code: Optional[str] = Field(None, description="Labor/Gerät, gilt für alle Zeilen")
    analysendatum: Optional[str] = Field(None, description="ISO-Datum der Analyse, gilt für alle Zeilen")

    @field_validator("rows", mode="before")
    @classmethod
    def _coerce_rows_json(cls, value: object) -> object:
        if isinstance(value, str):
            import json
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError as exc:
                raise ValueError("rows muss gültiges JSON sein") from exc
            return parsed
        return value


class QualityBatchRowResult(BaseModel):
    acceptance_id: str
    ok: bool
    error: Optional[str] = None


class QualityBatchOut(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[QualityBatchRowResult]


@router.post("/quality-batch", dependencies=[Depends(beleg_write)], response_model=QualityBatchOut, summary="Qualitätswerte als Batch nachtragen")
async def create_quality_batch(
    payload: QualityBatchIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Laborwerte (hl-Gewicht, Feuchte, Besatz, ...) für mehrere unterbrochene
    Annahmen in einem Schritt nachtragen — typischer Nachtrag aus dem Laborbuch,
    seitenweise oder als Batch. Zeilenfehler brechen den Batch nicht ab."""
    svc = _svc(db, tenant_id)
    results: list[QualityBatchRowResult] = []
    for row in payload.rows:
        measurement_fields = (
            row.feuchte_prozent,
            row.hektolitergewicht_kg_hl,
            row.besatz,
            row.protein_prozent,
            row.fallzahl,
        )
        if all(v is None for v in measurement_fields):
            results.append(QualityBatchRowResult(
                acceptance_id=row.acceptance_id, ok=False, error="Keine Messwerte in der Zeile",
            ))
            continue
        data = {
            "feuchte_prozent": row.feuchte_prozent,
            "hektolitergewicht_kg_hl": row.hektolitergewicht_kg_hl,
            "besatz": row.besatz,
            "protein_prozent": row.protein_prozent,
            "fallzahl": row.fallzahl,
            "bemerkungen": row.bemerkungen,
            "labor_code": payload.labor_code,
            "analysendatum": payload.analysendatum,
        }
        try:
            svc.create_quality_protocol_for_acceptance(row.acceptance_id, data)
            results.append(QualityBatchRowResult(acceptance_id=row.acceptance_id, ok=True))
        except EntityNotFoundError as exc:
            db.rollback()
            results.append(QualityBatchRowResult(acceptance_id=row.acceptance_id, ok=False, error=str(exc.detail)))
        except ValidationFailedError as exc:
            db.rollback()
            results.append(QualityBatchRowResult(acceptance_id=row.acceptance_id, ok=False, error=str(exc.detail)))
        except Exception as exc:  # noqa: BLE001 — Zeilenfehler dürfen den Laborbuch-Batch nicht abbrechen
            db.rollback()
            results.append(QualityBatchRowResult(acceptance_id=row.acceptance_id, ok=False, error=str(exc)))
    succeeded = sum(1 for r in results if r.ok)
    return QualityBatchOut(
        total=len(results),
        succeeded=succeeded,
        failed=len(results) - succeeded,
        results=results,
    )


# ============================================================================
# FRACHTKOSTEN-BERECHNUNG
# ============================================================================

@router.post("/{acceptance_id}/frachtkosten", dependencies=[Depends(beleg_write)], response_model=FrachtkostenCalculateOut, summary="Frachtkosten berechnen")
async def calculate_frachtkosten(
    acceptance_id: str,
    data: dict,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Berechne Frachtkosten für Lieferung."""
    try:
        return _svc(db, tenant_id).calculate_frachtkosten(acceptance_id, data)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)
    except ValidationFailedError as exc:
        raise HTTPException(status_code=400, detail=exc.detail)


@router.get("/{acceptance_id}/frachtkosten", response_model=FrachtkostenOut, summary="Frachtkosten abrufen")
async def get_frachtkosten(
    acceptance_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Hole Frachtkosten für Ernte-Annahme."""
    try:
        return _svc(db, tenant_id).get_frachtkosten(acceptance_id)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.detail)


# ── QS-CHARGE-001: QS-Abschlag-Kalkulator ────────────────────────────────────

@router.get("/{acceptance_id}/qs-abschlag", response_model=TypedObjectOut, summary="QS-CHARGE-001: QS-Abschläge berechnen")
async def get_qs_abschlag(
    acceptance_id: str,
    net_weight_kg: float = Query(..., description="Nettomenge in kg"),
    unit_price_eur_per_t: float = Query(..., description="Preis EUR/t"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Berechnet QS-basierte Preisabschläge aus dem zugehörigen Qualitätsprotokoll.

    Berücksichtigt Feuchte, Unreinheiten, HL-Gewicht und Mykotoxine.
    """
    from decimal import Decimal
    from app.services.qs_charge_service import QsChargeService

    svc = QsChargeService(db, tenant_id)
    return svc.calculate_deductions(
        acceptance_id=acceptance_id,
        net_weight_kg=Decimal(str(net_weight_kg)),
        unit_price_eur_per_t=Decimal(str(unit_price_eur_per_t)),
    )


@router.post("/{acceptance_id}/qs-protokoll-link", dependencies=[Depends(beleg_write)], response_model=TypedObjectOut, summary="QS-Protokoll mit Annahme verknüpfen")
async def link_qs_protokoll(
    acceptance_id: str,
    quality_protocol_id: str = Query(...),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Setzt die quality_protocol_id auf der Ernte-Annahme (QS-CHARGE-001)."""
    from app.services.qs_charge_service import QsChargeService

    QsChargeService(db, tenant_id).link_quality_protocol_to_acceptance(
        acceptance_id, quality_protocol_id
    )
    return {"ok": True, "acceptance_id": acceptance_id, "quality_protocol_id": quality_protocol_id}

