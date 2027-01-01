"""
VALEO-NeuroERP API v1 Router
Main API router that includes all domain routers
"""

from fastapi import APIRouter, Depends

from app.core.security import require_bearer_token

from app.api.v1.endpoints import (
    export_service,
    agrar_feldbuch,
    agrar_wetter,
    agrar_maschinen,
    portal_feldbuch,
    health,
    tenants,
    users,
    customers,
    crm_reports,
    leads,
    contacts,
    activities,
    farm_profiles,
    opportunities,
    cases,
    crm_360,
    crm_account_hierarchy,
    accounts,
    journal_entries,
    articles,
    standardartikel,
    margenkontrolle,
    saatgutberatung,
    branchenprofil,
    sales_blanket_orders,
    credit_management,
    docflow,
    warehouses,
    warehouse_wms,
    agri_lot_link_booking,
    agri_qs_workflow,
    agri_silo_material_flow,
    agri_plc_stub,
    policies,
    gap,
    geo,
    prospecting,
    audit,
    accounting_periods,
    payment_matching,
    ap_invoices,
    bank_accounts,
    direct_debits,
    debtors,
    creditors,
    open_items,
    bank_statement_import,
    bank_reconciliation,
    tax_keys,
    subsidiary_ledger_reconciliation,
    financial_reports,
    bulk_journal_import,
    exchange_rates,
    waehrung,
    ust_id_pruefung,
    steuernachweise,
    steuerzuordnungen,
    kontenplan_vorlagen,
    berichtsschemata,
    booking_templates,
    dunning,
    ap_approval_workflow,
    payment_runs,
    finance_geldtransit,
    auto_matching,
    vat_return_export,
    zusammenfassende_meldung,
    partner_bankverbindungen,
    we_re_verpflichtungen,
    rohertrag_vorgaenge,
    closing_checklists,
    accruals_provisions,
    chart_of_accounts,
    finance_actions,
    lohn_connector,
    quadriga_connector,
    asset_ledger_connector,
    fibu_connectors,
    iban_lookup,
    credit_debit_memos,
    portal_shop,
    # L3-Connect gap closure
    inventory_counts,
    inventory_operations,
    weighing_tickets,
    warehouse_transfers,
    preparation_lists,
    pick_lists,
    gs1_parser,
    nve,
    webhooks,
    article_extensions,
    nutrient_compositions,
    customer_extensions,
    business_partners,
    number_ranges,
    messages,
    channel_work_surfaces,
    dms_images,
    dms_inbox,
    admin_dms,
    sales_shipping_ext,
    master_data,
    charges,
    banken,
    compliance,
    gobd_archiv,
    dokumente,
    vertraege,
    waage,
    zertifikate,
    foerderung,
    crm_campaigns,
    labor,
    fuhrpark,
    strecke_speditionen,
    tours,
    sustainability,
    compat,
    modules,
    agrar_contracts,
    agrar_varieties,
    silo,
    agrar_settlements,
    agrar_drying_rules,
    harvest_acceptance,
    rations_optimization,
    feeding_measures,
    grundfutter_analysen,
    rations_zugang,
    quality_protocols,
    daily_prices,
    nawaro,
    nawaro_raps,
    einkauf_lieferschein,
    einkauf_bestellvorschlag,
    rfq,
    einkauf_kpis,
    admin_monitoring,
    admin_core,
    data_quality,
    admin_pos,
    admin_devices,
    admin_mobile,
    admin_reporting,
    admin_suite,
    mandant_firmenangaben,
    admin_suite_parity,
    einkauf_compat_writes,
    config_service,
    job_runner,
    controlling,
    controlling_actions,
    feed_produktion_actions,
    doc_nachweisraum_actions,
    hrm_lifecycle_actions,
    meldewesen_lifecycle_actions,
    training,
    personal,
    personal_bewerbungen,
    personal_lohnabrechnung,
    personal_lohnparameter,
    dienst_ankuendigungen,
    compliance_dsgvo,
    compliance_whistleblower,
    compliance_whistleblower_lksg,
    analytics,
    flow_spines,
    commodity_positions,
    position_rules,
    position_overrides,
    batch,
    agents,
    pos_notbetrieb,
    pos_gutscheine,
    pos_kassentag,
    pos_verkauf,
    pos_dsfinvk,
    pos_fiscalization,
    service_anfragen,
    neuro_prompt_packs,
    schaeden,
    etiketten,
    produktion_mischfutter,
    produktion_mahlbuchung,
    pos_payments,
    central_contracts,
    futtermittel_rohwaren,
    futtermittel_rezepte,
    futtermittel_qs,
    gs1_barcode,
    webhook_system,
    ruestliste,
    report_print,
)

# VALEO Agrarhandel — Kontrakt-Klassen, Hedging, E-Rechnung, Preiskalkulation
from app.api.v1.endpoints import (
    kontrakt_klassen,
    kontrakt_hedging,
    erechnung_import,
    price_calculation,
)

# ROHWARE-SCHEMA-001
from app.api.v1.endpoints import rohware_schema

# Integration stubs — Wave 105
from app.api.v1.endpoints import (
    webshop_integration,
    atlas_zollausfuhr,
    saatzucht,
    o2c_uat_scaffold,
)

# Wave 6-9 Process-Kernel-Endpoints (agrar-p0, supplier, wave-7, wave-9)
from app.api.v1.endpoints import (
    agrar_p0,
    supplier_portal,
    reklamation_api,
    price_hedge_api,
    silo_operations_api,
    read_model_snapshots,
    edi_api,
    ernte_kampagne_api,
    ernte_planung,
)
# Wave 2-19 Process-Kernel Read-Models + Commands
from app.api.v1.endpoints import agent_context_api, finance_read_models, process_kernel_api, process_kernel_idempotency_lists

# Wave 69 — Knowledge Core
from app.api.v1.endpoints import knowledge_api

# Lane B — Neuro State Graph + Confidence Ledger
from app.api.v1.endpoints import neuro_state_graph_api

# Finance — Anlagenbuchhaltung, Budgetierung, Liquiditätsplanung
from app.api.v1.endpoints import asset_accounting, budget_planning, liquidity_planning

# VALEO / Wave-104 extensions
from app.api.v1.endpoints import rohware_sammelabrechnung, ebilanz_elster, waagen_vorlagen

# Fachliche Vertiefung Wave 1 — Massebilanz, Zinsabrechnung, Hofliste, Artikelstamm-Erw.
from app.api.v1.endpoints import (
    massebilanz,
    zinsabrechnung,
    hofliste,
    artikel_stamm_ext,
)

# Fachliche Vertiefung Wave 2 — Kontraktmengenzeitraum, Zu-/Abschläge, Rezepturgruppen
from app.api.v1.endpoints import (
    kontrakt_mengenzeitraum,
    produktion_rezepturgruppen,
)

# Fachliche Vertiefung Wave 3 — Kundenbanken, PIV, Stoffstrom, Skonto-Auszifferung
from app.api.v1.endpoints import (
    kundenbanken,
    inventur_piv,
    artikel_stoffstrom,
    op_skonto_auszifferung,
)

# Fachliche Vertiefung Wave 4 — Rabattgruppen/klassen, Hausbankenstamm, Bestandteile, Frachttabellen
from app.api.v1.endpoints import (
    preis_rabattgruppen,
    hausbankenstamm,
    artikel_bestandteile,
    logistik_frachttabellen,
    logistik_frachtbriefe,
)

# Fachliche Vertiefung Wave 5 — Vermehrungsvertrag, Vertreterstamm, Geschäftsjahre, Periodische Buchungen
from app.api.v1.endpoints import (
    vermehrungsvertrag,
    vertreterstamm,
    fibu_geschaeftsjahre,
)

# Fachliche Vertiefung Wave 6 — Mengeneinheiten, Zahlungsmeldungen (Artikelverpackung: Gebinde-Mengeneinheiten)
from app.api.v1.endpoints import (
    artikel_mengeneinheiten,
    fibu_zahlungsmeldungen,
)

# Fachliche Vertiefung Wave 7 — Daueraufträge, Individualpreise, Stücklisten
from app.api.v1.endpoints import (
    dauerauftraege,
    individualpreise,
    stuecklisten,
)

# Fachliche Vertiefung Wave 8 — Rohwarengruppen, Qualitäten, Zu-/Abschlag-Staffeln
from app.api.v1.endpoints import rohwarengruppen

# Fachliche Vertiefung Wave 9 — Betriebsstätten, Individuelle Artikelnummern, Versandprofile
from app.api.v1.endpoints import (
    betriebsstaetten,
    individuelle_artikelnummern,
    versandprofile,
    mailkonto,
)

# Fachliche Vertiefung Wave 10 — Warengruppen, Erlöskennziffern, Zahlungsbedingungen
from app.api.v1.endpoints import (
    warengruppen,
    funktionale_gruppen,
    artikel_kennungen,
    artikel_pflichtdokumente,
    artikel_rollen,
    artikel_vorlagen,
    katalog_quellen,
    katalog_dateiquellen,
    katalog_abgleich,
    katalog_lieferantenpreise,
    agrar_sorten_referenz,
    psm_fristen,
    psm_stamm,
    psm_sachkunde,
    saatgut_aufzeichnungen,
    saatgut_lizenzabrechnung,
    erloeskennziffern,
    zahlungsbedingungen,
)

# Fachliche Vertiefung Wave 11 — Partiestamm, Forderungsgruppen, Periodische Buchungen
from app.api.v1.endpoints import (
    partiestamm,
    forderungsgruppen,
    periodische_buchungen,
)

# Fachliche Vertiefung Wave 12 — Zu-/Abschlaggruppen/-klassen, Vertreterprovisionen
from app.api.v1.endpoints import (
    zu_abschlaggruppen,
    vertreterprovisionen,
)

# Fachliche Vertiefung Wave 13 — Zahlungsformulare, Zinsgruppen, Leergutarten
from app.api.v1.endpoints import fibu_stammdaten

