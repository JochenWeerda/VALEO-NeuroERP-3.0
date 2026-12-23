from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


ProviderName = Literal["fiskaly", "swissbit_cloud", "swissbit_gateway", "simulation"]

#: Betriebsumgebung einer TSE (ADR-FIN-CASH-001): ``MOCK`` = lokaler Ersatz ohne Zertifikat, ``TEST`` = Sandbox des
#: Anbieters, ``LIVE`` = zertifizierte TSE. Belege aus MOCK und TEST sind Testbelege; produktiv zaehlt nur LIVE.
Umgebung = Literal["MOCK", "TEST", "LIVE"]


#: Umsatzsteuersaetze, die eine deutsche Kasse nach DSFinV-K signieren kann (§ 146a AO, ``amounts_per_vat_rate``).
#: Das ist Kassenrecht des Landes, keine Steuerregel: welcher Satz gilt, kommt aus den Steuerschluesseln
#: des Mandanten (``app.finance.steuerschluessel``); hier steht nur, wie die Kasse ihn meldet.
DSFINVK_UST_SAETZE: dict[Decimal, str] = {
    Decimal("19"): "NORMAL",
    Decimal("7"): "REDUCED_1",
    Decimal("10.7"): "SPECIAL_RATE_1",
    Decimal("5.5"): "SPECIAL_RATE_2",
    Decimal("0"): "NULL",
}


#: Bargeld ohne Umsatz (Anfangsbestand, Einlage, Entnahme): eigene TSE-Transaktion ohne Steuer, kein Tagesumsatz.
GELDBEWEGUNGEN = ("ANFANGSBESTAND", "EINLAGE", "ENTNAHME")


#: Mehrzweckgutscheine (Paragraf 3 Abs. 15 UStG) sind bei Ausgabe und Einloesung nicht steuerbar: Die TSE meldet sie
#: zum Satz ``NULL``, das Brutto je Satz fuehrt sie unter diesen Schluesseln, nicht unter 0 %.
GUTSCHEIN_AUSGABE = "gutschein_ausgabe"
GUTSCHEIN_EINLOESUNG = "gutschein_einloesung"


class FiscalLine(BaseModel):
    text: str
    quantity: Decimal = Decimal("1")
    gross_amount: Decimal
    vat_rate: Decimal
    #: ``ausgabe`` (Verkauf eines Gutscheins) oder ``einloesung`` (negativ auf dem Bon); sonst ``None``.
    gutschein: Optional[Literal["ausgabe", "einloesung"]] = None

    @property
    def satz_schluessel(self) -> str:
        """Schluessel im Brutto je Satz: der Satz, bei Gutscheinen ihre Art."""
        if self.gutschein:
            return GUTSCHEIN_AUSGABE if self.gutschein == "ausgabe" else GUTSCHEIN_EINLOESUNG
        return format(Decimal(str(self.vat_rate)).normalize(), "f")


class PaymentLine(BaseModel):
    method: str
    amount: Decimal


class StartTransactionCommand(BaseModel):
    terminal_id: str
    cash_register_id: str
    client_id: str
    transaction_id: str
    transaction_type: str = "RECEIPT"
    lines: list[FiscalLine] = Field(default_factory=list)
    payments: list[PaymentLine] = Field(default_factory=list)
    receipt_number: str | None = None


class FinishTransactionCommand(StartTransactionCommand):
    pass


class FiscalTransactionResult(BaseModel):
    provider: ProviderName
    transaction_id: str
    state: str
    signature: str | None = None
    signature_counter: int | None = None
    serial_number: str | None = None
    qr_code_data: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    provider_reference: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)
    #: Testbeleg (MOCK oder TEST): nie ein gueltiger Kassenbeleg, nie gebucht.
    simulated: bool = False
    umgebung: Optional[Umgebung] = None


class CashPointClosingCommand(BaseModel):
    closing_id: str
    cash_register_id: str
    terminal_id: str
    business_date: date
    transaction_count: int = Field(ge=0)
    gross_total: Decimal
    payments: list[PaymentLine] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)


class ExportCommand(BaseModel):
    export_id: str
    cash_register_id: str
    period_from: date
    period_to: date
    export_type: Literal["tse", "dsfinvk"]


class ProviderResult(BaseModel):
    provider: ProviderName
    operation: str
    provider_reference: str | None = None
    status: str
    download_url: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)
    simulated: bool = False


class ProviderReadiness(BaseModel):
    provider: ProviderName
    ready: bool
    live: bool
    blockers: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    umgebung: Optional[Umgebung] = None


class FiscalProductReadiness(BaseModel):
    product: Literal["submit_de", "receipt", "safe"]
    label: str
    ready: bool
    blockers: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
