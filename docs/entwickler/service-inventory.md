---
title: Service-Inventar
type: reference
audience: [entwickler, qa]
owner: Cursor
status: aktiv
last_reviewed: 2027-01-02
version: 3.0.0
description: Vollständiges Inventar aller Backend-Service-Module mit Kurzbeschreibung. Beschreibungen sind aus den Modul-Docstrings extrahiert.
---

# Service-Inventar

> Automatisch generiert via `python scripts/generate_code_inventories.py`. **Nicht manuell bearbeiten.**

Vollständiges Inventar aller Backend-Service-Module mit Kurzbeschreibung. Beschreibungen sind aus den Modul-Docstrings extrahiert.

## Service-Module

| Modul | Beschreibung |
|---|---|
| `accounting_export_profiles` | Canonical tax-advisor export profiles. |
| `action_execution_mutations` | Nachgelagerte Schreibpfade fuer ActionExecutionService (Wave-17/18). |
| `admin_core_service` | Service layer for the core admin domain. |
| `agent_autonomie` | Agent Trust & Autonomy Engine (ADR-086 "Risk-based Autonomous ERP", Entwurf mit gesonderter Freigabe). |
| `agent_pruefagenten` | Unabhaengige Pruefagenten (ADR-086): zusaetzliche fachliche Kontrolle vor einer autonomen Ausfuehrung. |
| `agrar_contract_service` | Service layer for Agrar contract management and allocation logic. |
| `agrar_drying_rule_service` | Service layer for Agrar Drying Rule Sets, Lookup Rows, and Factor Ranges. |
| `agrar_partie_aggregate_service` | DOM-AGRAR-004.2 — Partie-Aggregations-Service (Ernteannahmen → Partie). |
| `agrar_selbstabrechnung_lifecycle_service` | DOM-AGRAR-004.4 — Selbstabrechnung-Lifecycle-Service (Status-Maschine + Storno). |
| `agrar_settlement_service` | Service layer for Agrar self-billing settlements (AGRAR-SET-01). |
| `agrar_trocknung_abrechnung_service` | DOM-AGRAR-004.3 — Trocknungsabrechnung-Service. |
| `agri_flush_booking` | Physical flush transfer, sharing the caller's transaction and trusted tenant. |
| `agri_lot_link_booking_service` | WM-AGRI-LOT-LINK-001: Waage/WE-Lot in Materialfluss-Silozelle buchen. |
| `agri_material_flow_trace_integration` | WM-AGRI-CHAIN-002 — Materialfluss ↔ Lieferketten-Log + Outbox. |
| `agri_qs_workflow_service` | WM-AGRI-QS-003: QS-Workflow fuer Silo-Lots mit Audit-Rueckkopplung. |
| `agri_silo_lot_link_service` | WM-AGRI-LOT-LINK — Sync silo_lots (DOM-SUPPLY) ↔ silo_cells (Materialfluss-Graph). |
| `agri_silo_material_flow_service` | Agrar-Siloanlagen und Materialfluss (Knoten/Kanten) — WM-AGRI-SILO-001. |
| `agribusiness_service` | Service layer for compat agribusiness/setup/management domain routes. |
| `ai_data_classification_service` | P2.3 — Lokale KI-Datenklassen fuer VALEO NeuroERP. |
| `ai_engineering_metrics_service` | P2.2 — Produktivitaetsmetriken fuer AI-Engineering in VALEO. |
| `annahme_service` | Service layer for compat Annahme (goods intake) and LKW queue routes. |
| `ap_invoice_approval_service` | AP review before posting; every adapter uses the same locked transaction. |
| `ap_invoice_kernel_posting` | Kernel adapter: same AP posting command, transaction owned by caller. |
| `archive_service` | Archive Service |
| `article_image_enrichment` | Article Image Enrichment Service |
| `article_import` | FSX-ARTIKEL-IMPORT — kanonisches Zwischenformat fuer den Artikelstamm. |
| `article_units_bridge` | Bruecke vom Importformat in das Mengenmodell. |
| `articles_service` | Helper functions for the Articles domain. |
| `artikel_kennungen` | Kennungen des Artikels (ADR artikelvarianten-katalogquellen-20261215, Punkt 8; Schritt A1). |
| `artikel_pflichtdokumente` | Pflichtdokumente des Artikels und ihre Beilage zu Belegen (ADR artikelvarianten-katalogquellen-20261215, Punkt 31). |
| `artikel_protokoll` | Aenderungsprotokoll des Artikelstamms (ADR artikelvarianten-katalogquellen-20261215, Punkt 15; A2a). |
| `artikel_rollen` | Rollen eines Artikels, mehrfach (ADR artikelvarianten-katalogquellen-20261215, Punkt 12; Schritt A3). |
| `artikel_vorlagen` | Merkmale, Artikelvorlagen und Varianten (ADR artikelvarianten-katalogquellen-20261215, Punkte 1-6; A2a). |
| `atlas_customs_service` | ATLAS Zollausfuhr Service — Implementierung nach Zollkodex der Union (UZK). |
| `audit_hardening` | Audit Hardening Service — NC-D1/D2 |
| `auftrag_lesewege` | SQL-Bausteine fuer Leser des Verkaufsauftrags in DocFlow (BELEG-052 S4). |
| `bedarfsdeckung_service` | Bedarfsdeckungs-Cockpit (Durchdringungs-CRM) — „Die Lücke ist das Vertriebsobjekt". |
| `beleg_abladestellen` | Lieferadresse und Abladestelle im Beleg (Nutzervorgabe 02.12.2026). |
| `beleg_anlage` | Belege aus Fachwegen anlegen: immer in DocFlow (BELEG-052 Stufe 3, Nutzerentscheidung 08.11.2026). |
| `beleg_artikel` | Artikel in der Belegposition: schnelle Auswahl und Vorbelegung (Nutzervorgabe 02.12.2026). |
| `beleg_druck` | Belegdruck: ein PDF je DocFlow-Beleg aus dem Belegvertrag (BELEG-052 Stufe 2b, 09.11.2026). |
| `beleg_erechnung` | E-Rechnung (XRechnung 3.0, UBL 2.1) aus dem DocFlow-Beleg (BELEG-052 Phase 2, 10.11.2026; Gutschrift 389 seit 15.12.). |
| `beleg_kopfauswahl` | Kopffelder des Belegs als Auswahl aus den Stammdaten (Nutzervorgabe 03.12.2026). |
| `beleg_liste` | Belegliste aus DocFlow: eine Quelle fuer Maske (Familie ``beleg-liste``), CLI, MCP (``beleg_suchen``) und REST. |
| `beleg_nummernreservierung` | Belegnummern beim Einstieg reservieren - lueckenlos (Nutzervorgabe 02.12.2026, GoBD). |
| `beleg_positionsauswahl` | Felder der Belegposition als Auswahl (Nutzervorgabe 03.12.2026). |
| `beleg_umrechnung` | Belege in fremder Waehrung: steuerliche Umrechnung bei der Freigabe festhalten (Nutzervorgabe 03.12.2026). |
| `bestandsbewertung` | Bestandsbewertung zum gleitenden Durchschnittspreis (Nutzerentscheid 24.11.2026, HGB § 240 Abs. 4 / § 256). |
| `bestandsbuchung_schluessel` | Buchungsschluessel: eine Bestandsbewegung je fachlichem Vorgang (Schnitt 2b-2, 24.11.2026). |
| `bestandssperre` | Eine Sperre je Lager fuer jede Bestandsbuchung (LG-05, 27.12.2026). |
| `bestell_kommunikation_service` | Kommunikation zu einer Bestellung (Reiter "Kommunikation") - nur noch lesend. |
| `bewerbung_einwilligung_service` | Erteilen und Widerrufen der Aufbewahrungs-Einwilligung. |
| `bewerbung_loeschlauf_service` | Der Loeschlauf fuer Bewerberdaten. |
| `bewerbung_service` | Bewerbungspipeline — ein Woerterbuch mit Uebergaengen und ein ehrlicher Fehler. |
| `billing_batch_service` | Billing-batch orchestration over canonical invoice and self-billing sources. |
| `branchenprofil_warengruppen` | Branchenprofil Agrarhandel: Warengruppen-Hierarchie als Vorschlag der Ersteinrichtung (Vorgabe 10.12.2026). |
| `business_partner_service` | Service layer for BusinessPartner aggregate management. |
| `calendar_projection_service` | UIX-063 planning calendar projections. |
| `case_management` | Case Management Service — NC-08 |
| `closing_checklist_validation` | Server-owned closing checks; persisted template text is never executable SQL. |
| `closing_checklists_service` | Schemas and helpers for the Closing Checklists domain (FIBU-CLS-01). |
| `command_handlers_finance` | AP kernel transport delegates to the same tenant-bound domain commands. |
| `command_handlers_procurement` | Domain-Mutationen fuer Process-Kernel-Commands (Einkauf). |
| `command_idempotency` | Transaction-bound replay helpers for versioned domain commands. |
| `compat_helpers` | Shared helpers for compat service classes. |
| `compensation_engine` | Compensation Engine — NC-006 |
| `competitor_monitor` | Competitor Price & Image Monitoring Service |
| `complaint_list_read` | Tenant-scoped projection for the complaint list. |
| `compliance_artikel_sperre` | Artikelsperre - ein Ort fuer den Zustand, einer fuer die Geschichte (Plan 15.12.2026, Paket 2.1). |
| `compliance_pcn_lifecycle_service` | DOM-COMPLIANCE-004.2 — PCN-Meldung Lifecycle Service (Status-Maschine). |
| `compliance_service` | Helpers and PDF builder for the Compliance domain. |
| `compliance_vvvo_sachkunde_service` | DOM-COMPLIANCE-004.3 — VVVO-Prüfung + Sachkunde-Ablauf-Monitoring. |
| `connector_config` | Per-Tenant-Konfiguration der Auto-Capture-Connectoren (STT + IMAP). |
| `consent_engine` | Consent Engine — NC-004 |
| `contract_engagement_service` | Kontrakt-Engagement & Kontraktmahnung (DOM-CON-004.3). |
| `contract_fixing_service` | Kontrakt-Fixierung & MATIF-Bewertung (DOM-CON-004.2). |
| `contract_fulfillment_service` | Kontrakt-Erfüllungsstand (DOM-CON-004). |
| `contract_settlement_service` | Kontrakt-Settlement-Übergabe & Storno (DOM-CON-004.4). |
| `controlling_abweichung_service` | DOM-CONTROLLING-004.3 — Plan/Ist-Abweichungsanalyse Service. |
| `controlling_budget_lifecycle_service` | DOM-CONTROLLING-004.2 — Budget Lifecycle Service (Statusmaschine). |
| `controlling_kostenstellen_abschluss_service` | DOM-CONTROLLING-004.4 — Kostenstellen-Abschluss Service. |
| `controlling_service` | Service layer for Controlling module (KPIs, Dashboards, Widgets, Timeseries, Actions). |
| `crm_activity_service` | Canonical CRM activity commands v1; transports never own business writes. |
| `crm_auto_capture_service` | Automatische Kontakt-Erfassung (KIM-AUTOCAPTURE). |
| `crm_capture_inbox_service` | Klärfall-Inbox für nicht zuordenbare Auto-Captures (KIM). |
| `crm_compat_service` | Service layer for compat CRM domain routes. |
| `crm_contact_ext_service` | Ansprechpartner-Erweiterung (KIM-S4): Werbe-/Marketingpräferenzen + Pseudonymisierung. |
| `crm_duplicate_service` | Kunden-Dubletten-Erkennung (DOM-CRM-004). |
| `crm_gift_service` | Kunden-Präsente (KIM-S3) — kundenbezogene Geschenke-PR mit Jahr-/AP-Filter. |
| `crm_kontakt_service` | Kunden-Kontakte (Kontakthistorie + Wiedervorlage) für das Kunden-Cockpit. |
| `crm_kunden_map_service` | CRM-Kundenkarte — alle Kunden (public.kunden) als GeoJSON-POIs. |
| `crm_lead_gen_service` | CRM Lead-Generierung — region-universale Lead-Kandidaten aus offenen Quellen. |
| `crm_lead_service` | The lead mask and qualification use the INTERESSENT-IST-LEAD register. |
| `crm_merge_service` | Kunden-Zusammenführung (DOM-CRM-004.2). |
| `crm_notification_service` | CRM-Benachrichtigungen — internes In-App-Postfach + externe Fachberater-Mail. |
| `crm_opportunity_reference` | Shared tenant-checked opportunity reference resolution for every activity adapter. |
| `crm_ownership_service` | Kunden-Ownership (DOM-CRM-004.3) — Zuordnung & Übergabe. |
| `crm_segment_service` | Canonical, tenant-scoped CRM segment data and bounded membership evaluation. |
| `customer_mandate_audit` | Tenant-scoped audit events for mandate decisions. |
| `customer_mandate_policy` | Fail-closed contract for customer mandates in feeding advice. |
| `customer_master_profile_service` | Tenant-scoped customer master profile; mutations stay within the caller's transaction. |
| `customer_reference` | Referenzen in Maskenkoepfen lesbar machen. |
| `customer_sales_eligibility` | CRM-Kunde ↔ Business-Partner: Sperr- und Lieferfähigkeit für Verkaufsbelege. |
| `customer_service` | Service layer for CRM Customer management (crm-core + monolith bridge). |
| `dienst_ankuendigung_versand` | Dienstankuendigungen per Mail an die Lohnzustaendigen und den Steuerberater eines Mandanten (02.01.2027). |
| `dienst_ankuendigungen` | Dienstankuendigungen: geaenderte Lohnparameter den Mandanten melden, Kenntnisnahme je Mandant (01.01.2027). |
| `doc_nachweisraum_lifecycle_service` | DOM-DOC-004.2 — Dokumenten-Nachweisraum Lifecycle (Upload/Freigabe/GoBD). |
| `docflow_artifact_service` | Artefakt-Upload, Versionierung & Freigabe (DOM-DOC-004.2). |
| `docflow_belegadapter` | DocFlow-Belege in der Form des Belegvertrags (BELEG-011). |
| `docflow_belegaktionen` | Aktionen der Belegmaske auf den Kommandos von DocFlow und der Approval Engine (BELEG-021). |
| `docflow_create_command` | Atomic, actor/content-bound DocFlow creation using existing replay storage. |
| `docflow_creation_context` | Tenant-bound partner references for registered document creation screens. |
| `docflow_evidence_service` | Dokument-Nachweisraum (DOM-DOC-004) — GoBD-Artefakt-/Vorgangs-Sicht. |
| `docflow_followup_service` | Bescheid/Rückmeldung & Wiedervorlage am Vorgang (DOM-DOC-004.3). |
| `docflow_freigabe` | DocFlow-Belege an der zentralen Approval Engine (APPROVAL-001). |
| `docflow_gobd_service` | GoBD-Exportpaket & DMS-/Paperless-Liveprobe (DOM-DOC-004.4). |
| `docflow_lagerzugang` | Lagerzugang des DocFlow-Wareneingangs (BELEG-052 Phase 3b, 10.11.2026). |
| `docflow_return_service` | Document-return worklist on top of canonical Docflow headers and artifacts. |
| `docflow_screen_provenance` | Verified screen provenance stored in the existing immutable document command log. |
| `docflow_service` | Service layer for the canonical Docflow command pipeline (DOCFLOW-P0-01..03). |
| `docflow_source_proposals` | Read-only source proposals over existing contracts and customer-owned stock. |
| `docflow_update_command` | Versioned, replay-safe DocFlow editing in the existing document transaction. |
| `document_allocation_service` | FSX-MENGENMODELL — Zuordnen von Teilmengen zwischen Belegpositionen. |
| `document_control_projection` | Project document-control exceptions from canonical source documents. |
| `document_control_service` | Central document-control exception worklist (Beleg-Kontrolle). |
| `ebilanz_xbrl_service` | Real simple-fact XBRL drafts; neither tax-rule validation nor ELSTER submission. |
| `einkauf_compat_service` | Service layer for compat einkauf domain routes. |
| `einvoice_generator` | E-Rechnung XRechnung/ZUGFeRD Generator (EN 16931). |
| `einvoice_validierung` | Referenzvalidatoren fuer E-Rechnungen (Qualitaetsprinzip 07.12.2026): KoSIT fuer XRechnung/EN 16931, Mustang |
| `erechnung_steuer` | EN-16931-Steuerangaben der E-Rechnung aus der festgehaltenen Steuerentscheidung (Vorgabe 07.12.2026). |
| `ers_ernte` | ERS ueber Docflow aus der Ernteannahme (Nutzerentscheidung 10.12.2026, Plan z2-referenzanalyse-we-re.md Abschnitt 10). |
| `esg_footprint_service` | ESG-CO2e-Fussabdruck je Charge (UIX-082) — auditierbarer Berechnungskern. |
| `etikettendruck_service` | Drucker und Druckauftraege — ein Auftrag, der gespeichert ist. |
| `eudr_register_service` | EUDR-Register — die gemeinsame Mitte der drei Wege. |
| `event_schema_registry` | Event Schema Registry — NC-G1 |
| `external_mock_harness_service` | EXTERNAL-MOCK-HARNESS-001 — Simulierte Responses fuer externe Systeme. |
| `fast_track` | Fast Track Classifier + Router — NC-E1/E2 |
| `feed_inventory_link_service` | FEED-CHAIN-004: Einzelfuttermittel ↔ domain_inventory.articles + Bewegungsbelege. |
| `feed_production_chain_service` | Produktion→Charge-Durchstich Mischfutter (FEED-CHAIN-001) — durchgängig. |
| `feed_produktion_lifecycle_service` | DOM-FEED-PROD-004.2 — Mischfutter Produktions-Lifecycle (Rezeptur→Charge→Freigabe). |
| `feed_rezeptur_service` | DOM-FEED-PROD-004.3 — Rezeptur-Verwaltung (Freigabe + Versionierung). |
| `feeding_actual_measure_service` | Versioned deviation policies, findings and human-created measures. |
| `feeding_actual_service` | Append-only component actual-feeding command and variance projection. |
| `feeding_assist_service` | Deterministische Assistenz (FEED-AI-046). |
| `feeding_business_service` | Feeding businesses, farm sites, herds and business grants (FEED-CORE-015). |
| `feeding_consulting_report_service` | Reproducible report-draft projection for consulting cases. |
| `feeding_consulting_service` | Beratungsfaelle und Beobachtungen (FEED-CONS-031). |
| `feeding_feed_analysis_service` | Application service for tenant-safe, versioned feed analyses. |
| `feeding_feed_catalog_service` | Application service for the canonical, versioned feeding feed catalog. |
| `feeding_herd_snapshot_service` | Gruppenhistorie aus Herd-Deltas (FEED-HERD-043). |
| `feeding_import_monitor_service` | Integrationsmonitor: Importvorschau, Quarantaene und kontrollierte Uebernahme |
| `feeding_measure_lifecycle_service` | Transactional lifecycle, overdue notification and history for feeding measures. |
| `feeding_mixer_service` | Mischtechnik bidirektional (FEED-INT-035). |
| `feeding_plan_service` | Transactional feeding-plan publication service. |
| `feeding_ration_editor_service` | Rationseditor: Draft-Bewertung gegen Katalog und Bedarfsprofil (FEED-EDITOR-021). |
| `feeding_ration_template_service` | Commands for immutable ration templates and read model for the feeding business file. |
| `feeding_recipe_service` | Bidirektionaler Kundenrezeptur-Kreislauf (FEED-RECIPE-052). |
| `feeding_reports_service` | Revisionssichere Berichte (FEED-REP-039). |
| `feeding_requirements_service` | Bewertungssysteme, Bedarfsprofile und Solverlauf-Dokumentation (FEED-CORE-020). |
| `feeding_supply_service` | Plan-bound supply projection and controlled procurement handoff. |
| `finance_belegbuchung` | Finance bucht, was die belegfuehrenden Domaenen freigeben: Gutschriften und Storno der Eingangsrechnung. |
| `finance_clearing_service` | Zahlungseingang / OP-Auszifferung (DOM-FIN-004.3). |
| `finance_closing_service` | FIN-ABSCHLUSS-STUBS-001 — GoBD-taugliche Periodenabschluss-Fachlogik. |
| `finance_datev_service` | DATEV-Export (DOM-FIN-004.5). |
| `finance_dunning_service` | Mahnlauf & Mahnstufen-Eskalation (DOM-FIN-004.2). |
| `finance_eingangsrechnung_buchung` | Eingangsrechnung buchen: Aufwand und Vorsteuer je Steuerschluessel im Soll, Kreditor brutto im Haben. |
| `finance_freigabe` | Die Buchungswege neben DocFlow an der zentralen Approval Engine (APPROVAL-001). |
| `finance_mahnstufe_service` | Mahnstufe eines offenen Postens: eskalieren und Verlauf - ueber den einen Mahnweg (M3, 23.11.2026). |
| `finance_op_service` | Offene-Posten-Cockpit / OP-Aging (DOM-FIN-004). |
| `finance_period_service` | Periodenabschluss & Storno-Konsistenz (DOM-FIN-004.4). |
| `finance_ratenzahlung_service` | DOM-FINANCE-004.3 — Ratenzahlungsplan-Lifecycle Service. |
| `finance_read_model_service` | Service layer for Finance Read-Models (cockpit KPI projections). |
| `finance_saldenvortrag_service` | Saldenvortrag ins neue Geschaeftsjahr (M3, 23.11.2026). |
| `finance_sepa_service` | DOM-FINANCE-004.2 — SEPA-Zahlungsträger Service (Mandate + Batch-Export). |
| `finance_transaction_service` | Service layer for finance journal entry and posting operations. |
| `fints_connector` | FinTS/HBCI Bank-API Connector (§ 25a KWG, PSD2). |
| `foreign_goods_worklist_service` | Governed operator projection over canonical foreign-goods storage records. |
| `frachtabrechnung` | LO-10: Frachtabrechnung mit dem Spediteur - Sammelabrechnung ueber mehrere Touren und Gutschrift. |
| `frachtbrief_service` | Frachtbrief als Transportbeleg der Sendung, nicht als Lieferschein. |
| `freigabe_engine` | Die zentrale Approval Engine (APPROVAL-001). |
| `funktionale_gruppen` | Funktionale Gruppen des Artikels (ADR artikelmodell-20261210 Punkt 3; Plan 15.12.2026, Paket 2.2). |
| `futtermittel_etikett` | PM-13: Etikett einer produzierten Mischfuttercharge nach VO (EG) 767/2009 (Art. 11, 15-17, Anhaenge I, IV, VI, VII). |
| `gap_analytics` | GAP-Analytik: Trend-/Wachstumsabschätzung aus mehreren Jahrgängen. |
| `gap_pipeline` | GAP (Gemeinsame Agrarpolitik) ETL-Engine. |
| `gap_pipeline_service` | Service layer for the GAP (Gemeinsame Agrarpolitik) ETL pipeline endpoints. |
| `gap_progress` | In-process job- and progress-tracking for the GAP ETL pipeline. |
| `gdpr_request_processor` | Explicit CRM-subject processing; never substitutes a system-user lookup. |
| `gebinde_aufloesung` | Gebinderechnung mit Stammdaten - der eine Weg fuer Einkauf, Verkauf, Lager, Waage, Fakturierung, Bewertung. |
| `genossenschaft_ergebnisverwendung_service` | Ergebnisverwendungslauf einer eG - Zustaende, Kontrollen und Buchungen (M3, ADR-087, Schnitt 4). |
| `genossenschaft_mitgliederabrechnung_service` | Mitgliederabrechnung einer eG: Dividende und Rückvergütung je Mitglied, Steuerabzug, Zuschreibung, Auszahlung |
| `genossenschaft_nebenbuch_service` | Mitglieder-Nebenbuch einer eG: Geschaeftsguthaben je Mitglied aus Einzelbewegungen (M3, ADR-087). |
| `genossenschaft_rueckverguetung_service` | Genossenschaftliche Rückvergütung aus dem Hauptbuch ermitteln und buchen (M3, ADR-087, Schnitt 5). |
| `genossenschaft_satzung_service` | Satzungsprofile und Kontenrollen einer eG - Ablage und Pruefung (M3, ADR-087). |
| `genossenschaft_service` | Mitgliederregister einer eG — eine Wahrheit uber den Anteilsbestand. |
| `genossenschaft_spiegel_service` | Ruecklagen- und Mitgliederkapitalspiegel einer eG je Geschaeftsjahr (M3, ADR-087, Schnitt 9). |
| `geo_pipeline` | Geo-Pipeline – Betriebsadressen → Koordinaten für den Außendienst-Viewer. |
| `governance_beschluss_service` | Beschlussverwaltung des Governance-Kerns: Organe, Mandate, Sitzungen, Beschluesse und ihre Wirksamkeit (ADR-089). |
| `guardrails` | Guardrails Service — NC-C3 |
| `gutschrift_docflow` | Verkaufsgutschrift in DocFlow (BELEG-052, 09.11.2026: DocFlow einziger Belegspeicher). |
| `harvest_acceptance_service` | Service layer for Harvest Acceptance (Ernte-Annahme) CRUD operations. |
| `hr_row_delete_commands` | Versioned, transaction-bound deletion for HR rows; no transport registration. |
| `hrm_abwesenheit_service` | — |
| `hrm_zeiterfassung_service` | DOM-HRM-004.2 — HRM Zeiterfassung Lifecycle (Einstempeln/Ausstempeln/Korrektur). |
| `integration_bootstrap` | — |
| `interaction_state_manager` | Interaction State Manager — NC-002 |
| `interessent_service` | Interessenten — und zwar die, die es gibt. |
| `inventory_auxiliary_service` | Controlled inventory count exports, checks, valuation and opening balances. |
| `inventory_balance_reconciliation` | Abstimmbericht fuer das Bestandshauptbuch (DOM-INV-006). |
| `inventory_compat_service` | Service layer for compat inventory (lager) and futter domain routes. |
| `inventory_correction_service` | DOM-INV-004.4 — Bestandskorrektur-Storno-Service. |
| `inventory_count_close_service` | DOM-INV-004.3 — Inventur-Differenzbeleg-Service. |
| `inventory_count_sheet_command` | Versioned count-sheet creation shared by REST, UI, CLI and MCP. |
| `inventory_document_reference` | Belegbezug einer Bestandsbewegung — kanonisch und historisch. |
| `inventory_lot_trace_service` | DOM-INV-004.2 — Chargen-/MHD-Traceability Service (FEFO). |
| `inventory_movement_direction` | DOM-INV-005: kanonische Bewegungsrichtung fuer inventory_stock_movements. |
| `inventory_schwund` | Tatsaechlicher physischer Schwund als eigene Warenbewegung (Abrechnungsmodell A-D, Nutzerentscheidung 08.12.2026). |
| `inventory_stock_balance` | Bestandssaldo aus inventory_stock_movements. |
| `iso20022_validierung` | SEPA-Dateien gegen das offizielle ISO-20022-Schema pruefen (Qualitaetsprinzip 07.12.2026: Referenzvalidatoren). |
| `ist_aggregation_service` | Echte Ist-Belegaggregation für das Bedarfsdeckungs-Cockpit. |
| `kaeufer_klassifikator` | Austauschbare Käufergruppen-Klassifikatoren (regelbasiert / KI). |
| `kaeufer_signal_service` | Aggregiert echte Verhaltenssignale je Betrieb (und je Produktgruppe) aus den |
| `kaeufergruppe` | Käufergruppen-Modell + realistisch gewinnbare Bedarfslücke (Durchdringungs-CRM). |
| `knowledge_store` | Knowledge Store — NC-06 |
| `kontrakt_disposition_service` | Abruf kontrahierter Mengen — eine Wahrheit uber Freigabe und Menge. |
| `kontrakt_movement_sync` | Automatic Kontrakt-Movement synchronization. |
| `kontrakt_position_service` | Rohwaren-Positionsmonitor: Long/Short-Berechnung pro Artikel. |
| `kontrakte_adapters` | — |
| `kontrakte_service` | — |
| `kontrollkorb` | Lesemodell des Pruefkorbs (FIN-CONTROL-002): Arbeitsliste und Lagebild fuer den Controller. |
| `kunden_anruf` | Waehlen aus der Kundenakte mit Kontaktprotokoll (M4 CRM-Paritaet, 24.12.2026). |
| `kunden_backfill` | Phase 2D Schritt 3: Backfill public.kunden -> Domänensatelliten. |
| `kunden_dossier` | KI-Zusammenfassung der Kundenakte (M4 CRM-Paritaet, 24.12.2026). |
| `kunden_geocode_service` | Befüllt public.kunden_geo mit präzisen Koordinaten je Kunde. |
| `kunden_leads_standort` | Register "Leads und Standort" der Kundenakte (M4 CRM-Paritaet, 24.12.2026). |
| `kunden_merge` | Kunden/Business-Partner-Merge — Dry-Run / Reconciliation (Phase 2A). |
| `kunden_stammblatt` | Kundenstammblatt als PDF (M4 CRM-Paritaet "Kundenakte drucken", 24.12.2026). |
| `kunden_unterlagen` | Unterlagen der Kundenakte: ablegen, ansehen, entfernen (M4 CRM-Paritaet, 24.12.2026). |
| `kundenerklaerungen` | Kundenerklaerungen (Auftrag 27.12.2026, Migration ``kundenerklaerungen_20261227``). |
| `l3_report_catalog_service` | Fixed L3 report catalog with shared sums, export and document drilldown. |
| `lagergeld_rechnung` | Lagergeld als Ausgangsrechnung an den Einlagerer (M3, 24.11.2026). |
| `legacy_interface_adapter_service` | Versioned, non-executing adapter framework for L3 Standard and Unimet. |
| `lieferschein_pdf` | Lieferschein PDF Generator |
| `list_experience_metrics` | Read-only list metrics shared across registered human/MCP/CLI projections. |
| `list_presets` | Registered read-only list selectors, shared by REST, MCP and CLI. |
| `lkv_pipeline` | LKV-Pipeline – Download der LKV-Weser-Ems-Jahresberichte (Milchleistungsprüfung). |
| `llm_gateway` | Anbieterunabhängiges LLM-Gateway. |
| `loeschlauf` | Loeschlauf mit Vier-Augen-Freigabe (M7 Loeschkonzept, Nutzerentscheid 26.11.2026). |
| `loeschpruefung` | Loeschpruefung nach den Aufbewahrungsfristen (M7 Loeschkonzept, 26.11.2026) - Bericht, loescht nie. |
| `logistics_disposition_service` | DOM-LOG-004.2 — Tour-Dispositions-Service (Kapazität + Zeitfenster). |
| `logistics_epod_service` | DOM-LOG-004.3 — ePOD-Lifecycle-Service (Ablieferungsbeleg → Settlement). |
| `logistics_fahrzeugakte_pdf` | Kompakte Druckfassung der Fahrzeugstammdaten. |
| `lohn_parameter_pflege` | Pflege der Lohnparameter: erfassen und durch eine zweite Person freigeben (Nutzerentscheidung 01.01.2027). |
| `lohn_parameter_service` | Lohnparameter aus ``domain_hr.lohn_parameter`` fuer einen Abrechnungsmonat (Nutzerentscheidung 01.01.2027). |
| `lohn_service` | Payroll calculation and closeout contracts. |
| `made_by_studio_gates` | Made-by-Studio Qualitätsgates A–C und E für registrierte ScreenDefinitions. |
| `mahlbuchung` | PM-08: Mahlbuchung - eine Rohwarencharge vermahlen, mehrere Erzeugnisse mit Ausbeute und Verpackung buchen. |
| `mail_ingest_service` | Server-seitiger IMAP-Mail-Ingest (per Tenant konfiguriert). |
| `mail_versand` | E-Mail-Versand ueber SMTP — wirklich, oder mit klarer Absage. |
| `mail_workspace_service` | Role-scoped ERP mail workspace on top of the canonical IMAP ingest. |
| `mailkonto_service` | Postfaecher des Mandanten: ausgehende E-Mails ueber seinen eigenen Dienst. |
| `mandantenantrag` | Mandanten-Selbstanlage mit Freigabe durch eine Person (M8, 26.11.2026). |
| `margenkontrolle` | Margenkontrolle in Artikelmaske, Angebot und Auftrag (Spec preisbezug-saatguteinheiten-20261210, PR 3). |
| `mask_action_runtime_service` | SPEC-P1-04 — gemeinsame ActionRuntime für Mask-CommandEndpoints. |
| `mask_commands` | Statusaktionen einer Maske als Kommando-Weg (MASK-COMMANDS-ROLLOUT-20261019). |
| `mask_data_read` | Shared GET-source access for Human, CLI and MCP; no SQL or alternate business rights. |
| `mask_rollout_summary_service` | Data service for batch mask rollout screen-summary endpoints (Waves 42–51). |
| `mask_table_query` | Deterministic table projection; all channels share this implementation. |
| `mcp_beleg_tools` | Lesende MCP-Werkzeuge fuer Belege (BELEG-013). |
| `mcp_execution_service` | Authenticated ERP adapters; a catalog entry alone never enables execution. |
| `mcp_mask_actions` | Generische MCP-Werkzeuge fuer Maskenaktionen — eine Fachaktion, derselbe Kommandoweg wie die Maske. |
| `mcp_studio_authoring` | Studio-Authoring fuer Agenten (MCP/CLI): ein LLM baut Masken nur ueber Studio, nie daran vorbei. |
| `mcp_studio_plans` | Versioned Studio-authoring capability; only the registered HTTP command writes. |
| `mcp_tool_registry_service` | MCP-ERP-TOOLS-001 — Rollenbasierter ERP-Tool-Katalog fuer Agent-Zugriff. |
| `mcp_write_capability` | Freigabe generischer Agenten-Schreibwege (MCP ``mask.action.execute`` und Kommandowege mit Agentenpruefung). |
| `meldewesen_lifecycle_service` | DOM-MEL-004.2 — Meldewesen Lifecycle (Intrastat/ELSTER/ATLAS — extern gegated). |
| `mengeneinheiten_grund` | Mitgelieferte Grundmengeneinheiten (a.eins: "die gaengigsten Mengeneinheiten werden als Grundeinheit mit |
| `milchvieh_crosssell_service` | Cross-Sell-Auswertung Milchvieh: Hygiene-Bedarf + Kraftfutter-Potenzial. |
| `mobile_sync_service` | MOB-SYNC-001: Mobile Offline-Sync Service. |
| `nats_event_handlers` | NC-G3 -- Core NATS event handlers. |
| `nawaro_ernte` | KS-22: NaWaRo-Lieferungen, Uebersicht, Ernteerklaerung und Druckmitteilung aus den Ernteannahmen. |
| `neuro_decision_protocol` | Neuro Decision Protocol — NC-D3 |
| `neuro_simulation_engine` | Neuro Simulation Engine — NC-005 |
| `neuro_tool_broker` | Neuro Tool Broker - NC-A6 / NC-A7 |
| `neuro_tool_execution` | Neuro Tool Execution Service - NC-A7 |
| `neuro_verification_engine` | Neuro Verification Engine — NC-001 / Wave 2 |
| `notification_service` | Notification Service |
| `number_range_service` | Configurable number range service for Debitor/Kreditor accounts and partner numbers. |
| `numbering_service` | Numbering Service |
| `numbering_service_pg` | Numbering Service (PostgreSQL) |
| `o2c_chain_service` | Order-to-Cash-Kette (DOM-SALES-004) — Angebot → Auftrag → Lieferschein → Rechnung. |
| `open_item_read_source` | Canonical open-item read source shared by the API and Studio detail summaries. |
| `operator_agent_service` | OPERATOR-AGENT-001 — ERP-Operator-Agent: Proposal + kontrollierte LOW-Schreibaktionen. |
| `ordrsp_service` | EDIFACT ORDRSP (Bestellantwort, D.96A) lesen und gegen die Bestellung abgleichen. |
| `payment_run_freigabe` | Freigabe eines Zahlungslaufs: Mandant und Vier-Augen-Prinzip. |
| `pdf_service` | PDF Service |
| `pdf_template_service` | PDF Template Service |
| `periodische_buchungen` | Periodische Buchungen [WZA] buchen: je faelligem Termin ein Buchungsentwurf (27.12.2026). |
| `personal_organisation_service` | Organigramm und Arbeitszeitkonto — eine Wahrheit uber Baum und Saldo. |
| `personal_service` | Service layer for HR/Personal domain queries (Mitarbeiter, Zeiterfassung, Abwesenheiten). |
| `pii_detector` | PII Detector + Masker — NC-C1/C2 |
| `policy_registry` | Policy Registry — NC-G4 |
| `policy_service` | Policy Service - Policy-Framework für Alert-Actions |
| `portal_compat_service` | Service layer for compat portal domain routes (supplier/customer portal). |
| `portal_intelligence_service` | — |
| `portal_interessent_service` | — |
| `portal_lohndienst_service` | — |
| `portal_preisspiegel_service` | — |
| `portal_tenant_directory` | Read-only directory of the authenticated person's own portal trade partners. |
| `portal_unterlagen` | Unterlagen fuer das Kundenportal (Auftrag 27.12.2026, Migration ``portal_unterlagen_20261227``). |
| `pos_accounting_service` | — |
| `pos_ebeleg` | Elektronischer Beleg der Kasse (ADR-FIN-CASH-001, BON-02; Paragraf 6 Satz 2 KassenSichV). |
| `pos_fiscal_document_service` | — |
| `pos_geldtransit` | Geldtransit zwischen Kasse und Bank (ADR-FIN-CASH-001, GT-01 bis GT-04). |
| `pos_gutschein` | Gutscheine der Kasse (ADR kasse-neuaufbau-20261221, Schritt K6a). |
| `pos_kassentag` | Kassentag: oeffnen, Einlage und Entnahme, Kassensturz und Tagesabschluss (ADR kasse-neuaufbau-20261221, Schritt K4). |
| `pos_notbetrieb` | Notbetrieb der Kasse: Bons, die ohne Netz im Browser kassiert wurden, nachreichen (ADR kasse-neuaufbau, K5). |
| `pos_ruecknahme` | Rueckgabe und Storno an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K3). |
| `pos_verkauf` | Barverkauf an der Kasse (ADR kasse-neuaufbau-20261221, Schritt K1). |
| `position_guard_service` | No-Speculation Guard Service for Commodity Positions. |
| `position_service` | Commodity Position Calculation Service. |
| `position_snapshot_service` | Commodity Position Snapshot Service (optional cache for matrix performance). |
| `preisbezug_position` | Preisbezug der Belegposition mit Stammdaten (Spec preisbezug-saatguteinheiten-20261210, PR 2). |
| `preisfindung_service` | Die Preiskaskade — jede Stufe wird ausgewertet, jeder Fehlschlag gemeldet. |
| `pricing_condition_read` | Tenant-bound read shared by the existing pricing and POS adapters. |
| `proc_bestellung_lifecycle_service` | DOM-PROC-004.2 — Bestellung Lifecycle Service (Statusmaschine). |
| `proc_rechnungspruefung_service` | DOM-PROC-004.4 — Rechnungsprüfung + ERS (Evaluated Receipt Settlement) Service. |
| `proc_wareneingang_service` | DOM-PROC-004.3 — Wareneingangs-Buchung + QS Service. |
| `process_map_service` | P2.1 — Workflow-Designer / Prozesskarte fuer VALEO ERP-Prozessketten. |
| `procurement_match_service` | Beschaffungs-Abgleich / 3-Wege-Match (DOM-PROC-004). |
| `procurement_service` | Service layer for Einkauf/Procurement domain. |
| `production_control_service` | Tenant-scoped production control projection over canonical ERP sources. |
| `produktion_rohwarenchargen` | PM-12: Rohwarenchargen der Produktion - welche Wareneingangscharge ist ins Erzeugnis gegangen. |
| `produktionsbewertung` | PM-14: Bewertete Produktion - Rohstoffe zum gleitenden Durchschnitt, Erzeugnis zum Rohstoffwert. |
| `prompt_pack_registry` | Prompt Pack Registry -- NC-G5 |
| `psm_fristen` | Pflanzenschutz-Fristen und ihre Wirkung im Verkaufsbeleg (ADR artikelvarianten-katalogquellen-20261215, 23; K2). |
| `psm_sachkunde` | PSM-Abgabe mit Sachkundepruefung (Paragraf 23 Abs. 1 PflSchG; Schritt P1, Auftrag 17.12.2026). |
| `psm_stamm` | Regulatorischer PSM-Stamm aus der BVL PSM-API, historisiert je Datenstand (ADR artikelvarianten-katalogquellen- |
| `qs_charge_service` | QS-CHARGE-001: Qualitätsprotokoll → Preisabschlag-Kalkulation. |
| `query_center_service` | Safe query center over explicitly approved reporting read models. |
| `rations_controlling_service` | Idempotent daily feeding-control observations and variance read model. |
| `rations_herd_data_sync_service` | Contract-gated daily delta sync for external dairy herd-data APIs. |
| `rations_lifecycle_service` | Transactional persistence service for feeding groups and ration versions. |
| `rations_readiness_service` | Read model over existing feed inventory, lab and supplier-price sources. |
| `rations_reference_data_service` | Tenant-aware read service for feeding nutrient and unit reference data. |
| `recent_documents_service` | Tenant- and user-scoped recent document projection. |
| `report_print_service` | Report and print contracts for traceability, weighing tickets and labels. |
| `rfq_service` | RFQ-Service (Anfrage → Angebot → Zuschlag → Bestellung). |
| `rohware_formula` | Bounded arithmetic for Rohware preview formulas; never executes Python code. |
| `rohware_schema_service` | Rohware settlement schema: one tenant-bound catalog and lifecycle. |
| `saatgut_aufzeichnungen` | Aufzeichnungen ueber Ein- und Ausgaenge von Saatgut nach der Saatgutaufzeichnungsverordnung (Schritt S1a, 17.12.2026). |
| `saatgut_lizenzabrechnung` | Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (Schritt S1c, 17.12.2026). |
| `saatgut_partien` | Saatgutpartien: Anlage, Aufbereitung, Anerkennung, Sperre (Schritt S1b, 17.12.2026). |
| `saatgut_position` | Saatgut nach EH an Artikel, Partie und Belegposition (Spec preisbezug-saatguteinheiten-20261210, PR 4). |
| `saatgutberatung` | Saatgutberatung: EH/ha, Bedarf, Kosten/ha und Gewicht/ha (Spec preisbezug-saatguteinheiten-20261210, PR 5). |
| `sales_credit_service` | Kreditlimit-Prüfung & Rechnungs-/Billing-Status im O2C-Kontext (DOM-SALES-004.3). |
| `sales_invoice_mask` | Die Rechnungsmaske als Daten — Kopf, Positionen und Herkunft fuer den Builder. |
| `sales_match_service` | Auftrag-↔-Lieferschein-Positions-Match (DOM-SALES-004.2). |
| `sales_offer_import` | Atomic, idempotent import of explicitly specified sales offers. |
| `sales_posting_service` | Service for creating FIBU journal entries along the Auftrag → Lieferschein → Rechnung chain. |
| `sales_preisabweichung_service` | DOM-SALES-004.4 — Preisabweichungs-Prüfung + Eskalation/Freigabe Service. |
| `scancode` | Gescannte Codes lesen: Strichcode, GS1-Datenmatrix und QR-Code (GS1 Digital Link) aus dem Handscanner. |
| `schaden_service` | Schadenmeldungen und Versicherungsvertraege — eine Meldung, die es gibt. |
| `scheduler_service` | Scheduler Service |
| `secrets_vault` | Secrets Vault Service — NC-15 |
| `security_observability` | Central observability for security-relevant block and violation events. |
| `self_billing_docflow` | Gutschriftsverfahren (Selbstfakturierung, § 14 Abs. 2 Satz 2 UStG) in DocFlow: purchase_invoice ist der Beleg. |
| `semantic_e2e_chain_service` | SEMANTIC-E2E-MATRIX-001 — Semantische Prozessketten-Validierung. |
| `sepa_xml_generator` | SEPA pain.001.001.03 — XML einer Ueberweisungs-Sammeldatei fuer Zahlungslaeufe. |
| `settlement_approval_service` | Approval workflow service for Agrar settlements (AGRAR-SET-FREIGABE). |
| `settlement_document_archive_service` | Persistent settlement PDF versions in the existing PostgreSQL Docflow archive. |
| `settlement_drying_service` | Drying calculation service for Agrar settlements (AGRAR-SET-TROCKNUNG). |
| `settlement_pdf_service` | PDF generation and GoBD archiving for Agrar settlement self-billing documents. |
| `silo_rule_engine_service` | WM-SILO-RULE-ENGINE-001 — Automatische Zielzellen-Vorschlaege fuer Einlagerung. |
| `spiegel_abgleich_basis` | Gemeinsame Bausteine der lesenden Spiegelabgleiche (OP, Belege) - M6, 26.11.2026. |
| `spiegel_beleg_abgleich` | Spiegelbetrieb L3 -> VALEO: taeglicher Belegabgleich (M6, 26.11.2026) - liest nur, bucht nie. |
| `spiegel_op_abgleich` | Spiegelbetrieb L3 -> VALEO: Abgleich der offenen Posten (M6, 25.11.2026) - liest nur, bucht nie. |
| `spiegel_preise` | Spiegelbetrieb L3 -> VALEO: Preise (M6, 26.11.2026) - preisliste, artikelpreis, kundenpreis, kundenrabatt. |
| `spiegel_saldenabgleich` | Spiegelbetrieb L3 -> VALEO: monatlicher Saldenabgleich je Personenkonto (M6, 26.11.2026) - liest nur. |
| `spiegel_uebernahme` | Spiegelbetrieb L3 -> VALEO: Uebernahme freigegebener Adapter-Batches in die Fachtabellen (M6, 25.11.2026). |
| `standardartikel` | Standardrollen: Dienstleistungsartikel, ueber die die Fachlogik Systemfunktionen aufloest (Vorgabe 10.12.2026). |
| `streckengeschaeft` | Streckengeschaeft als Akte ueber Einkaufs- und Verkaufsseite (M4 KS-14/KS-17, 26.12.2026). |
| `streckengeschaeft_druck` | KS-20: Streckendokumente aus der Streckenakte drucken - Lieferung, Rechnung, Frachtauftrag. |
| `stt_client` | Speech-to-Text-Client (anbieterunabhängig, OpenAI-kompatibel). |
| `studio_catalog_contracts` | Bounded metadata for the registered Flow Spine catalog cockpit. |
| `studio_draft_store` | Studio drafts with tenant isolation, four-eyes publish, and optional Postgres. |
| `studio_entity_commands` | Generated domain-command implementation. Only deployment-owned EntitySpec selects tables. |
| `studio_entity_compiler` | Deterministic deployable entity bundle. Does not execute DDL or activate writes. |
| `studio_entity_contracts` | Compile-time contracts for new Studio-owned master data, never existing ledgers. |
| `studio_entity_evolution` | Reviewable additive evolution from trusted registered Studio master-data contracts. |
| `studio_entity_router` | One authenticated HTTP command adapter for generated master-data contracts. |
| `studio_entity_simulation` | Real rollback-only CRUD simulation for an exact registered Studio entity definition. |
| `studio_file_content_contracts` | Pure validation of bounded local file-content field declarations (UTF-8 text or Base64 documents). |
| `studio_history_view` | Read-only, type-preserving comparison of immutable Studio snapshots. |
| `studio_list_contracts` | Bounded declarative list behavior; no commands or executable expressions. |
| `studio_migration` | Studio migration compiler: catalog wiring and reviewable additive Alembic artifacts. |
| `studio_migration_store` | Revision-bound plans in the existing append-only Studio history, never DDL. |
| `studio_native_import` | Version native masks through the existing Studio store, without activation. |
| `studio_process_simulation` | Real domain-service simulation on the shared probe, always rolled back. |
| `studio_propose` | Deterministic ScreenDefinition proposals for humans and agents. |
| `studio_read_view_contracts` | Strict contracts for declarative related-row reads; grants no write access. |
| `studio_runtime_surface_contracts` | Fixed bindings for domain surfaces rendered inside the universal runtime. |
| `studio_semantic` | Versioned business vocabulary and side-effect-free Studio reference contract. |
| `studio_semantic_model` | Budgeted intent interpretation; model output can only select a known contract. |
| `studio_validation` | SD-Studio Draft-Validierung (UIX-090) — harte Sicherheitsregeln. |
| `supply_chain_event_service` | Append-only Ketten-Ereignis-Log + kanonischer Übergabestatus (DOM-SUPPLY-004.2). |
| `supply_chain_lot_service` | Lager-Lot-Folgeaktionen mit Abweichungsgrund (DOM-SUPPLY-004.3). |
| `supply_chain_trace_service` | Supply-Chain-Traceability (DOM-SUPPLY-004) — durchgängige, prüfbare Kette. |
| `sync_scheduler` | Advanced Sync Scheduler Service |
| `tank_adapter_service` | Idempotent tank-system intake, validation and delivery-note handover. |
| `tenant_lifecycle_service` | Explicit tenant administration; preserve every journal entry before deletion. |
| `versandprofil_commands` | Versandprofil-Deaktivierung: vorbereiteter transaktionaler Fachcommand v1. |
| `vies_service` | VIES Service |
| `voice_adapter` | Voice Adapter Layer — NC-003 |
| `waage_import_service` | Tenant-bound ASCII import into the canonical weighing-ticket aggregate. |
| `waehrungskurse` | Amtliche Waehrungskurse fuer Belege in fremder Waehrung (Nutzervorgabe 03.12.2026). |
| `warehouse_service` | — |
| `wareneingang_avis_service` | Wareneingang aus dem Anlieferavis — DocFlow-Bestellung beliefert, Ware im Lager (BELEG-052 Phase 3b). |
| `webfleet_connect` | Aktuelle Fahrzeugpositionen über WEBFLEET.connect. |
| `webhook_service` | Ausgehende Webhooks — die einzige Stelle, die die Anbindungen anfasst. |
| `webshop_integration_service` | Service layer for B2B webshop order imports. |
| `wf_cockpit_nats_projector` | WF-COCKPIT-PERSIST-001 — NATS-JetStream-Projector fuer Workflow-Cockpit. |
| `wf_cockpit_persist_service` | WF-COCKPIT-PERSIST-001 — DB-backed Workflow-Cockpit-Service. |
| `wf_trigger_service` | WF-TRIGGER-001: Status-Trigger → Folgeaktion-Automationen. |
| `whatsapp_agent_service` | WA-AGENT-001 — WhatsApp Bestellagent |
| `whatsapp_intake_service` | WhatsApp Bestell-Inbox: Freitext-Bestellungen → strukturierter Beleg-Entwurf. |
| `whatsapp_notify_service` | WA-NOTIFY-001 — Ausgehende WhatsApp-Benachrichtigungen |
| `wiegung_service` | Doppelwiegung auf dem kanonischen Wiegeschein. |
| `workflow_cockpit_service` | Workflow cockpit service for operational process visibility. |
| `workflow_guards` | Workflow Guards |
| `workflow_service` | Workflow Service (Gap 011: versionierte Definitionen). |