# Previously unreachable endpoints — now registered
from app.api.v1.endpoints import (
    ki_usability,
    pos_payments_promotions,
    system_metrics,
    websocket,
)

# Kostenrechnung — KOSTEN-001
from app.api.v1.endpoints import kostenrechnung

# Import domain routers
from app.domains.agrar.api import biostimulanzien, duenger, psm, psm_proplanta, saatgut
from app.domains.inventory.api import router as inventory_domain_router
from app.documents.router import router as documents_router
from app.reports.router import router as reports_router
from app.verkauf.router import router as verkauf_router

class _Sammelrouter(APIRouter):
    """APIRouter, der Standard-Lifespans der Unterrouter nicht verkettet.

    FastAPI verschachtelt je ``include_router`` den Lifespan um eine Ebene (``merged_lifespan``). Bei ueber 450
    Unterroutern sprengte das am 20.10.2026 beim Start unter uvicorn den Python-Stack (RecursionError, E2E rot).
    Ein Standard-Lifespan fuehrt nur on_startup/on_shutdown des Unterrouters aus, und die hat ``include_router``
    bereits in diesen Router uebernommen; verkettet liefen sie doppelt. Eigene Lifespans werden weiter verkettet.
    """

    def include_router(self, router: APIRouter, *args, **kwargs) -> None:  # type: ignore[override]
        from fastapi.routing import _DefaultLifespan

        vorher = self.lifespan_context
        super().include_router(router, *args, **kwargs)
        if isinstance(router.lifespan_context, _DefaultLifespan):
            self.lifespan_context = vorher


# Create main API router — auth enforced globally; exempt paths handled in require_bearer_token
api_router = _Sammelrouter(dependencies=[Depends(require_bearer_token)])

# WebSocket routes manage their own auth; excluded from the global auth dependency
ws_router = APIRouter()


@api_router.get("/status", tags=["meta"])
async def api_status():
    """Lightweight status endpoint for authenticated clients."""
    return {"status": "ok"}

# Include domain routers
api_router.include_router(
    batch.router,
    tags=["batch"],
)

api_router.include_router(
    agents.router,
    prefix="/agents",
    tags=["neuroassist", "agents"],
)

api_router.include_router(
    neuro_prompt_packs.router,
)

api_router.include_router(
    neuro_state_graph_api.router,
    prefix="/neuro",
    tags=["neuro-state-graph", "confidence-ledger"],
)

api_router.include_router(
    channel_work_surfaces.router,
)

api_router.include_router(
    health.router,
    prefix="/health",
    tags=["health"]
)

api_router.include_router(
    modules.router,
    prefix="/meta",
    tags=["modules", "meta"]
)

api_router.include_router(
    admin_monitoring.router,
    prefix="/admin/monitoring",
    tags=["admin", "monitoring"]
)

from app.api.v1.endpoints import admin_rollen_kommandos  # noqa: E402
api_router.include_router(admin_rollen_kommandos.router)
api_router.include_router(
    admin_core.router,
    prefix="/admin",
    tags=["admin"]
)

api_router.include_router(
    data_quality.router,
    prefix="/admin",
    tags=["admin", "data-quality"]
)

api_router.include_router(
    admin_pos.router,
    prefix="/admin",
    tags=["admin", "pos", "tse", "dsfinvk"]
)

api_router.include_router(
    admin_devices.router,
    prefix="/admin",
    tags=["admin", "settings", "devices", "output"]
)

api_router.include_router(
    admin_mobile.router,
    prefix="/admin/mobile",
    tags=["admin", "settings", "mobile", "routing", "connectors"]
)

from app.api.v1.endpoints import admin_reporting_kommandos  # noqa: E402
api_router.include_router(admin_reporting_kommandos.router)
api_router.include_router(
    admin_reporting.router,
    prefix="/admin",
    tags=["admin", "settings", "reporting"]
)

api_router.include_router(admin_suite.router)
api_router.include_router(mandant_firmenangaben.router)  # Firmenangaben (XRechnung, Futtermitteletikett PM-13)
api_router.include_router(admin_suite_parity.router)
api_router.include_router(einkauf_compat_writes.router)

api_router.include_router(
    config_service.router,
    prefix="/config",
    tags=["config", "connectors", "reporting-units", "schedules"]
)

api_router.include_router(
    job_runner.router,
    prefix="/jobs",
    tags=["jobs", "scheduler", "artifacts"]
)

api_router.include_router(
    tenants.router,
    prefix="/tenants",
    tags=["tenants"]
)

api_router.include_router(
    users.router,
    prefix="/users",
    tags=["users"]
)

api_router.include_router(
    customers.router,
    prefix="/crm/customers",
    tags=["crm", "customers"]
)

api_router.include_router(
    crm_reports.router,
    tags=["crm", "reports"]
)

from app.api.v1.endpoints import sales_order_commands  # noqa: E402

api_router.include_router(sales_order_commands.router, prefix="/sales/orders", tags=["sales", "orders"])

api_router.include_router(
    sales_blanket_orders.router,
    prefix="/sales/blanket-orders",
    tags=["sales", "blanket-orders"]
)

api_router.include_router(
    credit_management.router,
    prefix="/sales/credit-management",
    tags=["sales", "credit-management"]
)


# Angebote: DocFlow einziger Belegspeicher (BELEG-052, 09.11.2026); /sales/offers und /sales/quotations entfallen.
from app.api.v1.endpoints import beleg_import  # noqa: E402
api_router.include_router(beleg_import.router)

from .endpoints import branches, pricing, price_lists, sales_credit_notes, sales_reports
from .endpoints import scan as scan_module

api_router.include_router(
    branches.router,
    tags=["admin", "branches"]
)

api_router.include_router(
    pricing.router,
    tags=["pricing"]
)

# Preise-Alias: selber Router, zweiter Prefix für Frontend-Konvention /preise/*
api_router.include_router(
    pricing.router,
    prefix="/preise",
    tags=["pricing"],
    include_in_schema=False,
)

# Mobile-Scan / Barcode
api_router.include_router(scan_module.router)

api_router.include_router(
    price_lists.router,
    tags=["sales", "pricing", "price-lists"]
)

api_router.include_router(
    sales_credit_notes.router,
    tags=["sales", "returns"]
)
# Gutschrift-Buchungsvorschlaege (Agent schlaegt vor, Mensch gibt frei); die Gutschrift selbst liegt in DocFlow.
from app.api.v1.endpoints import gutschrift_vorschlaege  # noqa: E402
api_router.include_router(gutschrift_vorschlaege.router)
# Agentenautonomie (ADR-086): Politikfreigabe, Delegation, Qualitaetsmodell, Entscheidungsprotokoll.
from app.api.v1.endpoints import agent_autonomie  # noqa: E402
api_router.include_router(agent_autonomie.router)

api_router.include_router(
    sales_reports.router,
    tags=["sales", "reports", "dashboard"]
)

api_router.include_router(
    docflow.router,
    prefix="/docflow",
    tags=["docflow"]
)

# FSX-MENGENMODELL: positionsbezogene Mengenzuordnung (K5).
from app.api.v1.endpoints import document_allocations  # noqa: E402

api_router.include_router(
    document_allocations.router,
    prefix="/docflow",
    tags=["docflow", "allocations"]
)

# Rechnungsposition als eigenes Objekt: Ziel der Mengenzuordnung.


api_router.include_router(
    leads.router,
    prefix="/crm/leads",
    tags=["crm", "leads"]
)

api_router.include_router(
    contacts.router,
    prefix="/crm/contacts",
    tags=["crm", "contacts"]
)

api_router.include_router(
    activities.router,
    prefix="/crm/activities",
    tags=["crm", "activities"]
)

api_router.include_router(
    farm_profiles.router,
    prefix="/crm/farm-profiles",
    tags=["crm", "farm-profiles"]
)

api_router.include_router(
    opportunities.router,
    prefix="/crm/opportunities",
    tags=["crm", "opportunities"]
)

api_router.include_router(
    cases.router,
    prefix="/crm/cases",
    tags=["crm", "cases"]
)

api_router.include_router(
    crm_360.router,
    prefix="/crm/customers",
    tags=["crm", "customers", "360"]
)

api_router.include_router(
    crm_account_hierarchy.router,
    prefix="/crm/accounts",
    tags=["crm", "accounts"]
)

api_router.include_router(
    accounts.router,
    prefix="/accounts",
    tags=["finance", "accounts"]
)

api_router.include_router(
    journal_entries.router,
    prefix="/journal-entries",
    tags=["finance", "journal-entries"]
)


api_router.include_router(
    audit.router,
    prefix="/audit",
    tags=["audit", "compliance", "gobd"]
)

api_router.include_router(
    export_service.router,
    prefix="/export",
    tags=["export"]
)

api_router.include_router(
    accounting_periods.router,
    prefix="/finance/periods",
    tags=["finance", "periods", "gobd"]
)

api_router.include_router(
    payment_matching.router,
    prefix="/finance/payments",
    tags=["finance", "payments", "matching", "ar"]
)

api_router.include_router(
    ap_invoices.router,
    prefix="/finance",
    tags=["finance", "ap", "invoices"]
)

api_router.include_router(
    credit_debit_memos.router,
    tags=["procurement", "ap", "memos"]
)

api_router.include_router(
    debtors.router,
    prefix="/finance",
    tags=["finance", "debtors"]
)

api_router.include_router(
    creditors.router,
    prefix="/finance",
    tags=["finance", "creditors"]
)

api_router.include_router(
    open_items.router,
    prefix="/finance",
    tags=["finance", "open-items"]
)

api_router.include_router(
    bank_statement_import.router,
    prefix="/finance",
    tags=["finance", "bank-statements"]
)

api_router.include_router(
    bank_reconciliation.router,
    prefix="/finance",
    tags=["finance", "bank-reconciliation"]
)

