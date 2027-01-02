---
title: API-Endpoint-Inventar
type: reference
audience: [entwickler, integrator]
owner: Cursor
status: aktiv
last_reviewed: 2027-01-02
version: 3.0.0
description: Vollständiges Inventar aller FastAPI-Endpoint-Module mit Kurzbeschreibung. Beschreibungen sind aus den Modul-Docstrings extrahiert.
---

# API-Endpoint-Inventar

> Automatisch generiert via `python scripts/generate_code_inventories.py`. **Nicht manuell bearbeiten.**

Vollständiges Inventar aller FastAPI-Endpoint-Module mit Kurzbeschreibung. Beschreibungen sind aus den Modul-Docstrings extrahiert.

## Endpoint-Module

| Modul | Beschreibung |
|---|---|
| `accounting_periods` | Accounting Period Management API |
| `accounts` | Finance Account management endpoints |
| `accruals_provisions` | Accruals and Provisions API |
| `activities` | Canonical tenant-bound CRM activity resources and versioned commands. |
| `admin_core` | Core admin endpoints used by the settings/admin frontend. |
| `admin_devices` | Admin device mapping and output/form settings. |
| `admin_dms` | Admin DMS Endpoints |
| `admin_mobile` | Admin endpoints for stations, routing, scan profiles, mobile devices and connectors. |
| `admin_monitoring` | Admin monitoring endpoints. |
| `admin_pos` | Admin POS/TSE settings and DSFinV-K exports. |
| `admin_reporting` | Admin CRUD for self-service report permissions. |
| `admin_reporting_kommandos` | Report-Berechtigungen als Fachaktion fuer Maske, CLI und MCP (Studio-Liste ``admin/report-berechtigungen``). |
| `admin_rollen_kommandos` | Rollen als Fachaktion fuer Maske, CLI und MCP (Studio-Liste ``admin/rollen-verwaltung``, 09.11.2026). |
| `admin_suite` | Read-only Admin Suite production-readiness aggregation. |
| `admin_suite_parity` | Studio-Parity-Listen und -Overview der Admin Suite (Godfile-Auslagerung). |
| `agent_autonomie` | Agentenautonomie (ADR-086): Politikfreigabe, Delegation, Qualitaetsmodell, Entscheidungsprotokoll. |
| `agent_context_api` | — |
| `agent_tool_contracts` | External agent tool contracts. |
| `agents` | AI Agents API |
| `agrar_contracts` | Agrar contract endpoints — thin handlers, all logic in AgrarContractService. |
| `agrar_drying_rules` | Agrar Drying Rule Sets, Lookup Rows, and Factor Ranges — CRUD endpoints. |
| `agrar_feldbuch` | Agrar Feldbuch — ERP-interne Endpoints (Landhandel-Mitarbeiter) |
| `agrar_maschinen` | Agrar Maschinen — CRUD für Maschinenpark (Landhandel + Lohnunternehmer) |
| `agrar_p0` | — |
| `agrar_settlements` | Agrar self-billing settlements with deduction and posting workflow (AGRAR-SET-01). |
| `agrar_sorten_referenz` | Sorte als Referenz aus dem Bundessortenamt und Gebuehren je Wirtschaftsjahr (ADR Punkte 24, 32; Schritt K4b). |
| `agrar_stammdaten_kommandos` | Zeilenaktionen der Agrar- und Futtermittel-Stammdatenlisten als Fachaktion fuer Maske, CLI und MCP. |
| `agrar_varieties` | Agrar Sorten/Varieties API fuer Ernte-Annahme. |
| `agrar_wetter` | Agrar Wetter — Wetter-Proxy für BrightSky (DWD) + Open-Meteo (ICON-D2) |
| `agri_lot_link_booking` | WM-AGRI-LOT-LINK-001 endpoint: Annahme/Waage-Lot in Silozelle buchen. |
| `agri_plc_stub` | WM-AGRI-PLC-005 — PLC/OPC-UA Stub-Endpoint. |
| `agri_qs_workflow` | WM-AGRI-QS-003 endpoints fuer Silo-Lot-QS-Workflow. |
| `agri_silo_material_flow` | WM-AGRI-SILO-001 — Agrar-Siloanlagen und Materialfluss (additiv zu /lager/wms). |
| `agribusiness` | Agribusiness Farmers Endpoint |
| `ai_data_classification` | P2.3 — KI-Datenklassen API. |
| `ai_engineering_metrics` | P2.2 — AI-Engineering-Metriken API. |
| `analytics` | Analytics API v1 |
| `annahme` | Annahme — Eingangs-Warteschlange (Ernte-Annahme / Wareneingang) |
| `ap_approval_workflow` | AP Approval Workflow API |
| `ap_invoices` | Accounts Payable (AP) Invoices API |
| `approvals` | Der gemeinsame Freigabeweg (APPROVAL-001): anfragen, entscheiden, einsehen — fuer jeden Bereich gleich. |
| `article_extensions` | Article extension endpoints (l3c-artikel extras) |
| `articles` | Inventory Articles management endpoints. |
| `artikel_bestandteile` | Artikel-Bestandteile — Qualitätsmerkmale und Inhaltsstoffe. |
| `artikel_kennungen` | Kennungen des Artikels: GTIN je Verpackung, Herstellernummer, BVL-Kennnummer, STV-Zahlencode, Sonstige. |
| `artikel_mengeneinheiten` | Mengeneinheiten und Mengeneinheitengruppen — Artikelstamm. |
| `artikel_pflichtdokumente` | Pflichtdokumente des Artikels: Sicherheitsdatenblatt, Gebrauchsanleitung, Kennzeichnung, Anwendungsbestimmungen, |
| `artikel_rollen` | Artikelrollen (ADR artikelvarianten-katalogquellen-20261215, Punkt 12; Schritt A3). |
| `artikel_stamm_ext` | Artikelstamm-Erweiterungen: Folgeartikel, Inventurgruppen, Wiegungsgruppen. |
| `artikel_stoffstrom` | Artikelstoffstrom — THG/CO2-Bewertung und Nachhaltigkeitsattribute je Artikel. |
| `artikel_vorlagen` | Merkmale, Artikelvorlagen, Varianten und Aenderungsprotokoll des Artikelstamms. |
| `asset_accounting` | Anlagenbuchhaltung (Asset Accounting) — thin-router pattern with sqlalchemy.text() |
| `asset_ledger_connector` | VALEO Suite Anlagen (Asset Ledger) – Connector API. |
| `atlas_zollausfuhr` | ATLAS Zollausfuhr — German customs export declaration (ECS Phase 2). |
| `audit` | Audit Logging API |
| `audit_evidence` | Audit Evidence API — Wave 3 AP2 |
| `auto_matching` | Automatic Matching API |
| `background_jobs` | Queue-backed background job API for heavy process operations. |
| `bank_accounts` | Bankkontenstamm API |
| `bank_reconciliation` | Read-only bank balance evidence from one PostgreSQL statement snapshot. |
| `bank_statement_import` | Bank Statement Import API |
| `banken` | Bank Accounts API - Bankkonto Management (SQLAlchemy) |
| `batch` | OData-style $batch endpoint for bundling multiple read requests. |
| `bedarfsdeckung` | Bedarfsdeckungs-Cockpit (Durchdringungs-CRM) — Lücke je Betrieb × Produktgruppe. |
| `beleg_erechnung` | E-Rechnung des Belegs: XRechnung erzeugen und archivieren, archiviertes Original lesen (BELEG-052 Phase 2). |
| `beleg_import` | CSV-Import von Angeboten in DocFlow (BELEG-052, 09.11.2026; vorher ``/sales/offers/actions/import-csv``). |
| `beleg_versand` | Beleg versenden: der Beleg als PDF per E-Mail an seinen Partner (BELEG-052 Stufe 2b, 09.11.2026). |
| `beleg_vordrucke` | Belegformular-Vordruck-Editor (Admin) — Druckvorlagen für Papier/PDF-Ausdrucke. |
| `belege` | Lesender Belegweg: jeder Beleg in der Form des Belegvertrags (BELEG-011). |
| `benchmark_api` | — |
| `benchmark_cockpit` | — |
| `berichtsschemata` | Berichts-Engine: Schemata anlegen, pruefen, Zuordnungen importieren, freigeben, auswerten, Laeufe (Wave D4c). |
| `betriebsstaetten` | Betriebsstätten/Filialen — Filialsystem-Stammdaten. |
| `billing_batch` | Billing batch orchestration API. |
| `blockchain_runtime` | — |
| `booking_templates` | Booking Templates API |
| `branchenprofil` | Branchenprofil Agrarhandel - Warengruppen-Hierarchie als Vorschlag der Ersteinrichtung (10.12.2026). |
| `branches` | Branches (Niederlassungen) CRUD endpoints. |
| `budget_planning` | Budgetierung / Forecast — thin-router pattern with sqlalchemy.text() |
| `bulk_journal_import` | Bulk Journal Entry Import API |
| `business_partners` | Business partner master data endpoints. |
| `case_management_api` | Case Management REST API — NC-08. |
| `cases` | CRM Service Cases API endpoints proxied through crm-service. |
| `central_contracts` | Zentrales Vertragsregister — thin-router, sqlalchemy.text(). |
| `channel_work_surfaces` | — |
| `channels` | Channel Endpoints — NC-H1/H2/H4: WhatsApp Webhook, Email Ingress, Channel Router. |
| `charges` | Charges API - Lot/Batch Management (SQLAlchemy) |
| `chart_of_accounts` | Chart of Accounts management endpoints |
| `closing_checklists` | Closing Checklists API |
| `collab_notes` | Collab Rail notes API (UIX-062). |
| `command_catalog` | Command Catalog API — Wave 5 Paket A. |
| `commodity_positions` | Commodity Position Matrix API: Matrix, Drilldown, KPI, Coverage Monitor, Refresh. |
| `compat` | Compatibility endpoints for frontend path alignment and missing modules. |
| `compliance` | Compliance API - DB-backed endpoints. |
| `compliance_dsgvo` | DSGVO Löschkonzept — Erasure request management (Art. 17 DSGVO). |
| `compliance_whistleblower` | Hinweisgebersystem — Meldung, Statusabfrage, Bearbeitung. |
| `compliance_whistleblower_lksg` | Whistleblower and LkSG operating contracts for compliance. |
| `config_service` | Config Service API. |
| `contacts` | CRM Contact management endpoints proxied via crm-core |
| `contract_engagement` | Kontrakt-Engagement & Kontraktmahnung (DOM-CON-004.3). |
| `contract_fixing` | Kontrakt-Fixierung & MATIF-Bewertung (DOM-CON-004.2). |
| `contract_fulfillment` | Kontrakt-Erfüllungsstand (DOM-CON-004) — read-only. |
| `contract_pricing_api` | — |
| `contract_settlement` | Kontrakt-Settlement-Übergabe & Storno (DOM-CON-004.4). |
| `controlling` | Controlling module CRUD endpoints. |
| `controlling_actions` | DOM-CONTROLLING-004 — Budget-Lifecycle, Abweichungsanalyse, KST-Abschluss. |
| `copilot_ws` | Copilot WebSocket Streaming — NC-F3/F5 |
| `credit_debit_memos` | Credit Memos and Debit Memos API |
| `credit_management` | Kreditlimit-Verwaltung und Kreditstatus-Prüfung — thin-router, sqlalchemy.text(). |
| `creditors` | Creditor (Kreditoren) master data management endpoints. |
| `crm_360` | CRM 360°-Kundensicht — aggregiert echte ERP-Daten aus mehreren Domänen. |
| `crm_360_reads` | CRM-360: Register lesen und seitenweise ausliefern. |
| `crm_360_sql` | CRM-360: sichere Leseabfragen und die Kundensuche. |
| `crm_360_tabs` | Benannte Register der Kundenakte, vor der generischen Tab-Route. |
| `crm_account_hierarchy` | CRM Account-Hierarchien — Parent/Child-Beziehungen zwischen Business-Partnern. |
| `crm_auto_capture` | KIM-AUTOCAPTURE — automatische Kontakt-Erfassung (Telefon/E-Mail/WhatsApp). |
| `crm_call_transcript` | KIM Telefon-Transkript-Connector — Anrufe automatisch als Kontakt erfassen. |
| `crm_campaigns` | CRM Campaign Management API |
| `crm_capture_inbox` | KIM Klärfall-Inbox — nicht zuordenbare Auto-Captures sichten und zuordnen. |
| `crm_consents` | CRM-Einwilligungen (DSGVO) fuer Maskengenerator und Consent-Masken. |
| `crm_contacts_ext` | KIM-S4 — Ansprechpartner-Erweiterung: Werbe-Präferenzen + Pseudonymisierung. |
| `crm_duplicates` | Kunden-Dubletten (DOM-CRM-004) — Erkennung wahrscheinlicher Doppelanlagen. |
| `crm_gifts` | KIM-S3 — Kunden-Präsente-Endpoints (eigener Router, prefix /crm/kim). |
| `crm_kim` | KIM — „Kunde im Mittelpunkt": 360°-CRM-Cockpit-Backend. |
| `crm_kontakte` | Kunden-Kontakte (Kontakthistorie + Wiedervorlage) — Kunden-Cockpit. |
| `crm_kunden_map` | CRM-Kundenkarte — alle Kunden als GeoJSON (Karte + Hover-Kennzahlen). |
| `crm_lead_gen` | CRM Lead-Generierung — region-universale Lead-Kandidaten (GAP/LKV). |
| `crm_listen_kommandos` | Zeilenaktionen der CRM-Listen als Fachaktion fuer Maske, CLI und MCP (MASK-STUDIO-ROLLOUT, Welle 1). |
| `crm_mail_capture` | KIM E-Mail-Connector — ein-/ausgehende Mails als Kontakt erfassen. |
| `crm_ownership` | Kunden-Ownership (DOM-CRM-004.3) — Zuordnung/Übergabe Außendienst/Innendienst. |
| `crm_partner_klaerfaelle` | Klaerliste der Partnerzuordnung (ADR Geschaeftspartnerstamm, Stufe 2). |
| `crm_partner_suche` | Einheitliche Partner-Suche über Kunden, Lieferanten und Leads (Multi-Rolle). |
| `crm_reports` | CRM Reports and Analytics endpoints. |
| `crm_segments` | Canonical persistent CRM segments; all routes use the verified tenant. |
| `customer_extensions` | Customer extension endpoints (l3c-kunde extras) |
| `customer_master_profile` | Staff-only customer master profile and audited update command. |
| `customers` | CRM Customer endpoints backed by the crm-core service. |
| `daily_prices` | Daily Price API endpoints. |
| `data_quality` | Datenqualitäts-API (Gap 040): Validierung von Dubletten, Pflichtfeldern und Referenzen. |
| `dauerauftraege` | Daueraufträge [DAU] — Wiederkehrende Aufträge/Rechnungen. |
| `debtors` | Debtor (Debitoren) master data management endpoints |
| `dienst_ankuendigungen` | Dienstankuendigungen: geaenderte Lohnparameter sehen und je Mandant zur Kenntnis nehmen (01.01.2027). |
| `direct_debits` | Direct debit endpoints used by finance UI masks. |
| `dms_images` | Tenant-safe DMS metadata search and article-document links. |
| `dms_inbox` | DMS Inbox Endpoints |
| `doc_nachweisraum_actions` | DOM-DOC-004 — Nachweisraum: Dokument-Upload, Freigabe, Wiedervorlage, GoBD-Export. |
| `docflow` | Canonical Docflow command endpoints (DOCFLOW-P0-01..03). |
| `docflow_artifact` | Artefakt-Upload, Versionierung & Freigabe (DOM-DOC-004.2). |
| `docflow_evidence` | Dokument-Nachweisraum (DOM-DOC-004) — GoBD-Artefakt-/Vorgangs-Sicht (read-only). |
| `docflow_followup` | Bescheid/Rückmeldung & Wiedervorlage am Vorgang (DOM-DOC-004.3). |
| `docflow_gobd` | GoBD-Exportpaket & DMS-/Paperless-Liveprobe (DOM-DOC-004.4). |
| `docflow_return` | Document return and shipping-status API. |
| `document_allocations` | FSX-MENGENMODELL — Endpunkte fuer die positionsbezogene Mengenzuordnung. |
| `document_control` | Document control (Beleg-Kontrolle) API. |
| `dokumente` | Dokumente API - Dokumentenverwaltung (SQLAlchemy Version) |
| `dunning` | Dunning System API |
| `e2e_chain` | — |
| `ebilanz_elster` | eBilanz / ELSTER export and ERiC submission endpoint. |
| `edi_api` | — |
| `einkauf_ab_erfassung` | Erfassung eingehender Auftragsbestaetigungen (STAMMDATEN-BEARBEITEN-20261019, Folgepunkt). |
| `einkauf_anfrage_kommandos` | Zeilenaktionen der Anfragen-Liste als Fachaktion fuer Maske, CLI und MCP (MASK-STUDIO-ROLLOUT, Welle 1). |
| `einkauf_angebot_kommandos` | Zeilenaktionen der Angebots-Liste als Fachaktion fuer Maske, CLI und MCP (MASK-STUDIO-ROLLOUT, Welle 1). |
| `einkauf_avis_kommandos` | Zeilenaktionen der Anlieferavis-Liste als Fachaktion fuer Maske, CLI und MCP (MASK-STUDIO-ROLLOUT, Welle 1). |
| `einkauf_bestellvorschlag` | Einkauf — Bestell-Vorschlag Endpoints |
| `einkauf_bestellvorschlag_kommandos` | Bestellvorschlag als Fachaktion fuer Maske, CLI und MCP (Familie ``bestellvorschlag``, 09.11.2026). |
| `einkauf_compat_writes` | Einkauf Angebot/Anlieferavis Write-Endpunkte (Godfile-Auslagerung aus compat). |
| `einkauf_kpis` | Einkauf — KPIs |
| `einkauf_lieferschein` | Einkauf Lieferschein + Frachtauftrag CRUD endpoints. |
| `erechnung_import` | E-Rechnung Import — ZUGFeRD / XRechnung stub. |
| `erloeskennziffern` | Erlöskennziffern [EKZS/EKZZ] — WaWi→FIBU Kontozuordnung. |
| `ernte_kampagne_api` | — |
| `ernte_planung` | Ernte-Planungsübersicht — CRUD für Ernteplanung (Schlag, Kultur, Menge, Status). |
| `esg_footprint` | UIX-082 ESG charge footprint API. |
| `etiketten` | Etikettendrucker und Druckauftraege. |
| `eudr_anbindung` | EUDR — die zwei Richtungen zum EU-Informationssystem (Art. 33). |
| `eudr_chargen` | EUDR-Chargenkennzeichnung — welche Erklaerung deckt diese Charge? |
| `eudr_register` | EUDR-Sorgfaltserklaerungen — das Register. |
| `exchange_rates` | Exchange Rates API |
| `export_service` | Central Export Mikroservice |
| `external_agent_integrations` | — |
| `external_gates` | Externes Gate-Dashboard — Produktiv-API für den Integrationsstatus externer Systeme. |
| `external_mock_harness` | EXTERNAL-MOCK-HARNESS-001 — Dev-Only API fuer simulierte externe Systeme. |
| `farm_profiles` | CRM Farm Profile endpoints proxied through crm-core. |
| `feed_produktion_actions` | DOM-FEED-PROD-004 — Mischfutter Produktion: Rezeptur, Auftrag, QS-Freigabe. |
| `feeding_actual` | Component actual-feeding command, projection and CSV API. |
| `feeding_assist` | Deterministic assist proposals API (FEED-AI-046, contract 11-agenten.md). |
| `feeding_consulting` | Consulting cases and observations API (FEED-CONS-031). |
| `feeding_core` | Feeding businesses, farm sites, herds and business grants API (FEED-CORE-015). |
| `feeding_feed_analyses` | Typed API contract for versioned feed analyses (FEED-CORE-019). |
| `feeding_feed_catalog` | Canonical feeding feed catalog API (FEED-CORE-018). |
| `feeding_governance` | Governance: unified master-data audit + tenant policies (FEED-RBAC-048). |
| `feeding_herd_history` | Group parameter history from herd deltas (FEED-HERD-043). |
| `feeding_import_monitor` | Integration monitor API: preview, quarantine and controlled acceptance (FEED-INT-034). |
| `feeding_measures` | Versioned measure lifecycle and recipient-scoped notification API. |
| `feeding_mixer` | Mixer export and feedback API (FEED-INT-035). |
| `feeding_performance` | Performance analytics API: ration version impact (FEED-PERF-033). |
| `feeding_plans` | Feeding-plan publication API. |
| `feeding_ration_editor` | Ration draft evaluation API for the ration editor (FEED-EDITOR-021). |
| `feeding_ration_templates` | Ration templates and grant-safe feeding-business file API (FEED-EDITOR-025). |
| `feeding_recipes` | Bidirektionaler Kundenrezeptur-Kreislauf (FEED-RECIPE-052). |
| `feeding_reports` | Revision-safe feeding reports API (FEED-REP-039). |
| `feeding_requirements` | Evaluation systems, requirement profiles and optimization runs API (FEED-CORE-020). |
| `feeding_supply` | Plan-bound supply projection and procurement-proposal API. |
| `fibu_connectors` | FIBU Connectors API – einheitliches Framework für PAYROLL und VALEO Suite Anlagen (ASSET_LEDGER). |
| `fibu_geschaeftsjahre` | Geschäftsjahre und FiBu-Perioden. |
| `fibu_stammdaten` | FIBU Stammdaten: Zahlungsformulare [FIZAF], Zinsgruppen, Leergut-Artikelklassen. |
| `fibu_zahlungsmeldungen` | Zahlungsmeldungen [KASSZAME] — Eingehende Zahlungsanzeigen. |
| `finance_actions` | Finance action endpoints – Start/run actions for bank reconciliation, posting, cash, direct debit, closing. |
| `finance_clearing` | Zahlungseingang / OP-Auszifferung (DOM-FIN-004.3). |
| `finance_datev` | DATEV-Export (DOM-FIN-004.5). |
| `finance_dunning` | Mahnlauf & Mahnstufen-Eskalation (DOM-FIN-004.2). |
| `finance_followup` | Finance Follow-up API — Wave 4 AP5 |
| `finance_geldtransit` | Geldtransit Kasse/Bank in der Fibu (ADR-FIN-CASH-001, GT-01 bis GT-04): offene Betraege und Bankbestaetigung. |
| `finance_op` | Offene-Posten-Cockpit / OP-Aging (DOM-FIN-004) — read-only. |
| `finance_period` | Periodenabschluss & Storno-Konsistenz (DOM-FIN-004.4). |
| `finance_read_models` | Finance Read-Models — Wave 2 AP2 |
| `finance_stammdaten` | Finance-Stamm fuer Debitoren und Kreditoren — Maskengenerator und Listen. |
| `finance_stammdaten_kommandos` | Zeilenaktionen der Finance-Stammdatenlisten als Fachaktion fuer Maske, CLI und MCP (MASK-STUDIO-ROLLOUT, Welle 1). |
| `financial_reports` | Financial Reports API |
| `flow_spines` | — |
| `foerderung` | Foerderantraege (Agrarfoerderung) im Mandanten. |
| `forderungsgruppen` | Forderungsgruppen [FORG] — Kundensegmentierung für Bestandskontenzuordnung. |
| `foreign_goods_worklist` | Foreign-goods operator worklist API. |
| `fuhrpark` | Fuhrpark API Endpoints - zvoove style master data mask. |
| `funktionale_gruppen` | Funktionale Gruppen des Artikels - Liste und Anlage (Plan 15.12.2026, Paket 2.2; ADR artikelmodell-20261210). |
| `futter_read` | Guarded feed list projections preserving the existing frontend read contract. |
| `futter_stamm` | Futtermittel-Stammdaten & Rezepte API |
| `futtermittel_qs` | FEED-QS-001 — Futtermittel QS: HACCP-Plaene, VLOG-Meldungen, QS-Leitfaden. |
| `futtermittel_rezepte` | Futtermittel Rezepturverwaltung |
| `futtermittel_rohwaren` | Futtermittel Rohwaren-Stamm mit Nährstoffprofil |
| `gap` | GAP Pipeline API Endpoints. |
| `gdpr` | GDPR API Endpoints |
| `gdpr_art30_ropa` | DSGVO Art. 30 — Verzeichnis von Verarbeitungstätigkeiten (Records of Processing Activities, RoPA). |
| `gdpr_art33_breach` | DSGVO Art. 33 — Datenpannen-Meldeprozess (Personal Data Breach Notification). |
| `gdpr_requests` | GDPR Data-Subject Requests API |
| `gelangensbestaetigung` | Gelangensbestätigung API — §17a UStDV |
| `genossenschaft` | Genossenschaft API — Mitgliederregister und Anteilsbewegungen einer eG. |
| `genossenschaft_ergebnisverwendung` | Genossenschaft - Ergebnisverwendungslauf als Fachaktionen (M3, ADR-087, Schnitt 4). |
| `genossenschaft_masken_kommandos` | Genossenschaft - Schritte des Ergebnisverwendungslaufs als Maskenaktionen (M3, ADR-087, Schnitt 8). |
| `genossenschaft_nebenbuch` | Genossenschaft - Mitglieder-Nebenbuch: Geschaeftsguthaben je Mitglied und Abstimmung mit dem Hauptbuch (ADR-087). |
| `genossenschaft_satzung` | Genossenschaft - Satzungsprofile und Kontenrollen der Ergebnisverwendung (M3, ADR-087). |
| `genossenschaft_spiegel` | Genossenschaft - Ruecklagen- und Mitgliederkapitalspiegel je Geschaeftsjahr (M3, ADR-087, Schnitt 9). |
| `geo` | Geo-Endpoints für den Außendienst-Kartenviewer. |
| `gobd_archiv` | GoBD: Archiv (document_artifacts), E-Rechnung XML, Audit-Package Export (Z1/Z2/Z3). |
| `grundfutter_analysen` | Grundfutter-Analysen API |
| `gs1_barcode` | GS1 Barcode Parse Service |
| `gs1_parser` | GS1 barcode parser endpoint (l3c-gs1) |
| `gutschrift_vorschlaege` | Buchungsvorschlaege fuer Verkaufsgutschriften: ein Agent schlaegt vor, ein Mensch gibt frei (09.11.2026). |
| `harvest_acceptance` | Harvest Acceptance (Ernte-Annahme) API endpoints. |
| `harvest_rules` | Transport adapter for versioned harvest domain commands, never direct CRUD. |
| `hausbankenstamm` | Hausbankenstamm — Eigene Bankverbindungen des Mandanten. |
| `hofliste` | Hofliste — Fahrzeugvormeldungen und Status am Waagenterminal. |
| `hrm_abwesenheit` | HRM-ABWESENHEIT-ANTRAG-001 — Abwesenheitsantrag API. |
| `hrm_lifecycle_actions` | DOM-HRM-004 — HRM Lifecycle: Zeiterfassung, Abwesenheit, Arbeitszeitkonto. |
| `iban_lookup` | IBAN Lookup Service |
| `idempotency_monitoring` | — |
| `identity_management` | Server-side session management in the shared identity boundary. |
| `import_pipeline` | Import Pipeline Endpoints — Wave 3 AP6 |
| `individualpreise` | Individualpreise [PRI/PRIE] — Kunden-/Lieferanten-spezifische Preise. |
| `individuelle_artikelnummern` | Individuelle Artikelnummern [INDIVART] — Kunden-/Lieferanten-spezifische Artikelnummern. |
| `intrastat` | Intrastat API — EU-Handelsstatistik |
| `inventory_auxiliary` | Inventory auxiliary batch API. |
| `inventory_counts` | Inventory counts endpoints (l3c-inventur) |
| `inventory_operations` | Inventory Operations — Bestandskorrektur, Schwund, MHD-Abschreibung |
| `inventur_piv` | Permanente Inventur (PIV) — Rollierender Bestandsabschluss. |
| `iot_telemetry` | IoT / Telemetrie Endpoints — Wave 3 AP3 |
| `job_runner` | Job Runner API. |
| `journal_entries` | Finance Journal Entry management endpoints |
| `kaeufergruppe` | Käufergruppen-Klassifikation — lesen, vorschlagen, bestätigen, überschreiben. |
| `katalog_abgleich` | Katalogabgleich: Dubletten, Aenderungsvorschau, Uebernahme in Artikel, Pruefkorb (ADR Punkte 21, 22, 30; K3b). |
| `katalog_dateiquellen` | Dateiquellen des Herstellerkatalog-Frameworks: Konfiguration, Probelesen, Import (ADR Punkte 29-30, Schritt K3a). |
| `katalog_lieferantenpreise` | Lieferantenpreislisten in die Einkaufskonditionen: Vorschau und Uebernahme (ADR Punkte 22, 28, 30; K3c). |
| `katalog_quellen` | Externe Katalogquellen: Register, Freischaltung, Importlauf, Katalogeintraege. |
| `ki_usability` | KI-Usability API. |
| `knowledge_api` | Knowledge Core API — Wave 69 |
| `kontenplan_vorlagen` | Branchenvorlage Kontenrahmen: Probelauf, Vergleich, Uebernahme je Mandant, Zuordnung, Freigabe (Wave D4a). |
| `kontrakt_hedging` | Kontrakt-Hedging und MATIF-Preisbindung. |
| `kontrakt_klassen` | Kontrakt-Klassen und Kontraktvarianten (Agrar-Spezialsoftware Feature). |
| `kontrakt_mengenzeitraum` | Kontraktmengenzeitraum — Ratierliche Lieferpläne für Rohwarenkontrakte. |
| `kontrakt_vorgang` | Kontrakt-Vorgang: Lese- und Kommandowege der Maskenfamilien ``kontrakt`` und ``kontrakt-liste`` (08.11.2026). |
| `kontrakte` | Kontrakte endpoints — contract CRUD, movements, amendments, dispositionen. |
| `kontrakte_auswahl` | Auswahlwege der Kontrakt-Anlage (KS-01): Partner und Artikel des eigenen Mandanten. |
| `kontrakte_positionen` | Positionsmonitor und Kontraktvergleich EK/VK (KS-02). |
| `kontrolle` | Pruefkorb des Controllers (FIN-CONTROL-001). |
| `kostenrechnung` | Kostenrechnung: Kostenstellen, Kostenarten, Kostenstellen-Buchungen. |
| `kunden_stamm_pflege` | Partnerstamm-Pflege in der Studio-Maske ``crm/customer-360`` (09.11.2026). |
| `kunden_unterlagen` | Unterlagen der Kundenakte: ablegen, ansehen, entfernen (M4 CRM-Paritaet, 24.12.2026). |
| `kundenbanken` | Kundenbanken — IBAN/BIC-Bankverbindungen pro Kunde. |
| `kundenerklaerungen` | Kundenerklaerungen (Auftrag 27.12.2026): Erklaerungsarten pflegen, Eingang in der Kundenakte erfassen, im Portal |
| `l3_report_catalog` | Prioritized fixed L3 report catalog API. |
| `labor` | Laborproben, Laborauftraege und Befunde im Mandanten. |
| `leads` | Tenant-bound lead CRUD and qualification on domain_crm.crm_leads. |
| `legacy_interface_adapters` | Governed L3 Standard and Unimet adapter API. |
| `liquidity` | Liquidity Planning API -- Liquiditaetsplanung |
| `liquidity_planning` | Liquiditätsplanung — 13-Wochen-Rolling-Forecast, thin-router pattern |
| `logistics_freight` | Logistik – Frachtkostenberechnung (Feature 2) |
| `logistics_tour_aendern` | Tour aendern - PATCH /logistik/tours/{tour_id} (Abnahme LO-03). |
| `logistics_tours` | Logistik – Tourenplanung-Engine (Feature 1 + Track & Trace / ePOD Feature 3) |
| `logistik_frachtabrechnung` | LO-10: Sammelabrechnung ueber mehrere Touren und Gutschrift an den Spediteur. |
| `logistik_frachtbriefe` | LOG-FRACHTBRIEF-001 — GET/POST /api/v1/logistik/frachtbriefe. |
| `logistik_frachttabellen` | Frachttabellen — Frachtkosten-Stammdaten und Zuordnungen. |
| `lohn_connector` | Lohn-Connector API – Lohn-Import-Läufe (LEXWARE / externe Lohnbuchhaltung). |
| `mail_workspace` | Role-scoped ERP mail workspace API. |
| `mailkonto` | Postfaecher des Mandanten — Einrichtung, Freigaben, Testmail, Anmeldung bei Google/Microsoft. |
| `mandant_firmenangaben` | Firmenangaben des Mandanten: Name, Anschrift, USt-IdNr., Rechnungskontakt, Futtermittel-Registriernummer und |
| `margenkontrolle` | Margenkontrolle: Kalkulation des Artikels, Marge des Belegs, Nebenkostenvorgaben (Spec preisbezug, PR 3). |
| `mask_actions` | SPEC-P1-04 / UIX-053+: Mask Action CommandEndpoints mit ActionRuntime. |
| `mask_frontend_bridges` | Frontend-Pfade, die der Maskengenerator und die Fachmasken schon rufen. |
| `mask_registry` | Mask Registry API — Wave 3 AP1 |
| `mask_rollout_summaries` | Central screen-summary routes for batch mask rollouts (Waves 42–51). |
| `mask_screen_definition` | Mask ScreenDefinition API — native generator payloads. |
| `massebilanz` | Massebilanz — Periodische Mengenbilanzierung für Rohwarenbewegungen. |
| `master_data` | Master-data / Stammdaten endpoints (l3c-stammdaten) |
| `mcp_tool_registry` | MCP-ERP-TOOLS-001 — API fuer den ERP-Tool-Katalog. |
| `meldewesen_lifecycle_actions` | DOM-MEL-004 — Meldewesen Lifecycle: Intrastat, ELSTER, ATLAS. |
| `messages` | Internal messaging endpoints (l3c-nachricht) |
| `milchvieh_crosssell` | Cross-Sell-Auswertung Milchvieh (Hygiene-Bedarf + Kraftfutter-Potenzial). |
| `mobile_sync` | MOB-SYNC-001: Mobile Offline-Sync Endpoints. |
| `modules` | Runtime module visibility endpoints. |
| `nawaro` | NaWaRo CRUD endpoints for print notifications, contracts, and cultivation areas. |
| `nawaro_ernte` | KS-22: NaWaRo-Lieferungen, Uebersicht und Drucke (Ernteerklaerung, Erntemitteilung, Uebersicht). |
| `nawaro_raps` | NaWaRo Raps profile API: usage split, sustainability certificates, coproduct balances. |
| `neuro_audit` | Audit Hardening + Decision Protocol — REST API (NC-D). |
| `neuro_compensation` | Compensation Engine — REST API (NC-006). |
| `neuro_consent` | Consent Engine — REST API (NC-004). |
| `neuro_event_monitoring` | Neuro Event Bus Monitoring Surfacing - NC-G8. |
| `neuro_event_policy` | Event Schema Registry + Policy Registry -- REST API (NC-G). |
| `neuro_fast_track` | Fast Track — REST API (NC-E). |
| `neuro_guardrails` | Guardrails + PII — REST API (NC-C). |
| `neuro_interactions` | Interaction State Manager — REST API (NC-002). |
| `neuro_knowledge` | Knowledge Store REST API — NC-06. |
| `neuro_pipeline` | Neuro-Core Pipeline — REST API (NC-A). |
| `neuro_prompt_packs` | Prompt Pack Registry -- REST API (NC-G5). |
| `neuro_simulation` | Neuro Simulation Engine — REST API (NC-005). |
| `neuro_state_graph_api` | Neuro State Graph + Confidence Ledger REST API -- Lane B |
| `neuro_verification` | Neuro Verification Engine — REST API (NC-001). |
| `neuro_voice` | Voice Adapter Layer — REST API (NC-003). |
| `number_ranges` | Admin API for configurable number ranges (Debitor/Kreditor accounts, partner numbers). |
| `number_ranges_kommandos` | Nummernkreise als Fachaktion fuer Maske, CLI und MCP (Studio-Liste ``admin/nummernkreise``, 09.11.2026). |
| `nutrient_compositions` | Nutrient Composition (Düngemittel-Zusammensetzung) management endpoints. |
| `nve` | NVE / SSCC shipping-unit endpoints (l3c-nve) |
| `o2c_chain` | Order-to-Cash-Kette (DOM-SALES-004) — Angebot→Auftrag→Lieferschein→Rechnung (read-only). |
| `o2c_uat_scaffold` | O2C/P2P UAT scaffold — end-to-end process chain test data and scenario runner. |
| `op_skonto_auszifferung` | OP Skonto-Auszifferung — Offene Posten mit Skontoaufteilung ausgleichen. |
| `open_items` | Offene Posten (FIBU-AR-05): Lesen, Ausgleichshistorie und Mahnen. |
| `operational_governance` | Operational Governance API — Wave 4 AP4 |
| `operator_agent` | OPERATOR-AGENT-001 — API fuer den ERP-Operator-Agent (Proposal + LOW-Risiko-Execute). |
| `opportunities` | CRM Sales Opportunities API endpoints proxied through crm-sales. |
| `partiestamm` | Partiestamm [PAR] & Partiegruppen [PGR] — Lot-/Charge-Verwaltung. |
| `partner_bankverbindungen` | Partner-Bankverbindungen (Z1, 07.12.2026): erfassen, mit Vier Augen freigeben, sperren - die eine Quelle fuer |
| `payment_matching` | Payment Matching API |
| `payment_runs` | Payment Runs / SEPA API |
| `periodische_buchungen` | Periodische Buchungen [WZA] — Wiederkehrende FIBU-Buchungen. |
| `personal` | Personal endpoints for employee list, time entries and timesheets. |
| `personal_bewerbungen` | Bewerbermanagement — die Recruiting-Pipeline. |
| `personal_lohnabrechnung` | Lohnabrechnung — Brutto-Netto-Preview und Monats-Closeout. |
| `personal_lohnparameter` | Lohnparameter pflegen: Liste, erfassen, durch eine zweite Person freigeben (Nutzerentscheidung 01.01.2027). |
| `pick_lists` | Pick-list endpoints (l3c-pickliste) |
| `planung_kalender` | UIX-063 planning calendar API. |
| `policies` | Policy Manager API Endpoints |
| `portal_feldbuch` | Portal Feldbuch — Endpoints für den Landwirt im Kundenportal |
| `portal_handelspartner` | Own trade-partner discovery; never changes the active tenant or issues credentials. |
| `portal_innendienst` | PORTAL-INNENDIENST-001 — Innendienst-Sicht auf Kundenschlaege und Potentialanalyse. |
| `portal_intelligence` | — |
| `portal_interessent` | — |
| `portal_kundenwege` | Portalwege des Kundenportals: Uebersicht, Anfragen, Bestellungen, Rechnungen, Unterlagen, Feldbuchliste, |
| `portal_kundenzugaenge` | Kundenzugaenge des Portals: welche Anmeldung welche Kundenkonten mit welcher Portalrolle sieht (TENANT-DOC-001, |
| `portal_lohndienst` | — |
| `portal_preisspiegel` | PORTAL-PREISSPIEGEL-001 — Getreidekurs-API fuer Kundenportal und Innendienst. |
| `portal_shop` | Kundenportal Shop API Endpunkte |
| `portal_unterlagen` | Portalunterlagen pflegen (Innendienst): Zertifikate, Merkblaetter und Rundschreiben fuer alle Kunden im Portal |
| `pos_dsfinvk` | DSFinV-K-Exporte: eigener, anbieterneutraler Export (``/dsfinvk/export-datei``) und der Weg ueber den Provider. |
| `pos_fiscalization` | — |
| `pos_gutscheine` | Gutscheine der Kasse: verkaufen, pruefen, auflisten (ADR kasse-neuaufbau-20261221, Schritt K6a). |
| `pos_kassentag` | Kassentag: oeffnen, Einlage, Entnahme, Tagesabschluss und Kassenjournal (ADR kasse-neuaufbau-20261221, K4). |
| `pos_notbetrieb` | Notbetrieb der Kasse: Notbons nachreichen und Klaerliste (ADR kasse-neuaufbau-20261221, K5). |
| `pos_payments` | — |
| `pos_payments_promotions` | POS payment split and promotions preview endpoints. |
| `pos_verkauf` | Barverkauf an der Kasse (ADR kasse-neuaufbau-20261221): Bon anlegen, fuehren, bezahlen, abbrechen. |
| `position_overrides` | Commodity Position Override API (Freigabe anfordern / genehmigen / ablehnen). |
| `position_rules` | Commodity Position Rules API (No-Speculation Guard Regeln). |
| `preis_kalkulation_bridge` | Preiskalkulation der Maske ``preise/kalkulation`` (aus ``mask_frontend_bridges`` herausgeloest, 19.10.2026). |
| `preis_rabattgruppen` | Rabattgruppen und Rabattklassen — Stammdaten für die Rabattpflege. |
| `preparation_lists` | Preparation list endpoints (l3c-lager Rüstlisten) |
| `price_calculation` | Preis-Kalkulations-Engine (dynamisch). |
| `price_hedge_api` | — |
| `price_lists` | Price List management endpoints. |
| `pricing` | Pricing calculation endpoints with hierarchical cascade logic. |
| `pricing_governance` | Pricing Governance Endpoints — Wave 3 AP4 |
| `process_kernel_api` | Process Kernel API — Wave 11 |
| `process_kernel_idempotency_lists` | Idempotenz-Listen und Overview-Parity der Process-Kernel-API (Godfile-Auslagerung). |
| `process_map` | P2.1 — Workflow-Prozesskarte API. |
| `process_mining_api` | — |
| `process_mining_observation` | — |
| `process_sla` | Process SLA API — Wave 4 AP3 |
| `procurement_match` | Beschaffungs-Abgleich / 3-Wege-Match (DOM-PROC-004). |
| `production_control` | General production control worklist API. |
| `produktion_mahlbuchung` | PM-08: Mahlbuchung - Rohwarencharge vermahlen, Erzeugnisse mit Ausbeute und Verpackung buchen, stornieren. |
| `produktion_mischfutter` | Produktion – Mischfutter: Verfuegbarkeit, Rezepte & Produktionsauftraege |
| `produktion_rezepturgruppen` | Rezepturgruppen und Produktions-Schnellerfassung für Mischfutter. |
| `projection_consumer` | Projektions-Consumer API — Wave 4 AP2 |
| `projekte` | Projekte — vollständiges CRUD inkl. Aufgaben. |
| `prospecting` | Prospecting API Endpoints |
| `psm_fristen` | Pflanzenschutz-Fristen: Erfassung aus Bescheid, Arbeitsliste, Pruefung eines Verkaufsbelegs. |
| `psm_sachkunde` | PSM-Abgabe mit Sachkundepruefung: Register je Kunde und Pruefung je Beleg (Paragraf 23 Abs. 1 PflSchG; P1). |
| `psm_stamm` | Regulatorischer PSM-Stamm: Datenstaende, Zulassung zum Stichtag, wirkstoffgleiche Mittel, Import |
| `quadriga_connector` | Quadriga-Connector API – Konfiguration und Sync für Quadriga-Anbindung. |
| `quality_evidence` | INTEGRATION-EVIDENCE-BOARD-001 — GET /admin/quality-evidence/ aggregiert Qualitätsnachweise. |
| `quality_lot_binding` | Quality Lot Binding Endpoints — FEED-CHAIN-003. |
| `quality_protocols` | Quality Protocol API endpoints. |
| `query_center` | Safe user query-center API. |
| `rag` | RAG API Endpoints |
| `rations_controlling` | Daily feeding controlling API. |
| `rations_integrations` | Ration integrations: machine/lab imports and contract-gated herd-data sync. |
| `rations_lifecycle` | Feeding groups and immutable ration-version lifecycle API. |
| `rations_optimization` | Rationsoptimierung API  (GfE 2023 / DLG-Futterwerttabellen Stand Juli 2025) |
| `rations_readiness` | Feed inventory, analysis and price readiness API. |
| `rations_reference_data` | Feeding nutrient, unit and matter-basis reference API (FEED-CORE-017). |
| `rations_zugang` | Rationsoptimierung – DSGVO-Zugangsverwaltung |
| `read_model_snapshots` | — |
| `recent_documents` | Personal recent-document API. |
| `reklamation_api` | — |
| `report_print` | Report and print endpoints for traceability, weighing PDFs and labels. |
| `reporting_api` | — |
| `rfq` | Einkauf — RFQ (Request for Quotation) — Anfrageprozess |
| `rohertrag_vorgaenge` | Rohertrag je Vorgang (Z2d-4, 08.12.2026): erwartet, vorlaeufig, endgueltig - je Vorgang, Artikel, Kontrakt, Kunde, |
| `rohware_sammelabrechnung` | Rohware-Sammelabrechnung — gebündelte Abrechnung mehrerer Belege (Agrar-Spezialsoftware Feature). |
| `rohware_schema` | ROHWARE-SCHEMA-001 — Abrechnungsschema-Katalog für Rohwaren (Getreide, Raps, Mais, etc.) |
| `rohwarengruppen` | Rohwarengruppen [RWG] — Stammdaten für Rohwarenabrechnung. |
| `ruestliste` | Rüstliste (Kommissioniervorbereitung) |
| `runtime_operations` | Runtime Operations API — Wave 4 AP6 |
| `saatgut_aufzeichnungen` | Aufzeichnungen nach der Saatgutaufzeichnungsverordnung (SaatAufzV): Ein- und Ausgaenge von Saatgut (S1a). |
| `saatgut_lizenzabrechnung` | Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (S1c). |
| `saatgutberatung` | Saatgutberatung (Spec preisbezug-saatguteinheiten-20261210, PR 5): EH/ha, Bedarf, Kosten/ha, Gewicht/ha. |
| `saatzucht` | Saatzucht: Saatgutpartien mit Aufbereitung, Anerkennung und Etikett (Schritt S1b, 17.12.2026). |
| `sales_blanket_orders` | Rahmenaufträge / Abrufe (Blanket Orders) — thin-router, sqlalchemy.text(). |
| `sales_credit` | Kreditlimit-Prüfung & Billing-Status im O2C-Kontext (DOM-SALES-004.3) — read-only. |
| `sales_credit_notes` | Retouren (SALES-DLV-02/03/04). Gutschriften liegen seit BELEG-052 in DocFlow. |
| `sales_match` | Auftrag-↔-Lieferschein-Positions-Match (DOM-SALES-004.2) — read-only. |
| `sales_order_commands` | Lieferschein-Status und Preisabweichung (DOM-SALES-004) unter ``/sales/orders``; Bearbeiter aus dem Token. |
| `sales_reports` | Sales Reports and Dashboards endpoints. |
| `sales_shipping_ext` | Sales shipping extension endpoints (l3c-verkaufslieferschein extras) |
| `sanctions_compliance` | Sanctions Compliance API — Verbotsliste / Sanktionsprüfung |
| `scan` | Mobile-Scan / Barcode-Dispatch API. |
| `schaeden` | Schadenmeldungen und Versicherungsvertraege. |
| `security_monitoring` | Security monitoring surfacing for violation and block events. |
| `service_anfragen` | Service-Anfragen API — CRUD for service requests, feedback, and case closure. |
| `silo` | Silo capacity and virtual lot endpoints (AGRAR-SILO-01). |
| `silo_cells_readmodel` | UIX-081 Twin-Panel Read-Model fuer Silozellen. |
| `silo_operations_api` | — |
| `silo_target_cell` | WM-SILO-RULE-ENGINE-001 — Zielzellen-Vorschlag API. |
| `sla_escalation_api` | SLA-Eskalation API — Wave 12 |
| `stammdaten_bearbeiten` | Bearbeiten nativer Objektmasken als Fachaktion fuer Maske, CLI und MCP (STAMMDATEN-BEARBEITEN-20261019). |
| `standardartikel` | Standardrollen bei der Ersteinrichtung: Vorschlaege uebernehmen oder vorhandene Artikel zuordnen (10.12.2026). |
| `steuernachweise` | Steuerliche Nachweise (Gelangens-/Ausfuhrnachweis): offene Liste, Erfassung (Steuer-Wave C2). |
| `steuerzuordnungen` | Zuordnung Steuerkategorie -> Konten, UStVA, DATEV-BU: lesen, Entwurf pflegen, fachlich freigeben (Wave D1). |
| `stmd_duplikat` | STMD-DUP-001: Cross-Domain-Dublettenprüfung für Stammdaten. |
| `strecke_geschaefte` | KS-14/KS-17: Streckengeschaefte - Akte mit Streckennummer, Be-/Entladestelle, Spedition und Margenueberwachung. |
| `strecke_speditionen` | Strecke – Speditionen / Frachttarife nach PLZ |
| `studio_drafts` | ScreenDefinition Studio API — catalog, validate, propose, drafts. |
| `studio_native_import` | Authenticated native-mask baselines; no activation or release shortcut. |
| `stuecklisten` | Stücklisten / Rezepturen [ARTSTLI] — Artikelkomponenten-Stammdaten. |
| `subsidiary_ledger_reconciliation` | Subsidiary Ledger Reconciliation API |
| `supplier_portal` | — |
| `supply_chain` | Supply-Chain-Traceability (DOM-SUPPLY-004). |
| `supply_chain_blockchain` | — |
| `sustainability` | Sustainability API endpoints. |
| `system_metrics` | System Metrics API for AI Agents |
| `tank_adapter` | Tankanlagen adapter inbox API. |
| `tankstelle` | Tankstelle — Zapfungen und Tankbestand, vollständiges CRUD. |
| `tapi` | TAPI/Telefonie — eingehende Anrufe + Kunden-Auflösung für Click-to-Customer. |
| `tax_keys` | Tax Keys API |
| `tenant_governance` | Tenant Governance API — Wave 2 AP3-AP6 |
| `tenant_limits` | Tenant-isolated cache and rate-limit API. |
| `tenants` | Tenant lifecycle with explicit platform authority and journal preservation. |
| `terminology` | Terminology API for the Landhandel bilingual terminology registry. |
| `tours` | Tours API - Verladung/Tour Management |
| `training` | Training, qualification and onboarding CRUD endpoints. |
| `transporte` | Transporte — Fahrerverwaltung, vollständiges CRUD (mandantengefiltert, M4-LO-P0). |
| `users` | User API endpoints |
| `ust_id_pruefung` | USt-IdNr.-Pruefungen: Protokoll lesen, faellige Wiederholungen ausfuehren (Steuer-Wave B, Vorgabe Abschnitt 6). |
| `ux_overlays` | User-scoped ScreenDefinition overlays (UIX-071). |
| `ux_telemetry` | UX-Telemetrie — Omnibox-Intent-Signale (UIX-060). |
| `vat_return_export` | VAT Return Export API |
| `verladung` | Verladung — vollständiges CRUD. |
| `vermehrungsvertrag` | Vermehrungsvertrag [SAATV] — Saatgut-Anbauverträge mit Vermehrern. |
| `versandprofile` | Versandprofilstamm + Lieferavise — Belegversand-Konfiguration und Lieferavisierungen. |
| `versicherungen` | Versicherungen — vollständiges CRUD. |
| `vertraege` | Verträge API - Rahmenverträge (SQLAlchemy) |
| `vertreterprovisionen` | Vertreterprovisionsgruppen und -staffeln — Provisionsabrechnung Außendienst. |
| `vertreterprovisionen_kommandos` | Vertreterprovisionen als Fachaktion fuer Maske, CLI und MCP (Studio-Listen, 09.11.2026). |
| `vertreterstamm` | Vertreterstamm — Außendienstmitarbeiter und Vertretergruppen. |
| `waage` | Waage API Endpoints - SQLAlchemy Version |
| `waage_mobile` | WGE-MOB-001: Mobile-Sync für Waagenbelege. |
| `waagen_vorlagen` | Waagenvorlagen / Wiederholfall-Anlieferungen (Agrar-Spezialsoftware Feature). |
| `waehrung` | Standardwaehrung des Mandanten und amtliche Kurse (Nutzervorgabe 03.12.2026, app/services/waehrungskurse.py). |
| `warehouse_transfers` | Warehouse transfer & stock correction endpoints (l3c-lager) |
| `warehouse_wms` | — |
| `warehouses` | Warehouse management endpoints |
| `warengruppen` | Warengruppen 3-stufig — Hauptwarengruppe / Oberwarengruppe / Warengruppe. |
| `wartung` | Wartung / Anlagenverwaltung — vollständiges CRUD. |
| `we_re_verpflichtungen` | Liste ‚geliefert, nicht berechnet' (Z2d, 08.12.2026): WE/RE-Positionen aus bestaetigten Streckenlieferungen. |
| `webhook_system` | Outbound Webhook Registration |
| `webhooks` | Webhook management endpoints (l3c-webhook) |
| `webshop_integration` | B2B webshop integration endpoints. |
| `webshop_kommandos` | Webshop-Anbindung als Fachaktion fuer Maske, CLI und MCP (Studio-Listen, 09.11.2026). |
| `websocket` | WebSocket Endpoints |
| `weighing_tickets` | Weighing tickets endpoints (l3c-wiegeschein) |
| `wf_cockpit_persist` | WF-COCKPIT-PERSIST-001 — DB-backed Cockpit API (Dead-Letter + Detail). |
| `wf_trigger` | WF-TRIGGER-001: Status-Trigger → Folgeaktion-API. |
| `whatsapp_intake` | WhatsApp Bestell-Inbox — eingehende Freitext-Bestellungen erfassen & bestätigen. |
| `whatsapp_notify` | WA-NOTIFY-001 — Ausgehende WhatsApp Push-Benachrichtigungen |
| `whatsapp_webhook` | WA-AGENT-001/WA-NOTIFY-001 — WhatsApp Webhook + Dev-Simulator Endpoints |
| `workflow_cockpit` | Workflow cockpit API. |
| `workflow_runtime` | Workflow Runtime API — Wave 4 AP1 |
| `workflow_simulation` | — |
| `workflow_template_marketplace` | — |
| `zahlungsbedingungen` | Zahlungsbedingungen [ZABD] — Zahlungsziel, Skonto, Zahlungsart. |
| `zertifikate` | Zertifikate (Bio, QS, GlobalG.A.P. ...) im Mandanten. |
| `zinsabrechnung` | Zinsabrechnung — Zinsen auf Rohware-Einlagerungskontrakte. |
| `zu_abschlaggruppen` | Zu-/Abschlaggruppen [ZAGR] und Zu-/Abschlagklassen [ZAKL] — Konditionsstammdaten. |
| `zusammenfassende_meldung` | Fachliche Bestätigung und Vorschau zur Zusammenfassenden Meldung. |
