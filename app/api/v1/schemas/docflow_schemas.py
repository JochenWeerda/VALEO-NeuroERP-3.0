"""Canonical DocFlow request/response models shared by every adapter."""
from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Optional
from pydantic import BaseModel, BeforeValidator, Field, ConfigDict as _ConfigDict, field_validator, model_validator
from app.api.v1.schemas.base import BaseSchema
from app.api.v1.schemas.docflow_screen_context import DocflowScreenContextIn, DocflowScreenContextOut


class DocflowOut(BaseSchema):
    model_config = _ConfigDict(extra="allow")


class DocflowItemOut(BaseModel):
    id: str
    line_number: int
    source_line_id: Optional[str] = None
    article_number: str
    # Artikel-ID und Merkmal-Abbild bei Erfassung (ADR artikelvarianten-katalogquellen-20261215, A2b).
    article_id: Optional[str] = None
    artikel_abbild: Optional[dict[str, Any]] = None
    description: Optional[str] = None
    quantity: float
    unit: Optional[str] = None
    unit_price: float
    price_unit_quantity: float = 1  # Preis je Preisbezugsmenge (z. B. 100 Liter)
    discount_percent: float
    tax_code: Optional[str] = None
    expense_account: Optional[str] = None
    batch_id: Optional[str] = None
    charge: Optional[str] = None
    contract_ref: Optional[str] = None
    lagerplatz: Optional[str] = None  # aus document_items.metadata
    rc_tatbestand: Optional[str] = None  # aus document_items.metadata
    # Saatgut nach EH: Abbild der Position (EH, kg/dt ergaenzend, garantierte Koerner, Partie), ab Buchung fest.
    saatgut: Optional[dict[str, Any]] = None
    tax_rate: float
    line_total_net: float
    line_total_tax: float
    line_total_gross: float


class DocflowHeaderOut(BaseModel):
    screen_context: Optional[DocflowScreenContextOut] = None
    id: str
    tenant_id: str
    doc_type: str
    doc_number: str
    status: str
    source_system: str
    source_ref: Optional[str] = None
    customer_id: Optional[str] = None
    supplier_id: Optional[str] = None
    currency: str
    total_net: float
    total_tax: float
    total_gross: float
    document_date: datetime
    posting_date: Optional[date] = None
    version: int
    created_at: datetime
    updated_at: datetime
    items: list[DocflowItemOut] = Field(default_factory=list)
    # Kopfbausteine (Belegvertrag): der Dialog "Beleg bearbeiten" startet mit dem gespeicherten Stand.
    bausteine: dict[str, dict[str, Any]] = Field(default_factory=dict)
    pos_compliance: Optional[dict[str, Any]] = None
    printed_at: Optional[datetime] = None
    printed_by: Optional[str] = None
    print_count: int = 0
    exported_at: Optional[datetime] = None
    exported_by: Optional[str] = None


def _keine_boolesche_menge(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("Eine Positionsmenge darf kein Wahrheitswert sein.")
    return value


Positionsmenge = Annotated[float, Field(ge=0, allow_inf_nan=False), BeforeValidator(_keine_boolesche_menge)]


class DocflowConvertRequest(BaseModel):
    target_doc_type: str = Field(..., min_length=3, max_length=40)
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    quantities_by_source_item_id: dict[str, Positionsmenge] = Field(default_factory=dict)
    expected_version: Optional[int] = Field(default=None, ge=1)
    created_by: Optional[str] = Field(default=None, max_length=100)
    dry_run: bool = False
    # Streckenbestellung aus dem Auftrag (Z2d-4): der Lieferant der Direktlieferung.
    supplier_id: Optional[str] = Field(default=None, max_length=64)


class DocflowPostRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    expected_version: Optional[int] = Field(default=None, ge=1)
    posting_date: Optional[date] = None
    posted_by: Optional[str] = Field(default=None, max_length=100)


class DocflowReleaseRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    expected_version: Optional[int] = Field(default=None, ge=1)
    released_by: Optional[str] = Field(default=None, max_length=100)


class DocflowStoreRequest(DocflowReleaseRequest):
    """Wareneingang einlagern: Ziellager als Kennung oder Lagercode (BELEG-052 Phase 3b)."""
    lager: str = Field(..., min_length=1, max_length=100)


class DocflowStreckeRequest(DocflowReleaseRequest):
    """Streckenlieferung bestaetigen (Z2d): Lieferdatum laut Liefer-/Wiegenachweis; leer = heute."""
    liefer_datum: Optional[date] = None


class DocflowKorrekturzeile(BaseModel):
    item_id: str = Field(..., min_length=1, max_length=64)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)
    quantity: Optional[Decimal] = Field(default=None, gt=0)


class DocflowPositionKorrektur(BaseModel):
    """Positionsbezogene Fachkorrektur (Preis und/oder Menge, Bezug bleibt) - eine oder mehrere Positionen."""
    positionen: list[DocflowKorrekturzeile] = Field(..., min_length=1, max_length=200)
    grund: str = Field(..., min_length=3, max_length=300)
    expected_version: Optional[int] = Field(default=None, ge=1)
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=120)