api_router.include_router(
    bank_accounts.router,
    prefix="/finance",
    tags=["finance", "bank-accounts"]
)

api_router.include_router(
    direct_debits.router,
    prefix="/finance",
    tags=["finance", "direct-debits"]
)

api_router.include_router(
    tax_keys.router,
    prefix="/finance",
    tags=["finance", "tax"]
)

api_router.include_router(
    subsidiary_ledger_reconciliation.router,
    prefix="/finance",
    tags=["finance", "reconciliation"]
)

api_router.include_router(
    financial_reports.router,
    prefix="/finance",
    tags=["finance", "reports"]
)

api_router.include_router(
    bulk_journal_import.router,
    prefix="/finance",
    tags=["finance", "import"]
)

api_router.include_router(
    exchange_rates.router,
    prefix="/finance",
    tags=["finance", "currency"]
)
# Standardwaehrung und amtliche Kurse (BMF-Umsatzsteuer-Umrechnungskurse, EZB-Referenzkurse).
api_router.include_router(waehrung.router, prefix="/finance")
# USt-IdNr.-Pruefprotokoll und Wiederholungen (VIES, Steuer-Wave B).
api_router.include_router(ust_id_pruefung.router, prefix="/finance")
# Gelangens- und Ausfuhrnachweise je Beleg (Steuer-Wave C2).
api_router.include_router(steuernachweise.router, prefix="/finance")
# Zuordnung Steuerkategorie -> Konten/UStVA/DATEV mit Freigabe (Steuer-Wave D1).
api_router.include_router(steuerzuordnungen.router, prefix="/finance")
api_router.include_router(kontenplan_vorlagen.router, prefix="/finance")
api_router.include_router(berichtsschemata.router, prefix="/finance")

api_router.include_router(
    booking_templates.router,
    prefix="/finance",
    tags=["finance", "templates"]
)

api_router.include_router(
    dunning.router,
    prefix="/finance",
    tags=["finance", "dunning"]
)

api_router.include_router(
    ap_approval_workflow.router,
    prefix="/finance",
    tags=["finance", "ap", "approval"]
)

api_router.include_router(
    payment_runs.router,
    prefix="/finance",
    tags=["finance", "ap", "sepa"]
)
# ADR-FIN-CASH-001 GT-01 bis GT-04: Geldtransit Kasse/Bank (Prefix /finance/geldtransit im Router)
api_router.include_router(finance_geldtransit.router)

api_router.include_router(
    auto_matching.router,
    prefix="/finance",
    tags=["finance", "bank", "matching"]
)

api_router.include_router(
    vat_return_export.router,
    prefix="/finance",
    tags=["finance", "tax", "vat"]
)
api_router.include_router(zusammenfassende_meldung.router)
api_router.include_router(partner_bankverbindungen.router)
api_router.include_router(we_re_verpflichtungen.router)
api_router.include_router(rohertrag_vorgaenge.router)

api_router.include_router(
    closing_checklists.router,
    prefix="/finance",
    tags=["finance", "closing"]
)

api_router.include_router(
    accruals_provisions.router,
    prefix="/finance",
    tags=["finance", "closing", "accruals"]
)

api_router.include_router(
    chart_of_accounts.router,
    prefix="/finance",
    tags=["finance", "kontenplan", "chart-of-accounts"]
)

api_router.include_router(
    finance_actions.router,
    prefix="/finance",
    tags=["finance", "actions"]
)

# Finance — Anlagenbuchhaltung
api_router.include_router(
    asset_accounting.router,
    tags=["finance", "asset-accounting"],
)

# Finance — Budgetierung / Forecast
api_router.include_router(
    budget_planning.router,
    tags=["finance", "budget-planning"],
)

# Finance — Liquiditätsplanung
api_router.include_router(
    liquidity_planning.router,
    tags=["finance", "liquidity"],
)

api_router.include_router(
    lohn_connector.router,
    prefix="/finance",
    tags=["finance", "lohn", "connectors"]
)
api_router.include_router(
    quadriga_connector.router,
    prefix="/finance",
    tags=["finance", "quadriga", "connectors"]
)
api_router.include_router(
    asset_ledger_connector.router,
    prefix="/finance",
    tags=["finance", "asset-ledger", "connectors"]
)
api_router.include_router(
    fibu_connectors.router,
    prefix="/finance",
    tags=["finance", "fibu-connectors"]
)
api_router.include_router(
    iban_lookup.router,
    prefix="/finance",
    tags=["finance", "iban", "validation"]
)

api_router.include_router(
    articles.router,
    prefix="/articles",
    tags=["inventory", "articles"]
)
api_router.include_router(
    standardartikel.router,
    prefix="/stammdaten/standardartikel",
    tags=["inventory", "einrichtung"]
)
api_router.include_router(
    margenkontrolle.router,
    prefix="/margenkontrolle",
    tags=["inventory", "margenkontrolle"]
)
api_router.include_router(
    saatgutberatung.router,
    prefix="/saatgutberatung",
    tags=["agrar", "saatgutberatung"]
)
api_router.include_router(
    branchenprofil.router,
    prefix="/stammdaten/branchenprofil",
    tags=["inventory", "einrichtung"]
)

api_router.include_router(
    warehouses.router,
    prefix="/warehouses",
    tags=["inventory", "warehouses"]
)

api_router.include_router(
    inventory_domain_router,
    prefix="/inventory",
    tags=["inventory"]
)

api_router.include_router(
    policies.router,
    prefix="/mcp",
    tags=["mcp", "policies"]
)

api_router.include_router(
    gap.router,
    tags=["gap", "prospecting"]
)

api_router.include_router(
    geo.router,
    tags=["geo", "prospecting"]
)

from app.api.v1.endpoints import milchvieh_crosssell  # noqa: E402

api_router.include_router(
    milchvieh_crosssell.router,
    tags=["agrar", "crosssell"]
)

from app.api.v1.endpoints import crm_lead_gen  # noqa: E402

api_router.include_router(
    crm_lead_gen.router,
    tags=["crm", "prospecting"]
)

from app.api.v1.endpoints import crm_kunden_map  # noqa: E402

api_router.include_router(
    crm_kunden_map.router,
    tags=["crm", "map"]
)

from app.api.v1.endpoints import crm_kontakte  # noqa: E402

api_router.include_router(
    crm_kontakte.router,
    tags=["crm", "kontakte"]
)

from app.api.v1.endpoints import whatsapp_intake  # noqa: E402

api_router.include_router(
    whatsapp_intake.router,
    tags=["crm", "bestell-inbox"]
)

from app.api.v1.endpoints import crm_partner_suche  # noqa: E402

api_router.include_router(
    crm_partner_suche.router,
    tags=["crm", "partner"]
)

from app.api.v1.endpoints import crm_partner_klaerfaelle  # noqa: E402  # Klaerliste der Partnerzuordnung

api_router.include_router(crm_partner_klaerfaelle.router)

from app.api.v1.endpoints import tapi  # noqa: E402

api_router.include_router(
    tapi.router,
    tags=["crm", "tapi"]
)

from app.api.v1.endpoints import bedarfsdeckung  # noqa: E402

api_router.include_router(
    bedarfsdeckung.router,
    tags=["crm", "bedarfsdeckung"]
)

from app.api.v1.endpoints import crm_kim  # noqa: E402

