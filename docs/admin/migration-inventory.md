---
title: Datenbank-Migrations-Inventar
type: reference
audience: [entwickler, betrieb]
owner: Cursor
status: aktiv
last_reviewed: 2027-01-02
version: 3.0.0
description: Vollständiges Inventar aller Alembic-Migrationsskripte mit Kurzbeschreibung. Beschreibungen sind aus den Datei-Docstrings extrahiert.
---

# Datenbank-Migrations-Inventar

> Automatisch generiert via `python scripts/generate_code_inventories.py`. **Nicht manuell bearbeiten.**

Vollständiges Inventar aller Alembic-Migrationsskripte mit Kurzbeschreibung. Beschreibungen sind aus den Datei-Docstrings extrahiert.

## Migrationsskripte

| Modul | Beschreibung |
|---|---|
| `001_initial_schema` | initial_schema |
| `05c409bd64c6_merge_bank_statements_and_kontrakte_` | merge bank_statements and kontrakte heads |
| `09e3b0da2b08_add_quality_protocols_daily_prices_self_` | add_quality_protocols_daily_prices_self_billing_dispute_nuts2_20260217 |
| `1368e3f15650_align_schema_with_domain__tables` | align schema with domain_* tables |
| `2012a7987e7f_add_finance_tables` | add_finance_tables |
| `31b00be545af_merge_wave106_and_kontrakt_klasse_` | merge_wave106_and_kontrakt_klasse_20260520 |
| `34a9ed912cd7_add_crm_tables_contacts_leads_` | Add CRM tables - contacts, leads, activities, betriebsprofile |
| `42e0e183bd0c_merge_heads_feed_qs_wf_cockpit_repair_` | merge heads: feed_qs_wf_cockpit_repair + pricing_staffelrabatt_artikel_m2m |
| `4601a09c0fc1_add_farmer_declaration_fields_to_psm` | Add farmer declaration fields to PSM |
| `4b6600ac3926_merge_heads` | merge heads |
| `4e8447ad429a_merge_gdpr_base` | — |
| `519e0d90cd66_add_sales_orders_table` | add_sales_orders_table |
| `59b4fa8420f2_add_crm_subservices_seed` | Add CRM sub-service seed tables with demo data. |
| `5ebb49807644_merge_heads` | merge_heads |
| `69a59fde9295_add_sales_offers_table` | Add sales_offers table |
| `6c69769c28cb_merge_all_heads` | merge_all_heads |
| `7f8529f27eb0_add_crm_activities_and_farm_profiles` | add_crm_activities_and_farm_profiles |
| `8f4c2b1d9e7a_merge_current_heads_20260319` | merge current heads for deterministic single-head bootstrap |
| `9efbf36742d6_add_contract_amendments_table` | add_contract_amendments_table |
| `a489a6a4a212_add_l3_target_tables` | add_l3_target_tables |
| `abrechnungskategorie_20261208` | Abrechnungskategorie A-D und Fibu-Behandlung je Position der Ernteabrechnung (08.12.2026). |
| `accruals_provisions_table_20260305` | Accruals and Provisions table (FIBU-CLS-03) |
| `add_agrar_domain_models_saatgut_duenger_psm_biostimulanzien` | Add agrar domain models: Saatgut, Duenger, PSM, Biostimulanzien |
| `add_amendment_templates_table_20260303` | add amendment_templates table and seed EHB/EB Nachtrag |
| `add_article_extended_fields_20260219` | Add extended article fields for Einheiten, Kennzeichnung, LH, Analyse, etc. |
| `add_article_fulltext_search_20260222` | Add PostgreSQL fulltext search for articles |
| `add_article_price_thresholds_20260303` | add_article_price_thresholds_20260303 |
| `add_article_search_fields_20260217` | Add missing article search fields for ArtikelSuchDialog. |
| `add_article_search_filter_discount_fields_20260219` | Add article search filter and discount fields. |
| `add_article_suppliers_documents_20260219` | Add article_suppliers and article_documents tables. |
| `add_audit_logs_and_accounting_periods_20260304` | FIBU-COMP-01 / FIBU-GL-05: domain_shared.audit_logs + finance_accounting_periods |
| `add_audit_logs_hash_chain_20260306` | Gap 010: Hash-Kette für domain_shared.audit_logs (Betriebsprüfungsfest) |
| `add_bank_statements_and_lines_20260304` | FIBU-AR-03 / FIBU-BNK-02: bank_statements und bank_statement_lines (Zahlungseingänge, Kontoauszugsimport) |
| `add_business_partners_tenant_id_20260219` | Add tenant_id to business_partners table for multi-tenant isolation. |
| `add_commodity_position_tables_20260304` | add_commodity_position_tables_20260304 |
| `add_config_service_and_jobs_20260218` | add_config_service_and_jobs_20260218 |
| `add_crm_customers_discount_if_missing` | Add discount column to crm_core_customers if present (Rabatt-Vorbelegung) |
| `add_customer_address_generated_columns_20260217` | add_customer_address_generated_columns |
| `add_customer_chefanweisung_20260217` | Add chefanweisung field to customers table. |
| `add_delivery_note_position_fields_20260217` | Add missing delivery note position fields. |
| `add_documents_json_table` | add_documents_json_table |
| `add_gobd_compliance_20260220` | Add GoBD Compliance Tables - Verfahrensdokumentation & Aufbewahrungsfristen |
| `add_harvest_acceptance_vat_modes_20260217` | add_harvest_acceptance_vat_modes_20260217 |
| `add_inventory_entities_stock_movements_and_inventory_counts` | Add inventory entities: stock movements and inventory counts |
| `add_journal_entries_currency_20260303` | journal_entries: Spalte currency ergänzen |
| `add_kontrakte_module_tables_20260303` | add_kontrakte_module_tables_20260303 |
| `add_l3_connect_gap_closure_tables` | Add L3-Connect gap closure tables |
| `add_lkw_annahme_queue_20260306` | add lkw_annahme_queue table (Gap 002) |
| `add_missing_bank_accounts_table_20260304` | — |
| `add_missing_domain_erp_finance_tables_20260304` | — |
| `add_missing_domain_ops_tables_20260304` | add missing domain_ops tables (compliance, enni, qs, zulassungen, sachkunde, saatgut, vvvo, disposition, foerderantraege, labor, marketing, zertifikate) |
| `add_number_ranges_table_20260417` | Add number_ranges table for configurable Debitor/Kreditor account numbering. |
| `add_nutrient_compositions_20260219` | Add nutrient compositions table and article linkage |
| `add_portal_tables_contracts_prepurchases_orders` | Add portal tables: contracts, prepurchases, orders |
| `add_procurement_p0_tables` | add procurement p0 tables |
| `add_schedules_config_json_20260218` | add_schedules_config_json_20260218 |
| `add_system_properties_subledger_20260218` | add_system_properties_subledger_20260218 |
| `add_vat_codes_tables_20260220` | Add VAT codes tables with audit trail |
| `add_weighing_ticket_article_notes_20260219` | add_weighing_ticket_article_notes_20260219 |
| `add_workflow_version_20260307` | Gap 011: workflow_version in workflow_status (versionierte Workflow Engine) |
| `admin_api_keys_20260215` | admin api key management |
| `admin_devices_output_profiles_20260215` | admin devices and output profile settings |
| `admin_mobile_repair_20260626` | ALEMBIC-MERGE-001: Admin-Mobile + Charge-Lineage Repair-Migration. |
| `admin_mobile_routing_connectors_20260215` | admin stations, routing, mobile scan and connectors |
| `admin_report_permissions_20260215` | admin self-service report permissions |
| `agent_autonomie_20261109` | Risikobasierte Agentenautonomie: Politikfreigabe, Delegation, Qualitaetsmodell, Autonomieentscheidung (ADR-086). |
| `agent_proposals_persist_20260626` | OPERATOR-AGENT-002: Tabelle agent_proposals fuer persistente Agent-Proposals. |
| `agent_workflow_zwischenstand_20261210` | Zwischenstaende der LangGraph-Workflows in PostgreSQL statt SQLite-Dateien. |
| `agrar_contracts_initial_20260213` | add agrar contracts and allocations |
| `agrar_drying_rules_20260217` | add drying rule sets (lookup/factor/normalization) and audit snapshot on agrar_settlements |
| `agrar_drying_rules_audit_contract_dms_20260217` | add audit fields, contract/customer links, DMS ref to drying rule sets |
| `agrar_ernte_planung_20260520` | agrar_ernte_planung — domain_agrar.ernte_planung table for harvest overview |
| `agrar_harvest_acceptances_sammel_20260911` | Add domain_agrar.harvest_acceptances columns used by Sammelabrechnung. |
| `agrar_kontierung_20261205` | Freigegebene mandantenspezifische AGRAR-Kontierungsregeln, Wave D4d. |
| `agrar_maschinen_wetter_20260301` | Agrar Maschinenpark — Tabelle agrar_maschinen in domain_agrar |
| `agrar_parallelstamm_ohne_preise_20261217` | Parallelstamm Saatgut/PSM ohne Preise und Bestaende (ADR artikelvarianten-katalogquellen-20261215, Punkt 33; A4b-2). |
| `agrar_partie_settlement_20260623` | DOM-AGRAR-004: agrar_partien, agrar_partie_links, agrar_trocknung_abrechnungen, agrar_selbstabrechnung_status_log |
| `agrar_sammelabrechnungen_20260911` | Create domain_agrar.sammelabrechnungen for Rohware-Sammelabrechnung. |
| `agrar_settlement_campaign_reference_20260327` | AgrarSettlement campaign reference |
| `agrar_settlement_row_version_20260324` | AgrarSettlement optimistic locking: row_version |
| `agrar_settlements_initial_20260213` | add agrar settlements and deductions |
| `agrar_silo_lots_initial_20260213` | add agrar silo lots and quality snapshots |
| `agrar_stammdaten_mandant_20270101` | Agrar-Stammdaten je Mandant: Artikel- und Partienummern, Zeilenschutz fuer PSM, Duenger, Sachkunde, Futterprotokolle |
| `agrar_wiegeschein_contract_link_20260213` | link weighing tickets to agrar contracts |
| `agrar_wiegeschein_fields_20260213` | add agrar weighing ticket fields |
| `agri_silo_cells_layout_20260619` | WM-AGRI-SILO-001: silo_cells layout_x/y + updated_at (Hofplan + Transfer) |
| `agri_silo_lot_link_20260619` | WM-AGRI-LOT-LINK: silo_cells.legacy_silo_id → domain_inventory.silos |
| `agri_silo_material_flow_20260612` | Agrar: Siloanlagen, Silozellen, Materialfluss-Knoten/Kanten (domain_inventory). |
| `agribusiness_farmers_table_20260525` | Agribusiness farmers table |
| `altrechnungen_schutz_20261110` | Schutz vor dem Entfernen des alten Rechnungswegs: keine echten Altrechnungen ausserhalb DocFlow (BELEG-052 2b). |
| `anzahlung_schluessel_20261207` | Steuerzuordnung: freigegebener Steuerschluessel fuer Anzahlungen (Kz 41/42 erst mit der Ausfuehrung). |
| `approval_engine_20261013` | Freigaben fuer buchungs- und stornorelevante Vorgaenge (APPROVAL-001). |
| `approval_log_20261013` | Unveraenderliches Freigabeprotokoll fuer alle Bereiche (APPROVAL-001). |
| `articles_image_url_20260322` | Add image_url to articles |
| `articles_master_fields_gap_83_20260215` | Close 8.3 article master-data field gaps. |
| `articles_model_alignment_20260214` | align domain_inventory.articles with Article model |
| `artikel_einheiten_rollen_20261216` | Einheiten je Zweck, Umrechnung mit Gueltigkeit, Artikelrollen (ADR artikelvarianten-katalogquellen-20261215, A3). |
| `artikel_kennungen_20261215` | Artikelkennungen als eigene Tabelle (ADR artikelvarianten-katalogquellen-20261215, Punkt 8; Schritt A1). |
| `artikel_merkmale_einort_20261215` | Artikelmerkmale je an einem Ort (Plan 15.12.2026, Paket 2.1; Coverage-Matrix Artikelmodell Abschnitt 6). |
| `artikel_ohne_analyse_istwerte_20261217` | Artikel ohne Analyse-Istwerte (ADR artikelvarianten-katalogquellen-20261215, Punkt 14; A4c). |
| `artikel_pflichtdokumente_20261217` | Artikelbezogene Pflichtdokumente (ADR artikelvarianten-katalogquellen-20261215, Punkt 31; Schritt D1). |
| `artikel_redundanzen_20261214` | Redundanzen am Artikel abloesen (Spec preisbezug-saatguteinheiten-20261210, PR 6; Abschnitt 2, letzte Zeile). |
| `artikel_steuerschluessel_20261013` | Artikel tragen Steuerschluessel statt eines Prozentsatzes. |
| `artikelnummer_mandant_20261008` | Artikelnummer je Mandant eindeutig statt systemweit. |
| `artikelvorlagen_varianten_20261215` | Merkmale, Artikelvorlagen, Varianten und Aenderungsprotokoll (ADR artikelvarianten-katalogquellen-20261215, A2a). |
| `audit_attestations_20260917` | Die Attestierung bekommt ihre Tabelle. |
| `audit_evidence_20261020` | GoBD-Belegnachweise: Tabelle ``domain_shared.audit_evidence`` anlegen. |
| `audit_urheber_20261011` | Masken-Audit: gepruefter Urheber. |
| `aufbewahrung_geltendes_recht_20261125` | Aufbewahrungsrichtlinien auf geltendes Recht (BEG IV, Fristbeginn Kalenderjahresende) - 25.11.2026. |
| `auszifferung_journal_20261208` | Auszifferung kennt ihre Zahlungsbuchung (Z2, 08.12.2026): journal_entry_id an domain_shared.op_auszifferungen. |
| `b38680c2f581_add_harvest_acceptance_with_nuts2_` | add_harvest_acceptance_with_nuts2_20260217 |
| `bank_gl_binding_20261001` | Persist an explicit tenant-bound bank-to-ledger link; no inferred backfill. |
| `bank_legacy_retirement_20261001` | Remove the competing bank model and its development-only legacy records. |
| `beleg_altspeicher_entfernen_20261117` | Die alten Belegspeicher entfallen - DocFlow ist der einzige Belegspeicher (BELEG-052 S5). |
| `beleg_artikel_id_20261215` | Belegposition referenziert den Artikel ueber die ID, mit Merkmal-Abbild (ADR artikelvarianten-katalogquellen-20261215, |
| `beleg_artikel_indizes_20261203` | Indizes fuer Artikelauswahl und letzte Preise in der Belegposition (03.12.2026). |
| `beleg_vordrucke_20260702` | admin: beleg_vordrucke — Druckvorlagen-Editor für Papier/PDF-Ausdrucke |
| `belegnummer_reservierung_20261214` | Belegnummern beim Einstieg reservieren (Nutzervorgabe 02.12.2026, lueckenlos nach GoBD). |
| `berichtsschemata_20261205` | Berichts-Engine: versionierte Berichtsschemata, Zeilen, Kontenselektoren, Berichtslaeufe (Finanz-Wave D4c). |
| `bestandsbuchung_schluessel_20261124` | Buchungsschluessel fuer Bestandsbewegungen - doppelte Bewegungen technisch ausgeschlossen (24.11.2026). |
| `bewerbung_einwilligung_20261006` | Das Verzeichnis der Aufbewahrungs-Einwilligungen — Nachweis und Widerruf. |
| `bewerbung_erklaerung_fassung_20261006` | Die Einwilligungserklaerung in Fassungen — welchem Wortlaut zugestimmt wurde. |
| `bewerbung_loeschlauf_20261006` | Der Loeschlauf fuer Bewerberdaten — Frist, Einwilligung und Nachweis. |
| `bewerbung_statuswoerterbuch_20261006` | Die Bewerbungspipeline bekommt ein Woerterbuch — in der Datenbank. |
| `billing_batch_20260821` | Billing batch orchestration and audit. |
| `bp_merge_tab23_json_20260330` | Merge heads + domain_crm.business_partners.tab_23 JSONB (Tab-23 Stammdaten) |
| `budget_planning_schema_20261115` | Create tenant-bound budget plans and lines. |
| `business_partner_contacts_instructions_20260214` | Add business partner contacts and instructions tables. |
| `business_partner_discount_price_tables_20260214` | Add normalized discount and price agreement tables for business partners. |
| `business_partner_gap_811_normalized_20260214` | Close 8.11 business partner field gaps with normalized CRM tables. |
| `business_partner_item_constraints_20260214` | Add constraints and indexes for business partner discount/price items. |
| `business_partner_tab_23_24_25_20260214` | Add normalized Tab 23/24/25 structures for business partners. |
| `business_partners_customer_master_fields_20260214` | Add extended customer master fields to business_partners. |
| `c137c1d3ba3a_gdpr_requests_table` | — |
| `c4d5e6f7a8b9_add_harvest_acceptance_extensions_20260217` | add_harvest_acceptance_extensions_20260217 |
| `c68442f4d6dd_kontrakt_klasse_variante_enum` | kontrakt_klasse_variante_enum |
| `calendar_items_uix063` | UIX-063: Planungskalender Read-Model und ICS-Token. |
| `chargen_in_lots_20261216` | Chargen nur noch in ``inventory_lots`` (ADR artikelvarianten-katalogquellen-20261215, Schritt A3b, Punkt 14). |
| `coa_datev_automatikkonto_20261201` | DATEV-Automatikkonto am Sachkonto (M3, 01.12.2026). |
| `comp_artikel_sperren_20260618` | COMP-SPERR-001: Artikel-Sperr-Engine (artikel_sperren) |
| `compliance_pcn_audit_20260623` | DOM-COMPLIANCE-004: compliance_pcn_meldungen, pcn_status_log, vvvo/sachkunde registers, artikel_sperre_audit |
| `compliance_register_mandant_20261104` | Batch 9: Compliance-Register und Zertifikate im Mandanten, Disposition und zertifikate_api entfernt. |
| `con_fixing_matif_20260611` | DOM-CON-004.2 — Fixierungs-Arbeitsraum + MATIF-Marktnotierung. |
| `con_reminder_20260611` | DOM-CON-004.3 — Kontraktmahnung (append-only Mahnungs-Log). |
| `con_settlement_storno_20260611` | DOM-CON-004.4 — Settlement-Übergabe + Storno (Bewegungs-Felder). |
| `config_openitems_tables_20260412` | Create connectors, reporting_units, schedules, and open_items tables in domain_shared |
| `connectors_lohn_quadriga_20260301` | Connectors: Lohn-Import-Läufe und Quadriga/Connector-Konfiguration (domain_erp) |
| `consignment_storage_fee_engine_20260215` | add consignment storage fee run and charge tables |
| `control_findings_20261013` | Pruefkorb des Controllers: Befunde der Kontroll-Engine (FIN-CONTROL-001). |
| `controlling_budget_abschluss_20260623` | DOM-CONTROLLING-004 — controlling_budgets, ist_werte, kst_abschluss. |
| `controlling_module_initial_20260215` | controlling module initial tables |
| `create_all_tabellen_migriert_20261227` | Zehn Modelltabellen, die bisher nur ``create_all`` anlegte, bekommen ihre Migration (27.12.2026). |
| `crm360_o2c_delivery_20260608` | Repair canonical sales delivery-note tables for CRM360 O2C. |
| `crm_activity_canonical_20261029` | Unify the existing domain_crm.activities aggregate; preserve source provenance. |
| `crm_betriebsprofil_vvvo_20261202` | VVVO-Nr. am Betriebsprofil (02.12.2026). |
| `crm_campaigns_20260524` | CRM: campaign_templates, campaigns, campaign_recipients |
| `crm_capture_inbox_kim_20260609` | crm_capture_inbox — Klärfall-Inbox für nicht zuordenbare Auto-Captures (KIM) |
| `crm_consent_segments_20260305` | CRM: consent, segments and segment_members tables |
| `crm_consents_20260917` | Kontakt-Einwilligungen (DSGVO Double-Opt-in) neben dem Partner-Stamm. |
| `crm_contacts_ext_kim_s4_20260609` | crm_contacts_ext — Ansprechpartner-Erweiterung (KIM-S4) |
| `crm_customers_business_partner_id_20260404` | domain_crm.customers.business_partner_id — Verknüpfung CRM-Kunde ↔ Business Partner (Stammdaten) |
| `crm_customers_search_index_20260414` | domain_crm.customers — pg_trgm GIN-Indizes fuer schnelle Typeahead-Suche |
| `crm_gifts_kim_s3_20260609` | crm_gifts — Kunden-Präsente (KIM-S3) |
| `crm_kim_perf_indexes_20260612` | CRM/KIM Cockpit-Performance — fehlende Indizes. |
| `crm_kreditlimite_20260917` | Kreditlimite und Freigaben je Kunde. |
| `crm_leads_domain_crm_20261228` | Lead-Register ``crm_leads`` zieht von ``public`` nach ``domain_crm`` und steht unter RLS. |
| `crm_leads_spalten_20261028` | Zehn Spalten von domain_crm.leads, die das Modell liest und keine Migration anlegt. |
| `crm_merge_20260610` | crm_merge — Kunden-Zusammenführung (DOM-CRM-004.2) |
| `crm_notifications_kim_l3_backend_20260609` | crm_notifications — internes Benachrichtigungs-/Postfach-System fuer KIM (KIM-L3-BACKEND-001) |
| `crm_ownership_log_20260610` | crm_ownership_log — Übergabe-/Zuordnungs-Audit (DOM-CRM-004.3) |
| `crm_phase4_opportunity_links_20260305` | CRM Phase 4: Opportunity links to offer/order, loss_reason |
| `datev_journalexport_20261206` | Mandantengebundene, wiederabrufbare DATEV-Journalexporte. |
| `desktop_runtime_repair_20260909` | Repair missing historical tables in a database already stamped at head. |
| `dienst_ankuendigung_versand_20270102` | Dienstankuendigungen per Mail: Empfaenger je Mandant und Versandprotokoll. |
| `dienst_ankuendigungen_20270101` | Dienstankuendigungen: geaenderte Lohnparameter an die Mandanten melden, Kenntnisnahme je Mandant. |
| `dms_inbox_tenant_20261022` | dms_inbox: additive tenant_id fuer Queue-Isolation. |
| `doc_allocations_20260915` | FSX-MENGENMODELL: positionsbezogene n:m-Zuordnung zwischen Belegen |
| `doc_artifact_version_20260611` | DOM-DOC-004.2 — Artefakt-Versionierung + Freigabe-Status. |
| `doc_followup_20260611` | DOM-DOC-004.3 — Bescheid/Rückmeldung + Wiedervorlage am Vorgang. |
| `doc_nachweisraum_lifecycle_20260623` | DOM-DOC-004 — Nachweisraum Dokument-Lifecycle + GoBD-Export Tabellen |
| `docflow_archiv_wartung_20261110` | Archivierte Belegoriginale: Loeschen nur mit dem DocFlow-Wartungsschalter (BELEG-052 Phase 2). |
| `docflow_auftraege_uebernahme_20261109` | Verkaufsauftraege nach DocFlow uebernehmen; domain_crm.sales_orders wird Sicht auf DocFlow (BELEG-052). |
| `docflow_auftragsbestaetigung_20261109` | DocFlow-Stand ``confirmed``: Auftragsbestaetigung (BELEG-052, Nutzerentscheidung 09.11.2026). |
| `docflow_core_20260215` | docflow core tables and command idempotency |
| `docflow_create_idempotency_and_links_unique_20260301` | Docflow: Create-Idempotency-Tabelle + Docflow-Link UNIQUE (GoBD Schritt 3) |
| `docflow_einkauf_20261013` | DocFlow-Positionen tragen ein Aufwandskonto (Einkaufsbelege). |
| `docflow_kopfbausteine_20261109` | DocFlow fuehrt die Kopfbausteine des Belegvertrags (BELEG-052). |
| `docflow_pos_admin_dsfinvk_20260215` | docflow pos admin and dsfinvk export tables |
| `docflow_pos_tse_compliance_20260215` | docflow pos tse compliance table |
| `docflow_position_kontrakt_20261110` | DocFlow-Position fuehrt ihren Kontraktbezug (BELEG-052 Phase 1). |
| `docflow_print_event_20260301` | Docflow: Druck/Export als Ereignis (printed_at, print_count) — GoBD Schritt 3 |
| `docflow_returns_20260821` | Document return worklist and immutable status audit. |
| `docflow_steuerschluessel_20261013` | DocFlow-Positionen tragen ihren Steuerschluessel. |
| `docflow_teilmengen_statushistorie_20261013` | DocFlow: mehrere Folgebelege je Quelle, Statushistorie aus der Datenbank. |
| `document_control_20260821` | Document control exception worklist and audit. |
| `domain_schemas_baseline_20260409` | domain_* PostgreSQL-Schemas: idempotent anlegen (Baseline fuer ORM/create_all) |
| `driver_time_events_20260516` | add driver_time_events table |
| `dsgvo_loeschantraege_20260917` | Loeschantraege nach Art. 17 DSGVO bekommen ihre Tabelle. |
| `e7238c2e17a1_merge_inventory_operations_and_` | merge inventory_operations and futtermittel heads |
| `ebilanz_persist_20261007` | Own the existing eBilanz draft schema; requests never create tables. |
| `eca81651f8ba_merge_multiple_heads` | Merge multiple heads |
| `einkauf_3wm_invoice_verification_20260613` | Einkauf 3-Wege-Match: domain_einkauf.invoice_verification Alembic migration. |
| `einkauf_bestellung_fuehrend_20260918` | L3-Felder und drei Bestellfaelle an domain_einkauf.bestellungen. |
| `einkauf_bestellungen_dedupe_unique_20260407` | einkauf_bestellungen: Duplikate bereinigen + Unique-Index |
| `einkauf_domain_tables_20260227` | einkauf domain tables — Lieferanten, Kontrakte, Bestellungen, Bestellvorschlaege, ArtikelLagerParameter, LagerKonten, PalettenKonto, PfandKonto, FremdwarenEinlagerung |
| `einkauf_lieferschein_frachtauftrag_20260214` | Add procurement delivery note and freight order tables. |
| `einkauf_ls_opportunities_repair_20260626` | EINKAUF-LS-REPAIR-001: Einkauf-Lieferschein + Opportunities Repair-Migration. |
| `einkauf_missing_tables_20260305` | Einkauf: missing tables for RFQ, delivery advices, order confirmations, article groups, payment runs |
| `einkauf_po_dokumente_migrieren_20260925` | Die Bestelldokumente ziehen in den fuehrenden Bestellbestand um. |
| `einkauf_rechnungseingang_workflow_audit_20260301` | Add workflow audit columns to einkauf_rechnungseingaenge (Prüfen/Freigeben/Verbuchen) |
| `ensure_chart_of_accounts_and_journal_entry_lines_20260303` | chart_of_accounts und journal_entry_lines anlegen (Nachlauf zu journal_entries) |
| `ensure_controlling_tables_20260304` | ensure controlling tables exist |
| `ensure_creditors_table_20260304` | ensure creditors table exists after multi-head merges |
| `ensure_finance_api_tables_20260413` | Ensure finance API tables exist on all upgrade paths |
| `ensure_journal_entries_table_20260303` | domain_erp.journal_entries und journal_entry_lines anlegen (GoBD) |
| `entity_notes_uix062` | UIX-062 entity notes for collab rail. |
| `erklaerung_original_20261227` | Erklaerungsarten: Originalschreiben des Mandanten je Fassung (Entscheidung des Nutzers 27.12.2026). |
| `erp_gutscheinkonto_20260928` | Gutscheine bekommen ein eigenes Konto. |
| `erp_kontenrahmen_skr03_20260927` | Der Kontenrahmen bekommt die Konten, gegen die gebucht wird. |
| `ers_alttabellen_entfernen_20261226` | Alttabellen von ERS und Rechnungspruefung entfernen (Z2c-Abschluss, 26.12.2026). |
| `ers_altweg_abbau_20261215` | ERS: Altweg der Gutschrift entfernen (Plan 15.12.2026, Paket 1, PR 2; Entscheidung 10.12. ERS ueber Docflow). |
| `esg_charge_footprint_uix082` | UIX-082 ESG charge footprint read-model. |
| `eudr_chargenkennzeichnung_20261001` | Eine Charge sagt, welche Sorgfaltserklaerung sie deckt. |
| `eudr_sorgfaltserklaerung_20261001` | Die EUDR-Sorgfaltserklaerung bekommt die Form, die die Verordnung vorgibt. |
| `eudr_uebermittlung_20261001` | Die Erklaerung weiss, ob sie uebermittelt ist — und der Zukauf, ob er geprueft ist. |
| `exchange_rates_compat_20260413` | Align exchange rate table with API contract |
| `external_mock_sessions_20260623` | EXTERNAL-MOCK-HARNESS-001: Mock-Session-Log fuer Dev/Test. |
| `f49745206879_add_zahlungslauf_kreditoren_table` | add zahlungslauf kreditoren table |
| `fachliche_vertiefung_wave10_20260521` | Fachliche Vertiefung Wave 10: Erlöskennziffern, Warengruppen, Zahlungsbedingungen |
| `fachliche_vertiefung_wave11_20260522` | Fachliche Vertiefung Wave 11: Partiestamm, Forderungsgruppen, Periodische Buchungen |
| `fachliche_vertiefung_wave12_20260522` | Fachliche Vertiefung Wave 12: Zu-/Abschlaggruppen/-klassen, Vertreterprovisionen |
| `fachliche_vertiefung_wave13_20260522` | Fachliche Vertiefung Wave 13: Zahlungsformulare, Zinsgruppen, Leergutarten |
| `fachliche_vertiefung_wave1_20260521` | Fachliche Vertiefung Wave 1: Massebilanz, Zinsabrechnung, Hofliste, Folgeartikel |
| `fachliche_vertiefung_wave2_20260521` | Fachliche Vertiefung Wave 2: Kontraktmengenzeitraum, Zu-Abschlaege, Rezepturgruppen |
| `fachliche_vertiefung_wave3_20260521` | Fachliche Vertiefung Wave 3: Kundenbanken, PIV, Stoffstromanteil, Skonto-Auszifferung |
| `fachliche_vertiefung_wave4_20260521` | Fachliche Vertiefung Wave 4: Rabattgruppen/klassen, Hausbankenstamm, Bestandteile, Frachttabellen |
| `fachliche_vertiefung_wave5_20260521` | Fachliche Vertiefung Wave 5: Vermehrungsvertrag, Vertreterstamm, Geschäftsjahre, Periodische Buchungen |
| `fachliche_vertiefung_wave6_20260521` | Fachliche Vertiefung Wave 6: Mengeneinheitengruppen, Artikelverpackung/Gebinde, Zahlungsmeldungen |
| `fachliche_vertiefung_wave7_20260521` | Fachliche Vertiefung Wave 7: Daueraufträge, Individualpreise, Stücklisten/Rezepturen |
| `fachliche_vertiefung_wave8_20260521` | Fachliche Vertiefung Wave 8: Rohwarengruppen, Rohware-Qualitäten, Zu-/Abschlag-Staffeln |
| `fachliche_vertiefung_wave9_20260521` | Fachliche Vertiefung Wave 9: Betriebsstätten/Filialen, Individuelle Artikelnummern, Versandprofile |
| `faf00a6bfc11_006_missing_tenant_indexes` | 006 missing tenant indexes |
| `fc82677c98b4_add_documents_tables` | add_documents_tables |
| `feed_actual_feeding_20260716` | Component actual feeding records (FEED-ACT-029). |
| `feed_actual_measures_20260716` | Deviation policies, findings measures and IOFC projection (FEED-ACT-030). |
| `feed_advice_connectors_20260714` | Herd-data connector configuration, observations and delta-sync journal. |
| `feed_advice_controlling_20260714` | Daily feeding controlling observations. |
| `feed_advice_lifecycle_20260714` | Persistent feeding groups and immutable ration versions. |
| `feed_assist_20260717` | Audited deterministic assist proposals (FEED-AI-046). |
| `feed_benchmark_20260717` | Benchmark report type (FEED-PERF-044). |
| `feed_chain_article_map_20260623` | FEED-CHAIN-004: Einzelfuttermittel → inventory.articles Mapping-Spalte. |
| `feed_chain_quality_lot_20260613` | FEED-CHAIN-003 — quality_lot_profiles + quality_release_decisions (domain_ops). |
| `feed_chain_verbrauch_20260612` | Futtermittel-Produktionsauftrag: Verbrauchs-Snapshot + Charge-Referenz. |
| `feed_consulting_20260716` | Consulting cases and observations (FEED-CONS-031). |
| `feed_consulting_measures_20260716` | Versioned measure lifecycle, notifications and report drafts (FEED-CONS-032). |
| `feed_core_business_20260715` | Feeding businesses, farm sites, herds and business grants (FEED-CORE-015). |
| `feed_core_feed_analyses_20260715` | FEED-CORE-019: versioned feed analyses and provenance. |
| `feed_core_feed_catalog_20260715` | Canonical feed catalog, products, values and revisions (FEED-CORE-018). |
| `feed_core_groups_20260715` | Versioned feeding-group profiles and parameter history (FEED-CORE-016). |
| `feed_core_reference_data_20260715` | Versioned feeding nutrient and unit reference data (FEED-CORE-017). |
| `feed_core_requirements_20260715` | Evaluation systems, requirement profiles and optimization runs (FEED-CORE-020). |
| `feed_editor_evaluations_20260715` | Persisted ration version evaluations (FEED-EDITOR-022). |
| `feed_editor_templates_20260716` | Immutable ration templates (FEED-EDITOR-025). |
| `feed_herd_snapshots_20260717` | Animal group snapshots + parameter confirmation (FEED-HERD-043). |
| `feed_import_jobs_20260716` | Feeding import jobs for the integration monitor (FEED-INT-034). |
| `feed_mixer_feedback_20260716` | Mixer feedback on feeding plan versions (FEED-INT-035). |
| `feed_perf_mlp_20260716` | MLP/Milchguete metrics on the daily feeding series (FEED-PERF-033). |
| `feed_plan_versions_20260716` | Immutable feeding plan versions (FEED-PLAN-026). |
| `feed_produktion_lifecycle_20260623` | DOM-FEED-PROD-004 — Mischfutter Produktionsauftrag, Rezeptur, QS-Log |
| `feed_qs_wf_cockpit_repair_20260626` | FEED-QS-001 + WF-COCKPIT-002: Futtermittel-QS-Tabellen + domain_workflow sicherstellen. |
| `feed_rbac_audit_20260717` | Unified master-data audit + tenant four-eyes policy (FEED-RBAC-048). |
| `feed_recipes_20260717` | Customer recipe cycle: recipes, versions, orders, deliveries (FEED-RECIPE-052). |
| `feed_reports_20260716` | Revision-safe feeding reports (FEED-REP-039). |
| `feed_reports_types_20260716` | Report types consulting/target_actual/trend (FEED-REP-040). |
| `feed_supply_handoffs_20260716` | Controlled feeding supply procurement handoffs (FEED-SUP-028). |
| `feldbuch_acker_waves_20260713` | Ackerschlagkartei wave fields (AS-W1/W2/W4/W5/W6). |
| `feldbuch_inkrement1_20260716` | Ackerschlagkartei Inkrement-1: Wirtschaftsjahr am Schlag. |
| `feldbuch_open_gaps_20260716` | Ackerschlagkartei open-gaps: Register, AUM, Lager, Offline client_ref. |
| `feldbuch_schlag_massnahme_20260226` | Add feldbuch_schlaege and feldbuch_massnahmen to domain_agrar |
| `ff7b1a7899b4_add_customer_inquiries_table` | add_customer_inquiries_table |
| `fibu_altspeicher_entfernen_20261123` | Die Schein-Fibu auf vier leeren public-Tabellen entfaellt (M3). |
| `fibu_connector_asset_ledger_rename_20260301` | FIBU Connector: QUADRIGA → ASSET_LEDGER (geschützter Name entfernt) |
| `fibu_connector_framework_20260301` | FIBU Connector Framework: Profile, Runs, Run-Items (domain_erp) |
| `final_single_head_merge_20260626` | Final single-head merge: alle Repair-Wellen in einen Head zusammenführen. |
| `finance_agrar_sales_repair_20260626` | BULK-REPAIR-001: Finance + Agrar + Sales Batch-Repair-Migration Wave 11. |
| `finance_followup_exports_einkauf_uq_20260406` | finance_followup_exports + optional unique (tenant_id, bestellnummer) |
| `finance_hr_einkauf_repair_20260626` | FINANCE-HR-EINKAUF-REPAIR-001: Finance + HR + Einkauf Batch-Repair Wave 12. |
| `finance_router_altspeicher_entfernen_20261123` | Fuenf Finanz-Alttabellen ohne Migration entfallen (M3). |
| `finance_sepa_ratenzahlung_20260623` | DOM-FINANCE-004: finance_sepa_mandate, sepa_batches, ratenzahlungsplaene, ratenzahlungsraten, mahnstufen_audit |
| `flow_spine_document_link_unique_20260915` | FSX-011: eindeutiger Belegbezug fuer offene Flow-Spine-Vorgaenge |
| `flow_spine_instance_documents_20260915` | FSX-DOC-LINKS: beteiligte Belege je Flow-Spine-Vorgang |
| `flow_spine_instances_20260326` | Flow Spine Instance persistence table |
| `flow_spine_lifecycle_20260417` | Extend flow spine instances with lifecycle state and timeline events |
| `folgeartikel_fremdschluessel_20261124` | Folgeartikel referenziell: Artikel und Folgeartikel muessen im selben Mandanten existieren (24.11.2026). |
| `foreign_goods_worklist_20260821` | Audit trail for the foreign-goods operator worklist. |
| `frachtabrechnung_20261226` | Frachtabrechnung ueber mehrere Touren und Gutschrift an den Spediteur (M4 LO-10, 26.12.2026). |
| `frachtauftrag_belegbezug_20261225` | Frachtauftrag mit Belegbezug, Gewicht und Frachtpreis (M4 LO-05, 25.12.2026). |
| `fristen_kalender_20261207` | Fristenkalender: fachlich freigegebene regionale Feiertagsregel je Frist, historisiert; Frist an der Berichtigung. |
| `fuhrpark_drucker_20261203` | Druckerzuordnung in der Fahrzeugakte. |
| `fuhrpark_tables_speditionen_20260225` | Add Fuhrpark sub-tables and Speditionen Frachttarife |
| `fuhrpark_tenant_ce_20261009` | Fuhrpark: additive tenant_id fuer Masken-CRUD (CE+MCP Isolation). |
| `fuhrpark_vertiefung_20260616` | Fuhrpark Vertiefung: Statushistorie, Schaeden, Bussgeld |
| `funktionale_gruppen_20261215` | Funktionale Gruppen des Artikels, zuerst die Kontenfindungsgruppe (Plan 15.12.2026, Paket 2.2). |
| `futter_etikett_pflichtangaben_20261225` | Pflichtangaben des Futtermitteletiketts am Produktionsrezept (M4 PM-13, 25.12.2026). |
| `futtermittel_sorten_produktion_20260410` | Futtermittel-Stammdaten, Rezepte, Produktionsaufträge und Sortenregister |
| `gdpr_request_processing_20261031` | Explicit CRM subject type and processing receipts; no guessed legacy identity. |
| `gebinde_stamm_beleg_20261124` | Gebinde-Mengeneinheit am Stamm, Gebindefaktoren je Artikel, versionierte Berechnungsabbilder (24.11.2026). |
| `geno_ergebnisverwendung_lauf_20261129` | Ergebnisverwendungslauf einer Genossenschaft mit Zustaenden und Protokoll (M3, 29.11.2026, ADR-087). |
| `geno_mitgliederabrechnung_20261130` | Steuerprofile und Mitgliederabrechnungen der Genossenschaft (M3, 30.11.2026, ADR-087, Schnitt 6). |
| `geno_nebenbuch_20261130` | Mitglieder-Nebenbuch der Genossenschaft: Geschaeftsguthaben als Einzelbewegungen (M3, 30.11.2026, ADR-087). |
| `geno_satzung_kontenrollen_20261129` | Satzungsprofile und Kontenrollen einer Genossenschaft (M3, 29.11.2026, ADR-087). |
| `genossenschaft_mitgliederregister_20261005` | Das Mitgliederregister einer eingetragenen Genossenschaft. |
| `gis_geojson_schlag_20260527` | GIS: geometry_geojson column on feldbuch_schlaege for polygon capture. |
| `gobd_archiv_erechnung_20260301` | GoBD: Archiv (document_artifacts) + E-Rechnung XML-Speicher |
| `gobd_aufbewahrungsfristen_20260301` | GoBD: domain_finance.aufbewahrungsfristen (operative Fristentabelle) |
| `gobd_journal_hash_chain_trigger_20260303` | GoBD Hash-Chain: Trigger für journal_entries (sequence_number, hash_prev, hash_current) |
| `governance_beschluesse_20261201` | Governance-Kern: Organe, Mandate, Sitzungen, Beschluesse, Abstimmungen, Nachweise (M3, 01.12.2026, ADR-089). |
| `governance_ddl_log_20261026` | Record every schema change (DDL) independent of the tool that issues it. |
| `governance_ddl_log_roles_20261026` | Prepare governance.ddl_events for separated database roles. |
| `grundfutteranalysen_20260419` | Grundfutter-Laboranalysen: LUFA/VDLUFA-Prüfberichts-Schema (GfE-2023) |
| `gutschrift_einwaende_20261215` | Einwaende gegen eine Gutschrift am DocFlow-Kopf (ERS ueber Docflow, Schnitt 3 - 15.12.2026). |
| `gutschrift_ust_20261012` | Gutschrift: Umsatzsteuer je Position, Netto/Steuer/Brutto getrennt, Erloeskonto je Steuerschluessel. |
| `gutschrift_vorsteuerkorrektur_20261206` | Vorsteuerkorrektur nach Widerspruch gegen eine Gutschrift: Verweis auf die Korrekturbuchung (Steuer-Wave D3d). |
| `harvest_rule_store_20261015` | Append-only harvest rule, measurement, calculation and approval journal. |
| `hr_applications_table_20260702` | hr: applications-Tabelle für Bewerbungs-Pipeline |
| `hr_employee_files_20261019` | Canonical tenant-bound personal file metadata; no pilot persistence. |
| `hr_personal_time_tracking_20260215` | hr personal time tracking tables |
| `hr_planning_tables_20260625` | HR planning tables — employee_time_profiles, calendar_events, payroll_exports, |
| `hr_training_onboarding_module_20260215` | hr training/qualification/onboarding module |
| `hrm_operations_gates_20260513` | HRM operations gates persistence and evidence workflow. |
| `hrm_zeiterfassung_abwesenheit_20260623` | DOM-HRM-004 — HRM Zeiterfassung, Abwesenheit, Arbeitszeitkonto |
| `inv_lot_depth_spec_p1_08` | SPEC-P1-08: Chargen-Tiefenmodell — Herkunft, Sperrgrund, QS-Status, received_at. |
| `inv_lot_trace_20260623` | DOM-INV-004.2/.4: inventory_lots + inventory_lot_movements + storno_ref column |
| `inv_movement_type_register_20260825` | Belegartenregister fuer das Bestandshauptbuch (DOM-INV-006). |
| `inventory_auxiliary_20260821` | Inventory auxiliary batch governance. |
| `inventory_charge_lineage_20260215` | inventory charge lineage links |
| `inventory_operations_20260409` | Add source_document fields to stock_movements |
| `inventory_service_shape_20261026` | Bring the public inventory compatibility tables into the inventory service's shape. |
| `inventory_stock_movements_consignment_ownership_20260215` | add ownership/consignment fields to inventory_stock_movements |
| `inventory_stock_movements_l3_fields_20260214` | extend inventory_stock_movements with l3 migration fields |
| `job_runner_tables_repair_20260625` | Repair job runner tables for runtime sweep category A. |
| `journal_entries_document_type_20260408` | domain_erp.journal_entries: document_type ergaenzen (GoBD Belegart) |
| `journal_entries_unify_20260301` | Journal: Eine Tabelle für List + Connector (domain_erp.journal_entries) |
| `journal_number_tenant_20261005` | Journal numbers identify entries within a tenant, never across tenants. |
| `journal_periode_nachfuellen_20261119` | Buchungsperiode der Journalbuchungen aus dem Buchungsdatum nachfuellen (M3). |
| `journal_status_pflicht_20261124` | Journalstatus ist Pflicht: Vorgabe draft, NOT NULL, nur die vier Status des Buchungsdienstes (24.11.2026). |
| `katalog_abgleich_20261216` | Herstellerkatalog-Framework, Teil b: Feldherkunft und Aenderungsvorschlaege (ADR Punkte 21, 22, 28, 30; K3b). |
| `katalog_dateiquellen_20261216` | Herstellerkatalog-Framework, Teil a: Dateiquellen, Feldzuordnung, Versionserkennung (ADR Punkte 29-30, Schritt K3a). |
| `katalog_lieferantenpreise_20261216` | Herstellerkatalog-Framework, Teil c: Lieferantenpreislisten in die Einkaufskonditionen (ADR Punkte 22, 28, 30; K3c). |
| `katalog_pdf_20261216` | Katalogdateien im Format PDF (ADR artikelvarianten-katalogquellen-20261215, Schritt K5, Teil b). |
| `katalog_register_20261215` | Datenquellen- und Lizenzregister, Importlaeufe und Katalogeintraege (ADR artikelvarianten-katalogquellen-20261215, K1). |
| `kontenplan_vorlage_20261204` | Branchenvorlage Kontenrahmen, Uebernahme je Mandant und versionierte Berichtszuordnung (Finanz-Wave D4a). |
| `konto_sperre_20261012` | Kontosperre: ein gesperrtes Konto nimmt keine neue Buchungszeile an. |
| `kontrakt_disposition_20261005` | Der Abruf einer kontrahierten Menge — als Tabelle, nicht als Laufzeit-DDL. |
| `kontrakt_lifecycle_fixing_20260623` | DOM-CON-004 — Kontrakt Lifecycle, Fixing, Settlement Tabellen |
| `kontrakt_ordnung_20261001` | Der Kontrakt-Overlay ohne Vertragsbezug wird stillgelegt. |
| `kontraktregister_20261001` | Das zentrale Kontraktregister bekommt eine Migration. |
| `kostenrechnung_stammdaten_20260618` | Kostenrechnung: Kostenstellen-Stammdaten + Kostenarten |
| `kunden_ackerbau_profil_20260604` | Ackerbau-Bedarfsprofil je Betrieb (Fläche → Dünger/PSM/Saatgut). |
| `kunden_bp_bridge_20260601` | Kunden→BusinessPartner Identitäts-Brücke (Phase 1 Stammdaten-Konsolidierung). |
| `kunden_crm360_20260607` | KIM 360°-CRM Satellit: kunden_crm360 (L3-Vertriebsfelder). |
| `kunden_deprecate_legacy_cols_20260602` | Phase 2D Schritt 4: Altspalten in public.kunden deprecaten (nur Metadaten). |
| `kunden_domain_tables_20260602` | Phase 2D Schritt 2: schlanke Domänentabellen für public.kunden (additiv, leer). |
| `kunden_geo_20260604` | Autoritative Geokoordinaten je Kunde (Kartengenauigkeit). |
| `kunden_kaeufer_profil_20260604` | Käufergruppen-Profil je Betrieb (Einkaufsverhalten + realistischer Zielanteil). |
| `kunden_kontakte_20260603` | Kunden-Kontakte für das Kunden-Cockpit (Kontakthistorie + Wiedervorlage). |
| `kunden_lookup_adressen_20260602` | Phase 2D Schritt 3: kunden_lookup liest Adresse aus kunden_adressen. |
| `kunden_lookup_view_20260602` | kunden_lookup View für schnelle Kundenauswahl (Phase 2D, Decomposition). |
| `kunden_mandant_20261226` | public.kunden bekommt einen eigenen Mandanten (M4 CR-01, 26.12.2026). |
| `kunden_milchvieh_profil_20260602` | Milchvieh-Profil je Kunde (Herde/Leistung/Zellzahl) — Agrar-Anreicherung. |
| `kunden_produktgruppen_bezug_20260603` | Ist-Bezug je Betrieb × Produktgruppe (rollierend 12 M) — Durchdringungs-CRM. |
| `kunden_satelliten_mandant_20261226` | Satelliten von public.kunden bekommen den Mandanten und Zeilensicherheit (M4 CR-01, 26.12.2026). |
| `kunden_unterlagen_20261224` | Unterlagen in der Kundenakte (M4 CRM-Paritaet "Unterlagen ablegen, ansehen und entfernen", 24.12.2026). |
| `kundenerklaerungen_20261227` | Kundenerklaerungen: Erklaerungsarten je Mandant und die abgegebenen Erklaerungen je Kunde (Auftrag 27.12.2026). |
| `kundennummer_mandant_20261101` | Kundennummer (= Debitorennummer) je Mandant eindeutig statt systemweit. |
| `kundenstamm_altlasten_entfernt_20261228` | Kundenstamm-Altlasten entfernt: leere Untertabellen und zweiter CRM-Kundenspeicher (28.12.2026). |
| `l3_deep_mask_parity_20260822` | Tenant-safe L3 deep-mask parity foundations. |
| `l3_legacy_interfaces_20260821` | Governed L3 Standard and Unimet adapter contracts. |
| `l3_recent_documents_20260821` | Personal authorized recent-document projection. |
| `l3_report_catalog_20260821` | Governed L3 report catalog fact projection. |
| `l3_runtime_hardening_20260822` | L3 runtime tenant and uniqueness hardening. |
| `lagercode_mandant_20261008` | Lagercode je Mandant eindeutig statt systemweit. |
| `lastschrift_mandant_20260930` | Eine Lastschrift gehoert einem Haus. |
| `lead_pdf_archive_20261007` | Lead qualification reference and persistent PDF content in PostgreSQL. |
| `lieferanten_abgleichstoleranzen_20261226` | EK-07: Abgleichstoleranzen je Lieferant (Satellit zu business_partners). |
| `lieferavis_beleg_tour_20261225` | Lieferavis mit Lieferschein, Tour und Zustellung (M4 LO-08, 25.12.2026). |
| `lieferschein_abgleich_20261007` | Eingangslieferschein: gegen welche Bestellung abgeglichen, und wann. |
| `lieferschein_status_bedingung_20260929` | Die Statusbedingung des Lieferscheins kennt die Zustaende, die es gibt. |
| `lkw_annahme_queue_article_reference_20260328` | LKW-Annahme-Queue article reference |
| `lkw_annahme_queue_klaerung_20260328` | LKW-Annahme-Queue Klaerungsdaten |
| `loading_stop_fk_20261023` | Enforce delivery notes and stops belonging to the same tour. |
| `loading_tenant_20261023` | Isolate legacy loading tours through their owning tenant. |
| `loeschauftrag_20261126` | Loeschauftrag mit Vier-Augen-Freigabe (M7 Loeschkonzept, Nutzerentscheid 26.11.2026). |
| `log_carrier_invoices_20260618` | LOG-FRACHT-001: Spediteur-Rechnungen (carrier_invoices) |
| `log_disposition_20260623` | DOM-LOG-004.2/.3: tour_disposition_checks + epod_settlements |
| `log_frachtbriefe_20260626` | LOG-FRACHTBRIEF-001: Frachtbrief-Tabelle fuer /api/v1/logistik/frachtbriefe. |
| `log_freight_tariff_storno_20260613` | Fracht-Tarif: Storno-Spalten (soft, auditierbar). |
| `log_logistics_core_20260612` | Logistik Kern-Tabellen (domain_logistics) — Alembic statt Runtime-DDL. |
| `log_touren_initial` | Verladung Domain Models Migration |
| `lohn_parameter_einheit_20270101` | Einheit des durchschnittlichen KV-Zusatzbeitrags: Satz statt EUR/Jahr. |
| `lohn_parameter_tabelle_20270101` | Lohn- und SV-Parameter als versionierte Tabelle (Nutzerentscheidung 01.01.2027). |
| `mahlbuchung_20261225` | Mahlbuchung: eine Rohwarencharge vermahlen, mehrere Erzeugnisse mit Ausbeute zubuchen (M4 PM-08, 25.12.2026). |
| `mahnstufen_verlauf_entfernen_20261123` | Der eigene Mahnstufen-Verlauf entfaellt - der Verlauf sind die Mahnungen (M3, ein Mahnweg). |
| `mail_workspace_20260821` | Role based ERP mail workspace. |
| `mailkonto_mandant_20261008` | Postfaecher je Mandant: ausgehende E-Mails ueber den Dienst des Mandanten. |
| `mandant_finanz_crm_20261007` | Ersteller eines Zahlungslaufs, Opportunity an der Aktivitaet. |
| `mandantenantrag_20261126` | Mandantenantrag - Selbstanlage mit Freigabe durch eine Person (M8, 26.11.2026). |
| `mask_action_audit_20260921` | Persist the audit contract already used by native mask commands. |
| `mask_frontend_bridges_20260917` | Tabellen fuer Masken-Bruecken, die bisher ins Leere zeigten. |
| `match_belegnachweis_20261206` | Vollständiger Belegnachweis gespeicherter Drei-Wege-Abgleiche. |
| `mcp_tool_executions_20260921` | Transactional replay journal for authenticated ERP tool calls. |
| `mde_inbox_hardening_20260821` | Harden the existing mobile sync queue for the MDE operator inbox. |
| `meldewesen_lifecycle_20260623` | DOM-MEL-004 — Meldewesen Lifecycle Tabellen (Intrastat/ELSTER/ATLAS) |
| `mengeneinheit_aeins_felder_20261124` | Mengeneinheiten-Stamm mit den Feldern der Grundmengeneinheit nach a.eins (24.11.2026). |
| `mengeneinheitengruppe_artikel_20261211` | Mengeneinheitengruppe am Artikel, Vorschlag aus der Warengruppe (Spec preisbezug-saatguteinheiten-20261210, PR 1). |
| `merge_agent_job_runner_20260626` | Merge Alembic heads: agent_proposals + job_runner_tables_repair. |
| `merge_crm_capture_pos_fiscal_20260609` | Merge CRM capture inbox and POS fiscal provider branches. |
| `merge_crm_ownership_prod_20260610` | Merge CRM ownership and production-readiness migration branches. |
| `merge_doc_proc_20260612` | Merge DOC- und PROC-Branch zu einem Alembic-Head. |
| `merge_dom004_feed_chain_20260623` | Merge parallel 2026-06-23 branches (DOM-*-004 wave + FEED-CHAIN-004). |
| `merge_driver_time_hrm_gates_20260517` | merge driver_time and hrm_gates heads |
| `merge_einkauf_log_agent_20260626` | Merge Alembic heads: einkauf_ls_opportunities_repair + merge_log_agent. |
| `merge_finance_warehouse_20260626` | Merge Alembic heads: finance_agrar_sales_repair + merge_warehouse_einkauf. |
| `merge_heads_20260522` | Merge: agrar_ernte_planung_20260520 + fachliche_vertiefung_wave13_20260522 |
| `merge_heads_docflow_agrar_einkauf_20260301` | Merge heads: Agrar, Einkauf RE-Workflow, Docflow GoBD Schritt 3 |
| `merge_heads_ops_and_erp_20260304` | merge heads: domain_ops (missing_ops) and domain_erp (finance tables) |
| `merge_hr_tax_20261019` | Join the independently delivered HR and tax-account migration branches. |
| `merge_l3c_and_procurement_indexes_20260213` | Merge Alembic heads l3c_gap_001 and optimize_procurement_indexes_20260213. |
| `merge_log_agent_20260626` | Merge Alembic heads: log_frachtbriefe + merge_agent_job_runner. |
| `merge_log_agri_heads_20260623` | Merge log_disposition and agri_silo_lot_link heads (DOM-INV-004 pre-step). |
| `merge_sales_orders_and_consignment_20260215` | merge heads sales_orders_items_shipping and consignment_storage_fee_engine |
| `merge_supply_production_readiness_20260610` | Merge supply-chain and production-readiness migration branches. |
| `merge_warehouse_einkauf_20260626` | Merge Alembic heads: warehouse_schema_repair + merge_einkauf_log_agent. |
| `merge_wave104_20260326` | Merge Wave 104 migrations with main head |
| `mobile_event_queue_20260619` | MOB-SYNC-001: Mobile Offline-Sync Event-Queue |
| `nebenbuch_abstimmung_tabelle_20261123` | Die Nebenbuch-Abstimmung bekommt ihre Tabelle auch auf einer frischen Installation (M3). |
| `nebenkostenvorgaben_20261214` | Kalkulatorische Nebenkostenvorgaben je Artikel oder Warengruppe (Spec preisbezug-saatguteinheiten-20261210, PR 3). |
| `neuro_step_audit_einkauf_tenant_20260405` | neuro_step_audit_trace + einkauf_bestellungen.tenant_id |
| `neuroassist_state_graph_confidence_ledger_20260329` | Neuro State Graph + Confidence Ledger tables |
| `niederlassungen_standard_20261203` | Systemniederlassungen je Mandant: 0 Hauptgeschaeftsstelle, 10 Strecke, 11 Vorkaeufe (03.12.2026). |
| `normalize_finance_hr_contracts_20260610` | Normalize finance account values and restore HR shift schema. |
| `nummernkreis_mandant_cascade_20261102` | Nummernkreise gehoeren dem Mandanten: Fremdschluessel mit ON DELETE CASCADE. |
| `offene_posten_fields_crud_20260214` | Extend offene_posten with L3 fields for full CRUD. |
| `offenes_schliessen_20261008` | Bestellkommunikation mit Inhalt; Bankkonten im Mandanten. |
| `ops_chargen_add_mhd_20260215` | add mhd to ops_chargen |
| `ops_chargen_qs_fields_20260214` | add qs fields to ops_chargen |
| `ops_domain_initial` | Operations Domain Models Migration |
| `ops_fahrer_tenant_20261124` | ops_fahrer bekommt tenant_id (M4-LO-P0 Mandantenleck). |
| `ops_wave106_operations_crud_20260519` | Wave 106: Operations CRUD — Versicherungen, Wartung/Anlagen, Tankstelle/Zapfungen, |
| `ops_wave107_remaining_stubs_20260520` | ops_wave107_remaining_stubs — DB tables for critical in-memory stores |
| `optimize_procurement_indexes_20260213` | Optimize indexes for documents/procurement frequent query paths. |
| `partner_bankverbindungen_20261207` | Kanonische Partner-Bankverbindung (Z1, Zahlungsverkehr-Konsolidierung 07.12.2026). |
| `partner_kontonummern_20261102` | Stufe 3b Geschaeftspartnerstamm: eigene Debitoren- und Kreditorennummer je Partner. |
| `partner_rueckfuellung_20261101` | Stufe 2 Geschaeftspartnerstamm: bestehende Kunden und Lieferanten Partnern zuordnen. |
| `partner_steuerstatus_20261203` | Steuerstatus des Geschaeftspartners mit Gueltigkeit und Nachweis (03.12.2026, Steuer-Wave B). |
| `partnersuche_plz_ort_20261215` | Partnersuche im Beleg auch nach PLZ und Ort (Vorgabe 14.12.2026 "Belegeinstieg wie L3"). |
| `pcn_meldungen_20260326` | PCN-Meldungen Persistenz-Tabelle (Wave 104 Gap-D) |
| `perf_indexes_apply_20260602` | Catch-up: Performance-Indizes auf bereits migrierten DBs anlegen. |
| `perf_indexes_multitenant_20260408` | perf: add missing database indexes for multi-tenant queries |
| `performance_indexes_20260526` | Performance indexes for high-frequency query patterns. |
| `periode_statuswoerterbuch_20261001` | Eine Buchungsperiode hat einen Zustand, nicht drei Vokabulare. |
| `periodische_buchungen_ein_weg_20261227` | Periodische Buchungen: ein Speicher, der wirklich bucht (27.12.2026). |
| `personal_organisation_zeitkonto_20261006` | Organisationseinheiten und Zeitkontokorrekturen — zwei fehlende Tabellen. |
| `personenkonto_journalzeile_20261126` | Personenkonto an der Journalzeile (M3, Nutzerentscheid 26.11.2026). |
| `portal_interessenten_preise_20261020` | Kundenportal: Interessenten und Preisspiegel als Tabellen statt Arbeitsspeicher. |
| `portal_kundenzugaenge_20261014` | Portal: gepruefte Zuordnung einer Anmeldung zu Kundenkonten (TENANT-DOC-001). |
| `portal_lohndienst_persistenz_20261014` | Portal: Lohndienst-Auftraege und Empfehlungen in PostgreSQL; Portalrollen (PORTAL-CONTEXT-001). |
| `portal_order_idempotency_20261014` | Portal-Bestellungen: Spalte idempotency_key, eindeutig je Mandant und Kunde. |
| `portal_unterlagen_20261227` | Unterlagen fuer das Kundenportal: Zertifikate, Merkblaetter und Rundschreiben des Mandanten, dazu die Freigabe von |
| `pos_ebelege_20261223` | Elektronischer Beleg der Kasse mit Zustimmung des Empfaengers (ADR-FIN-CASH-001, BON-02). |
| `pos_fiscal_providers_20260609` | POS fiscal provider abstraction and evidence tables. |
| `pos_geldtransit_20261223` | Abgleich des Geldtransits zwischen Kasse und Bank (ADR-FIN-CASH-001, GT-01 bis GT-04). |
| `pos_geldtransit_storno_20261223` | Geldtransit Kasse/Bank nach ABN-01: Kontenbezeichnung, Storno einer Bankbestaetigung (GoBD). |
| `pos_gutscheine_20261222` | Gutscheine der Kasse (ADR kasse-neuaufbau-20261221, Schritt K6a). |
| `pos_kartenverrechnung_20261223` | Kartenzahlungen der Kasse auf eigenem Verrechnungskonto (ADR-FIN-CASH-001, FIBU-03). |
| `pos_kassenbewegung_lfd_20261227` | Kassenbewegungen: laufende Erfassungsnummer ``lfd`` statt Uhrzeit als Reihenfolge. |
| `pos_kassentag_20261221` | Kassentag mit Anfangsbestand, Kassensturz und Kassenbewegungen (ADR kasse-neuaufbau-20261221, Schritt K4). |
| `pos_notbetrieb_20261221` | TSE-Ausfall und Notbetrieb der Kasse (ADR kasse-neuaufbau-20261221, Schritt K5). |
| `pos_tagesabschluss_lifecycle_20260623` | DOM-POS-004 — POS Tagesabschluss Lifecycle Tabellen |
| `pos_ust_je_satz_20261119` | Kassiervorgaenge fuehren ihren Bruttobetrag je Umsatzsteuersatz (M3, POS-Umsatzsteuer). |
| `pos_zahlarten_aktionen_20260930` | Zahlarten und Kassenaktionen bekommen eine Migration. |
| `position_preisbezug_20261124` | Belegposition mit Preisbezugsmenge - Preis je 100 Liter, ohne die Menge umzurechnen (24.11.2026). |
| `postfach_microsoft_20261008` | Postfaecher: Anbieter Microsoft 365. |
| `preisbezug_position_20261214` | Preisbezugsabbild an der Belegposition (Spec preisbezug-saatguteinheiten-20261210, PR 2). |
| `preisfindung_rabattregeln_20261005` | Rollenrabatte als Tabelle — und ein Rabatt bleibt unter hundert Prozent. |
| `pricing_staffelrabatt_artikel_m2m_20260702` | pricing: staffelrabatte <-> artikel als many-to-many |
| `pricing_staffelrabatte_20260701` | pricing: staffelrabatte Tabelle anlegen |
| `proc_bestellung_wareneingang_20260623` | DOM-PROC-004: proc_bestellung_status_log, proc_wareneingaenge, proc_rechnungspruefungen |
| `proc_ers_credit_20260611` | Procurement ERS credit notes (Gutschriftsverfahren). |
| `proc_follow_up_20260611` | Procurement match follow-up actions (append-only). |
| `proc_rfq_20260611` | RFQ tables for procurement quotation process. |
| `proc_three_way_invoice_20260611` | Ensure finance_erechnungen for procurement three-way match. |
| `prod_fibu_journal_ref_20260618` | PROD-FIBU-001: fibu_journal_ref auf ProduktionsAuftrag |
| `production_control_20260821` | Production control worklist and audit. |
| `produktgruppen_kaeufer_20260604` | Käuferlogik je Produktgruppe + echte Signal-Herkunft. |
| `projektion_cursor_20260930` | Die Projektionsbuchhaltung bekommt eine Migration. |
| `psm_fristen_20261215` | Pflanzenschutz-Fristen je Kennnummer (ADR artikelvarianten-katalogquellen-20261215, Punkt 23; Schritt K2). |
| `psm_sachkunde_abgabe_20261217` | PSM-Abgabe mit Sachkundepruefung (Paragraf 23 Abs. 1 PflSchG; Schritt P1, Auftrag 17.12.2026). |
| `psm_stamm_20261217` | Regulatorischer PSM-Stamm mit Datenstaenden (ADR artikelvarianten-katalogquellen-20261215, Punkt 33; Schritt A4a). |
| `psm_zulassungen_register_entfernen_20261104` | Entfernt das ersetzte Zulassungsregister einschliesslich Testdaten. |
| `query_center_20260821` | Safe query-center definitions and audit. |
| `quittung_ohne_vorgang_20261006` | Vier Tabellen fuer drei Wege, die bisher nur quittiert haben. |
| `rahmenauftrag_afa_tabellen_20261102` | Tabellen, die Rahmenauftraege und AfA-Laeufe schon benutzen, auf frischen Installationen anlegen. |
| `rations_feeding_control_20260711` | Persisted feeding-control logs (DLG 01/2025 F1). |
| `rations_integrations_20260712` | Rations integration import journal. |
| `rations_zugang_dsgvo_20260420` | rations_zugang DSGVO access control table |
| `rechteklaerung_20261216` | Rechteklaerungs-Register (ADR artikelvarianten-katalogquellen-20261215, Punkte 27-29; Schritt R1). |
| `reklamation_nummer_20260930` | Die Reklamation bekommt eine Nummer, die man nennen kann. |
| `repair_article_dangerous_goods_20260610` | Repair dangerous-goods columns required by the Article runtime model. |
| `repair_business_partner_contract_20260610` | Complete the canonical business-partner runtime contract. |
| `repair_core_schema_drift_20260609` | Repair schema objects missing from databases stamped past older migrations. |
| `repair_customer_contract_20260610` | Complete the canonical CRM customer runtime contract. |
| `repair_runtime_contract_columns_20260610` | Repair runtime columns required by current ORM and domain checks. |
| `repair_runtime_model_alignment_20260610` | Align fresh installations with current CRM and article runtime models. |
| `repair_runtime_schema_20260610` | Bring runtime models that predate Alembic under the migration contract. |
| `rls_agrar_ernte_abrechnung_20261231` | Zeilenschutz fuer Ernteannahme und Erzeugerabrechnung in ``domain_agrar``. |
| `rls_agrar_saatgut_20261229` | Zeilenschutz fuer den Saatgut-Katalog ``domain_agrar.agrar_saatgut``. |
| `rls_artikel_kindtabellen_20261228` | Mandant und Zeilenschutz fuer die Artikel-Untertabellen Analysen und Druckeinstellungen. |
| `rls_booking_templates_shared_20261027` | Shared booking templates: 'system' templates readable for every tenant. |
| `rls_crm_contacts_20261229` | Mandant und Zeilenschutz fuer die Kundenkontakte ``domain_crm.contacts``. |
| `rls_crm_customers_20261229` | Zeilenschutz fuer den Kundenstamm ``domain_crm.customers``. |
| `rls_crm_farm_profiles_20261229` | Zeilenschutz fuer die Betriebsprofile ``domain_crm.farm_profiles``. |
| `rls_crm_leads_20261229` | Zeilenschutz fuer die Verkaufschancen am Kunden ``domain_crm.leads``. |
| `rls_crm_opportunities_20261229` | Zeilenschutz fuer die Verkaufschancen ``domain_crm.crm_opportunities``. |
| `rls_dienst_tabellen_20261231` | Zeilenschutz fuer die Tabellen der Dienste: Buchungsperioden und Lager/Wareneingang. |
| `rls_docflow_child_keys_20261027` | Tenant-bound keys for the children of the document backbone (P5 tables). |
| `rls_domain_audit_compliance_20261027` | Row-level security for audit attestations and compliance records (RLS domain slice). |
| `rls_domain_crm_20261027` | Row-level security for the CRM master data (RLS domain slice crm). |
| `rls_domain_docflow_20261027` | Row-level security for the document backbone (RLS domain slice docflow). |
| `rls_domain_einkauf_20261027` | Row-level security for purchasing (RLS domain slice einkauf). |
| `rls_domain_erp_20261028` | Row-level security for domain_erp part 1 (bank accounts, creditors, debitors, dunning notices, gift cards, |
| `rls_domain_hr_20261027` | Row-level security for domain_hr master data (RLS domain slice hr). |
| `rls_domain_inventory_20261027` | Row-level security for the inventory master data and stock documents (RLS domain slice inventory). |
| `rls_domain_ki_20261027` | Row-level security for the AI domain: agent proposals, tool executions, knowledge versions. |
| `rls_domain_logistics_20261028` | Row-level security for domain_logistics (tours, stops, events, disposition checks, ePOD settlements, freight |
| `rls_domain_nachweisraum_20261027` | Row-level security for the evidence room (RLS domain slice nachweisraum). |
| `rls_domain_ops_20261028` | Row-level security for domain_ops, part 1 (schema only, no data change). |
| `rls_domain_ops_teil2_20261028` | Row-level security for domain_ops part 2: the eight tables without a tenant column that are empty live. |
| `rls_domain_pricing_20261027` | Row-level security for domain_pricing (RLS domain slice, first after P0-P7). |
| `rls_domain_sales_20261027` | Row-level security for the sales documents (RLS domain slice sales). |
| `rls_domain_shared_20261027` | Row-level security for tenant tables in domain_shared (RLS domain slice shared). |
| `rls_erp_kontenrahmen_20261229` | Zeilenschutz fuer den Kontenplan ``domain_erp.chart_of_accounts``: eigene Konten plus gemeinsamer Kontenrahmen. |
| `rls_inventar_bestand_20261231` | Bestand, Partien, Bewegungen und EPCIS-Ereignisse des Inventar-Dienstes: angelegt und unter RLS. |
| `rls_knowledge_objects_shared_20261027` | Row-level security for knowledge objects: own objects plus shared product knowledge. |
| `rls_nutrient_compositions_20261028` | Row-level security for domain_agrar.nutrient_compositions (Naehrstoffgehalte der Duengemittel). |
| `rls_ops_chargen_20261229` | Zeilenschutz fuer die Chargen ``domain_ops.ops_chargen``. |
| `rls_pilot_finance_20261026` | Row-level security pilot: domain_finance and the posting journal (RLS plan P3). |
| `rls_rollout_20261026` | Roll row-level security out to the class-A tables cleared by the analysis (RLS plan P5). |
| `rls_schluessel_ics_token_20270101` | Zeilenschutz fuer API-Schluessel und ICS-Abo-Token. |
| `rls_shared_users_20261230` | Zeilenschutz fuer die Nutzerprofile ``domain_shared.users``: eigene Nutzer plus die technischen System-Konten. |
| `rls_silos_touren_20261229` | Zeilenschutz fuer die Silos ``domain_inventory.silos`` und die Touren ``domain_log.log_touren``. |
| `rls_system_read_justified_20261027` | Shared 'system' rows readable only where justified (RLS, system-wide). |
| `rls_system_role_20261026` | Row-level security for tables freed by the valeo_system connection (RLS plan P6). |
| `rls_tour_positionen_20261230` | Mandant und Zeilenschutz fuer die Positionstabellen der Tour: Stopps, Lieferscheine, Ereignisse. |
| `rls_verified_agrar_20261027` | RLS for two Agrar tables whose API tenant fallbacks have been removed. |
| `rohware_schema_canonical_20261115` | Extend the canonical raw-material settlement catalog with lifecycle and formula lines. |
| `ruestlisten_tabelle_20261103` | Rüstlisten (Kommissioniervorbereitung): Tabelle, die der Weg /lager/ruestliste schon benutzt. |
| `runtime_ddl_to_migrations_20261026` | Move schema objects that the application created at request time into the migration chain. |
| `runtime_sweep_repair_20260702` | RUNTIME-SWEEP-REPAIR-001: Fresh-DB-Drift schliessen (SPEC-P0-02). |
| `saatgut_eh_20261214` | Saatgut nach EH: Deklaration am Artikel, Partiewerte an der Charge, Abbild an der Belegposition. |
| `saatgut_lizenzabrechnung_20261217` | Lizenzabrechnung je Sorte und Wirtschaftsjahr (ADR artikelvarianten-katalogquellen-20261215, Punkt 26; S1c). |
| `saatgut_partie_anerkennung_20261217` | Saatgutpartie mit Anerkennung, die bleibt (ADR artikelvarianten-katalogquellen-20261215, Punkt 26; S1b). |
| `sales_ab_preisabweichung_20260623` | DOM-SALES-004: sales_ab_status_log, lieferschein_close_log, sales_preisabweichungen |
| `sales_angebot_auftrag_tables_20260225` | Add sales_offers, sales_offer_items, sales_orders, sales_order_items to domain_crm |
| `sales_beleg_druck_buchung_20260917` | Druck- und Buchungsstand an Auftrag und Angebot. |
| `sales_credit_returns_pricing_20260305` | Sales: credit notes, returns, price list items |
| `sales_delivery_notes_branches_audit_20260216` | Add sales delivery notes, branches, and audit attestations tables. |
| `sales_delivery_storno_20260611` | DOM-SALES-004.4 — Lieferungs-Storno (Grund am Lieferschein). |
| `sales_invoice_lines_20260915` | Ausgangsrechnung und Rechnungsposition als eigene Objekte |
| `sales_o2c_link_20260610` | sales O2C-Link — Auftrag→Lieferschein-Verknüpfung (DOM-SALES-004.1) |
| `sales_offer_number_tenant_20261031` | Scope active offer numbers to their tenant without changing historical data. |
| `sales_orders_items_shipping_20260215` | Add sales_order_items relation and shipping_method on sales_orders. |
| `scheinwege_mandant_20261103` | Batch 8 Scheinwege: Seeds und Testreste weg, Foerderung und Labor im Mandanten, Marketingtabelle entfernt. |
| `screen_definition_drafts_20260916` | Studio ScreenDefinition drafts for Masken-Studio persistency. |
| `seed_anlage1_abzugstabelle_template_20260303` | seed Anlage 1 (Abzugstabelle Qualität) amendment template |
| `seed_default_tenant_20260214` | seed default tenant for foreign-key constrained domain tables |
| `selbstfakturierung_20261203` | Gutschriftsverfahren: Vereinbarung mit Gueltigkeit, steuerlicher Widerspruch (03.12.2026, Steuer-Wave B). |
| `self_billing_m3_konsolidierung_20261127` | Self-Billing M3: Agrar-Erweiterung an DocFlow + Idempotenz. |
| `service_anfragen_20261027` | Service-Anfragen und ihre Rueckmeldungen liegen in der Datenbank. |
| `sorte_referenz_20261216` | Sorte als Referenz und Gebuehren je Wirtschaftsjahr (ADR artikelvarianten-katalogquellen-20261215, Punkte 24, 32; |
| `sorteneigenschaften_20261216` | Sorteneigenschaften als Katalogeintraege (ADR artikelvarianten-katalogquellen-20261215, Punkte 24, 27; K4c). |
| `spiegel_quellreferenz_20261125` | Spiegelbetrieb L3: Quellreferenz je uebernommenem Datensatz und Uebernahmeprotokoll (M6, 25.11.2026). |
| `standardartikel_rolle_20261210` | Standardrolle am Artikel: fester Bezug der Fachlogik auf Standardartikel (10.12.2026). |
| `standardrollen_umbenennen_20261210` | Standardrollen umbenennen: gespeicherte Rollen aus #331 auf die Systemfunktionen aus #332 (10.12.2026). |
| `steuerfall_merkmale_20261203` | Merkmale fuer die Steuerfindung am Artikel (03.12.2026, Steuer-Wave C). |
| `steuernachweis_mandant_20261001` | Steuerliche Nachweise bekommen eine Migration — und einen Mandanten. |
| `steuernachweise_20261203` | Steuerliche Nachweise je Beleg: Gelangens- und Ausfuhrnachweis mit Frist (03.12.2026, Steuer-Wave C). |
| `steuersaetze_20261203` | Versionierte Steuersaetze je Mandant fuer die Steuerfindung (03.12.2026, Wave A). |
| `steuerschluessel_aufwandskonto_20261013` | Steuerschluessel tragen ein Aufwandskonto fuer Eingangsbelege. |
| `steuerschluessel_einheit_20261012` | Steuerschluessel: eine Quelle. Erloeskonto und Paragraf-24-Kennzeichen an ``tax_keys``. |
| `steuerzuordnungen_20261204` | Zuordnung Steuerkategorie -> Konten, UStVA-Kennzahlen, DATEV-BU je Mandant, versioniert mit Freigabe (Wave D). |
| `strecke_altstruktur_entfernen_20261208` | Alte Streckenstruktur entfernen (Z2d-3b, Nutzerentscheidung 08.12.2026). |
| `streckengeschaefte_20261226` | Streckengeschaeft als eigene Akte ueber Einkaufs- und Verkaufsseite (M4 KS-14/KS-17, 26.12.2026). |
| `streckengeschaefte_table_merge_20260424` | Streckengeschaefte persistent (public.streckengeschaefte); merge mehrerer Alembic-Heads. |
| `studio_history_20261014` | Transactional append-only Studio revision history. |
| `suchbegriff_suchschluessel_20261202` | Suchbegriff am Geschaeftspartner, Suchschluessel mit Praefix-Index (02.12.2026). |
| `supply_chain_events_20260610` | supply_chain_events — append-only Ketten-Ereignis-Log (DOM-SUPPLY-004.2) |
| `tank_adapter_20260821` | Tank adapter inbox and delivery-note handover. |
| `tapi_calls_20260603` | TAPI/Telefonie — eingehende Anrufe für Click-to-Customer-Popup. |
| `tax_account_category_20261019` | Steuerkonten: Kategorie ``tax`` auf die Kategorien des Kontenplan-Schemas umstellen. |
| `team_calendar_20260821` | Team calendar ownership and privacy model. |
| `user_screen_overlays_uix071` | UIX-071 user screen overlays. |
| `ust_id_pruefungen_20261203` | Pruefprotokoll der USt-IdNr. (VIES/BZSt) je Mandant (03.12.2026, Steuer-Wave B). |
| `ustva_berichtigungskette_20261223` | Uebermittelte Umsatzsteuer-Voranmeldungen unveraenderlich, Berichtigungen versioniert (PR #490, Punkt 7). |
| `ustva_quelle_20261206` | Berechnungsquelle im UStVA-Snapshot speichern. |
| `ustva_voranmeldungen_20260527` | UStVA Voranmeldungen Tabelle (§ 18 UStG ELSTER-Übertragung). |
| `vat_codes_entfernt_20261012` | vat_codes entfaellt: Steuerschluessel kommen allein aus domain_erp.tax_keys. |
| `vat_return_bearbeiter_20261027` | UStVA-Anmeldungen speichern, wer berechnet, geprueft, freigegeben und uebermittelt hat. |
| `verkauf_fehlende_spalten_20260929` | Fuenf Spalten, die der Code schreibt und keine Migration anlegt. |
| `versandwege_echt_20261008` | Versandwege: Anfragen mit Mandant, Mahnungen mit Versandweg. |
| `vertreter_am_partner_20261214` | Vertreter am Geschaeftspartner (Vorgabe 14.12.2026: Belegeinstieg wie L3). |
| `waage_tenant_20261030` | Bind operations scales to verified tenant; leave unknown legacy ownership unassigned. |
| `waagen_wiegungen_mandant_20261103` | Waagen und Alt-Wiegungen im selben Mandantenmuster wie die uebrigen domain_ops-Tabellen. |
| `warehouse_schema_repair_20260626` | WAREHOUSE-REPAIR-001: domain_inventory.warehouses fehlende Spalten nachziehen. |
| `warehouse_wms_structure_20260517` | WMS warehouse zones, bins, bin_stock, pick_lists and pick_list_lines |
| `warengruppe_fk_20261210` | Artikel -> Warengruppe als mandantengebundener Fremdschluessel (ADR artikelmodell-20261210, Entscheidung 3). |
| `wave3_wf_trigger_log_20260618` | wave3: wf_trigger_log + bank_statements + bank_statement_lines + waagen_quittungen |
| `we_re_20261208` | WE/RE-Verpflichtungen (Z2d, Nutzerentscheidung 08.12.2026): bestaetigte Streckenlieferung ohne Rechnung. |
| `we_re_abzug_20261208` | WE/RE-Mengenabzug bei Schlussabrechnung (Z2c, 08.12.2026). |
| `we_re_verrechnung_20261208` | WE/RE-Verrechnung (Z2d-2, 08.12.2026): welche Rechnungsposition welche Lieferposition mit welcher Menge und welchem |
| `webhook_zustellprotokoll_20261001` | Ein Zustellversuch braucht einen Nachweis. |
| `webshop_tabellen_20261020` | Webshop-Anbindung: Konfigurationen, Bestellungen und Synchronisationsprotokoll als Tabellen. |
| `wf_cockpit_persist_20260625` | WF-COCKPIT-PERSIST-001: Persistente Workflow-Cockpit-Tabellen. |
| `whatsapp_bestell_inbox_20260603` | WhatsApp Bestell-Inbox — eingehende Freitext-Bestellungen + AI-Extraktion. |
| `whistleblower_eine_tabelle_20260930` | Hinweisgebermeldungen bekommen eine Migration, eine Form und einen Mandanten. |
| `wiegung_kanonisch_20261005` | Ein Wiegeergebnis, eine Tabelle — und das Netto stimmt. |
| `wms_material_flow_stock_link_20260619` | WMS-FLOW-001: silo_cells current_stock_kg + BAB-Umlagen-Tabelle |
| `wms_pickposition_stand_20261110` | WMS-Pickposition fuehrt ihren Stand (BELEG-052 Phase 1). |
| `wms_warehouse_aisles_20260612` | WMS: Lager-Gang (warehouse_aisles) + optionale Zuordnung auf warehouse_bins. |
| `zm_belegnachweise_20261206` | Geprüfte Meldezeilen zur Zusammenfassenden Meldung je Belegposition. |
| `zm_entgeltaenderungen_20261207` | ZM: nachtraegliche Entgeltaenderungen getrennt von Berichtigungen (UStAE 18a.4 / 18a.5). |
| `zm_meldestaende_20261206` | Unveränderliche ZM-Berichtigungen und Meldestände. |
| `zm_randfaelle_20261207` | ZM-Randfaelle nach Review 07.12.2026: Belegdatum neben dem Aenderungszeitpunkt, begruendete Fristausnahme. |
| `zusammenfuehrung_20261005_eudr_uebermittlung_trifft_bank_gl_` | Fuehrt die beiden Koepfe zusammen: EUDR-Uebermittlung und Bank-GL-Bindung. |
| `zusammenfuehrung_20261005_preis_journal` | Fuehrt die beiden Koepfe zusammen: Preisfindung und Journalnummer. |