class DocflowQualitaetsposition(BaseModel):
    """C (Preis-/Qualitaetskorrektur) oder D (Dienstleistung/Nebenkosten) einer Qualitaetsabrechnung."""
    kategorie: Literal["C", "D"]
    behandlung: Literal["anschaffungspreiskorrektur", "anschaffungsnebenkosten", "dienstleistung"]
    bezeichnung: str = Field(..., min_length=1, max_length=200)
    betrag: Decimal = Field(..., description="Netto; C mit Vorzeichen (Abschlag negativ), D positiv")
    tax_code: Optional[str] = Field(default=None, max_length=20, description="D: eigener Steuerschluessel")
    artikel_nr: Optional[str] = Field(default=None, max_length=64, description="D: Leistungsartikel fuer die Kontierung")


class DocflowQualitaetsabrechnung(BaseModel):
    """Qualitaetsabrechnung zur Warenposition (Abrechnungsmodell A-D): B als Menge, C im Preis, D als Positionen."""
    item_id: str = Field(..., min_length=1, max_length=64, description="Warenposition")
    abrechnungsmenge: Optional[Decimal] = Field(default=None, gt=0, description="B - kaufmaennische Abrechnungsmenge")
    positionen: list[DocflowQualitaetsposition] = Field(default_factory=list, max_length=50)
    regelversion: str = Field(..., min_length=1, max_length=120)
    nachweis_hash: str = Field(..., min_length=8, max_length=200)
    grund: str = Field(..., min_length=3, max_length=300)
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    expected_version: Optional[int] = Field(default=None, ge=1)


class DocflowQuelleUebernehmen(BaseModel):
    """Sammelbeleg: Positionen eines weiteren Vorgaengerbelegs uebernehmen (ohne Mengen: ganze Restmenge)."""
    quelle: str = Field(..., min_length=1, max_length=64, description="Kennung oder Belegnummer")
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    expected_version: Optional[int] = Field(default=None, ge=1)
    quantities_by_source_item_id: Optional[dict[str, Positionsmenge]] = None

    @field_validator("quantities_by_source_item_id")
    @classmethod
    def _keine_leere_quellauswahl(cls, value: Optional[dict[str, float]]) -> Optional[dict[str, float]]:
        # Nur None bedeutet Vollübernahme. Der Wiederholungsschlüssel unterscheidet None und {} nicht.
        if value == {}:
            raise ValueError("Mindestens eine Position auswählen oder die Mengenangabe weglassen.")
        return value


class DocflowReverseRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    reason: str = Field(..., min_length=3, max_length=300)
    expected_version: Optional[int] = Field(default=None, ge=1)
    reversed_by: Optional[str] = Field(default=None, max_length=100)


class DocflowRecordPrintRequest(BaseModel):
    printed_by: Optional[str] = Field(default=None, max_length=100)


class DocflowRecordExportRequest(BaseModel):
    exported_by: Optional[str] = Field(default=None, max_length=100)


class DocflowCommandResult(BaseModel):
    command: str
    idempotent_hit: bool = False
    source_doc_id: Optional[str] = None
    target_doc_id: Optional[str] = None
    posting_id: Optional[str] = None
    status: str
    payload: dict[str, Any] = Field(default_factory=dict)


class DocflowLineInput(BaseModel):
    article_number: str = Field(..., min_length=1, max_length=80)
    description: Optional[str] = None
    quantity: float = Field(default=0, ge=0)
    unit: Optional[str] = Field(default=None, max_length=20)
    unit_price: float = Field(default=0, ge=0)
    # Preis gilt je Preisbezugsmenge (z. B. 140,00 EUR je 100 Liter -> 100). Standard 1: Preis je Mengeneinheit.
    # Die Menge bleibt in ihrer Einheit; sie wird nicht in die Preiseinheit umgerechnet.
    # float wie quantity/unit_price (JSON-tauglich bei model_dump); gerechnet wird in Decimal ueber str().
    price_unit_quantity: float = Field(default=1, gt=0, allow_inf_nan=False)
    discount_percent: float = Field(default=0, ge=0, le=100)
    # Steuerschluessel des Mandanten (tax_keys.code). Mit ihm kommt der Satz vom Server; ein abweichend
    # mitgeschickter Satz wird abgelehnt. Ohne ihn gilt der Satz der Anfrage — gebucht wird so nicht.
    tax_code: Optional[str] = Field(default=None, max_length=2)
    tax_rate: Optional[float] = Field(default=None, ge=0, le=100)
    # Nur Einkaufsbelege: Aufwandskonto der Position; leer = das des Steuerschluessels.
    expense_account: Optional[str] = Field(default=None, max_length=20)
    batch_id: Optional[str] = Field(default=None, max_length=64)
    charge: Optional[str] = Field(default=None, max_length=64)
    # Kontraktnummer (domain_ops.kon_contract.contract_no des Mandanten); der Lieferschein bucht darauf den Abruf.
    contract_ref: Optional[str] = Field(default=None, max_length=50)
    # Lager der Position (Lagercode, domain_inventory.warehouses); gespeichert in document_items.metadata.
    lagerplatz: Optional[str] = Field(default=None, max_length=64)
    # § 13b-Tatbestand der Position (app/finance/steuerfindung/kategorien.RC_TATBESTAENDE); gespeichert in metadata.
    rc_tatbestand: Optional[str] = Field(default=None, max_length=20)