api_router.include_router(
    crm_kim.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_gifts  # noqa: E402

api_router.include_router(
    crm_gifts.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_contacts_ext  # noqa: E402

api_router.include_router(
    crm_contacts_ext.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_auto_capture  # noqa: E402

api_router.include_router(
    crm_auto_capture.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_capture_inbox  # noqa: E402

api_router.include_router(
    crm_capture_inbox.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_mail_capture  # noqa: E402

api_router.include_router(
    crm_mail_capture.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import crm_call_transcript  # noqa: E402

api_router.include_router(
    crm_call_transcript.router,
    tags=["crm", "kim", "360"]
)

from app.api.v1.endpoints import supply_chain  # noqa: E402

api_router.include_router(
    supply_chain.router,
    tags=["supply-chain", "agrar", "lager"]
)

api_router.include_router(
    agri_qs_workflow.router,
)

from app.api.v1.endpoints import procurement_match  # noqa: E402

api_router.include_router(
    procurement_match.router,
    tags=["procurement", "einkauf"]
)

from app.api.v1.endpoints import crm_duplicates  # noqa: E402

api_router.include_router(
    crm_duplicates.router,
    tags=["crm", "dubletten"]
)

from app.api.v1.endpoints import crm_ownership  # noqa: E402

api_router.include_router(
    crm_ownership.router,
    tags=["crm", "ownership"]
)

from app.api.v1.endpoints import kontrolle  # noqa: E402

api_router.include_router(
    kontrolle.router,
    prefix="/kontrolle",
    tags=["kontrolle"]
)

from app.api.v1.endpoints import approvals  # noqa: E402

api_router.include_router(
    approvals.router,
    prefix="/approvals",
    tags=["approvals"]
)

from app.api.v1.endpoints import belege  # noqa: E402

api_router.include_router(
    belege.router,
    prefix="/belege",
    tags=["belege"]
)

# Beleg versenden (PDF per E-Mail, BELEG-052 Stufe 2b); eigener Router, Pfad /belege/{art}/{id}/actions/versenden
from app.api.v1.endpoints import beleg_versand  # noqa: E402

api_router.include_router(beleg_versand.router)

# E-Rechnung des Belegs (XRechnung aus DocFlow, GoBD-Archiv; BELEG-052 Phase 2)
from app.api.v1.endpoints import beleg_erechnung  # noqa: E402

api_router.include_router(beleg_erechnung.router)

from app.api.v1.endpoints import docflow_evidence  # noqa: E402

api_router.include_router(
    docflow_evidence.router,
    tags=["docflow", "dms", "gobd"]
)

from app.api.v1.endpoints import docflow_artifact  # noqa: E402

api_router.include_router(
    docflow_artifact.router,
    tags=["docflow", "dms", "gobd"]
)

from app.api.v1.endpoints import docflow_followup  # noqa: E402

api_router.include_router(
    docflow_followup.router,
    tags=["docflow", "dms", "gobd"]
)

from app.api.v1.endpoints import docflow_return  # noqa: E402

api_router.include_router(docflow_return.router)
api_router.include_router(docflow_return.command_router)  # Maskenaktionen (MASK-COMMANDS-ROLLOUT)

from app.api.v1.endpoints import document_control  # noqa: E402

api_router.include_router(document_control.router)

from app.api.v1.endpoints import production_control  # noqa: E402

api_router.include_router(production_control.router)

from app.api.v1.endpoints import inventory_auxiliary  # noqa: E402

api_router.include_router(inventory_auxiliary.router)

from app.api.v1.endpoints import billing_batch  # noqa: E402

api_router.include_router(billing_batch.router)

from app.api.v1.endpoints import foreign_goods_worklist  # noqa: E402

api_router.include_router(foreign_goods_worklist.router)

from app.api.v1.endpoints import query_center  # noqa: E402

api_router.include_router(query_center.router)

from app.api.v1.endpoints import mail_workspace  # noqa: E402

api_router.include_router(mail_workspace.router)

from app.workspace.agrar_chain_router import router as workspace_agrar_chain_router  # noqa: E402

api_router.include_router(workspace_agrar_chain_router)

from app.api.v1.endpoints import tank_adapter  # noqa: E402

api_router.include_router(tank_adapter.router)

from app.api.v1.endpoints import l3_report_catalog  # noqa: E402

api_router.include_router(l3_report_catalog.router)

from app.api.v1.endpoints import recent_documents  # noqa: E402

api_router.include_router(recent_documents.router)

from app.api.v1.endpoints import legacy_interface_adapters  # noqa: E402

api_router.include_router(legacy_interface_adapters.router)

from app.api.v1.endpoints import docflow_gobd  # noqa: E402

api_router.include_router(
    docflow_gobd.router,
    tags=["docflow", "dms", "gobd"]
)

from app.api.v1.endpoints import o2c_chain  # noqa: E402

api_router.include_router(
    o2c_chain.router,
    tags=["sales", "o2c"]
)

from app.api.v1.endpoints import sales_match  # noqa: E402

api_router.include_router(
    sales_match.router,
    tags=["sales", "o2c"]
)

from app.api.v1.endpoints import sales_credit  # noqa: E402

api_router.include_router(
    sales_credit.router,
    tags=["sales", "o2c", "credit"]
)


from app.api.v1.endpoints import finance_op  # noqa: E402

api_router.include_router(
    finance_op.router,
    tags=["finance", "fibu", "op"]
)

from app.api.v1.endpoints import finance_dunning  # noqa: E402

api_router.include_router(
    finance_dunning.router,
    tags=["finance", "fibu", "mahnwesen"]
)

from app.api.v1.endpoints import finance_clearing  # noqa: E402

api_router.include_router(
    finance_clearing.router,
    tags=["finance", "fibu", "op"]
)

from app.api.v1.endpoints import finance_period  # noqa: E402

api_router.include_router(
    finance_period.router,
    tags=["finance", "fibu", "abschluss"]
)

from app.api.v1.endpoints import finance_datev  # noqa: E402

api_router.include_router(
    finance_datev.router,
    tags=["finance", "fibu", "datev"]
)

from app.api.v1.endpoints import contract_fulfillment  # noqa: E402

api_router.include_router(
    contract_fulfillment.router,
    tags=["contracts", "kontrakte", "agrar"]
)

from app.api.v1.endpoints import contract_fixing  # noqa: E402

api_router.include_router(
    contract_fixing.router,
    tags=["contracts", "kontrakte", "agrar"]
)

from app.api.v1.endpoints import contract_engagement  # noqa: E402

api_router.include_router(
    contract_engagement.router,
    tags=["contracts", "kontrakte", "agrar"]
)

from app.api.v1.endpoints import contract_settlement  # noqa: E402

api_router.include_router(
    contract_settlement.router,
    tags=["contracts", "kontrakte", "agrar"]
)

# Kontrakt-Vorgang: Lese- und Kommandowege der Maskenfamilien kontrakt / kontrakt-liste (08.11.2026)
from app.api.v1.endpoints import kontrakt_vorgang  # noqa: E402

api_router.include_router(kontrakt_vorgang.router)

from app.api.v1.endpoints import kaeufergruppe as kaeufergruppe_ep  # noqa: E402

api_router.include_router(
    kaeufergruppe_ep.router,
    tags=["crm", "kaeufergruppe"]
)

api_router.include_router(
    prospecting.router,
    tags=["prospecting", "leads"]
)

api_router.include_router(
    verkauf_router,
    prefix="/verkauf",
    tags=["verkauf", "kundenstamm"]
)

# Documents and Reports routers
api_router.include_router(
    documents_router,
    tags=["documents", "sales"]
)

api_router.include_router(
    reports_router,
    tags=["reports", "analytics", "dashboard"]
)

api_router.include_router(
    analytics.router,
    tags=["analytics", "dashboard"]
)

api_router.include_router(
    flow_spines.router,
)

# Agrar domain routers
api_router.include_router(
    duenger.router,
    prefix="/agrar/duenger",
    tags=["agrar", "duenger"],
)
api_router.include_router(
    saatgut.router,
    prefix="/agrar/saatgut",
    tags=["agrar", "saatgut"],
)
api_router.include_router(
    biostimulanzien.router,
    prefix="/agrar/biostimulanzien",
    tags=["agrar", "biostimulanzien"],
)
api_router.include_router(
    psm.router,
    prefix="/agrar/psm",
    tags=["agrar", "psm"]
)

api_router.include_router(
    psm_proplanta.router,
    prefix="/agrar/psm/proplanta",
    tags=["agrar", "psm", "proplanta", "integration"]
)

api_router.include_router(
    agrar_contracts.router,
    prefix="/agrar/contracts",
    tags=["agrar", "contracts"]
)

api_router.include_router(
    agrar_varieties.router,
    prefix="/agrar/varieties",
    tags=["agrar", "varieties", "sorten"]
)

api_router.include_router(
    silo.router,
    prefix="/silo",
    tags=["agrar", "silo"]
)

api_router.include_router(
    agrar_settlements.router,
    prefix="/agrar/settlements",
    tags=["agrar", "settlements", "self-billing"]
)

api_router.include_router(
    agrar_drying_rules.router,
    prefix="/agrar/settlements",
    tags=["agrar", "settlements", "drying-rules"]
)

api_router.include_router(
    harvest_acceptance.router,
    prefix="/agrar/harvest-acceptance",
    tags=["agrar", "harvest", "acceptance", "ernte-annahme"]
)

api_router.include_router(
    quality_protocols.router,
    prefix="/agrar/quality-protocols",
    tags=["agrar", "quality", "protocols", "labor"]
)

api_router.include_router(
    daily_prices.router,
    prefix="/agrar/daily-prices",
    tags=["agrar", "pricing", "daily-prices"]
)

api_router.include_router(
    nawaro.router,
    prefix="/agrar/nawaro",
    tags=["agrar", "nawaro"]
)

api_router.include_router(
    nawaro_raps.router,
    prefix="/agrar/nawaro",
    tags=["agrar", "nawaro", "raps"]
)
from app.api.v1.endpoints import nawaro_ernte  # noqa: E402
api_router.include_router(nawaro_ernte.router)  # KS-22 NaWaRo-Lieferungen, Uebersicht, Drucke

# Kundenportal: Zuordnung Anmeldung -> Kundenkonto (TENANT-DOC-001)
from app.api.v1.endpoints import portal_kundenzugaenge  # noqa: E402
api_router.include_router(portal_kundenzugaenge.router)
from app.api.v1.endpoints import portal_handelspartner  # noqa: E402
api_router.include_router(portal_handelspartner.router)

# Kundenportal
api_router.include_router(
    portal_shop.router,
    prefix="/portal",
    tags=["portal", "shop", "customer"]
)

api_router.include_router(
    portal_feldbuch.router,
    prefix="/portal",
    tags=["portal", "feldbuch"]
)

# Agrar Feldbuch (ERP-intern)
api_router.include_router(
    agrar_feldbuch.router,
    prefix="/agrar",
    tags=["agrar", "feldbuch"]
)

# Agrar Wetter (BrightSky + Open-Meteo Proxy)
api_router.include_router(
    agrar_wetter.router,
    prefix="/agrar",
    tags=["agrar", "wetter"]
)

# Agrar Maschinenpark
api_router.include_router(
    agrar_maschinen.router,
    prefix="/agrar",
    tags=["agrar", "maschinen"]
)

# Rationsoptimierung (Proxy zu Microservice)
api_router.include_router(
    rations_optimization.router,
    prefix="/agrar/rations-optimization",
    tags=["agrar", "futtermittel", "rations-optimization"]
)
api_router.include_router(
    feeding_measures.router,
    prefix="/agrar/rations-optimization",
    tags=[
        "agrar",
        "futtermittel",
        "rations-optimization",
        "agrar",
        "rations-optimization",
    ],
)

# Grundfutter-Laboranalysen (LUFA / VDLUFA-Import)
api_router.include_router(
    grundfutter_analysen.router,
    prefix="/agrar",
    tags=["agrar", "futtermittel", "grundfutter-analysen"]
)

# Rationsoptimierung – DSGVO-Zugangsverwaltung
api_router.include_router(
    rations_zugang.router,
    prefix="/agrar/rations",
    tags=["agrar", "futtermittel", "rations-zugang"]
)

# ── L3-Connect Gap Closure Routers ──────────────────────────────

api_router.include_router(
    inventory_counts.router,
    prefix="/inventory/counts",
    tags=["inventory", "counts"]
)

api_router.include_router(
    inventory_operations.router,
    prefix="/lager",
    tags=["lager", "inventory"]
)

api_router.include_router(
    weighing_tickets.router,
    prefix="/weighing-tickets",
    tags=["logistics", "weighing"]
)

api_router.include_router(
    warehouse_transfers.router,
    prefix="/warehouses/transfers",
    tags=["inventory", "warehouses", "transfers"]
)

api_router.include_router(
    warehouse_wms.router,
    prefix="/lager/wms",
    tags=["lager", "wms", "inventory"]
)

api_router.include_router(
    agri_silo_material_flow.router,
    prefix="/lager/wms/agri",
    tags=["lager", "wms", "agri", "inventory", "silo", "materialfluss"],
)

api_router.include_router(
    agri_lot_link_booking.router,
    prefix="/lager/wms/agri",
    tags=["lager", "wms", "agri", "inventory", "silo", "lot-link"],
)

api_router.include_router(
    agri_plc_stub.router,
    prefix="/lager/wms/agri",
    tags=["lager", "wms", "agri", "plc", "opc-ua", "iot"],
)

api_router.include_router(
    preparation_lists.router,
    prefix="/preparation-lists",
    tags=["inventory", "logistics"]
)

api_router.include_router(
    pick_lists.router,
    prefix="/pick-lists",
    tags=["logistics", "picking"]
)

api_router.include_router(
    gs1_parser.router,
    prefix="/gs1",
    tags=["utility", "barcode"]
)

api_router.include_router(
    nve.router,
    prefix="/nve",
    tags=["logistics", "shipping"]
)

api_router.include_router(
    webhooks.router,
    prefix="/webhooks",
    tags=["system", "integrations"]
)

api_router.include_router(
    article_extensions.router,
    prefix="/articles",
    tags=["inventory", "articles"]
)

api_router.include_router(
    nutrient_compositions.router,
    prefix="/nutrient-compositions",
    tags=["nutrient-compositions", "duengemittel", "composition"]
)

api_router.include_router(
    customer_extensions.router,
    prefix="/crm/customers",
    tags=["crm", "customers"]
)

api_router.include_router(
    business_partners.router,
    prefix="/crm/business-partners",
    tags=["crm", "business-partners"]
)

from app.api.v1.endpoints import number_ranges_kommandos  # noqa: E402
api_router.include_router(number_ranges_kommandos.router)
api_router.include_router(
    number_ranges.router,
    prefix="/admin/number-ranges",
    tags=["admin", "number-ranges"]
)

api_router.include_router(
    messages.router,
    prefix="/messages",
    tags=["communication", "internal"]
)

api_router.include_router(
    dms_images.router,
    prefix="/dms",
    tags=["documents", "dms"]
)

api_router.include_router(
    dms_inbox.router,
    prefix="/dms",
    tags=["dms"]
)

api_router.include_router(
    admin_dms.router,
    tags=["admin", "dms"]
)

api_router.include_router(
    sales_shipping_ext.router,
    prefix="/sales-shipping",
    tags=["sales", "shipping"]
)

api_router.include_router(
    master_data.router,
    prefix="/master-data",
    tags=["system", "master-data"]
)

# Charges API
api_router.include_router(
    charges.router
)

api_router.include_router(
    banken.router
)

# Compliance API
api_router.include_router(
    compliance.router
)

# GoBD Archiv, E-Rechnung, Audit-Package (Z1/Z2/Z3)
api_router.include_router(
    gobd_archiv.router
)

# Commodity Position Matrix (rules/overrides before positions for route precedence)
api_router.include_router(position_rules.router)
api_router.include_router(position_overrides.router)
api_router.include_router(commodity_positions.router)

# Kasse: Barverkauf (ADR kasse-neuaufbau-20261221)
api_router.include_router(pos_kassentag.router)
api_router.include_router(pos_verkauf.router)

# Kasse: Notbetrieb ohne Netz und Klaerliste (K5; ersetzt POST /pos/checkout)
api_router.include_router(pos_notbetrieb.router)

# Kasse: Gutscheine verkaufen und pruefen; eingeloest wird beim Bezahlen (K6a)
api_router.include_router(pos_gutscheine.router)

# POS DSFinV-K Export (KassenSichV)
api_router.include_router(
    pos_dsfinvk.router,
    prefix="/pos",
    tags=["pos", "dsfinvk"],
)

api_router.include_router(pos_fiscalization.router)

# Dokumente API
api_router.include_router(
    dokumente.router
)

# Verträge API
api_router.include_router(
    vertraege.router
)

# Waage API
api_router.include_router(
    waage.router
)

# Zertifikate API
api_router.include_router(
    zertifikate.router
)

# Förderung API
api_router.include_router(
    foerderung.router
)

# CRM Campaigns API — router prefix is already /crm/campaigns, no extra prefix needed
api_router.include_router(
    crm_campaigns.router,
)

# Labor API (kanonisch /labor; Alias /qualitaet fuer Frontend-Hooks)
api_router.include_router(
    labor.router,
    prefix="/labor",
    tags=["Labor"],
)
api_router.include_router(
    labor.router,
    prefix="/qualitaet",
    tags=["Labor", "Qualitaet"],
)

# Fuhrpark API
api_router.include_router(
    fuhrpark.router
)

# Strecke – Speditionen/Frachttarife API
api_router.include_router(
    strecke_speditionen.router
)
from app.api.v1.endpoints import strecke_geschaefte  # noqa: E402
api_router.include_router(strecke_geschaefte.router)  # KS-14/KS-17 Streckenakte und Margenueberwachung


# Produktion – Mischfutter
api_router.include_router(
    produktion_mischfutter.router
)
api_router.include_router(produktion_mahlbuchung.router)  # PM-08 Mahlbuchung

# Tours API
api_router.include_router(
    tours.router
)

# Logistik – Tourenplanung-Engine + Track&Trace + ePOD + Statistik
from app.api.v1.endpoints import logistics_tour_aendern, logistics_tours, logistics_freight, logistik_frachtabrechnung  # noqa: E402

api_router.include_router(
    logistics_tour_aendern.router,
    tags=["logistik", "tourenplanung"],
)
api_router.include_router(
    logistics_tours.router,
    tags=["logistik", "tourenplanung"],
)
api_router.include_router(
    logistics_freight.router,
    tags=["logistik", "frachtkosten"],
)
api_router.include_router(logistik_frachtabrechnung.router)  # LO-10 Sammelabrechnung/Gutschrift Spediteur

# Sustainability runtime API (BVL/Climatiq/FAOSTAT)
api_router.include_router(
    sustainability.router
)

# Compatibility API (path alignment and missing frontend endpoints)
api_router.include_router(
    compat.router
)

# Portalwege des Kundenportals (aus compat ausgelagert, PORTAL-CONTEXT-001)
from app.api.v1.endpoints import portal_kundenwege  # noqa: E402

api_router.include_router(
    portal_kundenwege.router
)

api_router.include_router(
    einkauf_lieferschein.router
)

api_router.include_router(
    einkauf_bestellvorschlag.router,
    tags=["einkauf", "bestellvorschlag", "kontrakte", "lager-konten"]
)

# Bestellvorschlag als Fachaktion (berechnen und speichern, zu Bestellung in DocFlow) - Familie bestellvorschlag
from app.api.v1.endpoints import einkauf_bestellvorschlag_kommandos  # noqa: E402

api_router.include_router(einkauf_bestellvorschlag_kommandos.router)

api_router.include_router(
    rfq.router,
    tags=["einkauf", "rfq"]
)

api_router.include_router(
    einkauf_kpis.router,
    tags=["einkauf", "kpi"]
)

api_router.include_router(
    controlling.router,
    tags=["controlling", "kpi", "dashboard"]
)

api_router.include_router(
    controlling_actions.router,
    tags=["controlling"]
)


api_router.include_router(
    feed_produktion_actions.router,
    tags=["feed-produktion"]
)

api_router.include_router(
    doc_nachweisraum_actions.router,
    tags=["nachweisraum"]
)

api_router.include_router(
    hrm_lifecycle_actions.router,
    tags=["hrm-lifecycle"]
)

api_router.include_router(
    meldewesen_lifecycle_actions.router,
    tags=["meldewesen-lifecycle"]
)

api_router.include_router(
    central_contracts.router,
    prefix="/vertraege",
    tags=["contracts", "obligations", "renewal"]
)

api_router.include_router(
    training.router,
    tags=["training", "hr", "onboarding"]
)

# Personalwege unter einem Prefix, in drei Modulen. Die festen Pfade der beiden
# herausgenommenen Faecher stehen **vor** `personal.router`: Dort gibt es heute
# keinen Platzhalter auf oberster Ebene, der sie verschlucken koennte — die
# Reihenfolge ist festgelegt, damit das auch so bleibt, wenn einer dazukommt.
# Zerlegt am 06.10.2026, siehe
# docs/quality-assurance/personal-zerlegung-20261006.md.
api_router.include_router(
    personal_bewerbungen.router,
    tags=["personal", "hr", "recruiting"]
)

api_router.include_router(
    personal_lohnabrechnung.router,
    tags=["personal", "hr", "lohn"]
)

api_router.include_router(
    personal_lohnparameter.router,
    tags=["personal", "hr", "lohn"]
)

api_router.include_router(
    dienst_ankuendigungen.router,
    tags=["personal", "hr", "lohn"]
)

api_router.include_router(
    personal.router,
    tags=["personal", "hr"]
)

api_router.include_router(
    compliance_dsgvo.router,
    tags=["compliance", "dsgvo", "erasure"]
)

api_router.include_router(
    compliance_whistleblower.router,
    tags=["compliance", "whistleblower"]
)
api_router.include_router(
    compliance_whistleblower_lksg.router,
    tags=["compliance", "lksg"]
)

# Wave 6 — Agrar-P0, Supplier-Portal, Silo-Operations, Contract-Pricing
from app.api.v1.endpoints import contract_pricing_api
api_router.include_router(agrar_p0.router)
api_router.include_router(supplier_portal.router)
api_router.include_router(silo_operations_api.router)
api_router.include_router(contract_pricing_api.router)

# Wave 7 — Reklamation, Price-Hedge, Read-Model-Snapshots
api_router.include_router(reklamation_api.router)
api_router.include_router(price_hedge_api.router)
api_router.include_router(read_model_snapshots.router)

# Wave 9 — EDI, Zertifikate, Ernte-Kampagne
api_router.include_router(edi_api.router)
api_router.include_router(ernte_kampagne_api.router)
api_router.include_router(ernte_planung.router)

# Wave 2-19 — Process-Kernel Finance Read-Models + Commands/Surfacing
api_router.include_router(finance_read_models.router)
api_router.include_router(process_kernel_api.router)
api_router.include_router(process_kernel_idempotency_lists.router)
api_router.include_router(agent_context_api.router)

# Wave 69 — Knowledge Core
api_router.include_router(knowledge_api.router, prefix="/knowledge", tags=["knowledge"])

# Service-Anfragen (Service Requests, Feedback, Case Closure)
api_router.include_router(
    service_anfragen.router,
    tags=["Service"],
)

# Supply Chain Blockchain
from app.api.v1.endpoints import supply_chain_blockchain
api_router.include_router(supply_chain_blockchain.router)

# Liquidity Planning (Liquiditätsplanung)
from app.api.v1.endpoints import liquidity
api_router.include_router(liquidity.router)

# Finance Follow-up (Mahnwesen-Export, Lastschriften)
from app.api.v1.endpoints import finance_followup
api_router.include_router(finance_followup.router)

# Audit Evidence (GoBD-konforme Belegnachweise)
from app.api.v1.endpoints import audit_evidence
api_router.include_router(audit_evidence.router)

# Reporting (Data-Products, Process-Mining)
from app.api.v1.endpoints import reporting_api
api_router.include_router(reporting_api.router)

# ── Previously unregistered routers ─────────────────────────────
from app.api.v1.endpoints import (
    agent_tool_contracts,
    background_jobs,
    benchmark_api,
    benchmark_cockpit,
    blockchain_runtime,
    command_catalog,
    collab_notes,
    e2e_chain,
    external_agent_integrations,
    idempotency_monitoring,
    import_pipeline,
    iot_telemetry,
    mask_registry,
    mask_actions,
    mask_rollout_summaries,
    mask_screen_definition,
    studio_drafts,
    finance_stammdaten,
    crm_consents,
    mask_frontend_bridges,
    operational_governance,
    planung_kalender,
    pricing_governance,
    esg_footprint,
    process_mining_api,
    process_mining_observation,
    process_sla,
    projection_consumer,
    quality_lot_binding,
    runtime_operations,
    silo_cells_readmodel,
    sla_escalation_api,
    tenant_governance,
    tenant_limits,
    terminology,
    ux_overlays,
    ux_telemetry,
    workflow_cockpit,
    workflow_runtime,
    workflow_simulation,
    workflow_template_marketplace,
)

api_router.include_router(agent_tool_contracts.router)
api_router.include_router(background_jobs.router)
api_router.include_router(benchmark_api.router)
api_router.include_router(benchmark_cockpit.router)
api_router.include_router(blockchain_runtime.router)
api_router.include_router(command_catalog.router)
api_router.include_router(collab_notes.router)
api_router.include_router(e2e_chain.router)
api_router.include_router(external_agent_integrations.router)
api_router.include_router(idempotency_monitoring.router)
api_router.include_router(import_pipeline.router)
api_router.include_router(iot_telemetry.router)
api_router.include_router(mask_registry.router)
api_router.include_router(mask_actions.router)
from app.api.v1.endpoints import stammdaten_bearbeiten  # noqa: E402  # Bearbeiten der Objektmasken
api_router.include_router(stammdaten_bearbeiten.router)
from app.api.v1.endpoints import einkauf_ab_erfassung  # noqa: E402  # Erfassung eingehender ABs
api_router.include_router(einkauf_ab_erfassung.router)
from app.api.v1.endpoints import einkauf_anfrage_kommandos  # noqa: E402  # Zeilenaktionen der Anfragen-Liste
api_router.include_router(einkauf_anfrage_kommandos.router)
from app.api.v1.endpoints import einkauf_angebot_kommandos  # noqa: E402  # Zeilenaktionen der Angebots-Liste
api_router.include_router(einkauf_angebot_kommandos.router)
from app.api.v1.endpoints import einkauf_avis_kommandos  # noqa: E402  # Zeilenaktionen der Anlieferavis-Liste
api_router.include_router(einkauf_avis_kommandos.router)
from app.api.v1.endpoints import agrar_stammdaten_kommandos  # noqa: E402  # Zeilenaktionen der Agrar-Listen
api_router.include_router(agrar_stammdaten_kommandos.router)
from app.api.v1.endpoints import finance_stammdaten_kommandos  # noqa: E402  # Zeilenaktionen der Finance-Listen
api_router.include_router(finance_stammdaten_kommandos.router)
from app.api.v1.endpoints import crm_listen_kommandos  # noqa: E402  # Zeilenaktionen der CRM-Listen
api_router.include_router(crm_listen_kommandos.router)

# Partnerstamm-Pflege der Studio-Maske crm/customer-360 (Anschriften, Ansprechpartner, CPD, Rabatte, Preise, Anweisungen)
from app.api.v1.endpoints import kunden_stamm_pflege  # noqa: E402

api_router.include_router(kunden_stamm_pflege.router)
from app.api.v1.endpoints import customer_master_profile  # noqa: E402
api_router.include_router(customer_master_profile.router)
api_router.include_router(mask_rollout_summaries.router)
api_router.include_router(mask_screen_definition.router)
api_router.include_router(studio_drafts.router)
api_router.include_router(finance_stammdaten.router)
api_router.include_router(crm_consents.router)
api_router.include_router(mask_frontend_bridges.router)
from app.api.v1.endpoints import preis_kalkulation_bridge  # noqa: E402

api_router.include_router(preis_kalkulation_bridge.router)  # aus mask_frontend_bridges herausgeloest
api_router.include_router(operational_governance.router)
api_router.include_router(planung_kalender.router)
api_router.include_router(pricing_governance.router)
api_router.include_router(esg_footprint.router)
api_router.include_router(process_mining_api.router)
api_router.include_router(process_mining_observation.router)
api_router.include_router(process_sla.router)
api_router.include_router(projection_consumer.router)
api_router.include_router(quality_lot_binding.router)
api_router.include_router(runtime_operations.router)
api_router.include_router(silo_cells_readmodel.router)
api_router.include_router(sla_escalation_api.router)
api_router.include_router(tenant_governance.router)
api_router.include_router(tenant_limits.router)
api_router.include_router(terminology.router)
api_router.include_router(ux_overlays.router)
api_router.include_router(ux_telemetry.router)
api_router.include_router(workflow_cockpit.router)
api_router.include_router(workflow_runtime.router)
api_router.include_router(workflow_simulation.router)
api_router.include_router(workflow_template_marketplace.router)

# ── Neuro-Core Architecture Layer (NC-001 bis NC-006) ──────────
from app.api.v1.endpoints import (
    neuro_verification,
    neuro_interactions,
    neuro_voice,
    neuro_consent,
    neuro_simulation,
    neuro_compensation,
)

api_router.include_router(neuro_verification.router)
api_router.include_router(neuro_interactions.router)
api_router.include_router(neuro_voice.router)
api_router.include_router(neuro_consent.router)
api_router.include_router(neuro_simulation.router)
api_router.include_router(neuro_compensation.router)

# ── Neuro-Core Lane D: Audit Hardening + Decision Protocol ────
from app.api.v1.endpoints import neuro_audit

api_router.include_router(neuro_audit.router)

# ── Neuro-Core Lanes C, E, F, G ───────────────────────────────
from app.api.v1.endpoints import (
    neuro_guardrails,
    neuro_fast_track,
    copilot_ws,
    neuro_event_policy,
    neuro_event_monitoring,
    security_monitoring,
)

api_router.include_router(neuro_guardrails.router)
api_router.include_router(neuro_fast_track.router)
ws_router.include_router(copilot_ws.router)  # WebSocket — handles auth internally
api_router.include_router(neuro_event_policy.router)
api_router.include_router(neuro_event_monitoring.router)
api_router.include_router(security_monitoring.router)

# ── Neuro-Core Lane A: Intent Engine + Planner + Pipeline ─────
from app.api.v1.endpoints import neuro_pipeline

api_router.include_router(neuro_pipeline.router)

# ── Neuro-Core Lane H: Channels (WhatsApp, E-Mail, Generic) ──
from app.api.v1.endpoints import channels

api_router.include_router(channels.router)

# ── Neuro-Core NC-06: Knowledge Store ─────────────────────────
from app.api.v1.endpoints import neuro_knowledge

api_router.include_router(neuro_knowledge.router)

# ── Neuro-Core NC-08: Case Management (Human Oversight) ──────
from app.api.v1.endpoints import case_management_api

api_router.include_router(case_management_api.router)

# ── Futtermittel-Stammdaten & Rezepte ──────────────────────────
from app.api.v1.endpoints import futter_stamm

api_router.include_router(
    futter_stamm.router,
    prefix="/futter",
    tags=["futter", "stammdaten"],
)

api_router.include_router(
    futtermittel_rohwaren.router,
    tags=["futtermittel", "rohwaren"],
)

api_router.include_router(
    futtermittel_rezepte.router,
    tags=["futtermittel", "rezepte"],
)

api_router.include_router(
    futtermittel_qs.router,
)

api_router.include_router(
    pos_payments.router,
    prefix="/pos",
    tags=["pos", "payments", "promotions"],
)

# Schaeden (Schadenmeldung + Versicherungen)
api_router.include_router(
    schaeden.router,
    tags=["schaeden", "versicherung"],
)

# Etiketten (Drucker + Druckaufträge)
api_router.include_router(
    etiketten.router,
    tags=["etiketten", "druck"],
)

# GDPR (Right-to-Access, Right-to-Delete, Data-Portability)
from app.api.v1.endpoints import gdpr
from app.api.v1.endpoints import gdpr_requests

api_router.include_router(
    gdpr.router,
    prefix="/gdpr",
    tags=["gdpr", "compliance"],
)

# GDPR Data-Subject Requests (create/verify/export/delete/reject/download)
api_router.include_router(gdpr_requests.router)

# ROHWARE-SCHEMA-001 — Abrechnungsschema-Katalog
api_router.include_router(
    rohware_schema.router,
    prefix="/rohware/schemata",
    tags=["agrar", "rohware", "schemata"],
)

# VALEO Agrarhandel — Kontrakt-Klassen
api_router.include_router(kontrakt_klassen.router)

# VALEO Agrarhandel — Kontrakt-Hedging / MATIF
api_router.include_router(kontrakt_hedging.router)

# E-Rechnung Import (ZUGFeRD / XRechnung)
api_router.include_router(erechnung_import.router)

# Slice-006: E-Rechnung Export (XRechnung 3.0 / ZUGFeRD 2.x) für B2B-Verkaufsrechnungen

# Slice-008: DSGVO Art. 30 Verarbeitungsverzeichnis (RoPA)
from app.api.v1.endpoints import gdpr_art30_ropa  # noqa: E402
api_router.include_router(gdpr_art30_ropa.router)

# Slice-009: DSGVO Art. 33 Datenpannen-Meldeprozess
from app.api.v1.endpoints import gdpr_art33_breach  # noqa: E402
api_router.include_router(gdpr_art33_breach.router)

# Dynamische Preis-Kalkulations-Engine
api_router.include_router(price_calculation.router)

# Sanctions / Compliance
from app.api.v1.endpoints import sanctions_compliance  # noqa: E402
api_router.include_router(sanctions_compliance.router)

# Genossenschaft — Mitglieder- und Anteilsverwaltung
from app.api.v1.endpoints import genossenschaft  # noqa: E402
api_router.include_router(genossenschaft.router)
from app.api.v1.endpoints import genossenschaft_satzung  # noqa: E402
api_router.include_router(genossenschaft_satzung.router)
from app.api.v1.endpoints import genossenschaft_ergebnisverwendung  # noqa: E402
api_router.include_router(genossenschaft_ergebnisverwendung.router)
from app.api.v1.endpoints import genossenschaft_nebenbuch  # noqa: E402
api_router.include_router(genossenschaft_nebenbuch.router)
from app.api.v1.endpoints import genossenschaft_masken_kommandos  # noqa: E402  # Laufschritte als Maskenaktionen
api_router.include_router(genossenschaft_masken_kommandos.router)
from app.api.v1.endpoints import genossenschaft_spiegel  # noqa: E402
api_router.include_router(genossenschaft_spiegel.router)

# Gelangensbestätigung §17a UStDV
from app.api.v1.endpoints import gelangensbestaetigung  # noqa: E402
api_router.include_router(gelangensbestaetigung.router)

# EUDR — Sorgfaltserklaerungen nach Verordnung (EU) 2023/1115.
# Drei Router unter einem Prefix: das Register, die Chargenkennzeichnung und
# die Anbindung an das EU-Informationssystem. Die Reihenfolge ist wichtig —
# die festen Pfade (/status, /chargen/..., /vorgelagerte/...) muessen vor
# ``/{erklaerung_id}`` stehen, sonst verschluckt der Platzhalter sie.
from app.api.v1.endpoints import eudr_anbindung, eudr_chargen, eudr_register  # noqa: E402
api_router.include_router(eudr_chargen.router)
api_router.include_router(eudr_anbindung.router)
api_router.include_router(eudr_register.router)

# Intrastat — EU-Handelsstatistik
from app.api.v1.endpoints import intrastat  # noqa: E402
api_router.include_router(intrastat.router)

# VALEO Wave-104 — Rohware-Sammelabrechnung, eBilanz/ELSTER, Waagenvorlagen
api_router.include_router(
    rohware_sammelabrechnung.router,
    tags=["agrar", "sammelabrechnung"],
)
api_router.include_router(
    ebilanz_elster.router,
    tags=["finance", "ebilanz", "elster"],
)
api_router.include_router(
    waagen_vorlagen.router,
    tags=["agrar", "waage", "vorlagen"],
)

# Belegformular-Vordruck-Editor (Admin): Druckvorlagen für Papier/PDF-Ausdrucke
from app.api.v1.endpoints import beleg_vordrucke  # noqa: E402

api_router.include_router(
    beleg_vordrucke.router,
    tags=["admin", "vordrucke", "druck"],
)

# GS1 Barcode Parse Service (service-erp.de analog)
api_router.include_router(
    gs1_barcode.router,
    prefix="/gs1/barcode",
    tags=["gs1", "barcode", "utility"],
)

# Fachliche Vertiefung Wave 1
api_router.include_router(massebilanz.router)
api_router.include_router(zinsabrechnung.router)
api_router.include_router(hofliste.router)
api_router.include_router(artikel_stamm_ext.router)

# Fachliche Vertiefung Wave 2
api_router.include_router(kontrakt_mengenzeitraum.router)
api_router.include_router(produktion_rezepturgruppen.router)

# Fachliche Vertiefung Wave 3
api_router.include_router(kundenbanken.router)
api_router.include_router(inventur_piv.router)
api_router.include_router(artikel_stoffstrom.router)
api_router.include_router(op_skonto_auszifferung.router)

# Fachliche Vertiefung Wave 4
api_router.include_router(preis_rabattgruppen.router)
api_router.include_router(hausbankenstamm.router)
api_router.include_router(artikel_bestandteile.router)
api_router.include_router(logistik_frachttabellen.router)
api_router.include_router(logistik_frachtbriefe.router, prefix="/logistik", tags=["logistik", "frachtbriefe"])

# Fachliche Vertiefung Wave 5
api_router.include_router(vermehrungsvertrag.router)
api_router.include_router(vertreterstamm.router)
api_router.include_router(fibu_geschaeftsjahre.router)

# Fachliche Vertiefung Wave 6
api_router.include_router(artikel_mengeneinheiten.router)
api_router.include_router(fibu_zahlungsmeldungen.router)

# Fachliche Vertiefung Wave 7
api_router.include_router(dauerauftraege.router)
api_router.include_router(individualpreise.router)
api_router.include_router(stuecklisten.router)

# Fachliche Vertiefung Wave 8
api_router.include_router(rohwarengruppen.router)

# Fachliche Vertiefung Wave 9
api_router.include_router(betriebsstaetten.router)
api_router.include_router(individuelle_artikelnummern.router)
api_router.include_router(versandprofile.router)
api_router.include_router(mailkonto.router)

# Fachliche Vertiefung Wave 10
api_router.include_router(warengruppen.router)
api_router.include_router(funktionale_gruppen.router)  # Plan 15.12.2026, Paket 2.2
api_router.include_router(artikel_kennungen.router)  # ADR artikelvarianten-katalogquellen-20261215, A1
api_router.include_router(artikel_pflichtdokumente.router)  # ADR artikelvarianten-katalogquellen-20261215, D1
from app.api.v1.endpoints import kunden_unterlagen  # noqa: E402
api_router.include_router(kunden_unterlagen.router)  # M4 CRM-Paritaet: Unterlagen der Kundenakte (24.12.2026)
from app.api.v1.endpoints import portal_unterlagen  # noqa: E402
api_router.include_router(portal_unterlagen.router)  # Downloads im Kundenportal: Zertifikate, Merkblaetter (27.12.2026)
from app.api.v1.endpoints import kundenerklaerungen  # noqa: E402
api_router.include_router(kundenerklaerungen.router)  # Kundenerklaerungen: Portal, Scan, Papier; Sperre/Hinweis (27.12.2026)
api_router.include_router(artikel_vorlagen.router)  # ADR artikelvarianten-katalogquellen-20261215, A2a
api_router.include_router(artikel_rollen.router)  # ADR artikelvarianten-katalogquellen-20261215, A3
api_router.include_router(katalog_quellen.router)  # ADR artikelvarianten-katalogquellen-20261215, K1
api_router.include_router(katalog_dateiquellen.router)  # ADR artikelvarianten-katalogquellen-20261215, K3a
api_router.include_router(katalog_abgleich.router)  # ADR artikelvarianten-katalogquellen-20261215, K3b
api_router.include_router(katalog_lieferantenpreise.router)  # ADR artikelvarianten-katalogquellen-20261215, K3c
api_router.include_router(agrar_sorten_referenz.router)  # ADR artikelvarianten-katalogquellen-20261215, K4b
api_router.include_router(psm_fristen.router)  # ADR artikelvarianten-katalogquellen-20261215, K2
api_router.include_router(psm_stamm.router)  # ADR artikelvarianten-katalogquellen-20261215, A4a
api_router.include_router(psm_sachkunde.router)  # Paragraf 23 PflSchG, Schritt P1 (17.12.2026)
api_router.include_router(saatgut_aufzeichnungen.router)  # SaatAufzV, Schritt S1a (17.12.2026)
api_router.include_router(saatgut_lizenzabrechnung.router)  # Lizenzabrechnung, Schritt S1c (17.12.2026)
api_router.include_router(erloeskennziffern.router)
api_router.include_router(zahlungsbedingungen.router)

# Fachliche Vertiefung Wave 11
api_router.include_router(partiestamm.router)
api_router.include_router(forderungsgruppen.router)
api_router.include_router(periodische_buchungen.router)

# Fachliche Vertiefung Wave 12
api_router.include_router(zu_abschlaggruppen.router)
api_router.include_router(vertreterprovisionen.router)
from app.api.v1.endpoints import vertreterprovisionen_kommandos  # noqa: E402
api_router.include_router(vertreterprovisionen_kommandos.router)

# Fachliche Vertiefung Wave 13
api_router.include_router(fibu_stammdaten.router)

# Report/Print: Partie-Genealogie, Wiegeschein-PDF-Preview, GS1-Labels
api_router.include_router(report_print.router)

# Outbound Webhook Registration
api_router.include_router(
    webhook_system.router,
    prefix="/webhooks",
    tags=["webhooks"],
)

# Rüstliste (Kommissioniervorbereitung)
api_router.include_router(
    ruestliste.router,
    prefix="/lager/ruestliste",
    tags=["lager", "ruestliste"],
)

# Process Kernel: Domain-Mutationen fuer Business-Commands registrieren
from app.services.command_handlers_procurement import register_command_mutations
from app.services.command_handlers_finance import register_finance_command_mutations

register_command_mutations()
register_finance_command_mutations()

# Wave 105 — Integration stubs
from app.api.v1.endpoints import webshop_kommandos  # noqa: E402
api_router.include_router(webshop_kommandos.router)  # vor webshop_integration: /bestellungen/liste
api_router.include_router(webshop_integration.router, tags=["webshop", "integration"])
api_router.include_router(atlas_zollausfuhr.router, tags=["zoll", "atlas", "customs"])
api_router.include_router(saatzucht.router, tags=["saatzucht", "agrar", "saatgut"])
api_router.include_router(o2c_uat_scaffold.router, tags=["uat", "o2c", "testing"])

# ── Wave 106 — Operations CRUD (DB-backed, replaces compat stubs) ──────────
from app.api.v1.endpoints import (  # noqa: E402
    versicherungen,
    wartung,
    tankstelle,
    verladung,
    projekte,
    transporte,
)

api_router.include_router(versicherungen.router, tags=["versicherungen", "betrieb"])
api_router.include_router(wartung.router, tags=["wartung", "anlagen"])
api_router.include_router(tankstelle.router, tags=["tankstelle", "zapfungen"])
api_router.include_router(verladung.router, tags=["verladung", "logistik"])
api_router.include_router(projekte.router, tags=["projekte"])
api_router.include_router(transporte.router, tags=["transporte", "fahrer"])

# Kontrakte — Amendments & Amendment-Templates
from app.api.v1.endpoints import kontrakte_auswahl  # noqa: E402
api_router.include_router(kontrakte_auswahl.router, tags=["kontrakte"])  # vor kontrakte: feste Pfade zuerst
from app.api.v1.endpoints import kontrakte_positionen  # noqa: E402
api_router.include_router(kontrakte_positionen.router, tags=["kontrakte"])  # vor kontrakte: /positionen (KS-02)
from app.api.v1.endpoints import kontrakte  # noqa: E402
api_router.include_router(kontrakte.router, tags=["kontrakte"])

# Previously unregistered endpoints — now reachable
# /ki = Legacy; ohne Prefix = Vite-Proxy /api/ki-usability → /api/v1/voice|/actions
api_router.include_router(ki_usability.router, prefix="/ki", tags=["ki", "usability"])
api_router.include_router(ki_usability.router, tags=["ki", "usability"])
api_router.include_router(pos_payments_promotions.router, tags=["pos", "payments", "promotions"])
api_router.include_router(system_metrics.router, prefix="/system", tags=["system", "metrics", "agents"])
ws_router.include_router(websocket.router, tags=["websocket", "realtime"])

# Agribusiness — Farmer master data
from app.api.v1.endpoints import agribusiness  # noqa: E402
api_router.include_router(
    agribusiness.router,
    prefix="/agribusiness",
    tags=["agribusiness", "farmers"],
)

# Kostenrechnung — KOSTEN-001
api_router.include_router(kostenrechnung.router)

# Mobile Offline-Sync — MOB-SYNC-001
from app.api.v1.endpoints import mobile_sync  # noqa: E402
api_router.include_router(mobile_sync.router)

# ── Wave 3 — Vollständige Prozess-Integration ──────────────────
# WF-TRIGGER-001: Status-Trigger → Follow-up-Automation
from app.api.v1.endpoints import wf_trigger  # noqa: E402
api_router.include_router(wf_trigger.router, tags=["workflow", "automation"])

# STMD-DUP-001: Cross-Domain-Dublettenprüfung
from app.api.v1.endpoints import stmd_duplikat  # noqa: E402
api_router.include_router(stmd_duplikat.router, tags=["stammdaten", "qualitaet"])

# INT-XRECHNUNG-001: XRechnung 3.0 / UBL 2.1 E-Rechnung Export

# INT-BANK-001: Bank-API / SEPA-Import (MT940 + CAMT.053)

# WGE-MOB-001: Mobile-Sync für Waagenbelege
from app.api.v1.endpoints import waage_mobile  # noqa: E402
api_router.include_router(waage_mobile.router, tags=["waage", "mobile", "logistik"])


# MCP-ERP-TOOLS-001: Rollenbasierter ERP-Tool-Katalog
from app.api.v1.endpoints import mcp_tool_registry  # noqa: E402
api_router.include_router(mcp_tool_registry.router, tags=["mcp", "tools"])

# EXTERNAL-MOCK-HARNESS-001: Mock-Stubs fuer externe Systeme (Dev-Only)
from app.api.v1.endpoints import external_mock_harness  # noqa: E402
api_router.include_router(external_mock_harness.router, tags=["dev", "mock"])

# OPERATOR-AGENT-001: Read-Only/Proposal-Modus fuer ERP-Operator-Agent
from app.api.v1.endpoints import operator_agent  # noqa: E402
api_router.include_router(operator_agent.router, tags=["agent", "operator"])

from app.api.v1.endpoints import external_gates  # noqa: E402
api_router.include_router(external_gates.router, tags=["external-gates"])

# INTEGRATION-EVIDENCE-BOARD-001: Qualitäts-Cockpit (Release-Evidenz-Aggregation)
from app.api.v1.endpoints import quality_evidence  # noqa: E402
api_router.include_router(quality_evidence.router, tags=["admin", "quality"])

# P2.1: Workflow-Prozesskarte
from app.api.v1.endpoints import process_map  # noqa: E402
api_router.include_router(process_map.router, tags=["process-map", "workflow"])

# P2.2: AI-Engineering-Metriken
from app.api.v1.endpoints import ai_engineering_metrics  # noqa: E402
api_router.include_router(ai_engineering_metrics.router, tags=["ai-engineering", "metrics"])

# P2.3: KI-Datenklassen
from app.api.v1.endpoints import ai_data_classification  # noqa: E402
api_router.include_router(ai_data_classification.router, tags=["ai-data-classification", "compliance"])


# WM-SILO-RULE-ENGINE-001: Zielzellen-Vorschlag fuer Agrar-Einlagerung
from app.api.v1.endpoints import silo_target_cell  # noqa: E402
api_router.include_router(silo_target_cell.router, tags=["silo", "rule-engine"])

# WF-COCKPIT-PERSIST-001: DB-backed Workflow-Cockpit (Dead-Letter-Sicht)
from app.api.v1.endpoints import wf_cockpit_persist  # noqa: E402
api_router.include_router(wf_cockpit_persist.router, tags=["workflow", "cockpit"])


# HRM-ABWESENHEIT-ANTRAG-001: Abwesenheitsantrag-Workflow
from app.api.v1.endpoints import hrm_abwesenheit  # noqa: E402
api_router.include_router(hrm_abwesenheit.router, tags=["hrm", "abwesenheit"])

# PORTAL-PREISSPIEGEL-001: Getreidekurs-Anzeige
from app.api.v1.endpoints import portal_preisspiegel  # noqa: E402
api_router.include_router(portal_preisspiegel.router, tags=["portal", "preisspiegel"])

# PORTAL-INTELLIGENCE-001: Cross-Sell-Empfehlungsengine
from app.api.v1.endpoints import portal_intelligence  # noqa: E402
api_router.include_router(portal_intelligence.router, tags=["portal", "intelligence"])

# PORTAL-LOHNDIENST-001: Lohndienstleistungs-Auftraege
from app.api.v1.endpoints import portal_lohndienst  # noqa: E402
api_router.include_router(portal_lohndienst.router, tags=["portal", "lohndienste"])

# PORTAL-INTERESSENT-001: Interessenten-Onboarding
from app.api.v1.endpoints import portal_interessent  # noqa: E402
api_router.include_router(portal_interessent.router, tags=["portal", "interessent"])

# PORTAL-INNENDIENST-001: Innendienst Kunden-Schlagkartei + Potentialanalyse
from app.api.v1.endpoints import portal_innendienst  # noqa: E402
api_router.include_router(portal_innendienst.router, tags=["innendienst", "portal"])

# WA-AGENT-001: WhatsApp Bestellkanal + Dev-Simulator
from app.api.v1.endpoints import whatsapp_webhook  # noqa: E402
api_router.include_router(whatsapp_webhook.router, prefix="/whatsapp", tags=["WhatsApp"])

# WA-NOTIFY-001: Ausgehende WhatsApp Push-Benachrichtigungen
from app.api.v1.endpoints import whatsapp_notify  # noqa: E402
api_router.include_router(whatsapp_notify.router, prefix="/whatsapp", tags=["WhatsApp"])

# Annahme-Warteschlange (Ernte-Annahme / Wareneingang)
from app.api.v1.endpoints import annahme  # noqa: E402
api_router.include_router(annahme.router, tags=["annahme", "warteschlange"])

# CRM Kundensegmente

from app.api.v1.endpoints import identity_management  # noqa: E402
api_router.include_router(identity_management.router)
from app.api.v1.endpoints import crm_segments  # noqa: E402
api_router.include_router(crm_segments.router, tags=["crm", "segments"])
