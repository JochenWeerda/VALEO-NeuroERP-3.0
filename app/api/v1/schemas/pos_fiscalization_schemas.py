"""Response-Schemas fuer die POS-Fiskalisierung (TSE / DSFinV-K).

SPEC-P1-06 Welle 2: ersetzt ``response_model=dict[str, Any]`` in
``app/api/v1/endpoints/pos_fiscalization.py``.

Sechs der neun Endpunkte liefern bereits die Pydantic-Vertraege
``FiscalTransactionResult`` bzw. ``ProviderResult`` aus
``app.services.fiscalization.contracts`` — dort genuegt es, das vorhandene
Modell als ``response_model`` zu deklarieren. Nur Konfiguration, Readiness und
Tageswerte brauchen eigene Schemas; ihre Feldlisten stammen aus
``FiscalizationService.get_config``, ``.readiness`` und ``.daily_summary``.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import Field

from app.api.v1.schemas.base import BaseSchema
from app.services.fiscalization.contracts import (
    FiscalProductReadiness,
    ProviderReadiness,
)


class FiscalConfigOut(BaseSchema):
    """``GET`` und ``PUT /pos/fiscalization/config``.

    ``settings`` ist bereits um Secret-Pfade bereinigt (``_public_settings``);
    ``updated_at`` fehlt, solange der Mandant keine Konfiguration hat.
    """

    provider: Optional[str] = Field(
        default=None, description="fiskaly | swissbit_cloud | swissbit_gateway | simulation"
    )
    dsfinvk_provider: Optional[str] = Field(default=None, description="fiskaly | simulation")
    cash_register_id: Optional[str] = Field(default=None, description="Kassen-/TSS-ID")
    client_id: Optional[str] = None
    simulation_allowed: Optional[bool] = None
    settings: dict[str, Any] = Field(
        default_factory=dict, description="Oeffentliche Einstellungen ohne Provider-Secrets"
    )
    updated_at: Optional[datetime] = None
    configured: bool = Field(
        default=False, description="False, solange der Mandant keine Konfiguration hinterlegt hat"
    )


class FiscalReadinessOut(BaseSchema):
    """``GET /pos/fiscalization/readiness``"""

    configured: Optional[bool] = None
    config_blockers: list[str] = Field(
        default_factory=list, description="Fehlende Mandantenkonfiguration"
    )
    sign: Optional[ProviderReadiness] = Field(default=None, description="TSE-Signaturprovider")
    dsfinvk: Optional[ProviderReadiness] = Field(default=None, description="DSFinV-K-Provider")
    products: list[FiscalProductReadiness] = Field(default_factory=list)
    ready: Optional[bool] = Field(
        default=None, description="True nur ohne Config-Blocker und mit beiden Providern bereit"
    )
    testbetrieb: Optional[bool] = Field(
        default=None, description="True, solange Signatur oder DSFinV-K nicht ueber eine LIVE-TSE laufen (Testbelege)"
    )


class KassenmeldungOut(BaseSchema):
    """``GET /pos/fiscalization/kassenmeldung``: Datensatz nach Paragraf 146a Abs. 4 AO (ADR-FIN-CASH-001)."""

    kasse: Optional[str] = None
    umgebung: str = Field(description="MOCK | TEST | LIVE; gemeldet wird nur LIVE")
    status: str = Field(description="nicht_meldepflichtig | unvollstaendig | zu_melden | ueberfaellig | gemeldet")
    anlass: Optional[str] = Field(default=None, description="Anschaffung | Ausserbetriebnahme")
    frist: Optional[date] = Field(default=None, description="ein Monat nach dem Anlass")
    gemeldet_am: Optional[date] = None
    fehlende_angaben: list[str] = Field(default_factory=list)
    datensatz: dict[str, Any] = Field(default_factory=dict, description="Unternehmen, Betriebsstaette, TSE, Kassensystem")


class FiscalZertifikatOut(BaseSchema):
    """``GET /pos/fiscalization/zertifikat``: Gueltigkeit des TSE-Zertifikats (ADR-FIN-CASH-001)."""

    tss_id: Optional[str] = None
    status: str = Field(description="GUELTIG | LAEUFT_AB | ABGELAUFEN | UNBEKANNT")
    gueltig_bis: Optional[str] = None
    resttage: Optional[int] = None
    tss_zustand: Optional[str] = None
    seriennummer: Optional[str] = None
    bsi_zertifizierung: Optional[str] = None
    hinweis: Optional[str] = None


class FiscalExportPruefungOut(BaseSchema):
    """``POST /pos/fiscalization/exports/{export_id}/pruefung``: Stand und Strukturpruefung des TSE-Exports."""

    export_id: str
    status: str = Field(description="PENDING | WORKING | COMPLETED | CANCELLED | ERROR | SIMULATED")
    gueltig: Optional[bool] = Field(default=None, description="nur bei COMPLETED: TAR-Struktur nach BSI TR-03153")
    fehler: Optional[str] = None
    dateien: Optional[int] = None
    protokolle: Optional[int] = None
    zertifikate: Optional[int] = None
    info_csv: Optional[bool] = None


class FiscalProductRowOut(BaseSchema):
    """Flache Produktzeile fuer ``GET /pos/fiscalization/products`` (Studio-Cockpit)."""

    id: Optional[str] = None
    product: Optional[str] = None
    label: Optional[str] = None
    ready: bool = False
    blockers: str = ""
    execution_note: str = ""


class FiscalDailySummaryOut(BaseSchema):
    """``GET /pos/fiscalization/daily-summary`` — signierte Tageswerte."""

    transaction_count: Optional[int] = None
    gross_total: Optional[float] = None
    cash_total: Optional[float] = None
    card_total: Optional[float] = None
    incomplete_count: Optional[int] = Field(
        default=None, description="Transaktionen, die nicht im Zustand FINISHED sind"
    )