class PosComplianceInput(BaseModel):
    terminal_id: str = Field(..., min_length=1, max_length=60)
    cash_register_id: Optional[str] = Field(default=None, max_length=60)
    transaction_type: str = Field(default="sale", min_length=4, max_length=20)
    payment_breakdown: Optional[dict[str, Any]] = None
    tse_transaction_id: str = Field(..., min_length=1, max_length=120)
    tse_signature: str = Field(..., min_length=1)
    tse_signature_counter: Optional[int] = None
    transaction_started_at: datetime
    transaction_ended_at: datetime
    receipt_issued_at: datetime
    dsfinvk_export_batch_id: Optional[str] = Field(default=None, max_length=120)
    correction_type: Optional[str] = Field(default=None, max_length=20)
    original_header_id: Optional[str] = Field(default=None, max_length=36)


def _zugelassene_waehrung(wert: Any) -> Any:
    """Belegwaehrung aus der festen Liste (app/core/belegvertrag.WAEHRUNGEN)."""
    from app.core.belegvertrag import pruefe_waehrung

    return pruefe_waehrung(wert)


def _bausteine_aus_flach(daten: Any) -> Any:
    """Flache Maskenfelder ``<baustein>__<feld>`` (Belegmaske, CLI, MCP) in ``bausteine`` zusammenfassen."""
    if not isinstance(daten, dict):
        return daten
    from app.core.belegvertrag import kopfbausteine_aus_flach

    rest, flach = kopfbausteine_aus_flach(daten)
    if not flach:
        return daten
    bausteine = {**(rest.get("bausteine") or {})}
    for name, felder in flach.items():
        bausteine[name] = {**(bausteine.get(name) or {}), **felder}
    return {**rest, "bausteine": bausteine}


class DocflowCreateRequest(BaseModel):
    screen_context: Optional[DocflowScreenContextIn] = None
    doc_type: str = Field(..., min_length=3, max_length=40)
    # Leer: die beim Einstieg reservierte Nummer der Person (sonst eine gezogene) aus dem Nummernkreis.
    doc_number: Optional[str] = Field(default=None, max_length=80)
    status: str = Field(default="draft", min_length=3, max_length=20)
    source_system: Optional[str] = Field(default=None, max_length=40)
    source_ref: Optional[str] = Field(default=None, max_length=80)
    customer_id: Optional[str] = None
    supplier_id: Optional[str] = None
    # Leer: Waehrung des Partners, sonst Standardwaehrung des Mandanten (docflow_create_command._belegwaehrung).
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    document_date: Optional[datetime] = None
    posting_date: Optional[date] = None
    created_by: Optional[str] = Field(default=None, max_length=100)
    items: list[DocflowLineInput] = Field(default_factory=list)
    pos_compliance: Optional[PosComplianceInput] = None
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=120)
    # Kopfbausteine des Belegvertrags (Lieferung, Zahlung, Texte, Kontakt, Referenzen); geprueft je Belegart.
    bausteine: Optional[dict[str, dict[str, Any]]] = None

    @model_validator(mode="before")
    @classmethod
    def _flach(cls, daten: Any) -> Any:
        return _bausteine_aus_flach(daten)

    @field_validator("currency")
    @classmethod
    def _waehrung(cls, wert: Optional[str]) -> Optional[str]:
        return _zugelassene_waehrung(wert)


class DocflowUpdateRequest(BaseModel):
    expected_version: int = Field(..., ge=1, strict=True)
    idempotency_key: str = Field(..., min_length=8, max_length=120)
    status: Optional[str] = Field(default=None, min_length=3, max_length=20)
    source_system: Optional[str] = Field(default=None, max_length=40)
    source_ref: Optional[str] = Field(default=None, max_length=80)
    customer_id: Optional[str] = None
    supplier_id: Optional[str] = None
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    document_date: Optional[datetime] = None
    posting_date: Optional[date] = None
    updated_by: Optional[str] = Field(default=None, max_length=100)
    items: Optional[list[DocflowLineInput]] = None
    pos_compliance: Optional[PosComplianceInput] = None
    # Kopfbausteine; je genannter Baustein wird ersetzt, ungenannte bleiben (geprueft je Belegart).
    bausteine: Optional[dict[str, dict[str, Any]]] = None

    @model_validator(mode="before")
    @classmethod
    def _flach(cls, daten: Any) -> Any:
        return _bausteine_aus_flach(daten)

    @field_validator("currency")
    @classmethod
    def _waehrung(cls, wert: Optional[str]) -> Optional[str]:
        return _zugelassene_waehrung(wert)


class DocflowApprovalRequest(BaseModel):
    action: str = Field(..., pattern="^(post|reverse)$")
    reason: Optional[str] = Field(default=None, max_length=300)


class DocflowApprovalDecision(BaseModel):
    granted: bool
    note: Optional[str] = Field(default=None, max_length=300)
