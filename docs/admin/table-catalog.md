---
title: Tabellenkatalog (physisch)
type: reference
audience: [entwickler, architect, betrieb]
owner: Cursor
status: aktiv
last_reviewed: 2027-01-02
version: 1.0.0
description: Generierter Katalog der domain_*-Tabellen aus information_schema.
---

# Tabellenkatalog (physisch)

> Automatisch generiert via `python scripts/generate_table_catalog.py`. **Nicht manuell bearbeiten.**

Quelle: `information_schema` nach `alembic upgrade head`. Verbraucher: SQL/ORM unter `app/`.
Logisches Modell: [ERD Canonical Domain](../architecture/views/erd-canonical-domain.md).
Lebenszyklus (Maske ≠ Drop): [Datenmodell & Tenancy](../entwickler/datenmodell-tenancy.md).

**31 Schemas, 779 Tabellen, 10194 Spalten.**

## Schemas

| Schema | Domain | Tabellen | Spalten |
|---|---|---|---|
| `domain_agrar` | `agrar` | 88 | 1113 |
| `domain_audit` | `platform` | 1 | 11 |
| `domain_compliance` | `dms-compliance` | 16 | 200 |
| `domain_contracts` | `agrar` | 3 | 30 |
| `domain_controlling` | `finance` | 9 | 88 |
| `domain_crm` | `crm` | 50 | 894 |
| `domain_dev_mock` | `platform` | 1 | 7 |
| `domain_docflow` | `dms-compliance` | 30 | 388 |
| `domain_docs` | `platform` | 2 | 25 |
| `domain_einkauf` | `procurement` | 16 | 259 |
| `domain_erp` | `finance` | 67 | 870 |
| `domain_finance` | `finance` | 20 | 205 |
| `domain_futtermittel` | `agrar` | 8 | 83 |
| `domain_hr` | `hr` | 31 | 381 |
| `domain_hrm` | `hr` | 3 | 32 |
| `domain_integration` | `platform` | 6 | 67 |
| `domain_inventory` | `inventory` | 91 | 1263 |
| `domain_log` | `platform` | 4 | 63 |
| `domain_logistics` | `logistics` | 10 | 114 |
| `domain_meldewesen` | `finance` | 2 | 21 |
| `domain_mfg` | `inventory` | 3 | 15 |
| `domain_nachweisraum` | `dms-compliance` | 3 | 31 |
| `domain_ops` | `inventory` | 74 | 1072 |
| `domain_portal` | `crm` | 12 | 207 |
| `domain_pos` | `finance` | 12 | 131 |
| `domain_pricing` | `finance` | 5 | 49 |
| `domain_procurement` | `procurement` | 5 | 52 |
| `domain_reporting` | `finance` | 6 | 80 |
| `domain_sales` | `crm` | 6 | 56 |
| `domain_shared` | `platform` | 192 | 2350 |
| `domain_workflow` | `platform` | 3 | 37 |

## Geschwister-Modelle

- `domain_crm.crm_consents` neben `domain_crm.crm_contact_consents` — Zwei Fachmodelle, zwei Tabellen — nicht umdeuten.

## Gleicher Tabellenname in mehreren Schemas

- `business_partners` in `domain_crm`, `domain_erp`
- `harvest_acceptances` in `domain_agrar`, `domain_inventory`
- `open_items` in `domain_erp`, `domain_shared`
- `policy_rules` in `domain_erp`, `domain_shared`
- `weighing_tickets` in `domain_agrar`, `domain_inventory`

## Verbraucher

Quelle: SQL und ORM unter `app/`, native ScreenDefinition-`dataSources`.

| Tabelle | gelesen von | geschrieben von | Masken |
|---|---|---|---|
| `domain_agrar.agrar_biostimulanzien` | `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.agrar_duenger` | `app/api/v1/endpoints/agrar_stammdaten_kommandos.py`, `app/infrastructure/models/agrar_models.py` | `app/api/v1/endpoints/agrar_stammdaten_kommandos.py` | — |
| `domain_agrar.agrar_duenger_mischungen` | `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.agrar_maschinen` | `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.agrar_partie_links` | `app/services/agrar_partie_aggregate_service.py` | `app/services/agrar_partie_aggregate_service.py` | — |
| `domain_agrar.agrar_partien` | `app/services/agrar_partie_aggregate_service.py`, `app/services/agrar_trocknung_abrechnung_service.py` | `app/services/agrar_partie_aggregate_service.py` | — |
| `domain_agrar.agrar_psm` | `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.agrar_saatgut` | `app/infrastructure/models/agrar_models.py`, `app/services/saatgutberatung.py` | — | — |
| `domain_agrar.agrar_saatgut_lizenzen` | `app/services/saatgut_lizenzabrechnung.py` | `app/services/saatgut_lizenzabrechnung.py` | — |
| `domain_agrar.agrar_sachkunde` | `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.agrar_selbstabrechnung_status_log` | — | `app/services/agrar_selbstabrechnung_lifecycle_service.py` | — |
| `domain_agrar.agrar_selbstabrechnungen` | `app/services/agrar_selbstabrechnung_lifecycle_service.py` | `app/services/agrar_selbstabrechnung_lifecycle_service.py` | — |
| `domain_agrar.agrar_sorten_gebuehren` | `app/services/katalog/sorten.py`, `app/services/saatgut_lizenzabrechnung.py` | `app/services/katalog/sorten.py` | — |
| `domain_agrar.agrar_trocknung_abrechnungen` | `app/services/agrar_trocknung_abrechnung_service.py` | `app/services/agrar_trocknung_abrechnung_service.py` | — |
| `domain_agrar.animal_group_snapshots` | `app/services/feeding_herd_snapshot_service.py` | `app/services/feeding_herd_snapshot_service.py` | — |
| `domain_agrar.consulting_case_measures` | `app/services/feeding_consulting_report_service.py` | `app/services/feeding_consulting_report_service.py` | — |
| `domain_agrar.consulting_cases` | `app/services/feeding_consulting_report_service.py`, `app/services/feeding_consulting_service.py` | `app/services/feeding_consulting_service.py` | — |
| `domain_agrar.consulting_observations` | `app/services/feeding_consulting_report_service.py`, `app/services/feeding_consulting_service.py` | `app/services/feeding_consulting_service.py` | — |
| `domain_agrar.consulting_report_drafts` | `app/services/feeding_consulting_report_service.py`, `app/services/feeding_reports_service.py` | `app/services/feeding_consulting_report_service.py` | — |
| `domain_agrar.ernte_kampagnen` | `app/domains/operations/models.py`, `app/services/customer_reference.py` | — | — |
| `domain_agrar.ernte_planung` | `app/domains/operations/models.py` | — | — |
| `domain_agrar.esg_charge_footprint` | `app/api/v1/endpoints/esg_footprint.py` | `app/api/v1/endpoints/esg_footprint.py` | — |
| `domain_agrar.evaluation_system_versions` | `app/services/feeding_requirements_service.py` | `app/services/feeding_requirements_service.py` | — |
| `domain_agrar.evaluation_systems` | `app/services/feeding_requirements_service.py` | `app/services/feeding_requirements_service.py` | — |
| `domain_agrar.farm_sites` | `app/services/feeding_business_service.py` | `app/services/feeding_business_service.py` | — |
| `domain_agrar.feeding_actual_components` | `app/api/v1/schemas/feeding_actual_schemas.py`, `app/services/feeding_actual_measure_service.py`, `app/services/feeding_actual_service.py`, `app/services/feeding_reports_service.py` | `app/services/feeding_actual_service.py` | — |
| `domain_agrar.feeding_actual_measures` | `app/services/feeding_actual_measure_service.py`, `app/services/feeding_assist_service.py`, `app/services/feeding_consulting_report_service.py`, `app/services/feeding_measure_lifecycle_service.py` | `app/services/feeding_actual_measure_service.py` | — |
| `domain_agrar.feeding_actual_records` | `app/api/v1/schemas/feeding_actual_schemas.py`, `app/services/feeding_actual_measure_service.py`, `app/services/feeding_actual_service.py`, `app/services/feeding_reports_service.py` | `app/services/feeding_actual_service.py` | — |
| `domain_agrar.feeding_assist_proposals` | `app/services/feeding_assist_service.py` | `app/services/feeding_assist_service.py` | — |
| `domain_agrar.feeding_business_grants` | `app/api/v1/endpoints/feeding_measures.py`, `app/services/customer_mandate_policy.py`, `app/services/feeding_business_service.py`, `app/services/feeding_consulting_report_service.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_supply_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/feeding_business_service.py` | — |
| `domain_agrar.feeding_businesses` | `app/api/v1/endpoints/feeding_measures.py`, `app/services/customer_mandate_policy.py`, `app/services/feeding_business_service.py`, `app/services/feeding_consulting_report_service.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_ration_template_service.py`, `app/services/feeding_supply_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/feeding_business_service.py` | — |
| `domain_agrar.feeding_controlling_daily` | `app/services/feeding_assist_service.py`, `app/services/feeding_reports_service.py`, `app/services/rations_controlling_service.py` | `app/services/rations_controlling_service.py` | — |
| `domain_agrar.feeding_customer_recipes` | `app/services/feeding_recipe_service.py` | `app/services/feeding_recipe_service.py` | — |
| `domain_agrar.feeding_deviation_policies` | `app/api/v1/schemas/feeding_actual_schemas.py`, `app/services/feeding_actual_measure_service.py` | `app/services/feeding_actual_measure_service.py` | — |
| `domain_agrar.feeding_feed_products` | `app/services/feeding_actual_service.py`, `app/services/feeding_feed_catalog_service.py`, `app/services/feeding_supply_service.py` | `app/services/feeding_feed_catalog_service.py` | — |
| `domain_agrar.feeding_feed_reference_values` | `app/services/feeding_actual_service.py`, `app/services/feeding_assist_service.py`, `app/services/feeding_feed_catalog_service.py` | `app/services/feeding_feed_catalog_service.py` | — |
| `domain_agrar.feeding_feed_revisions` | `app/services/feeding_feed_catalog_service.py` | `app/services/feeding_feed_catalog_service.py` | — |
| `domain_agrar.feeding_group_revisions` | `app/services/rations_lifecycle_service.py` | `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.feeding_groups` | `app/api/v1/endpoints/feeding_measures.py`, `app/api/v1/endpoints/feeding_ration_templates.py`, `app/services/customer_mandate_policy.py`, `app/services/feeding_actual_service.py`, `app/services/feeding_business_service.py`, `app/services/feeding_consulting_report_service.py`, `app/services/feeding_consulting_service.py`, `app/services/feeding_herd_snapshot_service.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_ration_editor_service.py`, `app/services/feeding_ration_template_service.py`, `app/services/feeding_reports_service.py`, `app/services/feeding_requirements_service.py`, `app/services/feeding_supply_service.py`, `app/services/mcp_execution_service.py`, `app/services/rations_controlling_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/feeding_business_service.py`, `app/services/feeding_herd_snapshot_service.py`, `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.feeding_import_jobs` | `app/services/feeding_import_monitor_service.py` | `app/services/feeding_import_monitor_service.py` | — |
| `domain_agrar.feeding_logs` | `app/api/v1/endpoints/rations_optimization.py` | `app/api/v1/endpoints/rations_integrations.py`, `app/api/v1/endpoints/rations_optimization.py` | — |
| `domain_agrar.feeding_master_data_audit_events` | `app/api/v1/endpoints/feeding_governance.py` | `app/agrar/rations/master_audit.py` | — |
| `domain_agrar.feeding_measure_versions` | `app/services/feeding_actual_measure_service.py`, `app/services/feeding_consulting_report_service.py`, `app/services/feeding_measure_lifecycle_service.py` | `app/services/feeding_actual_measure_service.py`, `app/services/feeding_measure_lifecycle_service.py` | — |
| `domain_agrar.feeding_mixer_feedback` | `app/services/feeding_mixer_service.py` | `app/services/feeding_mixer_service.py` | — |
| `domain_agrar.feeding_mixing_instructions` | `app/services/feeding_plan_service.py` | `app/services/feeding_plan_service.py` | — |
| `domain_agrar.feeding_notifications` | `app/services/feeding_measure_lifecycle_service.py` | `app/services/feeding_measure_lifecycle_service.py` | — |
| `domain_agrar.feeding_nutrient_definitions` | `app/services/feeding_feed_catalog_service.py`, `app/services/rations_reference_data_service.py` | — | — |
| `domain_agrar.feeding_plan_versions` | `app/services/feeding_actual_service.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_reports_service.py`, `app/services/rations_controlling_service.py` | `app/services/feeding_plan_service.py` | — |
| `domain_agrar.feeding_plans` | `app/services/feeding_plan_service.py`, `app/services/rations_controlling_service.py` | `app/services/feeding_plan_service.py` | — |
| `domain_agrar.feeding_recipe_deliveries` | `app/services/feeding_recipe_service.py` | `app/services/feeding_recipe_service.py` | — |
| `domain_agrar.feeding_recipe_orders` | `app/services/feeding_recipe_service.py` | `app/services/feeding_recipe_service.py` | — |
| `domain_agrar.feeding_recipe_versions` | `app/services/feeding_recipe_service.py` | `app/services/feeding_recipe_service.py` | — |
| `domain_agrar.feeding_reports` | `app/services/feeding_reports_service.py` | `app/services/feeding_reports_service.py` | — |
| `domain_agrar.feeding_supply_handoffs` | `app/services/feeding_supply_service.py` | `app/services/feeding_supply_service.py` | — |
| `domain_agrar.feeding_tenant_policies` | `app/api/v1/endpoints/feeding_governance.py`, `app/services/rations_lifecycle_service.py` | `app/api/v1/endpoints/feeding_governance.py` | — |
| `domain_agrar.feeding_unit_definitions` | `app/services/rations_reference_data_service.py` | — | — |
| `domain_agrar.feldbuch_massnahmen` | `app/api/v1/endpoints/portal_innendienst.py`, `app/infrastructure/models/agrar_models.py` | — | — |
| `domain_agrar.feldbuch_schlaege` | `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/portal_innendienst.py`, `app/api/v1/endpoints/portal_kundenzugaenge.py`, `app/infrastructure/models/agrar_models.py`, `app/services/portal_lohndienst_service.py` | — | — |
| `domain_agrar.harvest_acceptances` | `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/rohware_sammelabrechnung.py`, `app/services/wf_trigger_service.py` | `app/services/mobile_sync_service.py`, `app/services/qs_charge_service.py` | — |
| `domain_agrar.herd_data_connections` | `app/api/v1/endpoints/rations_integrations.py`, `app/api/v1/schemas/rations_integrations_schemas.py`, `app/services/rations_herd_data_sync_service.py`, `app/workers/herd_data_sync_worker.py` | `app/api/v1/endpoints/rations_integrations.py` | — |
| `domain_agrar.herd_data_observations` | `app/api/v1/endpoints/rations_integrations.py`, `app/api/v1/schemas/rations_integrations_schemas.py`, `app/services/feeding_herd_snapshot_service.py` | `app/services/rations_herd_data_sync_service.py` | — |
| `domain_agrar.herd_data_sync_runs` | `app/services/rations_herd_data_sync_service.py` | `app/services/rations_herd_data_sync_service.py` | — |
| `domain_agrar.herds` | `app/services/feeding_business_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/feeding_business_service.py` | — |
| `domain_agrar.kontrakt_dispositionen` | `app/services/kontrakt_disposition_service.py` | — | — |
| `domain_agrar.kontrakt_klassen` | `app/api/v1/endpoints/kontrakt_klassen.py` | `app/api/v1/endpoints/kontrakt_klassen.py` | — |
| `domain_agrar.nutrient_compositions` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_agrar.optimization_runs` | `app/services/feeding_requirements_service.py` | `app/services/feeding_ration_editor_service.py`, `app/services/feeding_requirements_service.py` | — |
| `domain_agrar.psm_abgabepruefungen` | `app/services/psm_sachkunde.py` | `app/services/psm_sachkunde.py` | — |
| `domain_agrar.psm_datenstaende` | `app/services/psm_stamm.py` | `app/services/psm_stamm.py` | — |
| `domain_agrar.psm_sachkundenachweise` | `app/services/psm_sachkunde.py` | `app/services/psm_sachkunde.py` | — |
| `domain_agrar.psm_saetze` | `app/services/artikel_vorlagen.py`, `app/services/psm_sachkunde.py`, `app/services/psm_stamm.py` | `app/services/psm_stamm.py` | — |
| `domain_agrar.ration_audit_events` | `app/api/v1/schemas/rations_lifecycle_schemas.py`, `app/services/rations_lifecycle_service.py` | `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.ration_evaluations` | `app/services/feeding_ration_editor_service.py`, `app/services/feeding_ration_template_service.py` | `app/services/feeding_ration_editor_service.py` | — |
| `domain_agrar.ration_templates` | `app/services/feeding_ration_template_service.py` | `app/services/feeding_ration_template_service.py` | — |
| `domain_agrar.ration_version_lifecycle` | `app/services/feeding_plan_service.py`, `app/services/feeding_ration_template_service.py`, `app/services/rations_controlling_service.py`, `app/services/rations_lifecycle_service.py`, `app/workers/ration_lifecycle_worker.py` | `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.ration_versions` | `app/api/v1/endpoints/feeding_plans.py`, `app/api/v1/endpoints/feeding_ration_templates.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_ration_editor_service.py`, `app/services/feeding_ration_template_service.py`, `app/services/feeding_reports_service.py`, `app/services/feeding_requirements_service.py`, `app/services/rations_controlling_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.rations` | `app/api/v1/endpoints/feeding_plans.py`, `app/api/v1/endpoints/feeding_ration_templates.py`, `app/api/v1/schemas/rations_lifecycle_schemas.py`, `app/services/feeding_plan_service.py`, `app/services/feeding_ration_editor_service.py`, `app/services/feeding_ration_template_service.py`, `app/services/rations_lifecycle_service.py` | `app/services/rations_lifecycle_service.py` | — |
| `domain_agrar.rations_integration_imports` | `app/api/v1/endpoints/rations_integrations.py`, `app/api/v1/schemas/rations_integrations_schemas.py`, `app/services/feeding_import_monitor_service.py` | `app/api/v1/endpoints/rations_integrations.py`, `app/services/feeding_import_monitor_service.py` | — |
| `domain_agrar.requirement_profiles` | `app/services/feeding_ration_editor_service.py`, `app/services/feeding_requirements_service.py` | `app/services/feeding_requirements_service.py` | — |
| `domain_agrar.saatgut_partien` | `app/services/saatgut_aufzeichnungen.py`, `app/services/saatgut_partien.py`, `app/services/saatgut_position.py` | `app/services/saatgut_partien.py` | — |
| `domain_agrar.sammelabrechnungen` | `app/api/v1/endpoints/rohware_sammelabrechnung.py` | `app/api/v1/endpoints/rohware_sammelabrechnung.py` | — |
| `domain_agrar.seed_orders` | — | `app/api/v1/endpoints/mask_frontend_bridges.py` | — |
| `domain_agrar.silo_bewegungen` | `app/domains/operations/models.py` | — | — |
| `domain_agrar.silo_zellen` | `app/domains/operations/models.py` | — | — |
| `domain_agrar.waagen_quittungen` | `app/api/v1/endpoints/waage_mobile.py` | `app/api/v1/endpoints/waage_mobile.py` | — |
| `domain_agrar.waagen_vorlagen` | `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/waagen_vorlagen.py` | `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/waagen_vorlagen.py` | — |
| `domain_agrar.weighing_tickets` | `app/api/v1/endpoints/waage_mobile.py` | `app/api/v1/endpoints/waage_mobile.py` | — |
| `domain_audit.attestations` | `app/services/docflow_service.py` | `app/services/docflow_service.py` | — |
| `domain_compliance.compliance_artikel_sperre_audit` | `app/services/compliance_artikel_sperre.py` | `app/services/compliance_artikel_sperre.py` | — |
| `domain_compliance.compliance_pcn_meldungen` | `app/services/compliance_pcn_lifecycle_service.py` | `app/services/compliance_pcn_lifecycle_service.py` | — |
| `domain_compliance.compliance_pcn_status_log` | — | `app/services/compliance_pcn_lifecycle_service.py` | — |
| `domain_compliance.compliance_sachkunde_register` | `app/services/compliance_vvvo_sachkunde_service.py` | — | — |
| `domain_compliance.compliance_vvvo_register` | `app/services/compliance_vvvo_sachkunde_service.py` | `app/services/compliance_vvvo_sachkunde_service.py` | — |
| `domain_compliance.data_erasure_requests` | `app/api/v1/endpoints/compliance_dsgvo.py` | `app/api/v1/endpoints/compliance_dsgvo.py` | — |
| `domain_compliance.eudr_due_diligence` | `app/services/eudr_register_service.py` | — | — |
| `domain_compliance.eudr_geolokationen` | `app/services/eudr_register_service.py` | — | — |
| `domain_compliance.eudr_vorgelagerte_erklaerungen` | `app/services/eudr_register_service.py` | — | — |
| `domain_compliance.gelangensbestaetigung` | `app/api/v1/endpoints/gelangensbestaetigung.py`, `app/finance/steuerfindung/nachweise.py` | `app/api/v1/endpoints/gelangensbestaetigung.py` | — |
| `domain_compliance.intrastat_meldungen` | `app/api/v1/endpoints/compliance.py`, `app/api/v1/endpoints/intrastat.py` | `app/api/v1/endpoints/intrastat.py` | — |
| `domain_compliance.lksg_supplier_risk_assessments` | `app/api/v1/endpoints/compliance_whistleblower_lksg.py` | `app/api/v1/endpoints/compliance_whistleblower_lksg.py` | — |
| `domain_compliance.sanctions_checks` | `app/api/v1/endpoints/sanctions_compliance.py` | `app/api/v1/endpoints/sanctions_compliance.py` | — |
| `domain_compliance.sanctions_list` | `app/api/v1/endpoints/sanctions_compliance.py` | `app/api/v1/endpoints/sanctions_compliance.py` | — |
| `domain_compliance.steuernachweise` | `app/finance/steuerfindung/nachweise.py` | `app/finance/steuerfindung/nachweise.py` | — |
| `domain_compliance.whistleblower_reports` | `app/api/v1/endpoints/compliance_whistleblower.py`, `app/api/v1/endpoints/compliance_whistleblower_lksg.py` | `app/api/v1/endpoints/compliance_whistleblower_lksg.py` | — |
| `domain_contracts.contract_obligations` | `app/api/v1/endpoints/central_contracts.py` | `app/api/v1/endpoints/central_contracts.py` | — |
| `domain_contracts.contract_versions` | `app/api/v1/endpoints/central_contracts.py` | `app/api/v1/endpoints/central_contracts.py` | — |
| `domain_contracts.contracts` | `app/api/v1/endpoints/central_contracts.py`, `app/services/preisfindung_service.py` | `app/api/v1/endpoints/central_contracts.py` | — |
| `domain_controlling.controlling_actions` | `app/services/controlling_service.py` | `app/services/controlling_service.py` | — |
| `domain_controlling.controlling_budget_status_log` | — | `app/services/controlling_budget_lifecycle_service.py` | — |
| `domain_controlling.controlling_budgets` | `app/services/controlling_abweichung_service.py`, `app/services/controlling_budget_lifecycle_service.py` | `app/services/controlling_budget_lifecycle_service.py` | — |
| `domain_controlling.controlling_ist_werte` | `app/services/controlling_abweichung_service.py` | `app/services/controlling_abweichung_service.py` | — |
| `domain_controlling.controlling_kst_abschluss` | `app/services/controlling_abweichung_service.py`, `app/services/controlling_kostenstellen_abschluss_service.py` | `app/services/controlling_kostenstellen_abschluss_service.py` | — |
| `domain_controlling.dashboard_configs` | `app/services/controlling_service.py` | `app/services/controlling_service.py` | — |
| `domain_controlling.dashboard_widgets` | `app/services/controlling_service.py` | `app/services/controlling_service.py` | — |
| `domain_controlling.kpi_definitions` | `app/services/controlling_service.py` | `app/services/controlling_service.py` | — |
| `domain_controlling.kpi_timeseries` | `app/services/controlling_service.py` | `app/services/controlling_service.py` | — |
| `domain_crm.activities` | `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_reads.py`, `app/crm/router.py`, `app/domains/crm/models.py`, `app/infrastructure/models/__init__.py`, `app/services/calendar_projection_service.py`, `app/services/gdpr_request_processor.py`, `app/services/mask_rollout_summary_service.py`, `app/services/mcp_execution_service.py` | `app/api/v1/endpoints/compliance_dsgvo.py` | — |
| `domain_crm.business_partner_addresses` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py`, `app/services/beleg_abladestellen.py`, `app/services/docflow_create_command.py` | — | — |
| `domain_crm.business_partner_billing_configs` | `app/infrastructure/models/__init__.py`, `app/services/customer_service.py` | — | — |
| `domain_crm.business_partner_communities` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_community_members` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_contacts` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_cooperative_memberships` | `app/finance/personenkonto.py`, `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_cpd_accounts` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_discount_items` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py`, `app/services/business_partner_service.py`, `app/services/spiegel_preise.py` | `app/services/spiegel_preise.py` | — |
| `domain_crm.business_partner_dispatch_media` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_email_distributions` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_instructions` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_interest_settings` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_interface_profiles` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_price_agreements` | `app/api/v1/endpoints/crm_360_reads.py`, `app/infrastructure/models/__init__.py`, `app/services/business_partner_service.py`, `app/services/spiegel_preise.py` | `app/services/spiegel_preise.py` | — |
| `domain_crm.business_partner_pricing_rules` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partner_profiles` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.business_partners` | `app/api/v1/endpoints/ap_invoices.py`, `app/api/v1/endpoints/beleg_versand.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_sql.py`, `app/api/v1/endpoints/crm_partner_klaerfaelle.py`, `app/api/v1/endpoints/crm_segments.py`, `app/api/v1/endpoints/finance_stammdaten.py`, `app/core/kontrakt_anlage.py`, `app/core/public_kunden_mandant.py`, `app/core/steuerarten.py`, `app/crm/router.py`, `app/finance/bankverbindungen.py`, `app/finance/personenkonto.py`, `app/finance/steuerfindung/beleg.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/einkauf_models.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agrar_settlement_service.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_liste.py`, `app/services/business_partner_service.py`, `app/services/crm_segment_service.py`, `app/services/customer_reference.py`, `app/services/customer_service.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_create_command.py`, `app/services/docflow_creation_context.py`, `app/services/finance_dunning_service.py`, `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/katalog/dateiquellen.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/kunden_merge.py`, `app/services/mcp_execution_service.py`, `app/services/procurement_match_service.py`, `app/services/rfq_service.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/spiegel_op_abgleich.py`, `app/services/spiegel_uebernahme.py`, `app/services/whatsapp_intake_service.py` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/services/business_partner_service.py` | `crm/betreuungsgebiet`, `crm/segment`, `crm/zielgruppen` |
| `domain_crm.contacts` | `app/api/v1/endpoints/compliance_dsgvo.py`, `app/infrastructure/models/__init__.py`, `app/services/gdpr_request_processor.py` | `app/api/v1/endpoints/compliance_dsgvo.py` | — |
| `domain_crm.credit_limits` | `app/api/v1/endpoints/credit_management.py`, `app/api/v1/endpoints/crm_360.py`, `app/services/customer_service.py` | `app/api/v1/endpoints/credit_management.py` | — |
| `domain_crm.credit_overrides` | — | `app/api/v1/endpoints/credit_management.py` | — |
| `domain_crm.crm_action_audit_log` | `app/services/mask_action_runtime_service.py` | `app/services/mask_action_runtime_service.py` | — |
| `domain_crm.crm_campaign_recipients` | `app/api/v1/endpoints/crm_campaigns.py`, `app/infrastructure/models/crm_campaign_models.py` | `app/api/v1/endpoints/crm_campaigns.py` | `crm/campaign` |
| `domain_crm.crm_campaign_templates` | `app/api/v1/endpoints/crm_campaigns.py`, `app/infrastructure/models/crm_campaign_models.py` | `app/api/v1/endpoints/crm_campaigns.py` | `crm/campaign` |
| `domain_crm.crm_campaigns` | `app/api/v1/endpoints/crm_campaigns.py`, `app/infrastructure/models/crm_campaign_models.py` | `app/api/v1/endpoints/crm_campaigns.py` | `crm/campaign` |
| `domain_crm.crm_consents` | `app/api/v1/endpoints/crm_consents.py`, `app/crm/router.py` | `app/crm/router.py` | `crm/consent` |
| `domain_crm.crm_contact_consent_history` | `app/infrastructure/models/crm_consent.py` | — | — |
| `domain_crm.crm_contact_consents` | `app/api/v1/endpoints/crm_consents.py`, `app/infrastructure/models/crm_consent.py` | — | `crm/consent` |
| `domain_crm.crm_leads` | `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/crm_partner_suche.py`, `app/api/v1/endpoints/crm_reports.py`, `app/api/v1/endpoints/customers.py`, `app/api/v1/endpoints/leads.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/crm/models.py`, `app/services/crm_lead_gen_service.py`, `app/services/crm_lead_service.py`, `app/services/gdpr_request_processor.py`, `app/services/interessent_service.py`, `app/services/kunden_leads_standort.py` | `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/leads.py`, `app/services/crm_lead_gen_service.py`, `app/services/crm_lead_service.py` | — |
| `domain_crm.crm_opportunities` | `app/api/v1/endpoints/crm_360_reads.py`, `app/api/v1/endpoints/crm_reports.py`, `app/api/v1/endpoints/opportunities.py`, `app/domains/crm/models.py`, `app/services/kunden_leads_standort.py`, `app/services/mask_rollout_summary_service.py` | `app/api/v1/endpoints/opportunities.py`, `app/services/crm_lead_service.py` | — |
| `domain_crm.crm_segment_members` | `app/api/v1/endpoints/crm_segments.py`, `app/services/crm_segment_service.py` | `app/api/v1/endpoints/crm_segments.py`, `app/services/crm_segment_service.py` | `crm/betreuungsgebiet`, `crm/segment`, `crm/zielgruppen` |
| `domain_crm.crm_segments` | `app/api/v1/endpoints/crm_campaigns.py`, `app/api/v1/endpoints/crm_segments.py`, `app/services/crm_segment_service.py` | `app/api/v1/endpoints/crm_segments.py` | `crm/betreuungsgebiet`, `crm/campaign`, `crm/segment`, `crm/zielgruppen` |
| `domain_crm.customers` | `app/agrar/feldbuch/portal_zugang.py`, `app/api/v1/endpoints/beleg_versand.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/contacts.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_sql.py`, `app/api/v1/endpoints/crm_consents.py`, `app/api/v1/endpoints/crm_partner_klaerfaelle.py`, `app/api/v1/endpoints/customers.py`, `app/api/v1/endpoints/dauerauftraege.py`, `app/api/v1/endpoints/debtors.py`, `app/api/v1/endpoints/finance_stammdaten.py`, `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/api/v1/endpoints/kunden_stamm_pflege.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/portal_kundenzugaenge.py`, `app/api/v1/endpoints/sales_reports.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/schemas/crm.py`, `app/auth/portal_kunde.py`, `app/core/fremdware_empfangsschein.py`, `app/core/public_kunden_mandant.py`, `app/core/screen_definitions_finance_capture.py`, `app/domains/crm/models.py`, `app/domains/logistik/strecke.py`, `app/finance/personenkonto.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/agrar_models.py`, `app/infrastructure/models/l3c_models.py`, `app/services/beleg_abladestellen.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_liste.py`, `app/services/business_partner_service.py`, `app/services/crm_activity_service.py`, `app/services/crm_lead_gen_service.py`, `app/services/crm_lead_service.py`, `app/services/customer_mandate_policy.py`, `app/services/customer_reference.py`, `app/services/customer_sales_eligibility.py`, `app/services/customer_service.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_creation_context.py`, `app/services/document_control_projection.py`, `app/services/finance_dunning_service.py`, `app/services/gdpr_request_processor.py`, `app/services/gutschrift_docflow.py`, `app/services/kunden_merge.py`, `app/services/kunden_unterlagen.py`, `app/services/kundenerklaerungen.py`, `app/services/mcp_execution_service.py`, `app/services/nawaro_ernte.py`, `app/services/o2c_chain_service.py`, `app/services/portal_intelligence_service.py`, `app/services/portal_lohndienst_service.py`, `app/services/portal_tenant_directory.py`, `app/services/pos_verkauf.py`, `app/services/psm_sachkunde.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/sales_credit_service.py`, `app/services/sales_match_service.py`, `app/services/sales_offer_import.py`, `app/services/sales_posting_service.py`, `app/services/spiegel_preise.py`, `app/services/spiegel_uebernahme.py`, `app/services/streckengeschaeft_druck.py`, `app/services/webshop_integration_service.py`, `app/services/whatsapp_agent_service.py` | `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/services/business_partner_service.py`, `app/services/customer_service.py`, `app/services/spiegel_uebernahme.py` | `crm/consent`, `verkauf/dauerauftraege` |
| `domain_crm.farm_profiles` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_crm.kunden_unterlagen` | `app/services/kunden_unterlagen.py`, `app/services/portal_unterlagen.py` | `app/services/kunden_unterlagen.py`, `app/services/portal_unterlagen.py` | — |
| `domain_crm.leads` | `app/api/v1/endpoints/compliance_dsgvo.py`, `app/infrastructure/models/__init__.py`, `app/services/interessent_service.py` | `app/api/v1/endpoints/compliance_dsgvo.py` | — |
| `domain_crm.mail_workspace_attachments` | `app/api/v1/endpoints/mail_workspace.py`, `app/services/mail_workspace_service.py` | `app/services/mail_workspace_service.py` | — |
| `domain_crm.mail_workspace_audit` | — | `app/services/mail_workspace_service.py` | — |
| `domain_crm.mail_workspace_messages` | `app/api/v1/endpoints/mail_workspace.py`, `app/services/mail_workspace_service.py` | `app/services/mail_workspace_service.py` | — |
| `domain_crm.opportunity` | `app/services/crm_opportunity_reference.py` | — | — |
| `domain_crm.partner_bankverbindungen` | `app/finance/bankverbindungen.py` | `app/finance/bankverbindungen.py` | — |
| `domain_crm.partner_klaerfaelle` | `app/api/v1/endpoints/crm_partner_klaerfaelle.py` | `app/api/v1/endpoints/crm_partner_klaerfaelle.py` | — |
| `domain_crm.sales_offers` | `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/sales_reports.py`, `app/services/sales_offer_import.py` | — | — |
| `domain_crm.supplier_tax_profiles` | `app/finance/steuerfindung/partnerstatus.py`, `app/infrastructure/models/l3c_models.py` | `app/finance/steuerfindung/partnerstatus.py` | — |
| `domain_crm.ust_id_pruefungen` | `app/api/v1/endpoints/ust_id_pruefung.py`, `app/finance/steuerfindung/ust_id_pruefung.py` | `app/finance/steuerfindung/ust_id_pruefung.py` | — |
| `domain_docflow.approval_log` | `app/services/freigabe_engine.py` | `app/services/freigabe_engine.py` | — |
| `domain_docflow.approvals` | `app/services/freigabe_engine.py` | `app/services/freigabe_engine.py` | — |
| `domain_docflow.command_idempotency_keys` | `app/services/docflow_service.py` | `app/services/docflow_service.py` | — |
| `domain_docflow.control_findings` | `app/api/v1/endpoints/kontrolle.py`, `app/services/finance_freigabe.py`, `app/services/freigabe_engine.py`, `app/services/kontrollkorb.py` | `app/api/v1/endpoints/vat_return_export.py`, `app/services/agent_autonomie.py`, `app/services/freigabe_engine.py`, `app/services/pos_geldtransit.py` | — |
| `domain_docflow.create_request_idempotency` | `app/services/docflow_service.py` | `app/services/docflow_service.py` | — |
| `domain_docflow.document_artifacts` | `app/api/v1/endpoints/gobd_archiv.py`, `app/core/dms_ocr_contracts.py`, `app/core/gobd_artifact.py`, `app/services/beleg_erechnung.py`, `app/services/docflow_artifact_service.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_evidence_service.py`, `app/services/docflow_return_service.py`, `app/services/governance_beschluss_service.py`, `app/services/settlement_document_archive_service.py` | `app/api/v1/endpoints/gobd_archiv.py`, `app/core/gobd_artifact.py`, `app/services/docflow_artifact_service.py`, `app/services/governance_beschluss_service.py`, `app/services/settlement_document_archive_service.py` | — |
| `domain_docflow.document_command_log` | `app/services/docflow_screen_provenance.py`, `app/services/docflow_service.py`, `app/services/loeschlauf.py` | `app/api/v1/command_handlers/logistics.py`, `app/services/docflow_freigabe.py`, `app/services/docflow_service.py` | — |
| `domain_docflow.document_followups` | `app/services/docflow_followup_service.py` | `app/services/docflow_followup_service.py` | — |
| `domain_docflow.document_header_links` | `app/api/v1/endpoints/einkauf_kpis.py`, `app/api/v1/endpoints/logistics_tours.py`, `app/finance/steuerfindung/nachweise.py`, `app/services/agent_pruefagenten.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_freigabe.py`, `app/services/docflow_service.py`, `app/services/gutschrift_docflow.py`, `app/services/loeschlauf.py`, `app/services/loeschpruefung.py`, `app/services/o2c_chain_service.py`, `app/services/procurement_match_service.py`, `app/services/sales_credit_service.py`, `app/services/sales_match_service.py`, `app/services/streckengeschaeft.py` | `app/services/docflow_service.py`, `app/services/gutschrift_docflow.py`, `app/services/pos_ruecknahme.py` | — |
| `domain_docflow.document_headers` | `app/api/v1/endpoints/admin_pos.py`, `app/api/v1/endpoints/articles.py`, `app/api/v1/endpoints/belege.py`, `app/api/v1/endpoints/branches.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/credit_management.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_reads.py`, `app/api/v1/endpoints/crm_kim.py`, `app/api/v1/endpoints/einkauf_ab_erfassung.py`, `app/api/v1/endpoints/einkauf_kpis.py`, `app/api/v1/endpoints/gobd_archiv.py`, `app/api/v1/endpoints/logistics_tours.py`, `app/api/v1/endpoints/pick_lists.py`, `app/api/v1/endpoints/sales_reports.py`, `app/api/v1/endpoints/sustainability.py`, `app/core/chargen_kette.py`, `app/core/dms_ocr_contracts.py`, `app/core/gobd_artifact.py`, `app/core/lieferavis_abgleich.py`, `app/finance/agrar_kontierung.py`, `app/finance/aufrechnung.py`, `app/finance/rohertrag_vorgang.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/beleg.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/nachweise.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py`, `app/finance/we_re.py`, `app/services/agent_pruefagenten.py`, `app/services/auftrag_lesewege.py`, `app/services/beleg_abladestellen.py`, `app/services/beleg_artikel.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_liste.py`, `app/services/beleg_umrechnung.py`, `app/services/bestell_kommunikation_service.py`, `app/services/customer_reference.py`, `app/services/docflow_artifact_service.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_evidence_service.py`, `app/services/docflow_followup_service.py`, `app/services/docflow_freigabe.py`, `app/services/docflow_return_service.py`, `app/services/docflow_service.py`, `app/services/document_control_projection.py`, `app/services/einkauf_compat_service.py`, `app/services/ers_ernte.py`, `app/services/finance_freigabe.py`, `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/gebinde_aufloesung.py`, `app/services/governance_beschluss_service.py`, `app/services/gutschrift_docflow.py`, `app/services/ist_aggregation_service.py`, `app/services/kontrollkorb.py`, `app/services/loeschpruefung.py`, `app/services/logistics_disposition_service.py`, `app/services/margenkontrolle.py`, `app/services/mask_rollout_summary_service.py`, `app/services/mcp_execution_service.py`, `app/services/o2c_chain_service.py`, `app/services/pos_kassentag.py`, `app/services/pos_notbetrieb.py`, `app/services/pos_ruecknahme.py`, `app/services/pos_verkauf.py`, `app/services/preisbezug_position.py`, `app/services/procurement_match_service.py`, `app/services/procurement_service.py`, `app/services/psm_fristen.py`, `app/services/psm_sachkunde.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/sales_credit_service.py`, `app/services/sales_match_service.py`, `app/services/sales_offer_import.py`, `app/services/self_billing_docflow.py`, `app/services/settlement_document_archive_service.py`, `app/services/spiegel_beleg_abgleich.py`, `app/services/streckengeschaeft.py`, `app/services/studio_process_simulation.py`, `app/services/warehouse_service.py`, `app/services/wareneingang_avis_service.py` | `app/core/gobd_artifact.py`, `app/services/beleg_umrechnung.py`, `app/services/docflow_create_command.py`, `app/services/docflow_gobd_service.py`, `app/services/docflow_service.py`, `app/services/docflow_update_command.py`, `app/services/governance_beschluss_service.py`, `app/services/loeschlauf.py`, `app/services/mcp_execution_service.py`, `app/services/pos_verkauf.py`, `app/services/settlement_document_archive_service.py`, `app/services/wareneingang_avis_service.py` | `admin/branches/detail` |
| `domain_docflow.document_item_gebinde_abbilder` | `app/services/gebinde_aufloesung.py` | `app/services/gebinde_aufloesung.py` | — |
| `domain_docflow.document_items` | `app/api/v1/endpoints/articles.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/einkauf_ab_erfassung.py`, `app/api/v1/endpoints/einkauf_kpis.py`, `app/api/v1/endpoints/gobd_archiv.py`, `app/api/v1/endpoints/sales_reports.py`, `app/api/v1/endpoints/sustainability.py`, `app/api/v1/endpoints/zusammenfassende_meldung.py`, `app/core/chargen_freigabe.py`, `app/core/chargen_kette.py`, `app/core/dms_ocr_contracts.py`, `app/finance/agrar_kontierung.py`, `app/finance/rohertrag_vorgang.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/beleg.py`, `app/finance/steuerfindung/meldemonat_festlegung.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py`, `app/finance/we_re.py`, `app/services/beleg_abladestellen.py`, `app/services/beleg_artikel.py`, `app/services/beleg_erechnung.py`, `app/services/docflow_freigabe.py`, `app/services/docflow_service.py`, `app/services/docflow_update_command.py`, `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/gebinde_aufloesung.py`, `app/services/ist_aggregation_service.py`, `app/services/loeschlauf.py`, `app/services/logistics_disposition_service.py`, `app/services/margenkontrolle.py`, `app/services/mcp_execution_service.py`, `app/services/o2c_chain_service.py`, `app/services/pos_ruecknahme.py`, `app/services/pos_verkauf.py`, `app/services/preisbezug_position.py`, `app/services/procurement_match_service.py`, `app/services/procurement_service.py`, `app/services/psm_fristen.py`, `app/services/psm_sachkunde.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/saatgut_position.py`, `app/services/sales_match_service.py`, `app/services/streckengeschaeft_druck.py`, `app/services/warehouse_service.py` | `app/services/docflow_service.py`, `app/services/docflow_update_command.py`, `app/services/ers_ernte.py`, `app/services/gebinde_aufloesung.py`, `app/services/pos_ruecknahme.py`, `app/services/pos_verkauf.py`, `app/services/preisbezug_position.py`, `app/services/saatgut_position.py` | — |
| `domain_docflow.document_links` | `app/api/v1/endpoints/articles.py`, `app/api/v1/endpoints/einkauf_kpis.py`, `app/finance/rohertrag_vorgang.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py`, `app/finance/we_re.py`, `app/services/auftrag_lesewege.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_evidence_service.py`, `app/services/docflow_freigabe.py`, `app/services/docflow_service.py`, `app/services/docflow_update_command.py`, `app/services/document_control_projection.py`, `app/services/loeschlauf.py`, `app/services/mcp_execution_service.py`, `app/services/o2c_chain_service.py`, `app/services/procurement_match_service.py`, `app/services/sales_match_service.py` | `app/services/docflow_service.py`, `app/services/pos_ruecknahme.py` | — |
| `domain_docflow.document_postings` | `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_evidence_service.py`, `app/services/docflow_service.py`, `app/services/loeschlauf.py` | `app/services/docflow_service.py` | — |
| `domain_docflow.document_return_audit` | `app/services/docflow_return_service.py` | `app/services/docflow_return_service.py` | — |
| `domain_docflow.document_return_cases` | `app/api/v1/endpoints/docflow_return.py`, `app/services/docflow_return_service.py` | `app/services/docflow_return_service.py` | — |
| `domain_docflow.document_status_history` | `app/services/docflow_service.py`, `app/services/loeschlauf.py` | — | — |
| `domain_docflow.dsfinvk_exports` | `app/api/v1/endpoints/admin_pos.py` | `app/api/v1/endpoints/admin_pos.py` | — |
| `domain_docflow.gutschrift_einwaende` | `app/finance/aufrechnung.py`, `app/finance/steuerfindung/gutschrift.py`, `app/services/docflow_belegadapter.py` | `app/finance/steuerfindung/gutschrift.py` | — |
| `domain_docflow.invoice_xml_store` | `app/api/v1/endpoints/gobd_archiv.py`, `app/core/dms_ocr_contracts.py` | `app/api/v1/endpoints/gobd_archiv.py` | — |
| `domain_docflow.number_reservations` | `app/services/beleg_nummernreservierung.py`, `app/services/docflow_create_command.py` | `app/services/beleg_nummernreservierung.py` | — |
| `domain_docflow.number_series` | `app/services/beleg_nummernreservierung.py` | `app/services/beleg_nummernreservierung.py` | — |
| `domain_docflow.pos_fiscal_closings` | `app/services/fiscalization/service.py` | `app/services/fiscalization/service.py` | — |
| `domain_docflow.pos_fiscal_exports` | `app/api/v1/endpoints/pos_dsfinvk.py`, `app/services/fiscalization/service.py` | `app/services/fiscalization/service.py` | — |
| `domain_docflow.pos_fiscal_provider_configs` | `app/services/fiscalization/service.py` | `app/services/fiscalization/service.py` | — |
| `domain_docflow.pos_fiscal_transactions` | `app/api/v1/endpoints/pos_payments.py`, `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/fiscalization/meldung.py`, `app/services/fiscalization/service.py`, `app/services/pos_gutschein.py`, `app/services/pos_kassentag.py`, `app/services/pos_verkauf.py` | `app/services/fiscalization/service.py` | — |
| `domain_docflow.pos_receipt_compliance` | `app/api/v1/endpoints/admin_pos.py`, `app/api/v1/endpoints/finance_followup.py`, `app/services/docflow_service.py` | `app/services/docflow_service.py` | — |
| `domain_docflow.pos_regulatory_notices` | `app/api/v1/endpoints/admin_pos.py` | `app/api/v1/endpoints/admin_pos.py` | — |
| `domain_docflow.pos_terminals` | `app/api/v1/endpoints/admin_pos.py` | `app/api/v1/endpoints/admin_pos.py` | — |
| `domain_docflow.pos_tse_devices` | `app/api/v1/endpoints/admin_pos.py`, `app/api/v1/endpoints/mask_frontend_bridges.py` | `app/api/v1/endpoints/admin_pos.py` | — |
| `domain_docs.doc_allocation_sources` | `app/domains/documents/allocation_models.py`, `app/services/sales_invoice_mask.py` | — | — |
| `domain_docs.doc_allocations` | `app/domains/documents/allocation_models.py`, `app/services/sales_invoice_mask.py` | — | — |
| `domain_einkauf.artikel_lager_parameter` | `app/infrastructure/models/einkauf_models.py` | — | — |
| `domain_einkauf.bestellung_kommunikation` | `app/services/bestell_kommunikation_service.py` | — | — |
| `domain_einkauf.bestellvorschlaege` | `app/api/v1/endpoints/einkauf_bestellvorschlag_kommandos.py`, `app/infrastructure/models/einkauf_models.py`, `app/workers/low_stock_agent.py` | `app/workers/low_stock_agent.py` | — |
| `domain_einkauf.bestellvorschlag_positionen` | `app/infrastructure/models/einkauf_models.py` | — | — |
| `domain_einkauf.foreign_goods_audit` | — | `app/services/foreign_goods_worklist_service.py` | — |
| `domain_einkauf.fremdwaren_einlagerung` | `app/api/v1/endpoints/foreign_goods_worklist.py`, `app/api/v1/schemas/ops_worklist_bundle_schemas.py`, `app/core/fremdware_empfangsschein.py`, `app/infrastructure/models/einkauf_models.py`, `app/services/docflow_source_proposals.py`, `app/services/foreign_goods_worklist_service.py` | `app/services/foreign_goods_worklist_service.py` | — |
| `domain_einkauf.kontrakt_positionen` | `app/api/v1/endpoints/price_calculation.py`, `app/infrastructure/models/einkauf_models.py` | — | — |
| `domain_einkauf.kontrakte` | `app/api/v1/endpoints/price_calculation.py`, `app/infrastructure/models/einkauf_models.py`, `app/services/customer_reference.py` | — | — |
| `domain_einkauf.lager_kontenzuordnung` | `app/api/v1/endpoints/inventory_operations.py`, `app/infrastructure/models/einkauf_models.py`, `app/services/bestandsbewertung.py` | — | — |
| `domain_einkauf.lieferanten` | `app/api/v1/endpoints/beleg_versand.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/crm_partner_klaerfaelle.py`, `app/api/v1/endpoints/crm_partner_suche.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/finance/bankverbindungen.py`, `app/finance/personenkonto.py`, `app/infrastructure/models/einkauf_models.py`, `app/services/beleg_abladestellen.py`, `app/services/beleg_liste.py`, `app/services/customer_reference.py`, `app/services/docflow_belegadapter.py`, `app/services/docflow_creation_context.py`, `app/services/docflow_service.py`, `app/services/document_control_projection.py`, `app/services/einkauf_compat_service.py`, `app/services/mask_rollout_summary_service.py`, `app/services/mcp_execution_service.py`, `app/services/rfq_service.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/spiegel_uebernahme.py`, `app/services/streckengeschaeft.py`, `app/services/streckengeschaeft_druck.py` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/services/spiegel_uebernahme.py` | — |
| `domain_einkauf.lieferanten_abgleichstoleranzen` | `app/services/procurement_match_service.py` | `app/services/procurement_match_service.py` | — |
| `domain_einkauf.paletten_konto_buchungen` | `app/infrastructure/models/einkauf_models.py` | — | — |
| `domain_einkauf.pfand_konto_buchungen` | `app/infrastructure/models/einkauf_models.py` | — | — |
| `domain_einkauf.procurement_follow_up` | `app/services/procurement_match_service.py` | `app/services/procurement_match_service.py` | — |
| `domain_einkauf.rfq_quotes` | `app/services/rfq_service.py` | `app/services/rfq_service.py` | — |
| `domain_einkauf.rfq_requests` | `app/services/rfq_service.py` | `app/services/rfq_service.py` | — |
| `domain_erp.accruals_provisions` | `app/api/v1/endpoints/accruals_provisions.py` | `app/api/v1/endpoints/accruals_provisions.py` | — |
| `domain_erp.ap_approval_requests` | `app/api/v1/endpoints/system_metrics.py`, `app/services/ap_invoice_approval_service.py` | `app/services/ap_invoice_approval_service.py` | — |
| `domain_erp.ap_approval_rules` | `app/api/v1/endpoints/ap_approval_workflow.py` | `app/api/v1/endpoints/ap_approval_workflow.py` | — |
| `domain_erp.ap_approvals` | `app/api/v1/endpoints/system_metrics.py`, `app/services/ap_invoice_approval_service.py` | `app/services/ap_invoice_approval_service.py` | — |
| `domain_erp.bank_accounts` | `app/api/v1/endpoints/bank_accounts.py`, `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/bank_statement_import.py`, `app/api/v1/endpoints/liquidity_planning.py`, `app/api/v1/endpoints/subsidiary_ledger_reconciliation.py`, `app/finance/zahlungsbuchung.py` | `app/api/v1/endpoints/bank_accounts.py` | — |
| `domain_erp.bank_matches` | `app/api/v1/endpoints/auto_matching.py` | `app/api/v1/endpoints/auto_matching.py`, `app/finance/zahlungsbuchung.py`, `app/services/pos_geldtransit.py` | — |
| `domain_erp.bank_statement_lines` | `app/api/v1/endpoints/auto_matching.py`, `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/bank_statement_import.py`, `app/api/v1/endpoints/payment_matching.py`, `app/finance/zahlungsbuchung.py`, `app/services/pos_geldtransit.py` | `app/api/v1/endpoints/auto_matching.py`, `app/api/v1/endpoints/bank_statement_import.py`, `app/api/v1/endpoints/payment_matching.py`, `app/finance/zahlungsbuchung.py`, `app/services/pos_geldtransit.py` | — |
| `domain_erp.bank_statements` | `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/bank_statement_import.py`, `app/api/v1/endpoints/payment_matching.py`, `app/finance/zahlungsbuchung.py` | `app/api/v1/endpoints/bank_statement_import.py`, `app/api/v1/endpoints/payment_matching.py` | — |
| `domain_erp.berichtslaeufe` | `app/finance/berichtsengine.py` | `app/finance/berichtsengine.py` | — |
| `domain_erp.berichtsschemata` | `app/finance/berichtsengine.py` | `app/finance/berichtsengine.py` | — |
| `domain_erp.berichtszeilen` | `app/finance/berichtsengine.py` | `app/finance/berichtsengine.py` | — |
| `domain_erp.berichtszeilen_selektoren` | `app/finance/berichtsengine.py` | `app/finance/berichtsengine.py` | — |
| `domain_erp.booking_templates` | `app/api/v1/endpoints/booking_templates.py` | `app/api/v1/endpoints/booking_templates.py` | — |
| `domain_erp.business_partners` | `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_sql.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/stmd_duplikat.py` | — | — |
| `domain_erp.cash_movements` | `app/api/v1/endpoints/admin_pos.py`, `app/services/finance_read_model_service.py` | — | — |
| `domain_erp.chart_of_accounts` | `app/api/v1/endpoints/bank_accounts.py`, `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/budget_planning.py`, `app/api/v1/endpoints/chart_of_accounts.py`, `app/api/v1/endpoints/export_service.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/financial_reports.py`, `app/api/v1/endpoints/journal_entries.py`, `app/api/v1/endpoints/subsidiary_ledger_reconciliation.py`, `app/core/connectors/workflow.py`, `app/core/screen_definitions_capture.py`, `app/finance/agrar_kontierung.py`, `app/finance/bilanzausweis.py`, `app/finance/jahresabschluss.py`, `app/finance/kontenplan_vorlage.py`, `app/finance/personenkonto.py`, `app/finance/rohertrag.py`, `app/finance/router.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerschluessel.py`, `app/finance/ustva.py`, `app/finance/we_re.py`, `app/finance/zahlungsbuchung.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/journal.py`, `app/services/finance_closing_service.py`, `app/services/finance_datev_service.py`, `app/services/finance_freigabe.py`, `app/services/finance_transaction_service.py`, `app/services/genossenschaft_ergebnisverwendung_service.py`, `app/services/genossenschaft_nebenbuch_service.py`, `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/genossenschaft_satzung_service.py`, `app/services/genossenschaft_spiegel_service.py`, `app/services/pos_geldtransit.py` | `app/finance/kontenplan_vorlage.py`, `app/finance/steuerschluessel.py` | — |
| `domain_erp.closing_checklist_templates` | `app/api/v1/endpoints/closing_checklists.py` | `app/api/v1/endpoints/closing_checklists.py` | — |
| `domain_erp.closing_checklists` | `app/api/v1/endpoints/closing_checklists.py` | `app/api/v1/endpoints/closing_checklists.py` | — |
| `domain_erp.collaterals` | `app/api/v1/endpoints/finance_actions.py` | — | — |
| `domain_erp.connector_configs` | `app/api/v1/endpoints/asset_ledger_connector.py`, `app/api/v1/endpoints/quadriga_connector.py` | `app/api/v1/endpoints/asset_ledger_connector.py`, `app/api/v1/endpoints/quadriga_connector.py` | — |
| `domain_erp.creditors` | `app/api/v1/endpoints/creditors.py`, `app/api/v1/endpoints/export_service.py`, `app/api/v1/schemas/finance.py` | `app/api/v1/endpoints/creditors.py` | — |
| `domain_erp.datev_journalexport_belege` | `app/services/finance_datev_service.py` | `app/services/finance_datev_service.py` | — |
| `domain_erp.datev_journalexporte` | `app/services/finance_datev_service.py` | `app/services/finance_datev_service.py` | — |
| `domain_erp.debitors` | `app/api/v1/endpoints/debtors.py`, `app/api/v1/endpoints/export_service.py`, `app/api/v1/endpoints/finance_stammdaten.py` | `app/api/v1/endpoints/debtors.py` | — |
| `domain_erp.debtors` | — | `app/services/finance_dunning_service.py` | — |
| `domain_erp.delivery_notes` | `app/api/v1/endpoints/admin_pos.py` | — | — |
| `domain_erp.druckauftraege` | `app/services/etikettendruck_service.py` | `app/api/v1/endpoints/etiketten.py` | — |
| `domain_erp.drucker` | `app/services/etikettendruck_service.py` | — | — |
| `domain_erp.dunning_notices` | `app/api/v1/endpoints/dunning.py`, `app/api/v1/endpoints/export_service.py`, `app/services/finance_dunning_service.py`, `app/services/finance_mahnstufe_service.py`, `app/services/mcp_execution_service.py` | `app/services/finance_dunning_service.py` | — |
| `domain_erp.dunning_rules` | `app/api/v1/endpoints/dunning.py`, `app/services/finance_dunning_service.py` | `app/api/v1/endpoints/dunning.py` | — |
| `domain_erp.exchange_rates` | `app/api/v1/endpoints/exchange_rates.py`, `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/api/v1/endpoints/waehrung.py`, `app/services/waehrungskurse.py` | `app/api/v1/endpoints/exchange_rates.py`, `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/services/waehrungskurse.py` | — |
| `domain_erp.fibu_connector_profiles` | `app/api/v1/endpoints/fibu_connectors.py`, `app/core/connectors/workflow.py` | `app/api/v1/endpoints/fibu_connectors.py` | — |
| `domain_erp.fibu_connector_run_items` | `app/api/v1/endpoints/fibu_connectors.py`, `app/core/connectors/workflow.py` | `app/core/connectors/workflow.py` | — |
| `domain_erp.fibu_connector_runs` | `app/api/v1/endpoints/fibu_connectors.py`, `app/core/connectors/workflow.py` | `app/core/connectors/workflow.py` | — |
| `domain_erp.fristen_kalender` | `app/core/fristen.py` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | — |
| `domain_erp.journal_entries` | `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/budget_planning.py`, `app/api/v1/endpoints/chart_of_accounts.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/financial_reports.py`, `app/api/v1/endpoints/gobd_archiv.py`, `app/api/v1/endpoints/health.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/subsidiary_ledger_reconciliation.py`, `app/api/v1/schemas/finance.py`, `app/core/connectors/workflow.py`, `app/finance/bilanzausweis.py`, `app/finance/gobd.py`, `app/finance/jahresabschluss.py`, `app/finance/personenkonto.py`, `app/finance/rohertrag.py`, `app/finance/router.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py`, `app/finance/ustva.py`, `app/finance/we_re.py`, `app/infrastructure/models/journal.py`, `app/services/ap_invoice_approval_service.py`, `app/services/closing_checklist_validation.py`, `app/services/finance_belegbuchung.py`, `app/services/finance_closing_service.py`, `app/services/finance_datev_service.py`, `app/services/finance_freigabe.py`, `app/services/finance_read_model_service.py`, `app/services/finance_saldenvortrag_service.py`, `app/services/finance_transaction_service.py`, `app/services/genossenschaft_ergebnisverwendung_service.py`, `app/services/genossenschaft_mitgliederabrechnung_service.py`, `app/services/genossenschaft_nebenbuch_service.py`, `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/genossenschaft_spiegel_service.py`, `app/services/kontrollkorb.py`, `app/services/loeschpruefung.py`, `app/services/open_item_read_source.py`, `app/services/pos_geldtransit.py`, `app/services/sales_posting_service.py`, `app/workers/monthly_report_worker.py`, `app/workers/weekly_report_worker.py` | — | — |
| `domain_erp.journal_entry_lines` | `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/budget_planning.py`, `app/api/v1/endpoints/chart_of_accounts.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/financial_reports.py`, `app/api/v1/endpoints/subsidiary_ledger_reconciliation.py`, `app/finance/bilanzausweis.py`, `app/finance/jahresabschluss.py`, `app/finance/personenkonto.py`, `app/finance/rohertrag.py`, `app/finance/router.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/ustva.py`, `app/finance/we_re.py`, `app/infrastructure/models/journal.py`, `app/services/finance_closing_service.py`, `app/services/finance_datev_service.py`, `app/services/finance_freigabe.py`, `app/services/genossenschaft_ergebnisverwendung_service.py`, `app/services/genossenschaft_nebenbuch_service.py`, `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/genossenschaft_spiegel_service.py`, `app/services/pos_geldtransit.py` | — | — |
| `domain_erp.kontenplan_uebernahmen` | `app/finance/kontenplan_vorlage.py` | `app/finance/kontenplan_vorlage.py` | — |
| `domain_erp.kontenrahmen_vorlage_konten` | `app/finance/kontenplan_vorlage.py` | `app/finance/kontenplan_vorlage.py` | — |
| `domain_erp.kontenrahmen_vorlagen` | `app/finance/kontenplan_vorlage.py` | `app/finance/kontenplan_vorlage.py` | — |
| `domain_erp.kontierungsregeln_agrar` | `app/finance/agrar_kontierung.py`, `app/finance/jahresabschluss.py`, `app/finance/we_re.py` | `app/finance/agrar_kontierung.py` | — |
| `domain_erp.konto_berichtszuordnungen` | `app/finance/bilanzausweis.py`, `app/finance/kontenplan_vorlage.py` | `app/finance/kontenplan_vorlage.py` | — |
| `domain_erp.lohn_import_runs` | `app/api/v1/endpoints/lohn_connector.py` | `app/api/v1/endpoints/lohn_connector.py` | — |
| `domain_erp.matching_rules` | `app/api/v1/endpoints/auto_matching.py` | `app/api/v1/endpoints/auto_matching.py` | — |
| `domain_erp.offene_posten` | `app/api/v1/endpoints/admin_monitoring.py`, `app/api/v1/endpoints/auto_matching.py`, `app/api/v1/endpoints/bank_reconciliation.py`, `app/api/v1/endpoints/closing_checklists.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/credit_management.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/crm_360_reads.py`, `app/api/v1/endpoints/finance_stammdaten.py`, `app/api/v1/endpoints/liquidity.py`, `app/api/v1/endpoints/liquidity_planning.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/op_skonto_auszifferung.py`, `app/api/v1/endpoints/open_items.py`, `app/api/v1/endpoints/payment_matching.py`, `app/api/v1/endpoints/payment_runs.py`, `app/api/v1/endpoints/rohware_sammelabrechnung.py`, `app/api/v1/endpoints/subsidiary_ledger_reconciliation.py`, `app/crm/router.py`, `app/finance/aufrechnung.py`, `app/finance/op_saldo.py`, `app/finance/router.py`, `app/finance/we_re.py`, `app/services/closing_checklist_validation.py`, `app/services/finance_clearing_service.py`, `app/services/finance_datev_service.py`, `app/services/finance_dunning_service.py`, `app/services/finance_mahnstufe_service.py`, `app/services/finance_op_service.py`, `app/services/finance_period_service.py`, `app/services/mcp_execution_service.py`, `app/services/open_item_read_source.py`, `app/services/sales_posting_service.py`, `app/services/spiegel_op_abgleich.py` | `app/api/v1/endpoints/erechnung_import.py`, `app/api/v1/endpoints/payment_matching.py`, `app/api/v1/endpoints/payment_runs.py`, `app/api/v1/endpoints/rohware_sammelabrechnung.py`, `app/api/v1/endpoints/zinsabrechnung.py`, `app/finance/aufrechnung.py`, `app/services/agrar_settlement_service.py`, `app/services/einkauf_compat_service.py`, `app/services/finance_belegbuchung.py`, `app/services/finance_clearing_service.py`, `app/services/finance_dunning_service.py`, `app/services/finance_eingangsrechnung_buchung.py`, `app/services/sales_posting_service.py` | `fibu/op-skonto-auszifferung` |
| `domain_erp.open_items` | `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/finance_actions.py`, `app/services/calendar_projection_service.py` | — | — |
| `domain_erp.payment_returns` | — | `app/api/v1/endpoints/payment_runs.py` | — |
| `domain_erp.payment_run_items` | `app/api/v1/endpoints/payment_runs.py`, `app/services/finance_freigabe.py`, `app/services/mask_rollout_summary_service.py` | `app/api/v1/endpoints/payment_runs.py` | — |
| `domain_erp.payment_runs` | `app/api/v1/endpoints/payment_runs.py`, `app/finance/zahlungsbuchung.py`, `app/services/finance_freigabe.py`, `app/services/mask_rollout_summary_service.py`, `app/services/payment_run_freigabe.py` | `app/api/v1/endpoints/payment_runs.py`, `app/finance/zahlungsbuchung.py` | — |
| `domain_erp.pos_transaction_lines` | `app/api/v1/endpoints/admin_pos.py` | — | — |
| `domain_erp.pos_transactions` | `app/api/v1/endpoints/admin_pos.py` | — | — |
| `domain_erp.schaden_meldungen` | `app/services/schaden_service.py` | — | — |
| `domain_erp.serial_numbers` | `app/api/v1/endpoints/admin_pos.py` | — | — |
| `domain_erp.steuersaetze` | `app/finance/steuerfindung/kategorien.py`, `app/finance/steuerfindung/saetze.py` | `app/finance/steuerfindung/saetze.py` | — |
| `domain_erp.steuerzuordnungen` | `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zuordnungen.py`, `app/services/finance_datev_service.py` | `app/finance/steuerfindung/zuordnungen.py` | — |
| `domain_erp.tax_keys` | `app/api/v1/endpoints/preis_kalkulation_bridge.py`, `app/api/v1/endpoints/tax_keys.py`, `app/core/screen_definitions_capture.py`, `app/finance/steuerfindung/anzahlung.py`, `app/finance/steuerfindung/beleg.py`, `app/finance/steuerfindung/gutschrift.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zuordnungen.py`, `app/finance/steuerschluessel.py`, `app/finance/ustva.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_positionsauswahl.py`, `app/services/docflow_service.py`, `app/services/finance_datev_service.py`, `app/services/finance_freigabe.py`, `app/services/fiscalization/service.py`, `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/lagergeld_rechnung.py`, `app/services/pos_accounting_service.py` | `app/api/v1/endpoints/tax_keys.py`, `app/finance/steuerfindung/zuordnungen.py`, `app/finance/steuerschluessel.py` | — |
| `domain_erp.ustva_quellenfreigaben` | `app/api/v1/endpoints/vat_return_export.py` | `app/api/v1/endpoints/vat_return_export.py` | — |
| `domain_erp.vat_returns` | `app/api/v1/endpoints/compliance.py`, `app/api/v1/endpoints/vat_return_export.py`, `app/services/closing_checklist_validation.py` | `app/api/v1/endpoints/vat_return_export.py` | — |
| `domain_erp.versicherungen` | `app/services/schaden_service.py` | — | — |
| `domain_erp.we_re_positionen` | `app/finance/rohertrag_vorgang.py`, `app/finance/we_re.py` | `app/finance/we_re.py` | — |
| `domain_erp.we_re_verrechnungen` | `app/finance/we_re.py` | `app/finance/we_re.py` | — |
| `domain_erp.zm_belegberichtigungen` | `app/finance/steuerfindung/meldemonat_festlegung.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | — |
| `domain_erp.zm_belegnachweise` | `app/finance/steuerfindung/meldemonat_festlegung.py`, `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | — |
| `domain_erp.zm_entgeltaenderungen` | `app/finance/steuerfindung/voranmeldung.py`, `app/finance/steuerfindung/zusammenfassende_meldung.py` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | — |
| `domain_erp.zm_meldemonat_festlegungen` | `app/finance/steuerfindung/meldemonat_festlegung.py` | `app/finance/steuerfindung/meldemonat_festlegung.py` | — |
| `domain_erp.zm_meldestaende` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | `app/finance/steuerfindung/zusammenfassende_meldung.py` | — |
| `domain_finance.asset_depreciation_runs` | `app/api/v1/endpoints/asset_accounting.py` | — | — |
| `domain_finance.aufbewahrungsfristen` | `app/finance/gobd.py`, `app/finance/models.py` | `app/finance/gobd.py` | — |
| `domain_finance.billing_batch_audit` | — | `app/services/billing_batch_service.py` | — |
| `domain_finance.billing_batch_lines` | `app/api/v1/endpoints/billing_batch.py`, `app/services/billing_batch_service.py` | `app/services/billing_batch_service.py` | — |
| `domain_finance.billing_batches` | `app/api/v1/endpoints/billing_batch.py`, `app/services/billing_batch_service.py` | `app/services/billing_batch_service.py` | — |
| `domain_finance.budget_lines` | `app/api/v1/endpoints/budget_planning.py` | — | — |
| `domain_finance.budget_plans` | `app/api/v1/endpoints/budget_planning.py` | `app/api/v1/endpoints/budget_planning.py` | — |
| `domain_finance.ebilanz_exports` | `app/api/v1/endpoints/ebilanz_elster.py`, `app/services/mcp_execution_service.py` | `app/api/v1/endpoints/ebilanz_elster.py` | — |
| `domain_finance.finance_ratenzahlungsplaene` | `app/services/finance_ratenzahlung_service.py` | `app/services/finance_ratenzahlung_service.py` | — |
| `domain_finance.finance_ratenzahlungsraten` | `app/services/finance_ratenzahlung_service.py` | `app/services/finance_ratenzahlung_service.py` | — |
| `domain_finance.finance_sepa_batches` | — | `app/services/finance_sepa_service.py` | — |
| `domain_finance.finance_sepa_mandate` | `app/api/v1/schemas/finance_actions_schemas.py`, `app/services/finance_sepa_service.py` | `app/services/finance_sepa_service.py` | — |
| `domain_finance.fixed_assets` | `app/api/v1/endpoints/asset_accounting.py`, `app/api/v1/endpoints/mask_frontend_bridges.py` | `app/api/v1/endpoints/mask_frontend_bridges.py` | — |
| `domain_finance.kostenarten` | `app/api/v1/endpoints/kostenrechnung.py` | `app/api/v1/endpoints/kostenrechnung.py` | — |
| `domain_finance.kostenstellen` | `app/api/v1/endpoints/budget_planning.py`, `app/api/v1/endpoints/kostenrechnung.py`, `app/services/beleg_kopfauswahl.py`, `app/services/personal_organisation_service.py` | `app/api/v1/endpoints/kostenrechnung.py` | — |
| `domain_finance.kostenstellen_buchungen` | `app/api/v1/endpoints/kostenrechnung.py` | `app/api/v1/endpoints/kostenrechnung.py` | — |
| `domain_finance.kostenstellen_umlagen` | `app/api/v1/endpoints/kostenrechnung.py` | `app/api/v1/endpoints/kostenrechnung.py` | — |
| `domain_finance.ustva_voranmeldungen` | `app/api/v1/endpoints/ebilanz_elster.py` | — | — |
| `domain_futtermittel.feed_produktion_log` | — | `app/services/feed_produktion_lifecycle_service.py` | — |
| `domain_futtermittel.feed_produktionsauftraege` | `app/services/feed_produktion_lifecycle_service.py` | `app/services/feed_produktion_lifecycle_service.py` | — |
| `domain_futtermittel.feed_raw_materials` | `app/api/v1/endpoints/futtermittel_rezepte.py`, `app/api/v1/endpoints/futtermittel_rohwaren.py` | `app/api/v1/endpoints/futtermittel_rohwaren.py` | `rezepte/rezept` |
| `domain_futtermittel.feed_recipes` | `app/api/v1/endpoints/futtermittel_rezepte.py` | `app/api/v1/endpoints/futtermittel_rezepte.py` | `rezepte/rezept` |
| `domain_futtermittel.feed_rezeptur_positionen` | `app/services/feed_rezeptur_service.py` | `app/services/feed_rezeptur_service.py` | — |
| `domain_futtermittel.feed_rezepturen` | `app/services/feed_rezeptur_service.py` | `app/services/feed_rezeptur_service.py` | — |
| `domain_futtermittel.raw_material_analyses` | `app/api/v1/endpoints/futtermittel_rohwaren.py` | `app/api/v1/endpoints/futtermittel_rohwaren.py` | — |
| `domain_futtermittel.recipe_ingredients` | `app/api/v1/endpoints/futtermittel_rezepte.py` | `app/api/v1/endpoints/futtermittel_rezepte.py` | `rezepte/rezept` |
| `domain_hr.applications` | `app/services/bewerbung_einwilligung_service.py`, `app/services/bewerbung_loeschlauf_service.py`, `app/services/bewerbung_service.py` | — | — |
| `domain_hr.bewerbung_aufbewahrung` | `app/services/bewerbung_loeschlauf_service.py` | — | — |
| `domain_hr.bewerbung_einwilligungen` | `app/services/bewerbung_einwilligung_service.py` | — | — |
| `domain_hr.bewerbung_einwilligungserklaerungen` | `app/services/bewerbung_einwilligung_service.py` | — | — |
| `domain_hr.bewerbung_loeschlaeufe` | `app/services/bewerbung_loeschlauf_service.py` | — | — |
| `domain_hr.calendar_events` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.campaign_capacity_plans` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.driver_time_events` | `app/api/v1/endpoints/personal.py` | `app/api/v1/endpoints/personal.py` | — |
| `domain_hr.driver_timesheets` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.employee_certificates` | `app/api/v1/endpoints/training.py` | `app/api/v1/endpoints/training.py` | — |
| `domain_hr.employee_file_documents` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.employee_time_profiles` | `app/api/v1/endpoints/personal.py`, `app/services/personal_service.py` | — | — |
| `domain_hr.field_service_plans` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.hrm_operations_gate_audit` | — | `app/services/personal_service.py` | — |
| `domain_hr.hrm_operations_gate_evidence` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.hrm_operations_gate_probes` | — | `app/services/personal_service.py` | — |
| `domain_hr.hrm_operations_gates` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.lohn_parameter` | `app/services/dienst_ankuendigungen.py`, `app/services/lohn_parameter_pflege.py`, `app/services/lohn_parameter_service.py`, `app/services/lohn_service.py` | `app/services/lohn_parameter_pflege.py` | — |
| `domain_hr.onboarding_checklists` | `app/api/v1/command_handlers/training.py`, `app/api/v1/endpoints/training.py`, `app/services/mcp_execution_service.py` | `app/api/v1/endpoints/training.py` | — |
| `domain_hr.onboarding_runs` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | — |
| `domain_hr.org_units` | `app/api/v1/endpoints/personal.py`, `app/services/personal_organisation_service.py` | — | — |
| `domain_hr.payroll_exports` | `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.qualification_profiles` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | — |
| `domain_hr.shifts` | `app/api/v1/endpoints/personal.py`, `app/services/personal_organisation_service.py`, `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.time_account_adjustments` | `app/api/v1/endpoints/personal.py`, `app/services/personal_organisation_service.py` | — | — |
| `domain_hr.time_entries` | `app/api/v1/endpoints/personal.py`, `app/services/personal_organisation_service.py`, `app/services/personal_service.py` | `app/services/personal_service.py` | — |
| `domain_hr.training_assignments` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | `app/api/v1/endpoints/training.py`, `app/services/hr_row_delete_commands.py` | — |
| `domain_hr.training_courses` | `app/api/v1/command_handlers/training.py`, `app/api/v1/endpoints/training.py`, `app/services/mcp_execution_service.py` | `app/api/v1/endpoints/training.py` | — |
| `domain_hr.work_plan_assignments` | — | `app/api/v1/endpoints/mask_frontend_bridges.py` | — |
| `domain_hrm.hrm_abwesenheiten` | `app/services/hrm_abwesenheit_service.py` | `app/services/hrm_abwesenheit_service.py` | — |
| `domain_hrm.hrm_mitarbeiter_konten` | `app/services/hrm_zeiterfassung_service.py` | — | — |
| `domain_hrm.hrm_zeitbuchungen` | `app/services/hrm_zeiterfassung_service.py` | `app/services/hrm_zeiterfassung_service.py` | — |
| `domain_integration.legacy_adapter_audit` | — | `app/services/legacy_interface_adapter_service.py` | — |
| `domain_integration.legacy_adapter_batches` | `app/api/v1/endpoints/legacy_interface_adapters.py`, `app/api/v1/schemas/legacy_interface_adapters_schemas.py`, `app/services/legacy_interface_adapter_service.py`, `app/services/spiegel_abgleich_basis.py`, `app/services/spiegel_uebernahme.py` | `app/services/legacy_interface_adapter_service.py` | — |
| `domain_integration.legacy_adapter_profiles` | `app/services/legacy_interface_adapter_service.py` | `app/services/legacy_interface_adapter_service.py` | — |
| `domain_integration.legacy_adapter_staging` | `app/services/legacy_interface_adapter_service.py`, `app/services/spiegel_abgleich_basis.py`, `app/services/spiegel_uebernahme.py` | `app/services/legacy_interface_adapter_service.py` | — |
| `domain_integration.spiegel_protokoll` | `app/services/spiegel_uebernahme.py` | `app/services/spiegel_abgleich_basis.py`, `app/services/spiegel_uebernahme.py` | — |
| `domain_integration.spiegel_quellreferenzen` | `app/services/spiegel_preise.py`, `app/services/spiegel_uebernahme.py` | `app/services/spiegel_uebernahme.py` | — |
| `domain_inventory.agrar_contract_allocations` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.agrar_contracts` | `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/supplier_portal.py`, `app/core/database.py`, `app/documents/inbox_service.py`, `app/infrastructure/models/l3c_models.py`, `app/services/customer_reference.py`, `app/services/mcp_execution_service.py`, `app/workspace/agrar_chain.py` | — | — |
| `domain_inventory.agrar_settlement_deductions` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py`, `app/services/mask_rollout_summary_service.py` | — | — |
| `domain_inventory.agrar_settlements` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py`, `app/services/mask_rollout_summary_service.py`, `app/services/settlement_document_archive_service.py`, `app/services/supply_chain_trace_service.py` | — | — |
| `domain_inventory.article_analyses` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_inventory.article_documents` | `app/api/v1/endpoints/dms_images.py`, `app/infrastructure/models/__init__.py` | `app/api/v1/endpoints/dms_images.py` | — |
| `domain_inventory.article_price_thresholds` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.article_print_settings` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_inventory.article_selections` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.article_suppliers` | `app/api/v1/endpoints/einkauf_ab_erfassung.py`, `app/infrastructure/models/__init__.py`, `app/services/articles_service.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/rations_readiness_service.py` | `app/services/katalog/lieferantenpreise.py` | — |
| `domain_inventory.articles` | `app/api/v1/endpoints/admin_monitoring.py`, `app/api/v1/endpoints/articles.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/compliance.py`, `app/api/v1/endpoints/dms_images.py`, `app/api/v1/endpoints/einkauf_ab_erfassung.py`, `app/api/v1/endpoints/einkauf_lieferschein.py`, `app/api/v1/endpoints/export_service.py`, `app/api/v1/endpoints/inventory_counts.py`, `app/api/v1/endpoints/inventory_operations.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/preis_kalkulation_bridge.py`, `app/api/v1/endpoints/scan.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/endpoints/stmd_duplikat.py`, `app/api/v1/endpoints/supplier_portal.py`, `app/api/v1/endpoints/warengruppen.py`, `app/core/fremdware_empfangsschein.py`, `app/core/inventur_zaehlzeile.py`, `app/core/kontrakt_anlage.py`, `app/finance/agrar_kontierung.py`, `app/finance/steuerfindung/beleg.py`, `app/finance/we_re.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/einkauf_models.py`, `app/infrastructure/models/futtermittel_models.py`, `app/infrastructure/models/l3c_models.py`, `app/seeds/inventory_seed.py`, `app/services/agri_flush_booking.py`, `app/services/artikel_kennungen.py`, `app/services/artikel_pflichtdokumente.py`, `app/services/artikel_vorlagen.py`, `app/services/beleg_artikel.py`, `app/services/beleg_positionsauswahl.py`, `app/services/bestandsbewertung.py`, `app/services/compliance_artikel_sperre.py`, `app/services/customer_reference.py`, `app/services/docflow_lagerzugang.py`, `app/services/docflow_service.py`, `app/services/ers_ernte.py`, `app/services/feed_inventory_link_service.py`, `app/services/gebinde_aufloesung.py`, `app/services/inventory_auxiliary_service.py`, `app/services/inventory_count_sheet_command.py`, `app/services/ist_aggregation_service.py`, `app/services/katalog/abgleich.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/margenkontrolle.py`, `app/services/mask_rollout_summary_service.py`, `app/services/mcp_execution_service.py`, `app/services/nawaro_ernte.py`, `app/services/pos_verkauf.py`, `app/services/preisbezug_position.py`, `app/services/preisfindung_service.py`, `app/services/procurement_service.py`, `app/services/psm_fristen.py`, `app/services/psm_sachkunde.py`, `app/services/saatgut_position.py`, `app/services/saatgutberatung.py`, `app/services/spiegel_preise.py`, `app/services/spiegel_uebernahme.py`, `app/services/standardartikel.py`, `app/services/warehouse_service.py`, `app/services/whatsapp_intake_service.py` | `app/seeds/inventory_seed.py`, `app/services/artikel_vorlagen.py`, `app/services/branchenprofil_warengruppen.py`, `app/services/docflow_lagerzugang.py`, `app/services/feed_inventory_link_service.py`, `app/services/inventory_compat_service.py`, `app/services/inventory_correction_service.py`, `app/services/katalog/abgleich.py`, `app/services/spiegel_uebernahme.py`, `app/services/standardartikel.py`, `app/services/warehouse_service.py` | `artikel/kategorien` |
| `domain_inventory.artikel_aenderungen` | `app/services/artikel_protokoll.py` | `app/services/artikel_protokoll.py` | — |
| `domain_inventory.artikel_aenderungsvorschlaege` | `app/services/katalog/abgleich.py` | `app/services/katalog/abgleich.py` | — |
| `domain_inventory.artikel_feldherkunft` | `app/services/katalog/abgleich.py` | `app/services/katalog/abgleich.py` | — |
| `domain_inventory.artikel_funktionale_gruppen` | `app/infrastructure/models/__init__.py`, `app/services/funktionale_gruppen.py` | `app/services/funktionale_gruppen.py` | — |
| `domain_inventory.artikel_kennungen` | `app/api/v1/endpoints/scan.py`, `app/infrastructure/models/__init__.py`, `app/services/articles_service.py`, `app/services/artikel_kennungen.py`, `app/services/katalog/abgleich.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/psm_fristen.py` | `app/services/artikel_kennungen.py` | — |
| `domain_inventory.artikel_merkmalwerte` | `app/services/artikel_vorlagen.py` | `app/services/artikel_vorlagen.py` | — |
| `domain_inventory.artikel_pflichtdokumente` | `app/services/artikel_pflichtdokumente.py` | `app/services/artikel_pflichtdokumente.py` | — |
| `domain_inventory.artikel_rollen` | `app/services/artikel_rollen.py` | `app/services/artikel_rollen.py` | — |
| `domain_inventory.artikel_vorlagen` | `app/services/artikel_vorlagen.py` | `app/services/artikel_vorlagen.py` | — |
| `domain_inventory.bestandsbuchung_schluessel` | `app/services/bestandsbuchung_schluessel.py`, `app/services/inventory_count_close_service.py` | `app/services/bestandsbuchung_schluessel.py` | — |
| `domain_inventory.bin_locations` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.bin_stock` | `app/infrastructure/models/wms_models.py`, `app/services/mask_rollout_summary_service.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.charge_lineage_links` | `app/core/chargen_kette.py`, `app/domains/inventory/api/charge_lineage.py`, `app/services/produktion_rohwarenchargen.py` | `app/domains/inventory/api/charge_lineage.py`, `app/domains/inventory/api/stock_movements.py`, `app/services/mahlbuchung.py`, `app/services/produktion_rohwarenchargen.py` | — |
| `domain_inventory.consignment_storage_fee_charges` | `app/domains/inventory/api/storage_fees.py`, `app/services/lagergeld_rechnung.py` | `app/domains/inventory/api/storage_fees.py` | — |
| `domain_inventory.consignment_storage_fee_runs` | `app/domains/inventory/api/storage_fees.py`, `app/services/lagergeld_rechnung.py` | `app/domains/inventory/api/storage_fees.py` | — |
| `domain_inventory.daily_prices` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.drying_rule_factor_ranges` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.drying_rule_lookup_rows` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.drying_rule_sets` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.epcis_events` | `app/api/v1/endpoints/mask_frontend_bridges.py` | `app/api/v1/endpoints/mask_frontend_bridges.py` | — |
| `domain_inventory.harvest_acceptance_lines` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.harvest_acceptance_positions` | `app/infrastructure/models/l3c_models.py`, `app/services/nawaro_ernte.py` | — | — |
| `domain_inventory.harvest_acceptances` | `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/supplier_portal.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agrar_partie_aggregate_service.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/kundenerklaerungen.py`, `app/services/nawaro_ernte.py`, `app/services/supply_chain_trace_service.py` | — | — |
| `domain_inventory.inventory_auxiliary_audit` | — | `app/services/inventory_auxiliary_service.py` | — |
| `domain_inventory.inventory_auxiliary_batches` | `app/api/v1/endpoints/inventory_auxiliary.py`, `app/api/v1/schemas/inventory_bundle_schemas.py`, `app/services/inventory_auxiliary_service.py` | `app/services/inventory_auxiliary_service.py` | — |
| `domain_inventory.inventory_count_lines` | `app/infrastructure/models/l3c_models.py`, `app/services/inventory_auxiliary_service.py`, `app/services/inventory_count_close_service.py`, `app/services/inventory_count_sheet_command.py`, `app/services/mcp_execution_service.py` | `app/services/inventory_auxiliary_service.py` | — |
| `domain_inventory.inventory_counts` | `app/api/v1/endpoints/inventory_counts.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/l3c_models.py`, `app/services/inventory_auxiliary_service.py`, `app/services/inventory_count_close_service.py`, `app/services/inventory_count_sheet_command.py`, `app/services/mcp_execution_service.py` | — | — |
| `domain_inventory.inventory_lot_movements` | `app/services/mcp_execution_service.py` | `app/services/inventory_lot_trace_service.py` | — |
| `domain_inventory.inventory_lots` | `app/api/v1/endpoints/article_extensions.py`, `app/api/v1/schemas/inventory_lot_bundle_schemas.py`, `app/services/eudr_register_service.py`, `app/services/inventory_lot_trace_service.py`, `app/services/mcp_execution_service.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/saatgut_position.py` | `app/api/v1/endpoints/inventory_operations.py`, `app/services/inventory_lot_trace_service.py`, `app/services/wf_trigger_service.py` | — |
| `domain_inventory.inventory_movement_types` | `app/services/inventory_balance_reconciliation.py` | — | — |
| `domain_inventory.inventory_stock_movements` | `app/api/v1/endpoints/articles.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/compliance.py`, `app/api/v1/endpoints/crm_360.py`, `app/api/v1/endpoints/einkauf_lieferschein.py`, `app/api/v1/endpoints/health.py`, `app/api/v1/endpoints/inventory_counts.py`, `app/api/v1/endpoints/inventory_operations.py`, `app/api/v1/endpoints/mask_actions.py`, `app/api/v1/endpoints/warehouse_transfers.py`, `app/core/chargen_freigabe.py`, `app/core/chargen_kette.py`, `app/domains/inventory/api/storage_fees.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/bestandsbewertung.py`, `app/services/docflow_lagerzugang.py`, `app/services/feed_inventory_link_service.py`, `app/services/inventory_balance_reconciliation.py`, `app/services/inventory_correction_service.py`, `app/services/inventory_count_close_service.py`, `app/services/inventory_document_reference.py`, `app/services/inventory_movement_direction.py`, `app/services/inventory_stock_balance.py`, `app/services/mcp_execution_service.py`, `app/services/procurement_service.py`, `app/services/produktion_rohwarenchargen.py`, `app/services/spiegel_uebernahme.py` | `app/api/v1/endpoints/inventory_operations.py`, `app/api/v1/endpoints/warehouse_transfers.py`, `app/domains/inventory/api/storage_fees.py`, `app/services/agri_flush_booking.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/agri_silo_material_flow_service.py`, `app/services/docflow_lagerzugang.py`, `app/services/inventory_correction_service.py`, `app/services/mobile_sync_service.py`, `app/services/warehouse_service.py` | — |
| `domain_inventory.lkw_annahme_queue` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.lot_eudr_erklaerungen` | `app/services/eudr_register_service.py` | — | — |
| `domain_inventory.mahlbuchungen` | `app/services/mahlbuchung.py` | `app/services/mahlbuchung.py` | — |
| `domain_inventory.material_flow_edges` | `app/api/v1/schemas/silo_material_flow_schemas.py`, `app/infrastructure/models/wms_models.py`, `app/services/agri_silo_material_flow_service.py`, `app/services/mcp_execution_service.py` | `app/services/agri_flush_booking.py`, `app/services/agri_silo_material_flow_service.py` | — |
| `domain_inventory.material_flow_nodes` | `app/api/v1/schemas/silo_material_flow_schemas.py`, `app/infrastructure/models/wms_models.py`, `app/services/agri_flush_booking.py`, `app/services/agri_silo_material_flow_service.py`, `app/services/mcp_execution_service.py` | `app/services/agri_silo_material_flow_service.py` | — |
| `domain_inventory.merkmal_definitionen` | `app/services/artikel_vorlagen.py`, `app/services/saatgut_aufzeichnungen.py` | `app/services/artikel_vorlagen.py` | — |
| `domain_inventory.nawaro_area_sheet_rows` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_area_sheets` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_contract_sheet_rows` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_contract_sheets` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_print_notifications` | `app/infrastructure/models/l3c_models.py`, `app/services/nawaro_ernte.py` | — | — |
| `domain_inventory.nawaro_raps_balances` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_raps_certificates` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nawaro_raps_profiles` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.nebenkostenvorgaben` | `app/services/margenkontrolle.py` | `app/services/margenkontrolle.py` | — |
| `domain_inventory.pick_list_lines` | `app/api/v1/endpoints/warehouse_wms.py`, `app/infrastructure/models/l3c_models.py`, `app/infrastructure/models/wms_models.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.pick_lists` | `app/api/v1/endpoints/warehouse_wms.py`, `app/infrastructure/models/l3c_models.py`, `app/infrastructure/models/wms_models.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.preparation_list_lines` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.preparation_lists` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.price_adjustment_rules` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.quality_protocols` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.ruestlisten` | `app/api/v1/endpoints/ruestliste.py` | `app/api/v1/endpoints/ruestliste.py` | — |
| `domain_inventory.shipping_units` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.silo_cells` | `app/api/v1/endpoints/agri_plc_stub.py`, `app/api/v1/endpoints/silo_cells_readmodel.py`, `app/api/v1/schemas/silo_material_flow_schemas.py`, `app/infrastructure/models/wms_models.py`, `app/services/agri_flush_booking.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/agri_qs_workflow_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/agri_silo_material_flow_service.py`, `app/services/mcp_execution_service.py`, `app/services/silo_rule_engine_service.py` | `app/api/v1/endpoints/agri_plc_stub.py`, `app/services/agri_flush_booking.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/agri_qs_workflow_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/agri_silo_material_flow_service.py` | — |
| `domain_inventory.silo_lot_movements` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py`, `app/services/mcp_execution_service.py`, `app/services/supply_chain_trace_service.py` | `app/services/agri_qs_workflow_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/supply_chain_lot_service.py` | — |
| `domain_inventory.silo_lots` | `app/api/v1/endpoints/supplier_portal.py`, `app/core/database.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/agri_qs_workflow_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/mcp_execution_service.py`, `app/services/silo_rule_engine_service.py`, `app/services/supply_chain_lot_service.py`, `app/services/supply_chain_trace_service.py` | `app/services/agri_qs_workflow_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/supply_chain_lot_service.py` | — |
| `domain_inventory.silo_quality_snapshots` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.silo_systems` | `app/api/v1/schemas/silo_material_flow_schemas.py`, `app/infrastructure/models/wms_models.py`, `app/services/agri_silo_material_flow_service.py` | `app/services/agri_silo_material_flow_service.py` | — |
| `domain_inventory.silos` | `app/api/v1/endpoints/supplier_portal.py`, `app/core/database.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/agri_silo_lot_link_service.py`, `app/services/silo_rule_engine_service.py` | — | — |
| `domain_inventory.stock_correction_lines` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.stock_corrections` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.supply_chain_events` | `app/api/v1/schemas/supply_chain_schemas.py`, `app/services/agri_material_flow_trace_integration.py`, `app/services/supply_chain_event_service.py` | `app/services/supply_chain_event_service.py` | — |
| `domain_inventory.vorlage_merkmale` | `app/services/artikel_vorlagen.py` | `app/services/artikel_vorlagen.py` | — |
| `domain_inventory.vorlage_vorbelegungen` | `app/services/artikel_vorlagen.py` | `app/services/artikel_vorlagen.py` | — |
| `domain_inventory.warehouse_aisles` | `app/infrastructure/models/wms_models.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.warehouse_bins` | `app/infrastructure/models/wms_models.py`, `app/services/mask_rollout_summary_service.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.warehouse_transfer_lines` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.warehouse_transfers` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.warehouse_zones` | `app/infrastructure/models/wms_models.py`, `app/services/mask_rollout_summary_service.py`, `app/services/warehouse_service.py` | `app/services/warehouse_service.py` | — |
| `domain_inventory.warehouses` | `app/api/v1/endpoints/inventory_operations.py`, `app/api/v1/endpoints/warehouse_transfers.py`, `app/api/v1/schemas/docflow_schemas.py`, `app/core/chargen_kette.py`, `app/core/fremdware_empfangsschein.py`, `app/core/inventur_zaehlzeile.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/einkauf_models.py`, `app/infrastructure/models/l3c_models.py`, `app/infrastructure/models/wms_models.py`, `app/seeds/inventory_seed.py`, `app/services/beleg_artikel.py`, `app/services/beleg_kopfauswahl.py`, `app/services/beleg_positionsauswahl.py`, `app/services/customer_reference.py`, `app/services/docflow_lagerzugang.py`, `app/services/feed_inventory_link_service.py`, `app/services/mask_rollout_summary_service.py`, `app/services/pos_verkauf.py`, `app/services/spiegel_uebernahme.py` | `app/seeds/inventory_seed.py` | — |
| `domain_inventory.weighing_measurements` | `app/core/database.py`, `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.weighing_ticket_lines` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_inventory.weighing_tickets` | `app/api/v1/endpoints/supplier_portal.py`, `app/api/v1/endpoints/waage.py`, `app/core/database.py`, `app/core/hofliste_offene_wiegungen.py`, `app/infrastructure/models/l3c_models.py`, `app/services/agrar_partie_aggregate_service.py`, `app/services/agri_lot_link_booking_service.py`, `app/services/kontrakt_disposition_service.py`, `app/services/mask_rollout_summary_service.py`, `app/services/mcp_execution_service.py`, `app/services/supply_chain_trace_service.py`, `app/services/wiegung_service.py` | `app/core/hofliste_offene_wiegungen.py` | — |
| `domain_log.log_tour_delivery_notes` | `app/domains/verladung/models.py` | — | — |
| `domain_log.log_tour_events` | `app/domains/verladung/models.py` | — | — |
| `domain_log.log_tour_stops` | `app/domains/verladung/models.py` | — | — |
| `domain_log.log_touren` | `app/domains/verladung/models.py` | — | — |
| `domain_logistics.carrier_invoice_tours` | `app/services/frachtabrechnung.py`, `app/services/streckengeschaeft.py` | `app/services/frachtabrechnung.py` | — |
| `domain_logistics.carrier_invoices` | `app/api/v1/endpoints/logistics_freight.py`, `app/services/frachtabrechnung.py`, `app/services/streckengeschaeft.py` | `app/api/v1/endpoints/logistics_freight.py`, `app/services/frachtabrechnung.py` | — |
| `domain_logistics.epod_settlements` | `app/services/logistics_epod_service.py` | `app/services/logistics_epod_service.py` | — |
| `domain_logistics.frachtbriefe` | `app/api/v1/endpoints/logistik_frachtbriefe.py`, `app/services/frachtbrief_service.py` | `app/api/v1/endpoints/logistik_frachtbriefe.py`, `app/services/frachtbrief_service.py` | — |
| `domain_logistics.freight_tariffs` | `app/api/v1/endpoints/logistics_freight.py` | `app/api/v1/endpoints/logistics_freight.py` | — |
| `domain_logistics.streckengeschaefte` | `app/services/streckengeschaeft.py` | `app/services/streckengeschaeft.py` | — |
| `domain_logistics.tour_disposition_checks` | — | `app/services/logistics_disposition_service.py` | — |
| `domain_logistics.tour_events` | `app/api/v1/endpoints/logistics_tours.py` | `app/api/v1/endpoints/logistics_tours.py` | — |
| `domain_logistics.tour_stops` | `app/api/v1/endpoints/logistics_tours.py`, `app/core/lieferavis_abgleich.py`, `app/core/tour_aendern.py`, `app/core/tour_status.py`, `app/services/logistics_disposition_service.py`, `app/services/logistics_epod_service.py` | `app/api/v1/command_handlers/logistics.py`, `app/api/v1/endpoints/logistics_tours.py`, `app/core/tour_aendern.py`, `app/services/logistics_epod_service.py`, `app/services/mobile_sync_service.py` | — |
| `domain_logistics.tours` | `app/api/v1/endpoints/logistics_freight.py`, `app/api/v1/endpoints/logistics_tours.py`, `app/core/lieferavis_abgleich.py`, `app/core/tour_aendern.py`, `app/core/tour_status.py`, `app/services/frachtabrechnung.py`, `app/services/logistics_disposition_service.py`, `app/services/streckengeschaeft.py`, `app/services/streckengeschaeft_druck.py` | `app/api/v1/command_handlers/logistics.py`, `app/api/v1/endpoints/logistics_tours.py`, `app/core/tour_aendern.py`, `app/core/tour_status.py` | — |
| `domain_meldewesen.meldung_log` | — | `app/services/meldewesen_lifecycle_service.py` | — |
| `domain_meldewesen.meldungen` | `app/services/meldewesen_lifecycle_service.py` | `app/services/meldewesen_lifecycle_service.py` | — |
| `domain_nachweisraum.gobd_exporte` | `app/api/v1/schemas/docflow_bundle_schemas.py`, `app/services/doc_nachweisraum_lifecycle_service.py`, `app/services/mcp_execution_service.py` | `app/services/doc_nachweisraum_lifecycle_service.py` | — |
| `domain_nachweisraum.nachweisraum_audit_log` | — | `app/services/doc_nachweisraum_lifecycle_service.py` | — |
| `domain_nachweisraum.nachweisraum_dokumente` | `app/api/v1/schemas/docflow_bundle_schemas.py`, `app/services/doc_nachweisraum_lifecycle_service.py`, `app/services/mcp_execution_service.py` | `app/services/doc_nachweisraum_lifecycle_service.py` | — |
| `domain_ops.agent_contexts` | `app/domains/operations/models.py` | — | — |
| `domain_ops.betriebs_kennzahlen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.document_control_audit` | — | `app/services/document_control_service.py` | — |
| `domain_ops.document_control_exceptions` | `app/api/v1/endpoints/document_control.py`, `app/api/v1/schemas/docflow_bundle_schemas.py`, `app/services/document_control_service.py` | `app/services/document_control_service.py` | — |
| `domain_ops.edi_nachrichten` | `app/domains/operations/models.py` | — | — |
| `domain_ops.edi_partner` | `app/domains/operations/models.py` | — | — |
| `domain_ops.kon_audit_log` | `app/domains/operations/models.py` | — | — |
| `domain_ops.kon_contract` | `app/api/v1/endpoints/crm_360_reads.py`, `app/api/v1/endpoints/kontrakt_vorgang.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/schemas/docflow_schemas.py`, `app/documents/inbox_service.py`, `app/domains/operations/models.py`, `app/finance/we_re.py`, `app/services/beleg_positionsauswahl.py`, `app/services/calendar_projection_service.py`, `app/services/contract_engagement_service.py`, `app/services/contract_fixing_service.py`, `app/services/contract_fulfillment_service.py`, `app/services/contract_settlement_service.py`, `app/services/docflow_service.py`, `app/services/docflow_source_proposals.py`, `app/services/kontrakt_disposition_service.py`, `app/services/preisfindung_service.py`, `app/workspace/agrar_chain.py` | — | `kontrakt/abrechnung`, `kontrakt/erfuellung`, `kontrakt/fixierung` |
| `domain_ops.kon_contract_fixing` | `app/api/v1/endpoints/kontrakt_vorgang.py`, `app/services/contract_fixing_service.py`, `app/services/contract_settlement_service.py` | `app/services/contract_fixing_service.py`, `app/services/contract_settlement_service.py` | `kontrakt/abrechnung`, `kontrakt/erfuellung`, `kontrakt/fixierung` |
| `domain_ops.kon_contract_line` | `app/domains/operations/models.py`, `app/finance/we_re.py`, `app/services/contract_engagement_service.py`, `app/services/contract_fixing_service.py`, `app/services/contract_fulfillment_service.py`, `app/services/docflow_source_proposals.py`, `app/services/kontrakt_disposition_service.py`, `app/services/preisfindung_service.py` | — | — |
| `domain_ops.kon_contract_movement` | `app/api/v1/endpoints/kontrakt_vorgang.py`, `app/domains/operations/models.py`, `app/services/contract_engagement_service.py`, `app/services/contract_fulfillment_service.py`, `app/services/contract_settlement_service.py`, `app/services/docflow_service.py`, `app/services/docflow_source_proposals.py` | `app/services/contract_settlement_service.py`, `app/services/docflow_service.py` | `kontrakt/abrechnung`, `kontrakt/erfuellung`, `kontrakt/fixierung` |
| `domain_ops.kon_contract_reminder` | `app/services/contract_engagement_service.py` | `app/services/contract_engagement_service.py` | — |
| `domain_ops.kon_number_range` | `app/domains/operations/models.py` | — | — |
| `domain_ops.matif_quote` | `app/services/contract_fixing_service.py` | `app/services/contract_fixing_service.py` | — |
| `domain_ops.mobile_event_queue` | `app/api/v1/endpoints/mobile_sync.py`, `app/services/mobile_sync_service.py` | `app/services/mobile_sync_service.py` | — |
| `domain_ops.mobile_event_queue_audit` | `app/services/mobile_sync_service.py` | `app/services/mobile_sync_service.py` | — |
| `domain_ops.ops_bankkonten` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/domains/operations/models.py`, `app/domains/operations/repository.py` | — | — |
| `domain_ops.ops_chargen` | `app/api/v1/endpoints/export_service.py`, `app/api/v1/endpoints/quality_lot_binding.py`, `app/core/chargen_kette.py`, `app/domains/operations/models.py`, `app/infrastructure/models/futtermittel_models.py`, `app/services/feed_production_chain_service.py` | `app/api/v1/endpoints/quality_lot_binding.py`, `app/services/inventory_compat_service.py` | `agrar/qualitaet/ausnahmen`, `agrar/qualitaet/laborwerte`, `agrar/silo-qualitaet` |
| `domain_ops.ops_chargen_audit` | `app/core/chargen_freigabe.py` | `app/core/chargen_freigabe.py` | — |
| `domain_ops.ops_compliance_items` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_dokument_versionen` | `app/core/database.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_dokumente` | `app/core/database.py`, `app/domains/operations/models.py`, `app/services/katalog/rechte.py` | — | — |
| `domain_ops.ops_enni_meldungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_fahrer` | `app/core/tour_aendern.py`, `app/domains/operations/models.py`, `app/domains/verladung/models.py` | — | — |
| `domain_ops.ops_fahrzeug_bussgeld` | `app/api/v1/endpoints/fuhrpark.py` | `app/api/v1/endpoints/fuhrpark.py` | — |
| `domain_ops.ops_fahrzeug_schaeden` | `app/api/v1/endpoints/fuhrpark.py` | `app/api/v1/endpoints/fuhrpark.py` | — |
| `domain_ops.ops_fahrzeug_status_historie` | `app/api/v1/endpoints/fuhrpark.py` | `app/api/v1/endpoints/fuhrpark.py` | — |
| `domain_ops.ops_fahrzeug_touren` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_fahrzeuge` | `app/core/tour_aendern.py`, `app/domains/operations/models.py`, `app/domains/verladung/models.py` | — | — |
| `domain_ops.ops_flow_spine_instance_documents` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_flow_spine_instance_events` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_flow_spine_instances` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_foerderantraege` | `app/api/v1/endpoints/foerderung.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_fuhrpark_ausgehende_dokumente` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_fuhrpark_rechnungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_fuhrpark_terminarten` | `app/api/v1/endpoints/fuhrpark.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_labor_auftraege` | `app/core/chargen_freigabe.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_labor_proben` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_pcn_meldungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_projekt_aufgaben` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_projekte` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_qs_checks` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_rahmenvertraege` | `app/core/database.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_saatgut_nachbau` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_tank_bestand` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_verladungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_versicherungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_vvvo_register` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_waagen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_wartung_anlagen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_wartungs_protokolle` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_wiegungen` | `app/domains/operations/models.py` | — | — |
| `domain_ops.ops_zapfungen` | `app/domains/operations/models.py` | `app/services/tank_adapter_service.py` | — |
| `domain_ops.ops_zertifikate` | `app/core/database.py`, `app/domains/operations/models.py` | — | — |
| `domain_ops.pos_position_override` | `app/domains/operations/models.py` | — | — |
| `domain_ops.pos_position_rule` | `app/domains/operations/models.py` | — | — |
| `domain_ops.pos_position_snapshot` | `app/domains/operations/models.py` | — | — |
| `domain_ops.price_hedges` | `app/domains/operations/models.py` | — | — |
| `domain_ops.pricing_sources` | `app/domains/operations/models.py` | — | — |
| `domain_ops.process_e2e_chains` | `app/domains/operations/models.py` | — | — |
| `domain_ops.production_operation_audit` | `app/api/v1/schemas/ops_worklist_bundle_schemas.py`, `app/services/production_control_service.py` | `app/services/production_control_service.py` | — |
| `domain_ops.production_operations` | `app/api/v1/endpoints/production_control.py`, `app/api/v1/schemas/ops_worklist_bundle_schemas.py`, `app/services/production_control_service.py` | `app/services/production_control_service.py` | — |
| `domain_ops.quality_lot_profiles` | `app/api/v1/endpoints/quality_lot_binding.py` | `app/api/v1/endpoints/quality_lot_binding.py` | `agrar/qualitaet/ausnahmen`, `agrar/qualitaet/laborwerte`, `agrar/silo-qualitaet` |
| `domain_ops.quality_release_decisions` | — | `app/api/v1/endpoints/quality_lot_binding.py` | `agrar/qualitaet/ausnahmen`, `agrar/qualitaet/laborwerte`, `agrar/silo-qualitaet` |
| `domain_ops.recent_documents` | `app/services/recent_documents_service.py` | `app/services/recent_documents_service.py` | — |
| `domain_ops.reklamationen` | `app/api/v1/endpoints/reklamation_api.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/domains/operations/models.py`, `app/services/complaint_list_read.py` | — | `qualitaet/reklamation` |
| `domain_ops.service_anfrage_rueckmeldungen` | `app/api/v1/endpoints/service_anfragen.py` | `app/api/v1/endpoints/service_anfragen.py` | — |
| `domain_ops.service_anfragen` | `app/api/v1/endpoints/service_anfragen.py` | `app/api/v1/endpoints/service_anfragen.py` | — |
| `domain_ops.strecke_speditionen_frachttarife` | `app/domains/operations/models.py` | — | — |
| `domain_ops.tank_adapter_audit` | — | `app/services/tank_adapter_service.py` | — |
| `domain_ops.tank_adapter_intake` | `app/api/v1/endpoints/tank_adapter.py`, `app/api/v1/schemas/ops_worklist_bundle_schemas.py`, `app/services/tank_adapter_service.py` | `app/services/tank_adapter_service.py` | — |
| `domain_ops.tank_delivery_note_outbox` | — | `app/services/tank_adapter_service.py` | — |
| `domain_ops.waage_import_entries` | `app/services/waage_import_service.py` | — | — |
| `domain_ops.wf_trigger_log` | `app/api/v1/endpoints/wf_trigger.py`, `app/services/scheduler_service.py` | `app/services/wf_trigger_service.py` | — |
| `domain_portal.customer_contracts` | `app/infrastructure/models/portal_models.py` | — | — |
| `domain_portal.customer_order_history` | `app/infrastructure/models/portal_models.py` | — | — |
| `domain_portal.customer_order_items` | `app/infrastructure/models/portal_models.py`, `app/services/ist_aggregation_service.py` | — | — |
| `domain_portal.customer_orders` | `app/core/sql_identifiers.py`, `app/infrastructure/models/portal_models.py`, `app/services/geo_pipeline.py`, `app/services/ist_aggregation_service.py` | — | — |
| `domain_portal.customer_pre_purchases` | `app/infrastructure/models/portal_models.py` | — | — |
| `domain_portal.empfehlungen` | `app/services/portal_intelligence_service.py` | `app/services/portal_intelligence_service.py` | — |
| `domain_portal.erklaerungsarten` | `app/services/kundenerklaerungen.py` | `app/services/kundenerklaerungen.py` | — |
| `domain_portal.kundenerklaerungen` | `app/services/kundenerklaerungen.py` | `app/services/kundenerklaerungen.py` | — |
| `domain_portal.kundenzugaenge` | `app/api/v1/endpoints/portal_kundenzugaenge.py`, `app/api/v1/endpoints/portal_lohndienst.py`, `app/auth/portal_kunde.py`, `app/services/portal_tenant_directory.py` | `app/api/v1/endpoints/portal_kundenzugaenge.py` | — |
| `domain_portal.lohndienst_auftraege` | `app/services/portal_lohndienst_service.py` | `app/services/portal_lohndienst_service.py` | — |
| `domain_portal.lohndienst_ereignisse` | `app/services/portal_lohndienst_service.py` | `app/services/portal_lohndienst_service.py` | — |
| `domain_portal.mandant_unterlagen` | `app/services/portal_unterlagen.py` | `app/services/portal_unterlagen.py` | — |
| `domain_pos.payment_methods` | `app/api/v1/endpoints/pos_payments.py` | — | — |
| `domain_pos.pos_ebelege` | `app/services/pos_ebeleg.py` | `app/services/pos_ebeleg.py` | — |
| `domain_pos.pos_gutschein_bewegungen` | `app/services/pos_gutschein.py` | `app/services/pos_gutschein.py` | — |
| `domain_pos.pos_gutscheine` | `app/api/v1/endpoints/admin_pos.py`, `app/services/pos_gutschein.py` | `app/services/pos_gutschein.py` | — |
| `domain_pos.pos_kassenbewegungen` | `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/pos_geldtransit.py`, `app/services/pos_kassentag.py` | `app/services/pos_kassentag.py` | — |
| `domain_pos.pos_klaerfaelle` | `app/services/pos_notbetrieb.py` | `app/services/pos_notbetrieb.py` | — |
| `domain_pos.pos_tagesabschluesse` | `app/api/v1/endpoints/pos_payments.py`, `app/services/finance_read_model_service.py`, `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/fiscalization/service.py`, `app/services/pos_geldtransit.py`, `app/services/pos_kassentag.py` | `app/services/pos_kassentag.py` | — |
| `domain_pos.pos_transit_abgleiche` | `app/services/pos_geldtransit.py` | `app/services/pos_geldtransit.py` | — |
| `domain_pos.pos_transit_storni` | `app/services/pos_geldtransit.py` | `app/services/pos_geldtransit.py` | — |
| `domain_pos.pos_tse_ausfaelle` | `app/services/fiscalization/service.py` | `app/services/fiscalization/service.py` | — |
| `domain_pos.promotions` | `app/api/v1/endpoints/pos_payments.py` | `app/api/v1/endpoints/pos_payments.py` | — |
| `domain_pricing.discount_rules` | `app/services/preisfindung_service.py` | — | — |
| `domain_pricing.price_list_items` | `app/api/v1/endpoints/price_lists.py`, `app/services/preisfindung_service.py`, `app/services/spiegel_preise.py` | `app/api/v1/endpoints/price_lists.py`, `app/services/spiegel_preise.py` | — |
| `domain_pricing.price_lists` | `app/api/v1/endpoints/price_lists.py`, `app/services/preisfindung_service.py`, `app/services/spiegel_preise.py` | `app/api/v1/endpoints/price_lists.py`, `app/services/spiegel_preise.py` | — |
| `domain_pricing.staffelrabatt_artikel` | `app/api/v1/endpoints/pricing.py`, `app/services/preisfindung_service.py` | — | — |
| `domain_pricing.staffelrabatte` | `app/api/v1/endpoints/pricing.py`, `app/services/preisfindung_service.py` | `app/api/v1/endpoints/pricing.py` | — |
| `domain_procurement.proc_bestellung_status_log` | — | `app/services/proc_bestellung_lifecycle_service.py` | — |
| `domain_procurement.proc_purchase_orders` | `app/api/v1/endpoints/procurement_match.py`, `app/services/proc_bestellung_lifecycle_service.py`, `app/services/proc_wareneingang_service.py` | `app/services/proc_bestellung_lifecycle_service.py`, `app/services/proc_wareneingang_service.py` | — |
| `domain_procurement.proc_rechnungspruefungen` | `app/api/v1/schemas/procurement_match_schemas.py`, `app/services/proc_rechnungspruefung_service.py` | `app/services/proc_rechnungspruefung_service.py` | — |
| `domain_procurement.proc_wareneingaenge` | `app/api/v1/schemas/procurement_match_schemas.py`, `app/services/proc_wareneingang_service.py` | `app/services/proc_wareneingang_service.py` | — |
| `domain_procurement.procurement_match_results` | `app/api/v1/endpoints/einkauf_kpis.py`, `app/api/v1/endpoints/procurement_match.py`, `app/api/v1/schemas/procurement_match_schemas.py` | `app/api/v1/endpoints/procurement_match.py` | — |
| `domain_reporting.l3_bonus_run_lines` | `app/services/l3_report_catalog_service.py` | `app/services/l3_report_catalog_service.py` | — |
| `domain_reporting.l3_bonus_runs` | `app/services/l3_report_catalog_service.py` | `app/services/l3_report_catalog_service.py` | — |
| `domain_reporting.l3_report_audit` | — | `app/services/l3_report_catalog_service.py` | — |
| `domain_reporting.l3_report_facts` | `app/services/l3_report_catalog_service.py` | `app/services/l3_report_catalog_service.py` | — |
| `domain_reporting.query_center_audit` | — | `app/services/query_center_service.py` | — |
| `domain_reporting.query_definitions` | `app/services/query_center_service.py` | `app/services/query_center_service.py` | — |
| `domain_sales.blanket_order_releases` | `app/api/v1/endpoints/sales_blanket_orders.py` | `app/api/v1/endpoints/sales_blanket_orders.py` | — |
| `domain_sales.blanket_orders` | `app/api/v1/endpoints/sales_blanket_orders.py` | `app/api/v1/endpoints/sales_blanket_orders.py` | — |
| `domain_sales.sales_preisabweichungen` | `app/services/sales_preisabweichung_service.py` | `app/services/sales_preisabweichung_service.py` | — |
| `domain_sales.sales_returns` | `app/api/v1/endpoints/sales_credit_notes.py` | `app/api/v1/endpoints/sales_credit_notes.py` | — |
| `domain_shared.admin_connector_configs` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_connector_events` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_device_mappings` | `app/api/v1/endpoints/admin_devices.py` | `app/api/v1/endpoints/admin_devices.py` | — |
| `domain_shared.admin_devices` | `app/api/v1/endpoints/admin_devices.py` | `app/api/v1/endpoints/admin_devices.py` | — |
| `domain_shared.admin_mobile_devices` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_output_profiles` | `app/api/v1/endpoints/admin_devices.py` | `app/api/v1/endpoints/admin_devices.py` | — |
| `domain_shared.admin_output_template_versions` | `app/api/v1/endpoints/admin_devices.py` | `app/api/v1/endpoints/admin_devices.py` | — |
| `domain_shared.admin_output_templates` | `app/api/v1/endpoints/admin_devices.py` | `app/api/v1/endpoints/admin_devices.py` | — |
| `domain_shared.admin_report_permissions` | `app/api/v1/endpoints/admin_reporting.py`, `app/api/v1/endpoints/admin_reporting_kommandos.py` | `app/api/v1/endpoints/admin_reporting.py`, `app/api/v1/endpoints/admin_reporting_kommandos.py` | `admin/berechtigungen-matrix` |
| `domain_shared.admin_routing_rules` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_scan_profiles` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_station_devices` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.admin_stations` | `app/api/v1/endpoints/admin_mobile.py` | `app/api/v1/endpoints/admin_mobile.py` | — |
| `domain_shared.agent_autonomy_decisions` | `app/api/v1/endpoints/agent_autonomie.py`, `app/services/agent_autonomie.py` | `app/services/agent_autonomie.py` | — |
| `domain_shared.agent_delegations` | `app/api/v1/endpoints/agent_autonomie.py`, `app/services/agent_autonomie.py` | `app/services/agent_autonomie.py` | — |
| `domain_shared.agent_policy_approvals` | `app/services/agent_autonomie.py` | `app/services/agent_autonomie.py` | — |
| `domain_shared.agent_quality_events` | `app/services/agent_autonomie.py` | `app/services/agent_autonomie.py` | — |
| `domain_shared.agent_workflow_zwischenstaende` | `app/agents/workflows/zwischenstand.py` | `app/agents/workflows/zwischenstand.py` | — |
| `domain_shared.agrar_sorten` | `app/api/v1/endpoints/agrar_varieties.py`, `app/infrastructure/models/futtermittel_models.py`, `app/services/artikel_vorlagen.py`, `app/services/katalog/sorten.py`, `app/services/saatgut_aufzeichnungen.py`, `app/services/saatgut_lizenzabrechnung.py` | `app/services/katalog/sorten.py` | — |
| `domain_shared.amendment_templates` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_shared.api_keys` | `app/services/admin_core_service.py` | `app/services/admin_core_service.py` | — |
| `domain_shared.artikel_bestandteile_def` | `app/api/v1/endpoints/artikel_bestandteile.py` | `app/api/v1/endpoints/artikel_bestandteile.py` | — |
| `domain_shared.artikel_bestandteile_zuordnung` | `app/api/v1/endpoints/artikel_bestandteile.py` | `app/api/v1/endpoints/artikel_bestandteile.py` | — |
| `domain_shared.artikel_folgeartikel` | `app/api/v1/endpoints/artikel_stamm_ext.py` | `app/api/v1/endpoints/artikel_stamm_ext.py` | — |
| `domain_shared.artikel_gebindefaktoren` | `app/api/v1/endpoints/artikel_mengeneinheiten.py`, `app/services/gebinde_aufloesung.py`, `app/services/saatgutberatung.py` | `app/services/gebinde_aufloesung.py` | — |
| `domain_shared.artikel_inventurgruppen` | `app/api/v1/endpoints/artikel_stamm_ext.py` | `app/api/v1/endpoints/artikel_stamm_ext.py` | — |
| `domain_shared.artikel_mengeneinheiten` | `app/api/v1/endpoints/artikel_mengeneinheiten.py`, `app/services/articles_service.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_positionsauswahl.py`, `app/services/gebinde_aufloesung.py`, `app/services/mengeneinheiten_grund.py`, `app/services/preisbezug_position.py`, `app/services/saatgutberatung.py`, `app/services/spiegel_uebernahme.py` | `app/api/v1/endpoints/artikel_mengeneinheiten.py`, `app/services/mengeneinheiten_grund.py` | — |
| `domain_shared.artikel_mengeneinheitengruppen` | `app/api/v1/endpoints/artikel_mengeneinheiten.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/endpoints/warengruppen.py`, `app/infrastructure/models/__init__.py`, `app/services/articles_service.py`, `app/services/branchenprofil_warengruppen.py`, `app/services/preisbezug_position.py`, `app/services/saatgut_position.py` | `app/api/v1/endpoints/artikel_mengeneinheiten.py`, `app/services/branchenprofil_warengruppen.py` | `artikel/kategorien` |
| `domain_shared.artikel_sperren` | `app/services/compliance_artikel_sperre.py` | `app/services/compliance_artikel_sperre.py` | — |
| `domain_shared.artikel_stoffstrom` | `app/api/v1/endpoints/artikel_stoffstrom.py` | `app/api/v1/endpoints/artikel_stoffstrom.py` | `stammdaten/artikel-stoffstrom` |
| `domain_shared.audit_evidence` | `app/api/v1/endpoints/audit_evidence.py` | `app/api/v1/endpoints/audit_evidence.py` | — |
| `domain_shared.audit_logs` | `app/api/v1/endpoints/auto_matching.py`, `app/api/v1/endpoints/compliance_dsgvo.py`, `app/api/v1/endpoints/gobd_archiv.py`, `app/api/v1/endpoints/mask_frontend_bridges.py`, `app/api/v1/endpoints/neuro_verification.py`, `app/core/fibu_audit.py`, `app/finance/gobd.py`, `app/infrastructure/models/__init__.py`, `app/security/dashboard.py`, `app/services/audit_hardening.py`, `app/services/finance_freigabe.py`, `app/services/open_item_read_source.py` | `app/api/v1/endpoints/payment_matching.py`, `app/finance/gobd.py`, `app/services/audit_hardening.py`, `app/services/consent_engine.py`, `app/services/neuro_verification_engine.py` | — |
| `domain_shared.beleg_vordrucke` | `app/api/v1/endpoints/beleg_vordrucke.py` | `app/api/v1/endpoints/beleg_vordrucke.py` | `admin/vordruck-editor` |
| `domain_shared.betriebsstaetten` | `app/api/v1/endpoints/betriebsstaetten.py` | `app/api/v1/endpoints/betriebsstaetten.py` | `betrieb/standorte`, `stammdaten/betriebsstaetten` |
| `domain_shared.blockchain_anchors` | `app/models/blockchain_anchors.py` | — | — |
| `domain_shared.branches` | `app/api/v1/endpoints/branches.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/einkauf_models.py`, `app/infrastructure/models/l3c_models.py`, `app/services/beleg_kopfauswahl.py`, `app/services/customer_reference.py` | `app/api/v1/endpoints/branches.py`, `app/services/beleg_kopfauswahl.py` | `admin/branches/detail` |
| `domain_shared.calendar_ics_tokens` | `app/services/calendar_projection_service.py` | `app/services/calendar_projection_service.py` | — |
| `domain_shared.calendar_items` | `app/services/calendar_projection_service.py` | `app/services/calendar_projection_service.py` | — |
| `domain_shared.calendar_team_memberships` | `app/services/calendar_projection_service.py` | — | — |
| `domain_shared.channel_process_threads` | `app/models/channel_threads.py`, `app/services/whatsapp_notify_service.py` | `app/services/whatsapp_notify_service.py` | — |
| `domain_shared.channel_thread_audit_items` | `app/models/channel_threads.py` | `app/services/whatsapp_notify_service.py` | — |
| `domain_shared.connectors` | `app/api/v1/endpoints/config_service.py` | `app/api/v1/endpoints/config_service.py` | — |
| `domain_shared.contract_amendments` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_shared.crm_vertreter` | `app/api/v1/endpoints/vertreterstamm.py`, `app/services/beleg_kopfauswahl.py`, `app/services/customer_master_profile_service.py`, `app/services/docflow_create_command.py`, `app/services/docflow_creation_context.py` | `app/api/v1/endpoints/vertreterstamm.py` | `crm/vertreter` |
| `domain_shared.crm_vertretergruppen` | `app/api/v1/endpoints/vertreterstamm.py` | `app/api/v1/endpoints/vertreterstamm.py` | `crm/vertreter` |
| `domain_shared.dauerauftraege` | `app/api/v1/endpoints/dauerauftraege.py` | `app/api/v1/endpoints/dauerauftraege.py` | `verkauf/dauerauftraege` |
| `domain_shared.dauerauftrag_ausfuehrungen` | `app/api/v1/endpoints/dauerauftraege.py` | `app/api/v1/endpoints/dauerauftraege.py` | `verkauf/dauerauftraege` |
| `domain_shared.dauerauftrag_positionen` | `app/api/v1/endpoints/dauerauftraege.py` | `app/api/v1/endpoints/dauerauftraege.py` | `verkauf/dauerauftraege` |
| `domain_shared.dienst_ankuendigung_empfaenger` | `app/services/dienst_ankuendigung_versand.py` | `app/services/dienst_ankuendigung_versand.py` | — |
| `domain_shared.dienst_ankuendigung_kenntnisnahmen` | `app/services/dienst_ankuendigung_versand.py`, `app/services/dienst_ankuendigungen.py` | `app/services/dienst_ankuendigungen.py` | — |
| `domain_shared.dienst_ankuendigung_versand` | `app/services/dienst_ankuendigung_versand.py` | `app/services/dienst_ankuendigung_versand.py` | — |
| `domain_shared.dienst_ankuendigungen` | `app/services/dienst_ankuendigung_versand.py`, `app/services/dienst_ankuendigungen.py` | `app/services/dienst_ankuendigungen.py` | — |
| `domain_shared.direct_debit_items` | `app/api/v1/endpoints/direct_debits.py`, `app/api/v1/endpoints/finance_followup.py`, `app/api/v1/endpoints/mask_frontend_bridges.py` | `app/api/v1/endpoints/direct_debits.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/mask_frontend_bridges.py` | — |
| `domain_shared.dispatchers` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_shared.dms_inbox` | `app/documents/dms_inbox_model.py`, `app/documents/inbox_service.py`, `app/routers/dms_webhook_router.py` | — | — |
| `domain_shared.entity_notes` | `app/api/v1/endpoints/collab_notes.py`, `app/infrastructure/models/l3c_models.py` | `app/api/v1/endpoints/collab_notes.py` | — |
| `domain_shared.erloeskennziffern` | `app/api/v1/endpoints/erloeskennziffern.py` | `app/api/v1/endpoints/erloeskennziffern.py` | — |
| `domain_shared.erloeskontenzuordnung` | `app/api/v1/endpoints/erloeskennziffern.py` | `app/api/v1/endpoints/erloeskennziffern.py` | — |
| `domain_shared.farmers` | `app/infrastructure/models/agribusiness_models.py` | — | — |
| `domain_shared.feeding_feed_analysis_findings` | `app/services/feeding_feed_analysis_service.py` | `app/services/feeding_feed_analysis_service.py` | — |
| `domain_shared.feeding_feed_analysis_revisions` | `app/services/feeding_feed_analysis_service.py` | `app/services/feeding_feed_analysis_service.py` | — |
| `domain_shared.feeding_feed_analysis_values` | `app/services/feeding_feed_analysis_service.py` | `app/services/feeding_feed_analysis_service.py` | — |
| `domain_shared.fibu_geschaeftsjahre` | `app/api/v1/endpoints/fibu_geschaeftsjahre.py`, `app/finance/geschaeftsjahr.py` | `app/api/v1/endpoints/fibu_geschaeftsjahre.py` | — |
| `domain_shared.fibu_perioden` | `app/api/v1/endpoints/fibu_geschaeftsjahre.py` | `app/api/v1/endpoints/fibu_geschaeftsjahre.py` | — |
| `domain_shared.fibu_zahlungsmeldungen` | `app/api/v1/endpoints/fibu_zahlungsmeldungen.py` | `app/api/v1/endpoints/fibu_zahlungsmeldungen.py` | `fibu/zahlungsmeldungen` |
| `domain_shared.finance_followup_exports` | `app/api/v1/endpoints/finance_followup.py` | `app/api/v1/endpoints/finance_followup.py` | — |
| `domain_shared.forderungsgruppen` | `app/api/v1/endpoints/forderungsgruppen.py` | `app/api/v1/endpoints/forderungsgruppen.py` | — |
| `domain_shared.funktionale_gruppen` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/infrastructure/models/__init__.py`, `app/services/funktionale_gruppen.py` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/services/funktionale_gruppen.py` | — |
| `domain_shared.futtermittel_einzelfutter` | `app/api/v1/endpoints/agrar_stammdaten_kommandos.py`, `app/infrastructure/models/futtermittel_models.py`, `app/services/feed_inventory_link_service.py`, `app/services/feeding_actual_measure_service.py`, `app/services/feeding_actual_service.py`, `app/services/feeding_assist_service.py`, `app/services/feeding_feed_analysis_service.py`, `app/services/feeding_feed_catalog_service.py`, `app/services/feeding_supply_service.py`, `app/services/rations_readiness_service.py` | `app/services/feed_inventory_link_service.py`, `app/services/feeding_feed_catalog_service.py` | — |
| `domain_shared.futtermittel_haccp_plaene` | `app/api/v1/endpoints/futtermittel_qs.py`, `app/api/v1/schemas/futtermittel_qs_schemas.py` | `app/api/v1/endpoints/futtermittel_qs.py` | — |
| `domain_shared.futtermittel_mischfutter` | `app/api/v1/endpoints/agrar_stammdaten_kommandos.py`, `app/api/v1/endpoints/compat.py`, `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/infrastructure/models/futtermittel_models.py` | `app/api/v1/endpoints/agrar_stammdaten_kommandos.py` | — |
| `domain_shared.futtermittel_produktionsauftraege` | `app/domains/operations/repository.py`, `app/infrastructure/models/futtermittel_models.py`, `app/services/production_control_service.py` | `app/api/v1/endpoints/produktion_rezepturgruppen.py` | — |
| `domain_shared.futtermittel_qs_pruefpunkte` | `app/api/v1/endpoints/futtermittel_qs.py`, `app/api/v1/schemas/futtermittel_qs_schemas.py` | `app/api/v1/endpoints/futtermittel_qs.py` | — |
| `domain_shared.futtermittel_rezept_komponenten` | `app/infrastructure/models/futtermittel_models.py` | — | — |
| `domain_shared.futtermittel_rezepte` | `app/core/screen_definitions_domain_batch15.py`, `app/infrastructure/models/futtermittel_models.py` | — | — |
| `domain_shared.futtermittel_rezepturgruppen` | `app/api/v1/endpoints/produktion_rezepturgruppen.py` | `app/api/v1/endpoints/produktion_rezepturgruppen.py` | — |
| `domain_shared.futtermittel_schnellerfassung` | `app/api/v1/endpoints/produktion_rezepturgruppen.py` | `app/api/v1/endpoints/produktion_rezepturgruppen.py` | — |
| `domain_shared.futtermittel_vlog_meldungen` | `app/api/v1/endpoints/futtermittel_qs.py`, `app/api/v1/schemas/futtermittel_qs_schemas.py` | `app/api/v1/endpoints/futtermittel_qs.py` | — |
| `domain_shared.geno_ergebnisverwendung_protokoll` | `app/services/genossenschaft_ergebnisverwendung_service.py` | — | — |
| `domain_shared.geno_ergebnisverwendungen` | `app/services/genossenschaft_ergebnisverwendung_service.py` | — | — |
| `domain_shared.geno_guthabenbewegungen` | `app/services/genossenschaft_nebenbuch_service.py` | — | — |
| `domain_shared.geno_kontenrollen` | `app/services/genossenschaft_satzung_service.py` | — | — |
| `domain_shared.geno_mitgliederabrechnungen` | `app/services/genossenschaft_mitgliederabrechnung_service.py` | — | — |
| `domain_shared.geno_satzungsprofile` | `app/services/genossenschaft_satzung_service.py` | — | — |
| `domain_shared.geno_steuerprofile` | `app/services/genossenschaft_mitgliederabrechnung_service.py` | — | — |
| `domain_shared.genossenschaft_anteilsbewegungen` | `app/services/genossenschaft_service.py` | — | — |
| `domain_shared.genossenschaft_mitglieder` | `app/services/genossenschaft_rueckverguetung_service.py`, `app/services/genossenschaft_service.py` | — | — |
| `domain_shared.grundfutter_analysen` | `app/infrastructure/models/futtermittel_models.py`, `app/services/feeding_feed_analysis_service.py`, `app/services/rations_readiness_service.py` | `app/services/feeding_feed_analysis_service.py` | — |
| `domain_shared.hauptwarengruppen` | `app/api/v1/endpoints/warengruppen.py`, `app/services/branchenprofil_warengruppen.py` | `app/api/v1/endpoints/warengruppen.py`, `app/services/branchenprofil_warengruppen.py` | `artikel/kategorien` |
| `domain_shared.hausbankenstamm` | `app/api/v1/endpoints/hausbankenstamm.py` | `app/api/v1/endpoints/hausbankenstamm.py` | `stammdaten/hausbank`, `stammdaten/hausbanken` |
| `domain_shared.individualpreise` | `app/api/v1/endpoints/individualpreise.py` | `app/api/v1/endpoints/individualpreise.py` | `preise/individualpreise` |
| `domain_shared.individuelle_artikelnummern` | `app/api/v1/endpoints/individuelle_artikelnummern.py` | `app/api/v1/endpoints/individuelle_artikelnummern.py` | `stammdaten/individuelle-artikelnummer`, `stammdaten/individuelle-artikelnummern` |
| `domain_shared.internal_messages` | `app/infrastructure/models/l3c_models.py` | `app/api/v1/endpoints/collab_notes.py` | — |
| `domain_shared.inventur_piv_abschluesse` | `app/api/v1/endpoints/inventur_piv.py` | `app/api/v1/endpoints/inventur_piv.py` | `lager/permanente-inventur` |
| `domain_shared.inventur_piv_positionen` | `app/api/v1/endpoints/inventur_piv.py` | `app/api/v1/endpoints/inventur_piv.py` | `lager/permanente-inventur` |
| `domain_shared.job_artifacts` | `app/api/v1/endpoints/job_runner.py` | — | — |
| `domain_shared.jobs` | `app/api/v1/endpoints/job_runner.py` | `app/api/v1/endpoints/job_runner.py` | — |
| `domain_shared.katalog_dateiquellen` | `app/services/katalog/dateiquellen.py`, `app/services/katalog/lieferantenpreise.py` | `app/services/katalog/dateiquellen.py` | — |
| `domain_shared.katalog_eintraege` | `app/services/katalog/abgleich.py`, `app/services/katalog/import_lauf.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/katalog/sorten.py`, `app/services/psm_fristen.py` | `app/services/katalog/import_lauf.py` | — |
| `domain_shared.katalog_importlaeufe` | `app/services/katalog/abgleich.py`, `app/services/katalog/dateiquellen.py`, `app/services/katalog/import_lauf.py`, `app/services/katalog/lieferantenpreise.py`, `app/services/katalog/rechte.py` | `app/services/katalog/import_lauf.py` | — |
| `domain_shared.katalog_quellen` | `app/services/katalog/abgleich.py`, `app/services/katalog/dateiquellen.py`, `app/services/katalog/rechte.py`, `app/services/katalog/register.py` | `app/services/katalog/rechte.py` | — |
| `domain_shared.katalog_quellen_freigaben` | `app/services/katalog/register.py` | `app/services/katalog/register.py` | — |
| `domain_shared.katalog_rechteanfragen` | `app/services/katalog/rechte.py` | `app/services/katalog/rechte.py` | — |
| `domain_shared.knowledge_improvement_proposals` | `app/models/knowledge.py` | — | — |
| `domain_shared.knowledge_objects` | `app/models/knowledge.py` | — | — |
| `domain_shared.knowledge_versions` | `app/models/knowledge.py` | — | — |
| `domain_shared.kontrakt_mengenzeitraeume` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `agrar/kontrakt-detail`, `agrar/kontrakte`, `agrar/kontrakte/formular`, `agrar/vertraege/formular`, `disposition/kontrakt-abruf` |
| `domain_shared.kontrakt_zinsabrechnungen` | `app/api/v1/endpoints/zinsabrechnung.py` | `app/api/v1/endpoints/zinsabrechnung.py` | — |
| `domain_shared.kontrakt_zuabschlaege` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `agrar/kontrakt-detail`, `agrar/kontrakte`, `agrar/kontrakte/formular`, `agrar/vertraege/formular`, `disposition/kontrakt-abruf` |
| `domain_shared.kontrakt_zuabschlagsgruppen` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `app/api/v1/endpoints/kontrakt_mengenzeitraum.py` | `agrar/kontrakt-detail`, `agrar/kontrakte`, `agrar/kontrakte/formular`, `agrar/vertraege/formular`, `disposition/kontrakt-abruf` |
| `domain_shared.kunden_bankverbindungen` | `app/api/v1/endpoints/kundenbanken.py` | `app/api/v1/endpoints/kundenbanken.py` | — |
| `domain_shared.leergutarten` | `app/api/v1/endpoints/fibu_stammdaten.py` | `app/api/v1/endpoints/fibu_stammdaten.py` | — |
| `domain_shared.lieferavise` | `app/api/v1/endpoints/versandprofile.py` | `app/api/v1/endpoints/versandprofile.py` | — |
| `domain_shared.loeschauftraege` | `app/services/loeschlauf.py` | `app/services/loeschlauf.py` | — |
| `domain_shared.logistik_frachttabellen` | `app/api/v1/endpoints/logistik_frachttabellen.py`, `app/services/mcp_execution_service.py` | `app/api/v1/endpoints/logistik_frachttabellen.py` | — |
| `domain_shared.logistik_frachttabellen_positionen` | `app/api/v1/endpoints/logistik_frachttabellen.py` | `app/api/v1/endpoints/logistik_frachttabellen.py` | — |
| `domain_shared.logistik_frachttabellen_zuordnung` | `app/api/v1/endpoints/logistik_frachttabellen.py` | `app/api/v1/endpoints/logistik_frachttabellen.py` | — |
| `domain_shared.mailkonten` | `app/core/screen_definitions_capture.py`, `app/services/mailkonto_service.py` | `app/services/mailkonto_service.py` | — |
| `domain_shared.mandantenantraege` | `app/services/mandantenantrag.py` | `app/services/mandantenantrag.py` | — |
| `domain_shared.master_data_entries` | `app/infrastructure/models/l3c_models.py` | — | — |
| `domain_shared.neuro_step_audit_trace` | `app/api/v1/endpoints/neuro_audit.py`, `app/services/action_execution_mutations.py` | `app/services/action_execution_mutations.py`, `app/services/neuro_tool_broker.py` | — |
| `domain_shared.neuroassist_confidence_ledger` | `app/infrastructure/models/neuro_state_models.py` | — | — |
| `domain_shared.neuroassist_state_edges` | `app/infrastructure/models/neuro_state_models.py` | — | — |
| `domain_shared.neuroassist_state_nodes` | `app/infrastructure/models/neuro_state_models.py` | — | — |
| `domain_shared.neuroassist_state_transitions` | `app/infrastructure/models/neuro_state_models.py` | — | — |
| `domain_shared.number_ranges` | `app/infrastructure/models/__init__.py`, `app/services/business_partner_service.py` | `app/services/business_partner_service.py` | — |
| `domain_shared.oberwarengruppen` | `app/api/v1/endpoints/warengruppen.py`, `app/services/branchenprofil_warengruppen.py` | `app/api/v1/endpoints/warengruppen.py`, `app/services/branchenprofil_warengruppen.py` | `artikel/kategorien` |
| `domain_shared.op_auszifferungen` | `app/api/v1/endpoints/op_skonto_auszifferung.py`, `app/finance/aufrechnung.py`, `app/services/finance_clearing_service.py` | `app/finance/aufrechnung.py`, `app/services/finance_clearing_service.py` | `fibu/op-skonto-auszifferung` |
| `domain_shared.open_items` | `app/agents/workflows/skonto_optimizer.py`, `app/api/v1/endpoints/crm_kim.py`, `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/finance_followup.py`, `app/api/v1/endpoints/liquidity.py` | — | — |
| `domain_shared.partiegruppen` | `app/api/v1/endpoints/partiestamm.py` | `app/api/v1/endpoints/partiestamm.py` | — |
| `domain_shared.partiestamm` | `app/api/v1/endpoints/partiestamm.py` | `app/api/v1/endpoints/partiestamm.py` | — |
| `domain_shared.periodische_buchungen` | `app/api/v1/endpoints/periodische_buchungen.py`, `app/services/calendar_projection_service.py`, `app/services/periodische_buchungen.py` | `app/api/v1/endpoints/periodische_buchungen.py`, `app/services/periodische_buchungen.py` | — |
| `domain_shared.policy_rules` | `app/infrastructure/models/__init__.py` | — | — |
| `domain_shared.portal_interessenten` | `app/services/portal_interessent_service.py` | `app/services/portal_interessent_service.py` | — |
| `domain_shared.portal_preise` | `app/services/portal_preisspiegel_service.py` | `app/services/portal_preisspiegel_service.py` | — |
| `domain_shared.preis_rabattgruppen` | `app/api/v1/endpoints/preis_rabattgruppen.py` | `app/api/v1/endpoints/preis_rabattgruppen.py` | — |
| `domain_shared.preis_rabattklassen` | `app/api/v1/endpoints/preis_rabattgruppen.py` | `app/api/v1/endpoints/preis_rabattgruppen.py` | — |
| `domain_shared.preis_rabattsaetze` | `app/api/v1/endpoints/preis_rabattgruppen.py` | `app/api/v1/endpoints/preis_rabattgruppen.py` | — |
| `domain_shared.process_projection_cursors` | `app/services/finance_read_model_service.py` | `app/core/projection_cursor_service.py`, `app/services/finance_read_model_service.py` | — |
| `domain_shared.process_projection_registry` | `app/services/finance_read_model_service.py` | `app/services/finance_read_model_service.py` | — |
| `domain_shared.process_projection_snapshots` | `app/services/finance_read_model_service.py` | `app/services/finance_read_model_service.py` | — |
| `domain_shared.psm_fristen` | `app/services/katalog/provider_bvl_psm.py`, `app/services/psm_fristen.py` | `app/services/psm_fristen.py` | — |
| `domain_shared.rations_zugang` | `app/infrastructure/models/futtermittel_models.py` | — | — |
| `domain_shared.reporting_units` | `app/api/v1/endpoints/config_service.py` | `app/api/v1/endpoints/config_service.py` | — |
| `domain_shared.rohware_abrechnungsschemata` | `app/api/v1/endpoints/rohware_schema.py`, `app/api/v1/endpoints/rohwarengruppen.py`, `app/services/rohware_schema_service.py` | `app/api/v1/endpoints/rohware_schema.py`, `app/services/rohware_schema_service.py` | `agrar/rohwarengruppen` |
| `domain_shared.rohware_massebilanz_bewegungen` | `app/api/v1/endpoints/massebilanz.py` | `app/api/v1/endpoints/massebilanz.py` | `lager/massebilanz` |
| `domain_shared.rohware_massebilanzen` | `app/api/v1/endpoints/massebilanz.py` | `app/api/v1/endpoints/massebilanz.py` | `lager/massebilanz` |
| `domain_shared.rohware_qualitaeten` | `app/api/v1/endpoints/rohwarengruppen.py` | `app/api/v1/endpoints/rohwarengruppen.py` | `agrar/rohwarengruppen` |
| `domain_shared.rohware_schema_lines` | `app/api/v1/endpoints/rohware_schema.py`, `app/services/rohware_schema_service.py` | `app/api/v1/endpoints/rohware_schema.py` | — |
| `domain_shared.rohware_za_staffel_zeilen` | `app/api/v1/endpoints/rohwarengruppen.py` | `app/api/v1/endpoints/rohwarengruppen.py` | `agrar/rohwarengruppen` |
| `domain_shared.rohware_za_staffeln` | `app/api/v1/endpoints/rohwarengruppen.py` | `app/api/v1/endpoints/rohwarengruppen.py` | `agrar/rohwarengruppen` |
| `domain_shared.rohwarengruppen` | `app/api/v1/endpoints/rohware_schema.py`, `app/api/v1/endpoints/rohwarengruppen.py`, `app/services/rohware_schema_service.py` | `app/api/v1/endpoints/rohwarengruppen.py` | `agrar/rohwarengruppen` |
| `domain_shared.saatzucht_vermehrungsvertraege` | `app/api/v1/endpoints/vermehrungsvertrag.py` | `app/api/v1/endpoints/vermehrungsvertrag.py` | `agrar/saatgut/vermehrung`, `agrar/sorten-vermehrung`, `agrar/vermehrungsvertraege` |
| `domain_shared.schedules` | `app/api/v1/endpoints/config_service.py` | `app/api/v1/endpoints/config_service.py` | — |
| `domain_shared.screen_definition_drafts` | `app/infrastructure/models/studio_models.py`, `app/services/studio_draft_store.py` | `app/services/studio_draft_store.py` | — |
| `domain_shared.screen_definition_history` | `app/infrastructure/models/studio_models.py` | — | — |
| `domain_shared.sepa_mandates` | `app/api/v1/endpoints/finance_actions.py`, `app/api/v1/endpoints/finance_followup.py` | — | — |
| `domain_shared.stuecklisten` | `app/api/v1/endpoints/stuecklisten.py` | `app/api/v1/endpoints/stuecklisten.py` | `artikel/stuecklisten` |
| `domain_shared.stuecklisten_positionen` | `app/api/v1/endpoints/stuecklisten.py` | `app/api/v1/endpoints/stuecklisten.py` | `artikel/stuecklisten` |
| `domain_shared.system_properties` | `app/core/produktivmarke.py`, `app/finance/steuerschluessel.py`, `app/infrastructure/models/l3c_models.py`, `app/services/branchenprofil_warengruppen.py`, `app/services/finance_freigabe.py`, `app/services/freigabe_engine.py` | `app/finance/steuerschluessel.py`, `app/services/branchenprofil_warengruppen.py`, `app/services/studio_process_simulation.py` | — |
| `domain_shared.tenants` | `app/api/v1/endpoints/admin_monitoring.py`, `app/api/v1/endpoints/admin_suite.py`, `app/api/v1/endpoints/agrar_wetter.py`, `app/api/v1/endpoints/health.py`, `app/api/v1/endpoints/mandant_firmenangaben.py`, `app/api/v1/endpoints/vat_return_export.py`, `app/core/geheimnis.py`, `app/core/policy_overrides.py`, `app/core/process_config.py`, `app/core/tenant_registry.py`, `app/core/workflow_template_marketplace.py`, `app/domains/crm/models.py`, `app/domains/inventory/api/charge_lineage.py`, `app/domains/inventory/api/stock_movements.py`, `app/finance/gobd.py`, `app/finance/kontenplan_vorlage.py`, `app/finance/steuerfindung/ust_id_pruefung.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/agrar_models.py`, `app/infrastructure/models/journal.py`, `app/infrastructure/models/l3c_models.py`, `app/infrastructure/models/studio_models.py`, `app/models/blockchain_anchors.py`, `app/models/channel_threads.py`, `app/models/knowledge.py`, `app/seeds/inventory_seed.py`, `app/services/admin_core_service.py`, `app/services/beleg_erechnung.py`, `app/services/beleg_kopfauswahl.py`, `app/services/connector_config.py`, `app/services/dienst_ankuendigung_versand.py`, `app/services/finance_read_model_service.py`, `app/services/fiscalization/dsfinvk_quelle.py`, `app/services/fiscalization/meldung.py`, `app/services/futtermittel_etikett.py`, `app/services/llm_gateway.py`, `app/services/mandantenantrag.py`, `app/services/nawaro_ernte.py`, `app/services/portal_tenant_directory.py`, `app/services/pos_verkauf.py`, `app/services/studio_entity_commands.py`, `app/services/studio_entity_simulation.py`, `app/services/studio_migration.py`, `app/services/studio_process_simulation.py`, `app/services/waehrungskurse.py`, `app/workers/mail_poll_worker.py` | `app/api/v1/endpoints/admin_monitoring.py`, `app/api/v1/endpoints/admin_suite.py`, `app/api/v1/endpoints/mandant_firmenangaben.py`, `app/api/v1/endpoints/waehrung.py`, `app/core/workflow_template_marketplace.py`, `app/seeds/inventory_seed.py`, `app/services/admin_core_service.py`, `app/services/connector_config.py` | — |
| `domain_shared.user_screen_overlays` | `app/api/v1/endpoints/ux_overlays.py` | `app/api/v1/endpoints/ux_overlays.py` | — |
| `domain_shared.users` | `app/api/v1/endpoints/collab_notes.py`, `app/api/v1/endpoints/export_service.py`, `app/api/v1/endpoints/personal.py`, `app/core/akteur.py`, `app/infrastructure/models/__init__.py`, `app/infrastructure/models/journal.py`, `app/infrastructure/models/l3c_models.py`, `app/services/admin_core_service.py`, `app/services/einkauf_compat_service.py`, `app/services/finance_transaction_service.py`, `app/services/personal_service.py` | `app/services/admin_core_service.py`, `app/services/personal_service.py` | — |
| `domain_shared.versandprofile` | `app/api/v1/endpoints/versandprofile.py`, `app/services/versandprofil_commands.py` | `app/api/v1/endpoints/versandprofile.py`, `app/services/versandprofil_commands.py` | — |
| `domain_shared.vertreter_provisionsgruppen` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | — |
| `domain_shared.vertreter_provisionsstaffeln` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | — |
| `domain_shared.vertreter_staffel_zeilen` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | `app/api/v1/endpoints/vertreterprovisionen.py`, `app/api/v1/endpoints/vertreterprovisionen_kommandos.py` | — |
| `domain_shared.waage_hofliste` | `app/api/v1/endpoints/hofliste.py`, `app/core/hofliste_offene_wiegungen.py` | `app/api/v1/endpoints/hofliste.py`, `app/core/hofliste_offene_wiegungen.py` | — |
| `domain_shared.waage_wiegungsgruppen` | `app/api/v1/endpoints/artikel_stamm_ext.py` | `app/api/v1/endpoints/artikel_stamm_ext.py` | — |
| `domain_shared.warengruppen` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/endpoints/warengruppen.py`, `app/infrastructure/models/__init__.py`, `app/services/articles_service.py`, `app/services/artikel_vorlagen.py`, `app/services/branchenprofil_warengruppen.py`, `app/services/margenkontrolle.py`, `app/services/spiegel_uebernahme.py` | `app/api/v1/endpoints/stammdaten_bearbeiten.py`, `app/api/v1/endpoints/warengruppen.py`, `app/services/branchenprofil_warengruppen.py` | `artikel/kategorien` |
| `domain_shared.webhook_deliveries` | `app/api/v1/endpoints/webhook_system.py`, `app/services/webhook_service.py` | `app/services/webhook_service.py` | — |
| `domain_shared.webhook_registrations` | `app/api/v1/endpoints/webhook_system.py`, `app/infrastructure/models/l3c_models.py`, `app/services/webhook_service.py` | `app/services/webhook_service.py` | — |
| `domain_shared.webshop_bestellungen` | `app/api/v1/endpoints/webshop_kommandos.py`, `app/services/webshop_integration_service.py` | `app/services/webshop_integration_service.py` | — |
| `domain_shared.webshop_configs` | `app/api/v1/endpoints/webshop_kommandos.py`, `app/services/webshop_integration_service.py` | `app/services/webshop_integration_service.py` | — |
| `domain_shared.webshop_sync_log` | `app/services/webshop_integration_service.py` | `app/services/webshop_integration_service.py` | — |
| `domain_shared.zahlungsbedingungen` | `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/api/v1/endpoints/zahlungsbedingungen.py`, `app/services/beleg_kopfauswahl.py` | `app/api/v1/endpoints/finance_stammdaten_kommandos.py`, `app/api/v1/endpoints/zahlungsbedingungen.py` | — |
| `domain_shared.zahlungsformulare` | `app/api/v1/endpoints/fibu_stammdaten.py` | `app/api/v1/endpoints/fibu_stammdaten.py` | — |
| `domain_shared.zinsgruppen` | `app/api/v1/endpoints/fibu_stammdaten.py` | `app/api/v1/endpoints/fibu_stammdaten.py` | — |
| `domain_shared.zu_abschlag_konditionen` | `app/api/v1/endpoints/zu_abschlaggruppen.py`, `app/services/pricing_condition_read.py` | `app/api/v1/endpoints/zu_abschlaggruppen.py` | — |
| `domain_shared.zu_abschlaggruppen` | `app/api/v1/endpoints/zu_abschlaggruppen.py`, `app/services/pricing_condition_read.py` | `app/api/v1/endpoints/zu_abschlaggruppen.py` | — |
| `domain_shared.zu_abschlagklassen` | `app/api/v1/endpoints/zu_abschlaggruppen.py` | `app/api/v1/endpoints/zu_abschlaggruppen.py` | — |
| `domain_workflow.wf_cockpit_blockers` | `app/api/v1/schemas/wf_cockpit_persist_schemas.py`, `app/services/wf_cockpit_persist_service.py` | `app/services/wf_cockpit_persist_service.py` | — |
| `domain_workflow.wf_cockpit_events` | `app/api/v1/schemas/wf_cockpit_persist_schemas.py`, `app/services/wf_cockpit_persist_service.py` | `app/services/wf_cockpit_persist_service.py` | — |
| `domain_workflow.wf_cockpit_instances` | `app/api/v1/schemas/wf_cockpit_persist_schemas.py`, `app/services/wf_cockpit_nats_projector.py`, `app/services/wf_cockpit_persist_service.py` | `app/services/wf_cockpit_persist_service.py` | — |

## `domain_agrar`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `agrar_biostimulanzien` | `agrar` | prefix | `id` | id, artikelnummer, name, typ, hersteller, zusammensetzung, anwendungsbereich, dosierung, eu_zulassung, ablauf_zulassung, ek_preis, vk_preis, waehrung, lagerbestand, ist_aktiv, tenant_id, created_at, updated_at |
| `agrar_duenger` | `agrar` | prefix | `id` | id, artikelnummer, name, typ, hersteller, n_gehalt, p_gehalt, k_gehalt, s_gehalt, mg_gehalt, dmv_nummer, eu_zulassung, ablauf_zulassung, gefahrstoff_klasse, wassergefaehrdend, lagerklasse, kultur_typ, dosierung_min, dosierung_max, zeitpunkt, ek_preis, vk_preis, waehrung, lagerbestand, ist_aktiv, tenant_id, created_at, updated_at, ausgangsstoff_explosivstoffe, erklaerung_landwirt_erforderlich, erklaerung_landwirt_status |
| `agrar_duenger_mischungen` | `agrar` | prefix | `id` | id, name, beschreibung, komponenten, gesamt_n, gesamt_p, gesamt_k, kosten_pro_tonne, ist_aktiv, freigegeben, freigegeben_am, freigegeben_durch, tenant_id, created_at, updated_at |
| `agrar_maschinen` | `agrar` | prefix | `id` | id, tenant_id, customer_id, name, typ, hersteller, modell, baujahr, kennzeichen, fahrgestellnummer, leistung_kw, betriebsstunden, naechste_wartung_stunden, naechste_wartung_datum, status, standort, notiz, ist_aktiv, created_at, updated_at |
| `agrar_partie_links` | `agrar` | prefix | `id` | id, partie_id, acceptance_id, gross_kg, net_kg, tenant_id |
| `agrar_partien` | `agrar` | prefix | `id` | id, tenant_id, partie_number, article_id, campaign_id, total_gross_kg, total_net_kg, avg_moisture_pct, avg_impurity_pct, status, created_at |
| `agrar_psm` | `agrar` | prefix | `id` | id, artikelnummer, name, wirkstoff, mittel_typ, bvl_nummer, zulassung_ablauf, eu_zulassung, kulturen, indikationen, dosierung_min, dosierung_max, wartezeit, bienenschutz, wasserschutz_gebiet, abstand_wohngebaeude, abstand_gewaesser, auflagen, wirkstoff_gruppe, rotations_empfehlung, ist_aktiv, tenant_id, created_at, updated_at, ausgangsstoff_explosivstoffe, erklaerung_landwirt_erforderlich, erklaerung_landwirt_status |
| `agrar_saatgut` | `agrar` | prefix | `id` | id, artikelnummer, name, sorte, art, zuechter, zulassungsnummer, bsa_zulassung, eu_zulassung, ablauf_zulassung, tkm, keimfaehigkeit, aussaatstaerke, ist_aktiv, tenant_id, created_at, updated_at |
| `agrar_saatgut_lizenzen` | `agrar` | prefix | `id` | id, typ, wirtschaftsjahr, gesamt_gebuehr, bezahlt, bezahlt_am, tenant_id, created_at, sorte_id, menge_kg, positionen, gebuehr_eur_dt, gebuehr_quelle, festgeschrieben_von |
| `agrar_sachkunde` | `agrar` | prefix | `id` | id, person_id, sachkunde_typ, zertifikat_nummer, ausgestellt_am, gueltig_bis, aussteller, ist_gueltig, erinnerung_versendet, tenant_id, created_at |
| `agrar_selbstabrechnung_status_log` | `agrar` | prefix | `id` | id, rechnung_id, old_status, new_status, operator, reason, tenant_id, created_at |
| `agrar_selbstabrechnungen` | `agrar` | prefix | `id` | id, tenant_id, status |
| `agrar_sorten_gebuehren` | `agrar` | prefix | `id` | id, tenant_id, sorte_id, wirtschaftsjahr, lizenzgebuehr_eur_dt, nachbaugebuehr_eur_dt, ust_satz, quelle, angelegt_von, angelegt_am |
| `agrar_trocknung_abrechnungen` | `agrar` | prefix | `id` | id, partie_id, tenant_id, moisture_in_pct, moisture_out_pct, brutto_kg, trocknungsabzug_kg, trocknungskosten_eur, created_at |
| `animal_group_snapshots` | `agrar` | native | `id` | id, tenant_id, group_id, snapshot_date, cow_count, kpis, source, source_observation_id, condensed_at |
| `consulting_case_measures` | `agrar` | native | `id` | id, tenant_id, case_id, measure_id, linked_by, linked_at |
| `consulting_cases` | `agrar` | native | `id` | id, tenant_id, business_id, group_id, case_type, title, initial_situation, status, closing_summary, closed_by, closed_at, created_by, created_at, updated_at |
| `consulting_observations` | `agrar` | native | `id` | id, tenant_id, case_id, category, text, photo_document_refs, ration_id, analysis_ref, observation_date, client_ref, created_by, created_at |
| `consulting_report_drafts` | `agrar` | native | `id` | id, tenant_id, case_id, version, content, content_hash, reason, created_by, created_at |
| `ernte_kampagnen` | `agrar` | native | `id` | id, kampagne_id, tenant_id, wirtschaftsjahr, ernte_art, bezeichnung, status, schlag_ziele, erstellt_am, updated_at |
| `ernte_planung` | `agrar` | native | `id` | id, tenant_id, schlag, kultur, datum, menge, ertrag, status, created_at, updated_at |
| `esg_charge_footprint` | `agrar` | native | `id` | id, tenant_id, charge_id, factor_version, co2e_kg, components, inputs, created_at, updated_at |
| `evaluation_system_versions` | `agrar` | native | `id` | id, system_id, version_label, module_ref, is_current, valid_from, created_at |
| `evaluation_systems` | `agrar` | native | `id` | id, name, description, created_at |
| `farm_sites` | `agrar` | native | `id` | id, tenant_id, business_id, name, address, active, created_at, updated_at |
| `feeding_actual_components` | `agrar` | native | `id` | id, tenant_id, actual_record_id, instruction_id, feed_id, feed_name, target_kg, actual_kg, delta_kg, delta_pct, value_consequences |
| `feeding_actual_measures` | `agrar` | native | `id` | id, tenant_id, actual_record_id, actual_component_id, group_id, finding, title, owner_subject, due_date, version, status, reason, idempotency_key, request_hash, created_by, created_at |
| `feeding_actual_records` | `agrar` | native | `id` | id, tenant_id, plan_version_id, group_id, feeding_at, source, source_ref, cause_class, comment, context, supersedes_id, idempotency_key, request_hash, recorded_by, recorded_at |
| `feeding_assist_proposals` | `agrar` | native | `id` | id, tenant_id, agent, objective, group_id, content, created_by, created_at |
| `feeding_business_grants` | `agrar` | native | `id` | id, tenant_id, business_id, subject, scope, valid_from, valid_until, granted_by, revoked_by, revoked_at, revoke_reason, created_at |
| `feeding_businesses` | `agrar` | native | `id` | id, tenant_id, business_partner_id, name, production_type, husbandry_form, feeding_system, milking_system, advisory_status, last_consultation_at, preferences, active, created_by, created_at, updated_by, updated_at |
| `feeding_controlling_daily` | `agrar` | native | `id` | id, tenant_id, group_id, ration_version_id, observation_date, source, source_ref, cow_count, target_dmi_kg_cow, actual_dmi_kg_cow, target_cost_eur_cow, actual_cost_eur_cow, target_milk_kg_cow, actual_milk_kg_cow, actual_fat_pct, actual_protein_pct, actual_ecm_kg_cow, feed_n_kg_cow, nitrogen_efficiency_pct, target_methane_kg_cow, actual_methane_kg_cow, methane_estimated, payload, recorded_by, recorded_at, feeding_plan_version_id, milk_price_eur_kg, milk_revenue_eur_cow, iofc_eur_cow, milk_urea_mg_dl, somatic_cell_count_k |
| `feeding_customer_recipes` | `agrar` | native | `id` | id, tenant_id, customer_ref, artikel_nr, name, source_ration_ref, approved_version_id, created_by, created_at, updated_at |
| `feeding_deviation_policies` | `agrar` | native | `id` | id, tenant_id, feed_class, version, warning_pct, critical_pct, valid_from, reason, created_by, created_at |
| `feeding_feed_products` | `agrar` | native | `id` | id, tenant_id, feed_id, supplier_partner_id, sku, display_name, packaging_unit, package_size, minimum_order_qty, price_eur_t, freight_eur_t, valid_from, valid_until, active, revision, created_by, created_at, updated_by, updated_at |
| `feeding_feed_reference_values` | `agrar` | native | `id` | id, tenant_id, feed_id, nutrient_code, value, unit_code, basis, value_status, source_type, source_ref, valid_from, valid_until, priority, revision, created_by, created_at |
| `feeding_feed_revisions` | `agrar` | native | `id` | id, tenant_id, feed_id, revision, snapshot, reason, changed_by, changed_at |
| `feeding_group_revisions` | `agrar` | native | `id` | id, tenant_id, group_id, revision, snapshot, reason, changed_by, changed_at |
| `feeding_groups` | `agrar` | native | `id` | id, tenant_id, external_ref, name, animal_type, animal_count, body_mass_kg, days_in_milk, lactation_number, target_milk_kg, feeding_system, location, active, created_by, created_at, updated_by, updated_at, business_id, herd_id, profile_code, pregnancy_status, gestation_day, milk_fat_pct, milk_protein_pct, milk_urea_mg_dl, risk_level, valid_from, valid_until, revision, parameters_confirmed_at |
| `feeding_import_jobs` | `agrar` | native | `id` | id, tenant_id, adapter, payload, payload_hash, status, findings, mapped_excerpt, result_ref, decision_reason, decided_by, decided_at, created_by, created_at |
| `feeding_logs` | `agrar` | native | `id` | id, tenant_id, group_id, feeding_date, ration_ref, payload, control_result, created_at |
| `feeding_master_data_audit_events` | `agrar` | native | `id` | id, tenant_id, entity_type, entity_id, event_type, actor, reason, delta, occurred_at |
| `feeding_measure_versions` | `agrar` | native | `id` | id, tenant_id, measure_id, version, status, owner_subject, due_date, reminder_date, escalation_status, effectiveness, effectiveness_result, reason, changed_by, changed_at |
| `feeding_mixer_feedback` | `agrar` | native | `id` | id, tenant_id, plan_version_id, client_ref, lines, residual_kg, accuracy_pct, created_by, created_at |
| `feeding_mixing_instructions` | `agrar` | native | `id` | id, tenant_id, plan_version_id, sequence, feed_id, feed_name, kg_fm_per_animal, raw_batch_kg, target_batch_kg, rounding_delta_kg |
| `feeding_notifications` | `agrar` | native | `id` | id, tenant_id, recipient_subject, event_type, aggregate_id, title, body, deep_link, dedupe_key, created_at, read_at |
| `feeding_nutrient_definitions` | `agrar` | native | `id` | id, tenant_id, code, display_name, canonical_unit_code, default_basis, value_kind, minimum_value, maximum_value, sort_order, revision, source, active, created_by, created_at, updated_by, updated_at |
| `feeding_plan_versions` | `agrar` | native | `id` | id, tenant_id, plan_id, version_no, source_ration_version_id, animal_count, dosing_step_kg, rounding_mode, valid_from, valid_until, reason, idempotency_key, request_hash, published_by, published_at |
| `feeding_plans` | `agrar` | native | `id` | id, tenant_id, group_id, name, created_by, created_at |
| `feeding_recipe_deliveries` | `agrar` | native | `id` | id, tenant_id, order_id, source, nachkalkulation, idempotency_key, created_by, created_at |
| `feeding_recipe_orders` | `agrar` | native | `id` | id, tenant_id, recipe_id, recipe_version_id, menge_t, soll_components, idempotency_key, created_by, created_at |
| `feeding_recipe_versions` | `agrar` | native | `id` | id, tenant_id, recipe_id, version_no, components, created_by, created_at |
| `feeding_reference_revisions` | `agrar` | native | `id` | id, tenant_id, entity_type, entity_id, code, revision, snapshot, reason, changed_by, changed_at |
| `feeding_reports` | `agrar` | native | `id` | id, tenant_id, report_type, profile, source_ref, content, content_hash, dms_document_ref, created_by, created_at |
| `feeding_supply_handoffs` | `agrar` | native | `id` | id, tenant_id, plan_version_id, group_id, feed_id, projection, status, idempotency_key, request_hash, reason, created_by, created_at |
| `feeding_tenant_policies` | `agrar` | native | `tenant_id` | tenant_id, four_eyes_approval, updated_by, updated_at |
| `feeding_unit_definitions` | `agrar` | native | `id` | id, tenant_id, code, display_name, dimension, factor_to_base, precision, revision, source, active, created_by, created_at, updated_by, updated_at |
| `feldbuch_massnahmen` | `agrar` | native | `id` | id, tenant_id, schlag_id, customer_id, datum, uhrzeit, typ, bezeichnung, mittel, mittel_id, mittel_typ, menge, einheit, flaeche, anwender, quelle, lieferschein_id, auflagen, wartezeit_tage, windgeschwindigkeit, temperatur, compliant, exportiert, exportiert_am, bemerkung, created_at, updated_at, n_kg, p2o5_kg, k2o_kg, mgo_kg, s_kg, duenger_form, kosten_eur, wirkungsbereich, begruendung, ertrag_dt_ha, qualitaet, erloes_eur, nebenleistung_eur, sachkunde_nummer, sachkunde_gueltig_bis, register_daten, aum_code, lager_artikel_id, lager_charge, lager_verbrauch, client_ref |
| `feldbuch_schlaege` | `agrar` | native | `id` | id, tenant_id, customer_id, name, flik, flaeche, kultur, vorkultur, gemeinde, gemarkung, bodenart, ackerzahl, status, created_at, updated_at, created_by, geometry_geojson, n_sollwert_kg_ha, ertragsniveau_dt_ha, nmin_fruehjahr_kg_ha, nmin_in_bedarf, boden_p2o5_mg, boden_k2o_mg, boden_mgo_mg, boden_ph, boden_datum, versorgungsstufe, wirtschaftsjahr |
| `harvest_acceptances` | `agrar` | native | `id` | id, tenant_id, lieferant_id, artikel_nr, menge_netto_kg, qualitaet_feuchte, qualitaet_besatz, preis_eur_t, erstellt_am |
| `herd_data_connections` | `agrar` | native | `id` | id, tenant_id, provider, herd_id, base_url, endpoint_templates, query_parameters, credential_env_key, contract_ref, consent_ref, enabled, live_enabled, created_at, updated_at |
| `herd_data_observations` | `agrar` | native | `id` | id, tenant_id, connection_id, provider, herd_id, kind, entity_id, effective_at, provider_updated_at, group_id, previous_group_id, is_deleted, payload, payload_hash, imported_at |
| `herd_data_sync_runs` | `agrar` | native | `id` | id, tenant_id, connection_id, status, cursor_from, cursor_to, imported_count, error, started_at, finished_at |
| `herds` | `agrar` | native | `id` | id, tenant_id, business_id, site_id, name, animal_type, active, created_at, updated_at |
| `kontrakt_dispositionen` | `agrar` | native | `id` | id, tenant_id, kontrakt_id, kontrakt_nr, kontrakt_pos_nr, disposition_nr, geplantes_lieferdatum, lieferdatum, menge, status, wiegeschein_id, bemerkung, erfasst_durch, created_at, updated_at |
| `kontrakt_klassen` | `agrar` | native | `id` | id, name, beschreibung, variante, paritaet, incoterm_ort, notiz, is_active, tenant_id, created_at, updated_at |
| `nutrient_compositions` | `agrar` | native | `id` | id, tenant_id, lfd_nr, bezeichnung, beschreibung, stickstoff_gesamt, ts_gehalt, n_anteil, ammonium_n, phosphat_p2o5, kalium_k2o, magnesium_mgo, calcium_cao, schwefel_s, natrium_na2o, basis, wirtschaftsduenger, composition_type, laborwert_id, laborwert_name, is_active, created_at, updated_at |
| `optimization_runs` | `agrar` | native | `id` | id, tenant_id, ration_id, ration_version_id, solver_version, objective, status, duration_ms, parameters, created_by, created_at |
| `psm_abgabepruefungen` | `agrar` | native | `id` | id, tenant_id, header_id, grundlage, nachweis_id, inhaber_name, nachweis_nr, ausstellende_stelle, ausweis_geprueft, abholer, vollmacht_geprueft, kennnummern, geprueft_von, geprueft_am |
| `psm_datenstaende` | `agrar` | native | `id` | id, tenant_id, quelle, stand, synthetisch, anzahl_neu, anzahl_geaendert, anzahl_entfallen, tabellen, angelegt_von, angelegt_am |
| `psm_sachkundenachweise` | `agrar` | native | `id` | id, tenant_id, customer_id, rolle, inhaber_name, dienstleister_firma, nachweis_nr, ausstellende_stelle, vorgelegt_am, ausweis_geprueft, geprueft_von, wiedervorlage_am, kopie, kopie_sha256, beendet_am, beendet_grund, angelegt_am |
| `psm_saetze` | `agrar` | native | `id` | id, tenant_id, tabelle, schluessel, kennr, awg_id, wirknr, synthetisch, daten, pruefsumme, ab_stand_id, bis_stand_id |
| `ration_audit_events` | `agrar` | native | `id` | id, tenant_id, ration_id, version_id, event_type, from_status, to_status, actor, reason, delta, occurred_at |
| `ration_evaluations` | `agrar` | native | `id` | id, tenant_id, ration_id, ration_version_id, requirement_profile_id, totals, deltas, findings, coverage, evaluated_by, evaluated_at |
| `ration_templates` | `agrar` | native | `id` | id, tenant_id, business_id, group_id, name, description, source_ration_version_id, created_by, created_at |
| `ration_version_lifecycle` | `agrar` | native | `version_id` | version_id, tenant_id, ration_id, group_id, status, feeding_start, reviewed_by, reviewed_at, approved_by, approved_at, activated_by, activated_at, retired_by, retired_at, archived_by, archived_at, updated_at |
| `ration_versions` | `agrar` | native | `id` | id, tenant_id, ration_id, version_no, source, comment, snapshot, snapshot_checksum, based_on_version_id, created_by, created_at |
| `rations` | `agrar` | native | `id` | id, tenant_id, group_id, name, description, created_by, created_at, updated_at |
| `rations_integration_imports` | `agrar` | native | `id` | id, tenant_id, adapter, external_id, source_version, payload_hash, target_model, result, imported_at |
| `requirement_profiles` | `agrar` | native | `id` | id, tenant_id, group_id, system_version_id, inputs, estimated_inputs, requirements, created_by, created_at |
| `saatgut_partien` | `agrar` | native | `id` | id, tenant_id, partie_nr, sorte_bezeichnung, art_code, z_stufe, vermehrungsbetrieb, anbauflaeche_ha, saatgutmenge_kg, keimfaehigkeit_prozent, sortenreinheit_prozent, tkg_gramm, anerkennungsnr, anerkennungsdatum, status, erstellt_am |
| `sammelabrechnungen` | `agrar` | native | `id` | id, tenant_id, bezeichnung, abrechnungsperiode, harvest_acceptance_ids, abrechnungsschema_id, sammeldatum, status, positionen, summe_menge_kg, summe_betrag_eur, erstellt_am |
| `seed_orders` | `agrar` | native | `id` | id, tenant_id, payload, created_at |
| `silo_bewegungen` | `agrar` | native | `id` | id, bewegung_id, silo_id, typ, menge_t, sorte, beleg_nr, zeitpunkt |
| `silo_zellen` | `agrar` | native | `id` | id, silo_id, tenant_id, bezeichnung, kapazitaet_t, bestand_t, sorte, gesperrt, created_at, updated_at |
| `waagen_quittungen` | `agrar` | native | `id` | id, tenant_id, weighing_ticket_id, device_id, driver_id, quittiert_am, gps_lat, gps_lon, bemerkung, idempotency_key, status |
| `waagen_vorlagen` | `agrar` | native | `id` | id, tenant_id, name, waage_id, kontrakt_nr, lieferant_nr, fahrer_name, kfz_kennzeichen, lager_id, silo_id, sorte_nr, artikel_nr, charge_nr, ist_aktiv, verwendungen_count |
| `weighing_tickets` | `agrar` | native | `id` | id, tenant_id, ticket_number, netto_gewicht_kg, brutto_gewicht_kg, tara_gewicht_kg, status, quittiert, quittiert_am, created_at |

## `domain_audit`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `attestations` | `platform` | native | `id` | id, tenant_id, entity_type, entity_id, action, reason, changes, approved_by, approved_at, created_by, created_at |

## `domain_compliance`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `compliance_artikel_sperre_audit` | `dms-compliance` | native | `id` | id, artikel_id, tenant_id, aktion, operator, grund, nachweis_ref, created_at |
| `compliance_pcn_meldungen` | `dms-compliance` | native | `id` | id, tenant_id, meldung_nummer, artikel_id, meldungstyp, status, bemerkung, eingereicht_am, abgeschlossen_am, created_at |
| `compliance_pcn_status_log` | `dms-compliance` | native | `id` | id, meldung_id, old_status, new_status, operator, reason, tenant_id, created_at |
| `compliance_sachkunde_register` | `dms-compliance` | native | `id` | id, tenant_id, mitarbeiter_name, zertifikat_art, zertifikat_nummer, ablauf_datum, created_at |
| `compliance_vvvo_register` | `dms-compliance` | native | `id` | id, tenant_id, betrieb_name, vvvo_nummer, letzte_pruefung_am, naechste_pruefung_am, created_at |
| `data_erasure_requests` | `dms-compliance` | native | `id` | id, requester_name, requester_email, subject_id, subject_type, request_date, completion_date, status, deletion_log, tenant_id, created_at, updated_at |
| `eudr_due_diligence` | `dms-compliance` | native | `id` | id, tenant_id, betreiber_name, betreiber_adresse, eori_nummer, rohstoff, hs_code, warenbeschreibung, menge_netto_kg, menge_volumen_m3, ergaenzende_einheit, produktionsland, produktion_von, produktion_bis, lieferant_name, lieferant_adresse, lieferant_email, nachweis_abholzungsfrei, nachweis_abholzungsfrei_quelle, nachweis_rechtskonform, nachweis_rechtskonform_quelle, risikostufe, risikobewertung_am, risikobewertung_durch, minderungsmassnahmen, erklaerung_abgegeben_am, erklaerung_durch_name, erklaerung_durch_funktion, referenznummer, verifizierungsnummer, eingereicht_am, status, created_at, updated_at, uebermittlung_status, eu_system_id, uebermittelt_am, uebermittlung_versuche, uebermittlung_fehler, uebermittlung_dienst, uebermittlung_umgebung |
| `eudr_geolokationen` | `dms-compliance` | native | `id` | id, tenant_id, erklaerung_id, flurstueck_kennung, breitengrad, laengengrad, flaeche_ha, polygon, erfasst_am |
| `eudr_vorgelagerte_erklaerungen` | `dms-compliance` | native | `id` | id, tenant_id, erklaerung_id, referenznummer, verifizierungsnummer, lieferant_name, erfasst_am, pruefung_status, geprueft_am, pruefung_quelle, pruefung_hinweis |
| `gelangensbestaetigung` | `dms-compliance` | native | `id` | id, tenant_id, lieferschein_nr, rechnung_nr, kunde_nr, bestimmungsland_code, warenwert_eur, versanddatum, empfaenger_name, empfaenger_ust_id_nr, status, token, erinnerung_am, erhalten_am, created_at, erinnerung_angefordert_am, erinnerung_versuche, erinnerung_angefordert_durch |
| `intrastat_meldungen` | `dms-compliance` | native | `id` | id, tenant_id, meldenummer, meldezeitraum, meldungsart, cn8_warennummer, ursprungsland, bestimmungsland, statistischer_wert_eur, nettomasse_kg, menge, mengeneinheit, geschaeftsvorgang_code, status, created_at, updated_at |
| `lksg_supplier_risk_assessments` | `dms-compliance` | native | `id` | id, tenant_id, supplier_id, country_code, spend_eur, sector_risk, human_rights_flags, environmental_flags, mitigation_note, risk_score, risk_level, created_at |
| `sanctions_checks` | `dms-compliance` | native | `id` | id, tenant_id, geprueft_name, status, scope, entity_ref, checked_by, geprueft_am |
| `sanctions_list` | `dms-compliance` | native | `id` | id, name, alias_namen, land_code, liste, eintragstyp, eintrags_nr, is_active, created_at |
| `steuernachweise` | `dms-compliance` | native | `id` | id, tenant_id, header_id, beleg_nr, art, status, frist, verantwortlich, referenz, erhalten_am, eskaliert_am, created_at |
| `whistleblower_reports` | `dms-compliance` | native | `id` | id, tenant_id, report_token, category, description, contact_email, anonymous, severity, status, notes, created_at, updated_at |

## `domain_contracts`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `contract_obligations` | `agrar` | native | `id` | id, contract_id, tenant_id, obligation_type, due_date, description, status, created_at |
| `contract_versions` | `agrar` | native | `id` | id, contract_id, tenant_id, version_number, changed_at, changed_by, change_summary, content_snapshot |
| `contracts` | `agrar` | native | `id` | id, tenant_id, contract_number, contract_type, title, counterparty_id, counterparty_type, status, start_date, end_date, auto_renewal_days, notice_period_days, total_value_eur, created_at |

## `domain_controlling`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `controlling_actions` | `finance` | native | `id` | id, tenant_id, kpi_id, dashboard_id, title, description, owner_user_id, status, due_date, created_at, updated_at |
| `controlling_budget_status_log` | `finance` | native | `id` | id, budget_id, tenant_id, old_status, new_status, operator, created_at |
| `controlling_budgets` | `finance` | native | `id` | id, tenant_id, kostenstelle_id, periode, plan_eur, bezeichnung, status, freigabe_operator, created_at |
| `controlling_ist_werte` | `finance` | native | `id` | id, tenant_id, kostenstelle_id, periode, ist_eur, buchungsref, created_at |
| `controlling_kst_abschluss` | `finance` | native | `id` | id, tenant_id, kostenstelle_id, periode, status, operator, abgeschlossen_am, created_at |
| `dashboard_configs` | `finance` | native | `id` | id, tenant_id, dashboard_code, name, description, layout, default_filters, role_scope, is_active, created_at, updated_at |
| `dashboard_widgets` | `finance` | native | `id` | id, tenant_id, dashboard_id, widget_type, title, kpi_id, position_x, position_y, size_w, size_h, settings, created_at, updated_at |
| `kpi_definitions` | `finance` | prefix | `id` | id, tenant_id, kpi_code, name, description, formula, target_value, unit, ampel_logic, filters, is_active, created_at, updated_at |
| `kpi_timeseries` | `finance` | prefix | `id` | id, tenant_id, kpi_id, period_start, period_end, value, dimensions, source, created_at |

## `domain_crm`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `activities` | `crm` | native | `id` | id, type, title, customer, contact_person, date, status, assigned_to, description, tenant_id, created_at, updated_at, opportunity_id, customer_id, contact_id, version, main_topics, orders_placed, follow_up_actions, origin, created_by, updated_by |
| `business_partner_addresses` | `crm` | native | `id` | id, partner_id, address_type, name_1, name_2, name_3, street, house_number, country, postal_code, city, po_box, po_box_postal_code, po_box_city, phone, fax, email, website, salutation, brief_salutation, free_field_1, free_field_2, free_field_3, area_code, is_default, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_billing_configs` | `crm` | native | `id` | id, partner_id, customer_group, customer_type, account_statement_print, account_statement_separate, account_statement_reprint, last_account_statement_number, last_account_statement_date, account_balance, print_ad_text, shipping_expenses_enabled, settlement_mode, admin_overhead_surcharge_percent, invoice_number_range, bonus_eligible, self_billing_sales, self_billing_purchase, remarkable_claim, vat_optimizer, created_by, updated_by, created_at, updated_at, tenant_id, gutschrift_vereinbart_am, gutschrift_gueltig_ab, gutschrift_gueltig_bis, gutschrift_nachweis |
| `business_partner_communities` | `crm` | native | `id` | id, community_number, description, created_at, updated_at |
| `business_partner_community_members` | `crm` | native | `id` | id, community_id, partner_id, share_percent, created_at, updated_at, tenant_id |
| `business_partner_contacts` | `crm` | native | `id` | id, partner_id, priority, salutation, brief_salutation, title, first_name, last_name, position, department, phone_1, phone_2, mobile, email, street, postal_code, city, birth_date, hobbies, info_1, info_2, invoice_email_recipient, reminder_email_recipient, contact_type, cad_system, software_systems, is_data_protection_officer, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_cooperative_memberships` | `crm` | native | `id` | id, partner_id, membership_number, account_number, membership_status, entry_date, termination_date, exit_date, termination_reason, mandatory_shares, terminated_mandatory_shares, created_at, updated_at, tenant_id |
| `business_partner_cpd_accounts` | `crm` | native | `id` | id, partner_id, cpd_customer_number, debtor_account, search_term, name_1, name_2, name_3, street, house_number, country, postal_code, city, po_box, po_box_city, phone_1, phone_2, fax, salutation, brief_salutation, email, website, branch_office, cost_center, invoice_type, collective_invoice, invoice_form_template, sales_representative, area_code, cash_discount_percent, cash_discount_days, payment_target_days, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_discount_items` | `crm` | native | `id` | id, partner_id, article_number, description, discount_percent, valid_from, valid_to, discount_list_number, source_type, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_dispatch_media` | `crm` | native | `id` | id, partner_id, document_type, dispatch_channel, enabled, zugferd_profile, recipient_email, recipient_name, notes, created_at, updated_at, tenant_id |
| `business_partner_email_distributions` | `crm` | native | `id` | id, partner_id, distribution_name, description, email, is_active, created_at, updated_at, tenant_id |
| `business_partner_instructions` | `crm` | native | `id` | id, partner_id, instruction_text, instruction_priority, valid_from, valid_to, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_interest_settings` | `crm` | native | `id` | id, partner_id, interest_table_debit_code, interest_table_credit_code, last_interest_date, last_interest_balance, auto_offset_enabled, currency_code, valid_from, valid_to, created_at, updated_at, tenant_id |
| `business_partner_interface_profiles` | `crm` | native | `id` | id, partner_id, tank_card_ean, customer_card_flag, edifact_invoic, edifact_orders, edifact_desadv, webshop_customer_number, webshop_description, created_at, updated_at, tenant_id |
| `business_partner_price_agreements` | `crm` | native | `id` | id, partner_id, article_number, description, valid_from, valid_to, price_net, price_incl_freight, price_unit, discount_allowed, special_freight, payment_condition, source_type, operator_name, operator_date, created_by, updated_by, created_at, updated_at, tenant_id |
| `business_partner_pricing_rules` | `crm` | native | `id` | id, partner_id, direct_account, discount_settlement, self_pickup_discount_percent, price_determination_mode, direct_deduction, weekly_price_ec_basis, valid_from, valid_to, notes, created_at, updated_at, tenant_id |
| `business_partner_profiles` | `crm` | native | `id` | id, partner_id, company_founded, annual_revenue, industry_key, industry_name, professional_association, professional_association_number, competitors, bottlenecks, organization_structure, employee_count, competitive_differentiation, works_council, company_philosophy, created_at, updated_at, tenant_id |
| `business_partners` | `crm` | native | `partner_id` | partner_id, tenant_id, partner_number, name_1, name_2, status, created_at, updated_at, salutation, first_name, last_name, account_holder, bank_connection_active, payment_method, price_group, discount_percent, customer_group, wants_account_statement, print_balance_on_invoice, invoice_print_blocked, delivery_note_print_blocked, calculate_shipping_flat, settlement_mode, collective_settlement_code, bonus_recipient, invoice_recipient, self_billing_customer, customer_addition, payment_target_days, cash_discount_percent, cash_discount_days, dunning_procedure, currency_code, euro_conversion_rate, interest_table_code, last_interest_date, last_interest_balance, auto_offset_enabled, loading_information, route_information, post_open_items_blocked, insurance_info, statistics_code, agricultural_office, operation_number, market_price_evaluation, threshold_value, webshop_customer, fax_blocked, industry_key, annual_revenue, employee_count, company_philosophy, competitive_differentiation, invoice_dispatch_channel, reminder_dispatch_channel, contact_dispatch_channel, zugferd_profile, delivery_condition, due_date_basis, proforma_invoice, proforma_discount_1, proforma_discount_2, consent_valid_until, consent_note, membership_number, membership_terminated, termination_reason, membership_entry_date, termination_date, exit_date, mandatory_shares, terminated_mandatory_shares, tank_card_ean, customer_card_flag, edifact_invoic, edifact_orders, edifact_desadv, webshop_customer_number, webshop_description, discount_items, price_agreements, tab_23, matchcode, legal_form, blocked_for_delivery, blocked_for_invoice, street, house_number, postal_code, city, country, state, language, is_customer, is_supplier, is_carrier, is_employee, is_service_provider, phone, mobile, email, website, fax, iban, bic, bank_name, sepa_mandate_reference, sepa_mandate_signed_at, debtor_account, creditor_account, tax_number, vat_id, tax_type, payment_terms_id, credit_limit, dunning_level, farm_number, eu_farm_id, harvest_year_default, qs_certificate_number, qs_valid_until, bio_certified, bio_certificate_valid_until, contract_group, default_silo_location, default_route_id, preferred_carrier_id, loading_requirements, email_opt_in, email_opt_in_timestamp, sms_opt_in, sms_opt_in_timestamp, whatsapp_opt_in, whatsapp_opt_in_timestamp, newsletter_opt_in, newsletter_language, flyer_subscription, flyer_delivery_type, marketing_segment, privacy_policy_accepted, privacy_policy_version, privacy_policy_accepted_at, data_processing_agreement_signed, data_retention_until, contact_block_reason, anonymized_at, created_by, updated_by, suchschluessel, vertreter_nr |
| `cancellation_reason` | `crm` | native | `id` | id, tenant_id, cancel_reason_id, description, created_at, updated_at |
| `contacts` | `crm` | native | `id` | id, first_name, last_name, email, phone, position, department, customer_id, is_active, created_at, updated_at, deleted_at, tenant_id |
| `credit_limits` | `crm` | native | `id` | id, tenant_id, customer_id, credit_limit_eur, warning_threshold_percent, block_threshold_percent, created_at, updated_at |
| `credit_overrides` | `crm` | native | `id` | id, tenant_id, customer_id, approved_by, reason, valid_until, created_at |
| `crm_action_audit_log` | `crm` | native | `id` | id, tenant_id, action_key, entity_type, entity_id, idempotency_key, audit_reason, performed_at, result_summary, performed_by |
| `crm_campaign_recipients` | `crm` | native | `id` | id, tenant_id, campaign_id, recipient_id, recipient_type, status, sent_at, opened_at, clicked_at, converted_at, bounce_reason, meta, created_at |
| `crm_campaign_templates` | `crm` | native | `id` | id, tenant_id, name, description, campaign_type, subject_line, message_body, is_active, created_by, meta, created_at, updated_at |
| `crm_campaigns` | `crm` | native | `id` | id, tenant_id, name, description, state, campaign_type, template_id, segment_id, start_date, end_date, budget, owner_id, total_sent, total_delivered, total_bounced, total_opens, total_clicks, total_conversions, revenue_generated, activated_at, paused_at, completed_at, campaign_channel, target_customer_type, seasonal_context, meta, created_at, updated_at |
| `crm_consents` | `crm` | native | `id` | id, tenant_id, partner_id, channel, purpose, granted, source, ip_address, notes, granted_at, revoked_at, created_at |
| `crm_contact_consent_history` | `crm` | native | `id` | id, consent_id, action, old_status, new_status, reason, changed_by, changed_at, ip_address, user_agent, tenant_id |
| `crm_contact_consents` | `crm` | native | `id` | id, tenant_id, contact_id, channel, consent_type, status, source, granted_at, denied_at, revoked_at, double_opt_in_token, double_opt_in_confirmed_at, ip_address, user_agent, expires_at, created_at, updated_at, created_by, updated_by |
| `crm_leads` | `crm` | native | `id` | id, company, contact_person, email, phone, source, potential, priority, status, assigned_to, expected_close_date, notes, created_at, updated_at, tenant_id, qualified_opportunity_id |
| `crm_opportunities` | `crm` | native | `id` | id, tenant_id, customer_id, title, description, product_category, estimated_value, estimated_quantity, currency, stage, probability, expected_close_date, assigned_to, source, status, is_active, competitors, created_at, updated_at, sales_offer_id, sales_order_id, loss_reason |
| `crm_segment_members` | `crm` | native | `id` | id, segment_id, partner_id, added_at, tenant_id |
| `crm_segments` | `crm` | native | `id` | id, tenant_id, name, description, criteria, segment_type, member_count, created_at, updated_at |
| `customer_inquiries` | `crm` | native | `id` | id, tenant_id, inquiry_number, customer_id, type, subject, description, priority, currency, status, contact_person, requested_delivery_date, budget, assigned_to, notes, version, created_at, updated_at, deleted_at |
| `customers` | `crm` | native | `id` | id, tenant_id, customer_number, company_name, contact_person, email, phone, address, customer_type, credit_limit, payment_terms, is_active, notes, created_at, updated_at, created_by, updated_by, address_country, address_postal_code, address_city, chefanweisung, business_partner_id, city, postal_code, country, industry, website, tax_id, deleted_at |
| `farm_profiles` | `crm` | native | `id` | id, farm_name, owner, total_area, crops, livestock, location, certifications, notes, tenant_id, created_at, updated_at |
| `kunden_unterlagen` | `crm` | native | `id` | id, tenant_id, customer_id, art, bezeichnung, dateiname, inhalt, groesse, sha256, angelegt_von, angelegt_am, entfernt_am, entfernt_von, entfernt_grund, portal_sichtbar, portal_freigabe_von, portal_freigabe_am |
| `leads` | `crm` | native | `id` | id, tenant_id, customer_id, lead_source, status, estimated_value, probability, assigned_to, expected_close_date, notes, created_at, updated_at, source, priority, company_name, contact_person, email, phone, converted_at, converted_to_customer_id, is_active, deleted_at |
| `mail_workspace_attachments` | `crm` | native | `id` | id, tenant_id, message_id, filename, mime_type, size_bytes, sha256, content, transfer_status, dms_document_id, transferred_at, created_at |
| `mail_workspace_audit` | `crm` | native | `id` | id, tenant_id, message_id, action, actor, reason, payload_hash, created_at |
| `mail_workspace_messages` | `crm` | native | `id` | id, tenant_id, role_key, message_id, direction, status, from_address, to_addresses, subject, body_text, contact_id, document_type, document_ref, document_route, assigned_to, provider_ref, error_message, received_at, sent_at, created_at, updated_at |
| `opportunity` | `crm` | native | `id` | id, tenant_id, stage, status, cancel_reason_id, created_at, updated_at |
| `partner_bankverbindungen` | `crm` | native | `id` | id, tenant_id, partner_id, iban, bic, kontoinhaber, waehrung, bevorzugt, gueltig_von, gueltig_bis, status, quelle, erfasst_von, erfasst_am, freigegeben_von, freigegeben_am, gesperrt_grund |
| `partner_klaerfaelle` | `crm` | native | `id` | id, tenant_id, quelle, satz_id, grund, kandidaten, erstellt_am, erledigt_am |
| `partner_konto_protokoll` | `crm` | native | `id` | id, tenant_id, art, spalte, partner_id, nummer, vergeben_am |
| `partner_rueckfuellung_protokoll` | `crm` | native | `quelle`, `satz_id` | quelle, satz_id, tenant_id, partner_id, partner_neu, zugeordnet_am |
| `sales_offer_items` | `crm` | legacy | `id` | id, tenant_id, offer_id, line_number, article_number, description, quantity, unit, unit_price, ek_price, discount_percent, line_total, created_at, updated_at |
| `sales_offers` | `crm` | legacy | `id` | id, tenant_id, customer_inquiry_id, customer_id, offer_number, subject, description, total_amount, currency, valid_until, status, contact_person, delivery_date, payment_terms, notes, created_at, updated_at, deleted_at, version, printed_at, print_count, posted_at, customer_name, is_pauschale |
| `supplier_tax_profiles` | `crm` | native | `id` | id, supplier_id, taxation_type, vat_id, valid_from, valid_to, notes, tenant_id, created_at, created_by, updated_at, updated_by, bestaetigt_am, bestaetigungsquelle, nachweis, pruefstatus, umsatzgrenze_24_bestaetigt |
| `ust_id_pruefungen` | `crm` | native | `id` | id, tenant_id, partner_id, geprueft_ust_id, anfragende_ust_id, geprueft_am, provider, status, transaktionsreferenz, qualifiziert, fehler, beleg_referenz, naechste_pruefung |

## `domain_dev_mock`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `mock_sessions` | `platform` | native | `id` | id, tenant_id, system, action, request, response, called_at |

## `domain_docflow`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `approval_log` | `dms-compliance` | native | `id` | id, tenant_id, subject_type, subject_id, approval_id, event, actor, payload, logged_at |
| `approvals` | `dms-compliance` | native | `id` | id, tenant_id, subject_type, subject_id, subject_version, action, amount, risk, fingerprint, status, reason, requested_by, requested_at, decided_by, decided_at, decision_note, expires_at, consumed_at |
| `command_idempotency_keys` | `dms-compliance` | native | `id` | id, tenant_id, command_name, resource_id, idempotency_key, response_payload, created_at, request_hash |
| `control_findings` | `dms-compliance` | native | `id` | id, tenant_id, subject_type, subject_id, action, code, severity, text, amount, actor, approval_id, created_at, status, reviewed_by, reviewed_at, review_note |
| `create_request_idempotency` | `dms-compliance` | native | `id` | id, tenant_id, idempotency_key, doc_id, created_at |
| `document_artifacts` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, artifact_type, content_hash_sha256, storage_key, file_name, created_at, created_by, version, freigabe_status, freigegeben_at, freigegeben_by, content_bytes |
| `document_command_log` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, command, actor, payload, logged_at |
| `document_followups` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, art, betreff, text, faellig_am, status, erledigt_at, erledigt_von, created_at, created_by |
| `document_header_links` | `dms-compliance` | prefix | `id` | id, tenant_id, from_header_id, to_header_id, relation_type, created_at |
| `document_headers` | `dms-compliance` | prefix | `id` | id, tenant_id, doc_type, doc_number, status, source_system, source_ref, customer_id, supplier_id, currency, total_net, total_tax, total_gross, document_date, posting_date, version, created_by, updated_by, created_at, updated_at, deleted_at, printed_at, printed_by, print_count, exported_at, exported_by, bausteine |
| `document_item_gebinde_abbilder` | `dms-compliance` | prefix | `id` | id, tenant_id, position_id, version, abbild, erstellt_von, erstellt_am |
| `document_items` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, line_number, source_line_id, article_number, description, quantity, unit, unit_price, discount_percent, tax_rate, line_total_net, line_total_tax, line_total_gross, batch_id, charge, metadata, created_at, updated_at, tax_code, expense_account, contract_ref, price_unit_quantity, gebinde_berechnung, preisbezug, saatgut, article_id, artikel_abbild |
| `document_links` | `dms-compliance` | prefix | `id` | id, tenant_id, from_header_id, to_header_id, relation_type, from_item_id, to_item_id, quantity_linked, created_at |
| `document_postings` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, posting_type, journal_entry_id, amount, currency, idempotency_key, outbox_event_id, posted_by, posted_at |
| `document_return_audit` | `dms-compliance` | prefix | `id` | id, tenant_id, case_id, action, old_value, new_value, actor, reason, created_at |
| `document_return_cases` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, artifact_id, subject_type, subject_ref, contact_ref, assigned_user, tags, shipping_status, return_status, due_at, sent_at, returned_at, source_route, created_at, updated_at |
| `document_status_history` | `dms-compliance` | prefix | `id` | id, tenant_id, header_id, from_status, to_status, command, actor, reason, changed_at |
| `dsfinvk_exports` | `dms-compliance` | native | `id` | id, tenant_id, period_from, period_to, status, file_path, checksum_sha256, row_count, generated_by, generated_at, error_message, created_at, updated_at |
| `gutschrift_einwaende` | `dms-compliance` | native | `id` | id, tenant_id, header_id, art, anlass, grund, betrag, erfasst_von, erfasst_am, stand, ergebnis, erledigt_von, erledigt_am, korrektur_journal_id |
| `invoice_xml_store` | `dms-compliance` | native | `id` | id, tenant_id, header_id, content_hash_sha256, storage_key, format_type, validation_status, validation_errors, created_at, created_by |
| `number_reservations` | `dms-compliance` | native | `id` | id, tenant_id, doc_type, year, number, doc_number, reserved_by, reserved_at, header_id, vergeben_am |
| `number_series` | `dms-compliance` | native | `id` | id, tenant_id, doc_type, year, prefix, counter, width, updated_at |
| `pos_fiscal_closings` | `dms-compliance` | native | `id` | id, tenant_id, closing_id, provider, provider_reference, cash_register_id, terminal_id, business_date, transaction_count, gross_total, status, provider_response, simulated, created_at, updated_at |
| `pos_fiscal_exports` | `dms-compliance` | native | `id` | id, tenant_id, export_id, export_type, provider, provider_reference, cash_register_id, period_from, period_to, status, download_url, provider_response, simulated, created_at, updated_at |
| `pos_fiscal_provider_configs` | `dms-compliance` | native | `tenant_id` | tenant_id, provider, dsfinvk_provider, cash_register_id, client_id, simulation_allowed, settings, created_at, updated_at |
| `pos_fiscal_transactions` | `dms-compliance` | native | `id` | id, tenant_id, transaction_id, provider, provider_reference, terminal_id, cash_register_id, client_id, business_date, transaction_type, state, receipt_number, gross_total, payment_breakdown, signature, signature_counter, serial_number, qr_code_data, started_at, finished_at, provider_response, simulated, created_at, updated_at, vat_breakdown |
| `pos_receipt_compliance` | `dms-compliance` | native | `id` | id, tenant_id, header_id, terminal_id, cash_register_id, transaction_type, payment_breakdown, tse_transaction_id, tse_signature, tse_signature_counter, transaction_started_at, transaction_ended_at, receipt_issued_at, dsfinvk_export_batch_id, correction_type, original_header_id, created_at, updated_at |
| `pos_regulatory_notices` | `dms-compliance` | native | `id` | id, tenant_id, terminal_id, tse_device_id, notice_type, notice_status, effective_date, submitted_at, reference_number, payload, created_at, updated_at |
| `pos_terminals` | `dms-compliance` | native | `id` | id, tenant_id, terminal_code, name, location_name, branch_code, is_active, registered_at, unregistered_at, metadata, created_at, updated_at |
| `pos_tse_devices` | `dms-compliance` | native | `id` | id, tenant_id, terminal_id, serial_number, provider, api_endpoint, certificate_fingerprint, status, activation_date, deactivation_date, last_heartbeat_at, settings, created_at, updated_at |

## `domain_docs`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `doc_allocation_sources` | `platform` | native | `id` | id, tenant_id, document_type, document_id, line_id, article_id, quantity, allocated_quantity, unit, created_at, updated_at |
| `doc_allocations` | `platform` | native | `id` | id, tenant_id, source_id, target_document_type, target_document_id, target_line_id, quantity, unit, entered_quantity, entered_unit, reason, note, created_by, created_at |

## `domain_einkauf`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `artikel_lager_parameter` | `procurement` | native | `id` | id, tenant_id, article_id, warehouse_id, niederlassung_id, mindestbestand, maximalbestand, meldebestand, soll_bestand, std_lieferant_id, std_bestellmenge, std_einheit, wiederbeschaffungs_tage, durchschnitt_verbrauch_tag, reichweite_tage, aktiv, notiz, created_at, updated_at, updated_by |
| `bestellung_kommunikation` | `procurement` | native | `id` | id, tenant_id, bestellung_id, kanal, empfaenger, versendet_am, status, betreff, nachricht, erfasst_am, erfasst_von |
| `bestellvorschlaege` | `procurement` | native | `id` | id, tenant_id, vorschlag_typ, bezeichnung, datum, niederlassung_id, parameter, status, erstellt_von, freigegeben_von, freigegeben_am, notiz, created_at, updated_at |
| `bestellvorschlag_positionen` | `procurement` | native | `id` | id, vorschlag_id, pos_nr, article_id, artikel_nr, artikel_bezeichnung, artikel_gruppe, einheit, ist_bestand, offene_auftraege, bedarf, vorschlag_menge, bestell_menge, lieferant_id, lieferant_name, kontrakt_id, letzter_preis, preis_einheit, letzter_kauf_datum, status, tenant_id |
| `foreign_goods_audit` | `procurement` | native | `id` | id, tenant_id, foreign_goods_id, action, old_status, new_status, old_warehouse_id, new_warehouse_id, old_location, new_location, old_quantity, new_quantity, actor, reason, created_at |
| `fremdwaren_einlagerung` | `procurement` | native | `id` | id, tenant_id, einlagerungs_nr, eigentuemer_id, eigentuemer_name, niederlassung_id, warehouse_id, lagerort, article_id, artikel_nr, artikel_bezeichnung, charge, einlagerungstyp, menge_eingelagert, menge_aktuell, einheit, einlagerungsdatum, auslagerungsdatum, geplante_auslagerung, gebuehr_pro_tag, gebuehr_einheit, letzte_abrechnung, status, notiz, created_at, updated_at, created_by |
| `kontrakt_positionen` | `procurement` | native | `id` | id, kontrakt_id, pos_nr, article_id, artikel_bezeichnung, menge, offene_menge, einheit, preis, preis_einheit, preisbindung, gueltig_von, gueltig_bis, notiz, tenant_id |
| `kontrakte` | `procurement` | legacy | `id` | id, tenant_id, kontraktnummer, lieferant_id, bezeichnung, gueltig_von, gueltig_bis, status, kontrakt_typ, waehrung, gesamtwert, gesamtmenge, offene_menge, niederlassung_id, notiz, anhang_ids, created_at, updated_at, created_by |
| `lager_kontenzuordnung` | `procurement` | native | `id` | id, tenant_id, artikelgruppe, niederlassung_id, bestandskonto, gegenkonto_zugang, gegenkonto_abgang, paletten_konto, pfand_konto, fremdwaren_konto, einlagerung_konto, chargen_konto, ust_schluessel, aktiv, notiz, created_at, updated_at, updated_by |
| `lieferanten` | `procurement` | native | `id` | id, tenant_id, lieferantennummer, partner_id, firmenname, ansprechpartner, email, telefon, fax, strasse, plz, ort, land, steuernummer, ust_id, zahlungsbedingungen, zahlungsziel_tage, skonto_prozent, lieferzeit_tage, mindestbestellwert, bewertung, aktiv, notiz, edi_kennung, edi_format, email_bestellung, fax_bestellung, created_at, updated_at, created_by |
| `lieferanten_abgleichstoleranzen` | `procurement` | native | `tenant_id`, `partner_id` | tenant_id, partner_id, menge_pct, wert_pct, begruendung, geaendert_von, geaendert_am |
| `paletten_konto_buchungen` | `procurement` | native | `id` | id, tenant_id, partner_id, partner_typ, niederlassung_id, buchungsdatum, buchungsart, paletten_typ, menge, saldo_vorher, saldo_nachher, referenz_typ, referenz_id, referenz_nr, notiz, created_at, created_by |
| `pfand_konto_buchungen` | `procurement` | native | `id` | id, tenant_id, partner_id, partner_typ, niederlassung_id, buchungsdatum, buchungsart, gebinde_typ, menge, pfandwert_je_einheit, gesamtpfandwert, saldo_menge, saldo_wert, referenz_typ, referenz_id, referenz_nr, notiz, created_at, created_by |
| `procurement_follow_up` | `procurement` | native | `id` | id, tenant_id, bestellnummer, action_type, ausnahme_code, grund, eskalationsstufe, created_at, created_by |
| `rfq_quotes` | `procurement` | native | `id` | id, rfq_id, supplier_id, unit_price, delivery_days, notes, status, received_at, tenant_id |
| `rfq_requests` | `procurement` | native | `id` | id, article_id, quantity, needed_by_date, notes, status, tenant_id, created_at |

## `domain_erp`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `accruals_provisions` | `finance` | native | `id` | id, tenant_id, description, amount, account_number, counterpart_account, period, accrual_type, status, created_at |
| `ap_approval_requests` | `finance` | native | `id` | id, tenant_id, invoice_id, requested_by, required_approvals, applicable_rule, status, comment, created_at, updated_at |
| `ap_approval_rules` | `finance` | native | `id` | id, tenant_id, name, description, conditions, required_approvals, approval_roles, priority, active, created_at, updated_at |
| `ap_approvals` | `finance` | native | `id` | id, tenant_id, request_id, approved_by, action, comment, created_at |
| `bank_accounts` | `finance` | native | `id` | id, tenant_id, account_number, bank_name, iban, bic, currency, balance, is_active, created_at, updated_at, gl_account_id |
| `bank_matches` | `finance` | native | `id` | id, tenant_id, statement_line_id, op_id, confidence, match_type, auto_matched, matched_at, created_at, bank_line_id, invoice_id, match_score, matched_by, amount_diff, status |
| `bank_statement_lines` | `finance` | native | `id` | id, tenant_id, statement_id, line_number, booking_date, value_date, amount, currency, reference, remittance_info, creditor_name, creditor_iban, debtor_name, debtor_iban, status, matched_op_id, created_at, updated_at |
| `bank_statements` | `finance` | native | `id` | id, tenant_id, bank_account_id, account_iban, statement_date, opening_balance, closing_balance, format, total_lines, imported_lines, status, created_at, updated_at |
| `berichtslaeufe` | `finance` | native | `id` | id, tenant_id, schema_id, schema_version, von, bis, ergebnis, ausgefuehrt_von, created_at |
| `berichtsschemata` | `finance` | native | `id` | id, tenant_id, schluessel, typ, version, name, status, gueltig_von, gueltig_bis, quelle, freigegeben_von, freigegeben_am, freigabe_grund, created_at |
| `berichtszeilen` | `finance` | native | `id` | id, tenant_id, schema_id, zeile, bezeichnung, reihenfolge, art, formel, vorzeichen, bezug_zeile |
| `berichtszeilen_selektoren` | `finance` | native | `id` | id, tenant_id, zeile_id, konto_von, konto_bis, bedingung, herkunft |
| `booking_templates` | `finance` | native | `id` | id, tenant_id, name, description, category, trigger_type, trigger_config, lines, default_amount, currency, active, created_at, updated_at |
| `business_partners` | `finance` | native | `id` | id, tenant_id, partner_name, credit_limit, used_credit, currency, created_at, updated_at, partner_number, name, partner_type, vat_id, tax_number, iban, bic, payment_terms, active |
| `cash_movements` | `finance` | native | `id` | id, tenant_id, created_at |
| `chart_of_accounts` | `finance` | native | `id` | id, tenant_id, account_number, account_name, account_type, category, is_active, created_at, updated_at, subcategory, description, is_summary, balance, last_transaction_date, parent_account_id, deleted_at, posting_blocked, datev_automatikkonto |
| `closing_checklist_templates` | `finance` | native | `id` | id, tenant_id, template_name, description, closing_type, items, active, created_at, updated_at |
| `closing_checklists` | `finance` | native | `id` | id, tenant_id, period, closing_type, template_id, status, progress_percentage, total_items, completed_items, required_items, completed_required_items, items, completed_at, completed_by, created_at, updated_at, period_start, period_end, notes |
| `collaterals` | `finance` | native | `id` | id, tenant_id, collateral_type, description, value, currency, created_at, updated_at |
| `connector_configs` | `finance` | native | `id` | id, tenant_id, connector_code, name, config_json, is_active, created_at, updated_at |
| `creditors` | `finance` | native | `id` | id, tenant_id, creditor_number, name, address, payment_terms, current_balance, is_active, created_at, updated_at |
| `datev_journalexport_belege` | `finance` | native | `tenant_id`, `beleg_id` | tenant_id, beleg_id, export_id |
| `datev_journalexporte` | `finance` | native | `id` | id, tenant_id, abrufschluessel, von, bis, snapshot, bearbeiter, erstellt_am |
| `debitors` | `finance` | native | `id` | id, tenant_id, customer_id, debitor_number, name, address, payment_terms, credit_limit, current_balance, is_active, created_at, updated_at |
| `debtors` | `finance` | native | `id` | id, tenant_id, name, blocked, created_at, updated_at |
| `delivery_notes` | `finance` | native | `id` | id, tenant_id, source, created_at |
| `druckauftraege` | `finance` | native | `id` | id, tenant_id, auftrags_nr, chargen_id, artikel, menge, lieferant, eingang, anzahl_etiketten, drucker_id, status, uebermittelt_am, gedruckt_am, fehler, erfasst_durch, created_at, updated_at |
| `drucker` | `finance` | native | `id` | id, tenant_id, name, standort, typ, modell, status, ip, aktiv, created_at, updated_at |
| `dunning_notices` | `finance` | native | `id` | id, tenant_id, op_id, debtor_id, dunning_level, dunning_date, due_date, open_amount, dunning_fee, interest, total_amount, payment_deadline, status, sent_date, payment_date, notes, created_at, updated_at, versand_art, empfaenger |
| `dunning_rules` | `finance` | native | `id` | id, tenant_id, level, days_overdue_min, days_overdue_max, fee_amount, fee_percentage, interest_rate, payment_deadline_days, block_customer, escalate_to_collection, description_template, active, created_at, updated_at |
| `exchange_rates` | `finance` | native | `id` | id, tenant_id, from_currency, to_currency, rate, valid_from, valid_to, source, active, created_at, updated_at, rate_date, rate_type |
| `fibu_connector_profiles` | `finance` | native | `id` | id, tenant_id, connector_type, name, is_default, settings, mapping, version, created_at, updated_at, created_by, updated_by |
| `fibu_connector_run_items` | `finance` | native | `id` | id, run_id, line_no, item_type, payload, validation_errors, posted_entity_id, status, tenant_id |
| `fibu_connector_runs` | `finance` | native | `id` | id, tenant_id, connector_type, direction, profile_id, idempotency_key, status, source_artifact_storage_key, source_artifact_sha256, source_artifact_file_name, protocol_artifact_storage_key, protocol_artifact_sha256, counts, totals, error_summary, started_at, finished_at, created_at, created_by |
| `fristen_kalender` | `finance` | native | `id` | id, tenant_id, frist_art, land, wiedervorlage_tage, gueltig_ab, regelversion, begruendung, freigegeben_von, freigegeben_am |
| `journal_entries` | `finance` | native | `id` | id, tenant_id, entry_number, entry_date, posting_date, document_type, document_number, reference, description, total_debit, total_credit, status, posted_by, posted_at, created_at, updated_at, source, reversed_entry_id, hash_prev, hash_current, sequence_number, currency, period, source_user |
| `journal_entry_lines` | `finance` | native | `id` | id, journal_entry_id, account_id, description, debit, credit, cost_center, project, line_number, created_at, tenant_id, debit_amount, credit_amount, tax_code, profit_center, reference, updated_at, partner_konto, agrar_regel_id |
| `kontenplan_uebernahmen` | `finance` | native | `id` | id, tenant_id, vorlage_id, gueltig_von, gewaehlt, konten_angelegt, zuordnungen, uebersprungen, ausgefuehrt_von, created_at |
| `kontenrahmen_vorlage_konten` | `finance` | native | `id` | id, vorlage_id, konto, bezeichnung, aktiva_code, passiva_code, guv_code, quelle_zeile, pruefstatus, hinweis |
| `kontenrahmen_vorlagen` | `finance` | native | `id` | id, schluessel, name, version, kontenrahmen, quelle, quelle_stand, pruefsumme, zeilen, status, freigegeben_von, freigegeben_am, freigabe_grund, created_at |
| `kontierungsregeln_agrar` | `finance` | native | `id` | id, tenant_id, katalogversion, artikelgruppe, belegart, rolle, sparte, konto_id, gueltig_von, gueltig_bis, freigegeben_von, freigabegrund, freigegeben_am |
| `konto_berichtszuordnungen` | `finance` | native | `id` | id, tenant_id, konto, aktiva_code, passiva_code, guv_code, ausweis, gueltig_von, gueltig_bis, quelle, vorlage_id, freigabe, freigegeben_von, freigegeben_am, freigabe_grund, created_at |
| `lohn_import_runs` | `finance` | native | `id` | id, tenant_id, period, source, status, journal_entry_count, total_debit, total_credit, message, created_at, updated_at, created_by |
| `matching_rules` | `finance` | native | `id` | id, tenant_id, rule_name, priority, match_type, conditions, confidence_threshold, auto_apply, active, created_at, updated_at |
| `offene_posten` | `finance` | native | `id` | id, tenant_id, rechnungsnr, datum, rechnungsdatum, booking_date, faelligkeit, due_date, konto_typ, kunde_id, kunde_name, lieferant_id, lieferant_name, debtor_id, creditor_id, waehrung, betrag, open_amount, offen, op_status, op_text, dunning_level, zahlbar, skonto_prozent, skonto_bis, created_at, updated_at, partner_id, partner_type, document_type, document_number, document_date, currency, gross_amount, discount_date, discount_amount, status |
| `open_items` | `finance` | native | `id` | id, tenant_id, typ, partner_name, beleg_nummer, faellig_am, offen, waehrung, created_at, updated_at |
| `payment_returns` | `finance` | native | `id` | id, tenant_id, payment_run_id, payment_item_id, return_reason, return_date, notes, created_at |
| `payment_run_items` | `finance` | native | `id` | id, tenant_id, payment_run_id, creditor_id, creditor_name, iban, bic, amount, purpose, op_id, invoice_number, discount_used, discount_amount, end_to_end_id, status, created_at, updated_at |
| `payment_runs` | `finance` | native | `id` | id, tenant_id, run_number, execution_date, initiator_name, initiator_iban, initiator_bic, total_amount, payment_count, status, approved_at, approved_by, executed_at, sepa_file_id, notes, created_at, updated_at, created_by |
| `policy_rules` | `finance` | native | `id` | id, tenant_id, when_kpi_id, when_severity, action, params, limits, window, approval, auto_execute, auto_suggest, created_at, updated_at |
| `pos_transaction_lines` | `finance` | native | `id` | id, tenant_id, transaction_id, created_at |
| `pos_transactions` | `finance` | native | `id` | id, tenant_id, source, created_at, transaction_date |
| `schaden_meldungen` | `finance` | native | `id` | id, tenant_id, meldungsnummer, art, schadendatum, ort, beschreibung, schadenhoehe, versicherung_id, zeuge, status, gemeldet_am, gemeldet_durch, meldeweg, regulierungsbetrag, abgelehnt_grund, erfasst_durch, created_at, updated_at |
| `serial_numbers` | `finance` | native | `id` | id, tenant_id, created_at |
| `steuersaetze` | `finance` | native | `id` | id, tenant_id, satzart, land, satz, gueltig_von, gueltig_bis, rechtsgrundlage, quelle, freigabe, created_at |
| `steuerzuordnungen` | `finance` | native | `id` | id, tenant_id, kontenrahmen, kategorie, richtung, gueltig_von, gueltig_bis, erloes_konto, aufwand_konto, steuer_konto, vorsteuer_konto, kz_bemessung, kz_steuer, kz_vorsteuer, datev_bu, steuerschluessel, quelle, hinweis, freigabe, freigegeben_von, freigegeben_am, freigabe_grund, created_at, anzahlung_steuerschluessel |
| `tax_keys` | `finance` | native | `id` | id, tenant_id, code, bezeichnung, steuersatz, ustva_position, ustva_bezeichnung, intracom, export, reverse_charge, gueltig_von, gueltig_bis, notizen, debit_account, credit_account, country, region, active, created_at, updated_at, revenue_account, par_24_ustg, expense_account |
| `ustva_quellenfreigaben` | `finance` | native | `tenant_id` | tenant_id, ab_monat, bearbeiter, begruendung, freigegeben_am |
| `vat_returns` | `finance` | native | `id` | id, tenant_id, period, return_type, taxpayer_name, tax_id, vat_id, total_sales_net, total_input_tax, total_output_tax, vat_payable, positions, status, calculated_at, validated_at, submitted_at, notes, created_at, updated_at, calculated_by, validated_by, approved_by, approved_at, submitted_by, elster_transferticket, berechnungsquelle, version, berichtigung_von |
| `versicherungen` | `finance` | native | `id` | id, tenant_id, bezeichnung, vertragsnummer, typ, versicherer, gueltig_von, gueltig_bis, meldefrist_tage, ansprechpartner, kontakt, aktiv, created_at, updated_at |
| `we_re_positionen` | `finance` | native | `id` | id, tenant_id, lieferung_id, lieferung_position_id, lieferung_nr, bestellung_id, kontrakt_nr, lieferant_id, artikel_nr, liefer_datum, menge, einheit, preis, preisquelle, preisherkunft, regelversion, betrag, verrechnet, status, klaerung_grund, wareneinsatz_konto, we_re_konto, journal_entry_id, erfasst_von, erfasst_am, aufgeloest_von, aufgeloest_am, frueherer_klaerungsgrund |
| `we_re_verrechnungen` | `finance` | native | `id` | id, tenant_id, position_id, rechnung_id, rechnung_position_id, rechnung_nr, menge, betrag, journal_entry_id, aufgehoben, aufgehoben_durch, erfasst_am, art, abzugsgrund |
| `zm_belegberichtigungen` | `finance` | native | `tenant_id`, `position_id`, `version` | tenant_id, position_id, version, ust_id, meldeart, meldemonat, bemessungsgrundlage, nachweisreferenz, begruendung, bearbeiter, erfasst_am, erkannt_am, frist_ausnahme, frist_bis, fristregel |
| `zm_belegnachweise` | `finance` | native | `tenant_id`, `position_id` | tenant_id, position_id, ust_id, meldeart, ausgefuehrt_am, meldemonat, bemessungsgrundlage, bearbeiter, begruendung, erfasst_am |
| `zm_entgeltaenderungen` | `finance` | native | `tenant_id`, `aenderung_position_id` | tenant_id, aenderung_position_id, position_id, ust_id, meldeart, geaendert_am, meldemonat, differenz, begruendung, bearbeiter, erfasst_am, belegdatum |
| `zm_meldemonat_festlegungen` | `finance` | native | `id` | id, tenant_id, position_id, nachweis_fassung, meldemonat, ausfuehrungsmonate, begruendung, nachweisreferenz, beantragt_von, beantragt_am, freigegeben_von, freigegeben_am |
| `zm_meldestaende` | `finance` | native | `id` | id, tenant_id, zeitraum, version, vorversion_id, bestaetigte_positionen, zeilen, aenderungen, begruendung, bearbeiter, erfasst_am |

## `domain_finance`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `asset_depreciation_runs` | `finance` | native | `id` | id, tenant_id, asset_id, period_year, period_month, depreciation_amount, book_value_after, created_at |
| `aufbewahrungsfristen` | `finance` | native | `id` | id, tenant_id, dokument_typ, gesetzliche_grundlage, aufbewahrungs_jahre, aeltestes_dokument_datum, anzahl_dokumente, ablauf_datum, status, created_at, updated_at |
| `billing_batch_audit` | `finance` | native | `id` | id, tenant_id, batch_id, line_id, action, old_value, new_value, actor, reason, created_at |
| `billing_batch_lines` | `finance` | native | `id` | id, tenant_id, batch_id, source_type, source_ref, source_number, source_route, evidence_route, amount, status, validation_error, retry_count, idempotency_key, processed_at, created_at |
| `billing_batches` | `finance` | native | `id` | id, tenant_id, batch_number, batch_type, status, description, maker, checker, currency, total_lines, processed_lines, failed_lines, total_amount, created_at, updated_at |
| `budget_lines` | `finance` | native | `id` | id, tenant_id, plan_id, account_id, kostenstelle_id, period_month, budgeted_amount |
| `budget_plans` | `finance` | native | `id` | id, tenant_id, plan_year, plan_name, status |
| `ebilanz_exports` | `finance` | native | `id` | id, tenant_id, wirtschaftsjahr, bilanzart, berichtsperiode_von, berichtsperiode_bis, steuernummer, finanzamt_nr, status, taxonomie_version, xbrl_paketgroesse_kb, elster_transfer_ticket, uebertragen_am, erstellt_am |
| `finance_ratenzahlungsplaene` | `finance` | native | `id` | id, tenant_id, op_id, gesamt_eur, anzahl_raten, restbetrag_eur, status, created_at |
| `finance_ratenzahlungsraten` | `finance` | native | `id` | id, plan_id, tenant_id, rate_nr, betrag_eur, faellig_am, bezahlt_am, status |
| `finance_sepa_batches` | `finance` | native | `id` | id, tenant_id, faellig_am, gesamt_eur, status, xml_payload, created_at |
| `finance_sepa_mandate` | `finance` | native | `id` | id, tenant_id, mandat_ref, glaeubiger_id, iban, bic, typ, status, erteilung_am, widerruf_am, created_at |
| `fixed_assets` | `finance` | native | `id` | id, tenant_id, asset_number, description, asset_class, acquisition_date, acquisition_cost, useful_life_years, residual_value, current_book_value, accumulated_depreciation, depreciation_method, is_active |
| `kostenarten` | `finance` | native | `id` | id, tenant_id, nummer, bezeichnung, kostenart_gruppe, konto_nr, aktiv, created_at |
| `kostenstellen` | `finance` | native | `id` | id, tenant_id, nummer, bezeichnung, kostenstelle_art, uebergeordnet, verantwortlicher, budget, budget_periode, aktiv, created_at, updated_at |
| `kostenstellen_buchungen` | `finance` | native | `id` | id, tenant_id, kostenstelle_id, kostenart_id, buchungsdatum, betrag_eur, buchungstext, belegnummer, periode, erstellt_von, created_at |
| `kostenstellen_umlagen` | `finance` | native | `id` | id, tenant_id, periode, von_kostenstelle_id, nach_kostenstelle_id, umlage_art, umlage_wert, umlage_basis, umlagebetrag_eur, created_at |
| `period_closure` | `finance` | native | `id` | id, tenant_id, fiscal_year, fiscal_period, code, dim_cost_center, dim_profit_center, dim_account_line, dim_project_tag, dim_region, created_at, updated_at |
| `sales_order` | `finance` | legacy | `id` | id, tenant_id, currency_code, fx_rate, fx_rate_ts, amount_txn, amount_base, created_at, updated_at |
| `ustva_voranmeldungen` | `finance` | native | `id` | id, tenant_id, steuernummer, finanzamt_nr, voranmeldungszeitraum, zahllast_eur, erstattung_eur, elster_status, transfer_ticket, payload_json, erstellt_am |

## `domain_futtermittel`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `feed_produktion_log` | `agrar` | native | `id` | id, auftrag_id, tenant_id, old_status, new_status, operator, qs_befund, created_at |
| `feed_produktionsauftraege` | `agrar` | native | `id` | id, tenant_id, rezeptur_id, soll_menge_kg, ist_menge_kg, geplant_datum, charge_nr, status, qs_befund, operator, created_at, updated_at |
| `feed_raw_materials` | `agrar` | native | `id` | id, material_code, name, kategorie, dry_matter_percent, energie_me_mj, rohprotein_g, rohfett_g, rohfaser_g, rohasche_g, lysin_g, methionin_g, calcium_g, phosphor_g, natrium_g, gueltig_ab, gueltig_bis, tenant_id, created_at, updated_at |
| `feed_recipes` | `agrar` | native | `id` | id, recipe_code, name, tierart, produktionsphase, status, version, erstellt_am, erstellt_von, tenant_id, updated_at |
| `feed_rezeptur_positionen` | `agrar` | native | `id` | id, rezeptur_id, tenant_id, rohware_id, anteil_pct, created_at |
| `feed_rezepturen` | `agrar` | native | `id` | id, tenant_id, rezeptur_nr, artikel_id, bezeichnung, version, status, operator, created_at, updated_at |
| `raw_material_analyses` | `agrar` | native | `id` | id, material_id, analyse_datum, labor_ref, analysiert_von, werte, tenant_id, created_at |
| `recipe_ingredients` | `agrar` | native | `id` | id, recipe_id, material_id, anteil_percent, min_anteil, max_anteil, sort_order, tenant_id |

## `domain_hr`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `applications` | `hr` | native | `id` | id, tenant_id, applicant_name, applicant_email, position_id, position_title, source, documents_ref, status, notes, applied_at, last_updated, ablehnungsgrund, entschieden_am, entschieden_durch, aufbewahrung_einwilligung_bis, aufbewahrung_einwilligung_am |
| `bewerbung_aufbewahrung` | `hr` | native | `id` | id, tenant_id, aufbewahrung_tage, gesetzliche_grundlage, beschluss_am, beschluss_durch, aktiv, created_at, updated_at |
| `bewerbung_einwilligungen` | `hr` | native | `id` | id, tenant_id, bewerbung_id, vorgang, erfolgt_am, gueltig_bis, kanal, erfasst_durch, created_at, erklaerung_id |
| `bewerbung_einwilligungserklaerungen` | `hr` | native | `id` | id, tenant_id, fassung, wortlaut, erstellt_am, erstellt_durch |
| `bewerbung_loeschlaeufe` | `hr` | native | `id` | id, tenant_id, gestartet_am, aufbewahrung_tage, stichtag, geprueft, geloescht, uebersprungen_sperre, uebersprungen_einwilligung, durchgefuehrt_durch, hinweis |
| `calendar_events` | `hr` | native | `id` | id, tenant_id, source_system, provider, external_event_ref, event_type, title, employee_ref, resource_ref, starts_at, ends_at, timezone, visibility, status, sync_state, conflict_level, source_ref, metadata, created_at, updated_at |
| `campaign_capacity_plans` | `hr` | native | `id` | id, tenant_id, campaign_code, name, period_from, period_to, location_code, role_demand, expected_volume, status, findings, created_at, updated_at |
| `driver_time_events` | `hr` | native | `id` | id, tenant_id, employee_ref, vehicle_id, tour_ref, event_type, event_ts, duration_minutes, absence_ref, source, notes, created_at, row_version |
| `driver_timesheets` | `hr` | native | `id` | id, tenant_id, entry_date, driver_name, vehicle_plate, tours, total_hours, overtime_hours, signature_data, created_at, updated_at |
| `employee_certificates` | `hr` | native | `id` | id, tenant_id, employee_ref, certificate_type, certificate_name, certificate_number, issuer, issued_at, valid_until, status, document_url, metadata, created_at, updated_at |
| `employee_file_documents` | `hr` | native | `id` | id, tenant_id, employee_ref, document_type, title, status, visibility, issued_at, valid_until, retention_until, dms_document_id, audit_ref, notes, created_by, created_at, updated_at |
| `employee_time_profiles` | `hr` | native | `id` | id, tenant_id, employee_ref, display_name, role_code, role_label, location_code, department, manager_ref, employment_type, weekly_hours, time_model, cost_center, payroll_group, qualifications, can_drive, driver_card_id, vehicle_refs, calendar_provider, status, created_at, updated_at |
| `employment` | `hr` | native | `id` | id, tenant_id, person_id, employment_start, employment_end, created_at, updated_at |
| `field_service_plans` | `hr` | native | `id` | id, tenant_id, employee_ref, customer_ref, territory_code, campaign_code, visit_type, starts_at, ends_at, status, conflicts, notes, created_at, updated_at |
| `hrm_operations_gate_audit` | `hr` | native | `id` | id, tenant_id, gate_id, action, actor, from_status, to_status, reason, details, created_at |
| `hrm_operations_gate_evidence` | `hr` | native | `id` | id, tenant_id, gate_id, evidence_type, title, artifact_ref, submitted_by, submitted_at, metadata |
| `hrm_operations_gate_probes` | `hr` | native | `id` | id, tenant_id, gate_id, provider, probe_type, result, performed_by, performed_at, details |
| `hrm_operations_gates` | `hr` | native | `tenant_id`, `gate_id` | tenant_id, gate_id, status, owner_role, go_live_blocking, last_probe_status, last_probe_at, approved_by, approved_at, rejection_reason, metadata, created_at, updated_at |
| `lohn_parameter` | `hr` | native | `id` | id, schluessel, block, wert, einheit, gueltig_ab, gueltig_bis, anwendbar_ab_periode, veroeffentlicht_am, rueckrechnung_grundlage, status, szenario, quelle_fundstelle, quelle_url, quelle_abgerufen_am, ersetzt_id, erfasst_von, erfasst_am, freigegeben_von, freigegeben_am |
| `onboarding_checklists` | `hr` | native | `id` | id, tenant_id, checklist_code, title, description, role_scope, tasks, is_active, created_at, updated_at |
| `onboarding_runs` | `hr` | native | `id` | id, tenant_id, checklist_id, employee_ref, assigned_by, started_at, due_date, completed_at, status, progress_percent, state, created_at, updated_at |
| `org_units` | `hr` | native | `id` | id, tenant_id, unit_code, name, unit_type, parent_id, cost_center_id, manager_ref, aktiv, created_at, updated_at |
| `payroll_exports` | `hr` | native | `id` | id, tenant_id, period_from, period_to, target_system, status, items, blockers, created_at, created_by |
| `person` | `hr` | native | `id` | id, tenant_id, person_id, created_at, updated_at |
| `qualification_profiles` | `hr` | native | `id` | id, tenant_id, employee_ref, role_code, qualification_level, skills, notes, valid_until, created_at, updated_at |
| `shifts` | `hr` | native | `id` | id, tenant_id, shift_date, name, location_code, required_role, required_qualifications, required_headcount, starts_at, ends_at, assigned_employee_refs, status, conflicts, notes, created_at, updated_at, created_by, updated_by |
| `time_account_adjustments` | `hr` | native | `id` | id, tenant_id, employee_ref, delta_hours, reason, adjustment_date, erfasst_durch, created_at |
| `time_entries` | `hr` | native | `id` | id, tenant_id, employee_ref, entry_date, start_time, end_time, hours, entry_type, source, notes, created_at, updated_at, status, version |
| `training_assignments` | `hr` | native | `id` | id, tenant_id, course_id, employee_ref, assigned_by, assigned_at, due_date, status, score_percent, completed_at, evidence_url, notes, created_at, updated_at |
| `training_courses` | `hr` | native | `id` | id, tenant_id, course_code, title, topic, description, mandatory, validity_months, provider, delivery_mode, metadata, is_active, created_at, updated_at |
| `work_plan_assignments` | `hr` | native | `id` | id, tenant_id, datum, employee_ref, label, start_time, end_time, role_code, notes, created_at |

## `domain_hrm`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `hrm_abwesenheiten` | `hr` | native | `id` | id, tenant_id, mitarbeiter_id, abwesenheit_typ, von_datum, bis_datum, arbeitstage, kommentar, status, ablehnungs_grund, operator, created_at, updated_at |
| `hrm_mitarbeiter_konten` | `hr` | native | `id` | id, tenant_id, mitarbeiter_id, soll_stunden_monat, created_at |
| `hrm_zeitbuchungen` | `hr` | native | `id` | id, tenant_id, mitarbeiter_id, datum, von_zeit, bis_zeit, stunden, taetigkeit, kostenstelle_id, status, korrektur_grund, operator, created_at, updated_at |

## `domain_integration`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `legacy_adapter_audit` | `platform` | native | `id` | id, tenant_id, profile_key, batch_id, action, actor, reason, details, created_at |
| `legacy_adapter_batches` | `platform` | native | `id` | id, tenant_id, profile_key, external_id, payload_hash, raw_payload, mapping_version, status, record_count, staged_count, mismatch_count, error_code, error_message, created_at, updated_at |
| `legacy_adapter_profiles` | `platform` | native | `id` | id, tenant_id, profile_key, format_version, mapping_version, status, format_contract, field_mapping, approved_by, approved_at, created_at, updated_at |
| `legacy_adapter_staging` | `platform` | native | `id` | id, tenant_id, batch_id, line_no, record_type, source_ref, canonical_payload, validation_status, error_message, created_at |
| `spiegel_protokoll` | `platform` | native | `id` | id, tenant_id, batch_id, line_no, objektart, quellschluessel, ergebnis, differenzen, fehler, erstellt_am |
| `spiegel_quellreferenzen` | `platform` | native | `tenant_id`, `quellsystem`, `objektart`, `quellschluessel` | tenant_id, quellsystem, objektart, quellschluessel, ziel_tabelle, ziel_id, payload_hash, batch_id, version, erstmals_am, zuletzt_am |

## `domain_inventory`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `agrar_contract_allocations` | `inventory` | legacy | `id` | id, contract_id, ticket_id, allocation_quantity_kg, allocated_at, note, tenant_id, created_at |
| `agrar_contracts` | `inventory` | legacy | `id` | id, contract_number, contract_type, harvest_year, partner_id, article_id, pricing_model, pool_group_id, fixed_price, currency, total_quantity_kg, remaining_quantity_kg, status, valid_from, valid_until, tenant_id, created_at, updated_at |
| `agrar_settlement_deductions` | `inventory` | legacy | `id` | id, settlement_id, deduction_type, mode, rate_per_ton_eur, fixed_amount_eur, basis_quantity_tons, amount_eur, note, tenant_id, created_at |
| `agrar_settlements` | `inventory` | legacy | `id` | id, settlement_number, contract_id, ticket_id, supplier_id, article_id, gross_quantity_kg, billing_quantity_kg, unit_price_eur_per_ton, gross_amount_eur, total_deductions_eur, net_amount_eur, currency, status, posted_journal_ref, posted_at, note, tenant_id, created_at, updated_at, drying_result, row_version, campaign_id |
| `article_analyses` | `inventory` | native | `id` | id, article_id, analyse_typ, bezeichnung, analyse_text, bild_datei, bild_vorschau, created_at, updated_at, tenant_id |
| `article_documents` | `inventory` | native | `id` | id, article_id, document_id, document_name, document_type, document_category, description, created_at, updated_at, valid_from, valid_to, seitenanzahl, dokument_nummer, tenant_id |
| `article_price_thresholds` | `inventory` | native | `id` | id, tenant_id, article_id, warengruppe, crop_code, min_eur_per_ton, max_eur_per_ton, effective_from, effective_to, created_at, updated_at |
| `article_print_settings` | `inventory` | native | `id` | id, article_id, belegart, drucken, druck_statt_artikel, druck_zusaetzlich, created_at, updated_at, tenant_id |
| `article_selections` | `inventory` | native | `id` | id, article_id, selection_code, label, tenant_id, created_at |
| `article_suppliers` | `inventory` | native | `id` | id, article_id, partner_id, supplier_article_number, purchase_price, price_valid_from, price_valid_to, lead_time_days, min_order_quantity, is_preferred, created_at, updated_at, einheit_schluessel, preis_einheit, nl_partner_id, letzter_bezug, wiederbeschaffungs_tage, tenant_id, preis_quelle, preis_quelle_stand, preis_katalog_eintrag_id, preis_uebernommen_von, preis_uebernommen_am |
| `articles` | `inventory` | native | `id` | id, tenant_id, article_number, name, description, unit, category, purchase_price, sales_price, minimum_stock, maximum_stock, current_stock, is_active, created_at, updated_at, subcategory, currency, min_stock, max_stock, weight, dimensions, reserved_stock, available_stock, deleted_at, suchbegriff, hersteller, herkunftsland, naehrwertangaben, mhd_erforderlich, lagerartikel, mehrwertsteuer_prozent, warengruppe, gefahrgutklasse, lagerorte, chargenpflicht, qs_pruefung_erforderlich, zolltarifnummer, bio_kennzeichnung, gmp_plus_relevanz, description2, short_description, matchcode2, customer_article_number, duengemittel_inhalte_id, duengemittel_inhalte_bezeichnung, kunden_artikelnummer, verwendungszweck, nachhaltige_biomasse, pool_artikel, rabatt_auftrag_rechnung, rabatt_lose, rabatt_selbstabholer, zu_abschlag_1_code, zu_abschlag_1_prozent, zu_abschlag_2_code, zu_abschlag_2_prozent, berechne_zu_abschlag_auf_netto, einfuegen_summe_nach_zu_abschlag, skontofaehig, warenrueckverguetung, bonus_faehig, rabattfaehig, etikett_druck, etikett_preis_je_1kg, etikett_vorlage, etikett_abweichende_bezugsgroesse, web_sichtbar, web_preis_auf_anfrage, intrastat_warennr, kontrakt_erlaubt, serien_nr_erforderlich, waage_artikel, pflanzenschutzmittel, explosionsstoff, nur_einzelverkauf, artikel_umbuchung_bei_ls_freigabe, haltbarkeit_tage, regal_flaeche, min_menge_auftrag, kostenstelle, kaufabrechnung, mva_kontrakt, mahlerzeugnis, schnittstelle_artikel_nr, schnittstelle_waage_nr, schnittstelle_produkt_nr, waage_etikett_art, nawaro_endprodukt, getreidemeldung_formular_spalte, getreidemeldung_herkunft, mvo_bereich, mvo_gruppe, mvo_erzeugnis, mvo_bestandsgroesse, analyse_text, analyse_bild_datei, druck_anfrage, druck_angebot, druck_auftragsbestaetigung, druck_lieferschein, druck_rechnung, druck_kontrakt, druck_wiegeschein, druck_statt_artikel_bezeichnung, druck_zusaetzlich, search_vector, image_url, gefahrgut_un_nummer, gefahrgut_verpackungsgruppe, gefahrgut_anhaenge, kennzeichnung_bio, kennzeichnung_vegan, kennzeichnung_vegetarisch, kennzeichnung_allergene, kennzeichnung_herkunft, lager_min_temperatur, lager_max_temperatur, lager_lagerdauer_tage, lager_zentral, lager_silo, steuerschluessel_verkauf, steuerschluessel_einkauf, suchschluessel, urerzeugnis, forstwirtschaftlich, standardrolle, warengruppe_id, mengeneinheitengruppe_id, preiseinheit_abweichend, saatgut_koerner_je_eh, saatgut_kornbezug, vorlage_id, identitaet_schluessel |
| `artikel_aenderungen` | `inventory` | native | `id` | id, tenant_id, objekt_typ, objekt_id, feld, alt, neu, grund, quelle, akteur, zeitpunkt |
| `artikel_aenderungsvorschlaege` | `inventory` | native | `id` | id, tenant_id, artikel_id, feld, ist, soll, grund, quelle, katalog_eintrag_id, externe_id, quelle_stand, status, angelegt_am, entschieden_von, entschieden_am, bemerkung |
| `artikel_feldherkunft` | `inventory` | native | `tenant_id`, `artikel_id`, `feld` | tenant_id, artikel_id, feld, quelle, dateiquelle_id, katalog_eintrag_id, externe_id, quelle_stand, wert, synthetisch, uebernommen_von, uebernommen_am |
| `artikel_funktionale_gruppen` | `inventory` | native | `tenant_id`, `artikel_id`, `gruppenart` | tenant_id, artikel_id, gruppenart, gruppe_id |
| `artikel_kennungen` | `inventory` | native | `id` | id, tenant_id, artikel_id, typ, code, mengeneinheit, aussteller_nr, hauptkennung, gueltig_ab, gueltig_bis, bemerkung, angelegt_von, angelegt_am |
| `artikel_merkmalwerte` | `inventory` | native | `artikel_id`, `merkmal_id` | tenant_id, artikel_id, merkmal_id, wert, quelle, geaendert_am |
| `artikel_pflichtdokumente` | `inventory` | native | `id` | id, tenant_id, artikel_id, dokumentart, bezeichnung, fassung, dateiname, mime_type, inhalt, groesse, sha256, gueltig_ab, gueltig_bis, beilage_belegarten, quelle, angelegt_von, angelegt_am |
| `artikel_rollen` | `inventory` | native | `tenant_id`, `artikel_id`, `rolle` | tenant_id, artikel_id, rolle, angelegt_von, angelegt_am |
| `artikel_vorlagen` | `inventory` | native | `id` | id, tenant_id, warengruppe_id, bezeichnung, aktiv, angelegt_von, angelegt_am |
| `bestandsbuchung_schluessel` | `inventory` | native | `tenant_id`, `schluessel` | tenant_id, schluessel, bewegung_id, erstellt_am |
| `bin_locations` | `inventory` | native | `id` | id, code, warehouse_id, zone, rack, shelf, is_active, tenant_id, created_at |
| `bin_stock` | `inventory` | native | `id` | id, bin_id, article_id, batch_number, best_before_date, quantity_kg, unit_cost, last_movement_at, tenant_id |
| `charge_lineage_links` | `inventory` | native | `id` | id, tenant_id, article_id, from_charge, to_charge, process_type, quantity_share, share_percent, source_movement_id, target_movement_id, notes, created_by, created_at |
| `consignment_storage_fee_charges` | `inventory` | native | `id` | id, run_id, tenant_id, owner_partner_id, article_id, warehouse_id, charge, basis_quantity, monthly_rate, amount, currency, calculation_details, created_at |
| `consignment_storage_fee_runs` | `inventory` | native | `id` | id, tenant_id, period_month, run_type, status, idempotency_key, posting_date, currency, total_items, total_amount, journal_entry_id, created_by, note, started_at, finished_at |
| `daily_prices` | `inventory` | native | `id` | id, tenant_id, article_id, warengruppe, crop_code, price_eur_per_ton, currency, price_date, valid_from, valid_to, source_type, source_id, source_name, created_at, created_by, updated_at, updated_by |
| `drying_rule_factor_ranges` | `inventory` | native | `id` | id, rule_set_id, from_moisture_incl, to_moisture_incl, factor, created_at, tenant_id |
| `drying_rule_lookup_rows` | `inventory` | native | `id` | id, rule_set_id, moisture_pct, entzug_pct_points, loss_pct, fee_value, fee_unit, created_at, tenant_id |
| `drying_rule_sets` | `inventory` | native | `id` | id, tenant_id, crop_code, site_id, valid_from, valid_to, version, is_active, method, base_moisture_pct, rounding_mode, clamp_mode, min_moisture_pct, max_moisture_pct, start_threshold_moisture_pct, fee_basis, created_at, updated_at, created_by, updated_by, contract_id, customer_id, is_customer_specific, justification, document_id |
| `epcis_events` | `inventory` | native | `id` | id, tenant_id, event_type, event_time, biz_step, read_point, lot_id, sku, quantity, extensions, created_at |
| `harvest_acceptance_lines` | `inventory` | native | `id` | id, harvest_acceptance_id, line_number, silo_id, lot_id, qty_kg_allocated, notes, created_at, updated_at, tenant_id |
| `harvest_acceptance_positions` | `inventory` | native | `id` | id, harvest_acceptance_id, position_number, description, is_printable, is_calculable, lab_value_pct, quantity_kg, unit, price_per_unit_eur, amount_eur, calculation_formula, origin_nuts2_code, nuts_version, origin_postal_code, origin_city, origin_country_code, article_id, variety_id, created_at, updated_at, tenant_id, kategorie, behandlung |
| `harvest_acceptances` | `inventory` | native | `id` | id, acceptance_number, tenant_id, branch_id, warehouse_id, delivery_date, delivery_time, sales_rep_id, operator_id, weighing_ticket_id, cost_center_id, customer_id, contract_id, forwarder_id, intermediate_dealer_id, deviating_vat_id, article_id, variety_id, vehicle_plate, origin_nuts2_code, nuts_version, origin_postal_code, origin_city, origin_country_code, is_sustainable_biomass, release_status, provisional_invoice_number, invoice_id, invoice_number, stock_movement_id, quality_protocol_id, remarks, print_remarks_on_acceptance_note, print_remarks_on_settlement, total_net_amount_eur, total_vat_amount_eur, total_gross_amount_eur, vat_rate_percent, created_at, created_by, updated_at, updated_by, pricing_mode, price_source_id, acceptance_mode, ownership_type, vat_event, advance_payment_amount_eur, advance_payment_date |
| `harvest_control_events` | `inventory` | native | `event_no` | event_no, id, tenant_id, aggregate_id, kind, actor, idempotency_key, request_hash, payload, recorded_at |
| `inventory_auxiliary_audit` | `inventory` | native | `id` | id, tenant_id, batch_id, action, old_value, new_value, actor, reason, created_at |
| `inventory_auxiliary_batches` | `inventory` | native | `id` | id, tenant_id, inventory_count_id, batch_type, status, source_hash, payload, line_count, difference_count, preliminary_value, maker, checker, source_route, notes, created_at, updated_at |
| `inventory_count_lines` | `inventory` | native | `id` | id, inventory_count_id, article_id, expected_qty, counted_qty, difference, warehouse_id, bin_location_id, batch_number, tenant_id, created_at, updated_at |
| `inventory_counts` | `inventory` | native | `id` | id, warehouse_id, count_date, counted_by, status, total_items, discrepancies_found, approved_by, approved_at, tenant_id, created_at, updated_at |
| `inventory_lot_movements` | `inventory` | native | `id` | id, lot_id, tenant_id, movement_type, quantity, reference_id, reference_type, created_at |
| `inventory_lots` | `inventory` | native | `id` | id, tenant_id, article_id, warehouse_id, lot_number, mhd, initial_qty, current_qty, unit, status, created_at, herkunft, sperrgrund, qs_status, received_at, eudr_relevant, tkg_gramm, keimfaehigkeit_prozent, netto_kg_je_eh, saatgut_partie_id |
| `inventory_movement_types` | `inventory` | native | `movement_type` | movement_type, direction, is_delta, note, created_at |
| `inventory_stock_movements` | `inventory` | native | `id` | id, article_id, warehouse_id, movement_type, quantity, unit_cost, reference_number, notes, previous_stock, new_stock, total_cost, tenant_id, created_at, movement_number, movement_date, movement_time, unit, warehouse_location, charge, booking_user, auto_created, linked_order_id, updated_at, ownership_type, owner_partner_id, agrar_contract_id, weighing_ticket_id, storage_fee_relevant, storage_fee_start_date, storage_fee_monthly_rate, storage_fee_last_charged_until, source_document_id, source_document_type, bin_id, storno_ref, reference_type, reference_id, booked_at, booked_by |
| `lkw_annahme_queue` | `inventory` | legacy | `id` | id, tenant_id, kennzeichen, lieferant, lieferschein_nr, artikel, ankunftszeit, prioritaet, status, attachment_ids, created_at, updated_at, article_id, klaerung |
| `lot_eudr_erklaerungen` | `inventory` | native | `id` | id, tenant_id, lot_id, erklaerung_id, menge_kg, verknuepft_am, verknuepft_durch |
| `mahlbuchungen` | `inventory` | native | `id` | id, tenant_id, nummer, warehouse_id, rohware_artikel_id, rohware_menge, einheit, schwund_menge, positionen, status, buchungsdatum, bemerkung, gebucht_von, storniert_von, storniert_am, created_at |
| `material_flow_edges` | `inventory` | native | `id` | id, warehouse_id, from_node_id, to_node_id, conveyor_type, status, contamination_guard_enabled, flush_required, max_capacity_kg_h, tenant_id, created_at |
| `material_flow_nodes` | `inventory` | native | `id` | id, warehouse_id, node_type, ref_type, ref_id, code, name, status, geo_lat, geo_lng, layout_x, layout_y, tenant_id, is_active, created_at |
| `merkmal_definitionen` | `inventory` | native | `id` | id, tenant_id, schluessel, bezeichnung, datentyp, einheit, auswahlwerte, referenz_auf, merkmalsart, aktiv, angelegt_am |
| `nawaro_area_sheet_rows` | `inventory` | native | `id` | id, sheet_id, customer_name, name_1, name_2, postal_code, city, phone, fax, area_2022, area_2023, area_2024, area_2025, area_2026, row_order, tenant_id, created_at |
| `nawaro_area_sheets` | `inventory` | native | `id` | id, harvest_year_from, harvest_year_to, article_number, is_summer, is_winter, form_code, tenant_id, created_at, updated_at |
| `nawaro_contract_sheet_rows` | `inventory` | native | `id` | id, sheet_id, contract_number, customer_name, name_1, total_area, standard_quantity, delivery_count, delivery_resource, quantity_b, harvest_declaration, row_order, tenant_id, created_at |
| `nawaro_contract_sheets` | `inventory` | native | `id` | id, harvest_year, article_number, is_summer, is_winter, tenant_id, created_at, updated_at |
| `nawaro_print_notifications` | `inventory` | native | `id` | id, document_name, harvest_year, article_number, tenant_id, created_at, updated_at, debtor_from, debtor_to, delivery_option, form_code, copies, printer_name |
| `nawaro_raps_balances` | `inventory` | native | `id` | id, profile_id, booking_period, input_seed_tons, output_oil_tons, output_meal_tons, output_other_tons, allocation_oil_pct, allocation_meal_pct, heap_location, logistics_note, tenant_id, created_at |
| `nawaro_raps_certificates` | `inventory` | native | `id` | id, profile_id, scheme, certificate_number, chain_stage, valid_from, valid_until, issuer, status, tenant_id, created_at |
| `nawaro_raps_profiles` | `inventory` | native | `id` | id, article_id, article_number, article_name, harvest_year, usage_food_pct, usage_feed_pct, usage_energy_pct, usage_material_pct, thg_gco2eq_mj, yield_dt_per_ha, notes, tenant_id, created_at, updated_at |
| `nebenkostenvorgaben` | `inventory` | native | `id` | id, tenant_id, artikel_id, warengruppe_id, art, betrag, einheit, bezugsmenge, aktiv, bemerkung, erfasst_am, geaendert_am |
| `pick_list_lines` | `inventory` | native | `id` | id, pick_list_id, article_id, required_qty, picked_qty, bin_location_id, batch_number, tenant_id, created_at, bin_id, best_before_date, quantity_required, quantity_picked, unit, sort_order, status |
| `pick_lists` | `inventory` | native | `id` | id, pick_list_number, status, tour_id, order_id, notes, tenant_id, created_at, updated_at, warehouse_id, source_doc_ref, source_doc_type, strategy, created_by, completed_at |
| `preparation_list_lines` | `inventory` | native | `id` | id, list_id, article_id, required_qty, picked_qty, bin_location_id, tenant_id, created_at |
| `preparation_lists` | `inventory` | native | `id` | id, list_number, status, notes, warehouse_id, tenant_id, created_at, updated_at |
| `price_adjustment_rules` | `inventory` | native | `id` | id, article_id, warengruppe, adjustment_type, parameter_name, method, steps, effective_from, effective_to, tenant_id, created_at, created_by, updated_at, updated_by |
| `quality_protocols` | `inventory` | native | `id` | id, tenant_id, harvest_acceptance_id, protocol_number, version, moisture_pct, impurities_pct, hl_weight_kg_per_hl, protein_pct, mycotoxin_ppb, other_values, source_type, source_device_id, source_file_name, source_file_content, is_final, approved_by, approved_at, created_at, created_by, updated_at, updated_by |
| `ruestlisten` | `inventory` | native | `id` | id, tenant_id, ruestlisten_nr, auftrag_nr, status, positionen, erstellt_fuer, prioritaet, bemerkung, erstellt_am, verarbeitet_am |
| `shipping_units` | `inventory` | native | `id` | id, sscc, status, order_id, delivery_note_id, weight, contents, tenant_id, created_at, updated_at |
| `silo_cells` | `inventory` | native | `id` | id, silo_system_id, warehouse_id, zone_id, aisle_id, bin_id, cell_code, name, capacity_kg, current_material_id, current_lot_id, qs_status, contamination_risk_class, tenant_id, is_active, created_at, current_stock_kg, layout_x, layout_y, updated_at, legacy_silo_id |
| `silo_lot_movements` | `inventory` | native | `id` | id, silo_lot_id, movement_type, quantity_tons, note, tenant_id, created_at |
| `silo_lots` | `inventory` | native | `id` | id, silo_id, virtual_lot_number, source_ticket_id, source_partner_id, article_id, quantity_tons, moisture_pct, protein_pct, impurities_pct, hl_weight, status, tenant_id, created_at, updated_at |
| `silo_quality_snapshots` | `inventory` | native | `id` | id, silo_id, total_quantity_tons, moisture_avg_pct, protein_avg_pct, impurities_avg_pct, hl_weight_avg, lot_count, tenant_id, created_at |
| `silo_systems` | `inventory` | native | `id` | id, warehouse_id, system_code, name, description, tenant_id, is_active, created_at |
| `silos` | `inventory` | native | `id` | id, silo_number, name, article_id, capacity_tons, tenant_id, is_active, created_at, updated_at |
| `stock_correction_lines` | `inventory` | native | `id` | id, correction_id, article_id, old_quantity, new_quantity, difference, batch_number, tenant_id, created_at |
| `stock_corrections` | `inventory` | native | `id` | id, correction_number, warehouse_id, reason, status, notes, tenant_id, created_at, updated_at |
| `stock_item` | `inventory` | native | `id` | id, tenant_id, uom_base, lot_id, created_at, updated_at |
| `stock_locations` | `inventory` | native | `id` | id, warehouse_id, location_code, location_type, capacity, is_active, tenant_id |
| `stock_movement` | `inventory` | native | `id` | id, tenant_id, quantity, created_at, updated_at |
| `stock_movements` | `inventory` | native | `id` | id, tenant_id, article_id, warehouse_id, location_id, movement_type, quantity, reference_document, reason, performed_by, movement_date, created_at |
| `storage_fee_runs` | `inventory` | native | `id` | id, tenant_id, run_date, warehouse_id, status, total_fees, processed_lots, created_at, updated_at |
| `supply_chain_events` | `inventory` | native | `id` | id, tenant_id, ticket_id, stage, ref_type, ref_id, ref_label, event_type, status_from, status_to, menge_kg, abweichung_grund, payload, bediener, source, occurred_at, created_at |
| `vorlage_merkmale` | `inventory` | native | `vorlage_id`, `merkmal_id` | tenant_id, vorlage_id, merkmal_id, regel, pflicht, wert, reihenfolge |
| `vorlage_vorbelegungen` | `inventory` | native | `vorlage_id`, `feld` | tenant_id, vorlage_id, feld, wert, regel |
| `warehouse_aisles` | `inventory` | native | `id` | id, zone_id, warehouse_id, aisle_code, name, description, tenant_id, is_active, created_at |
| `warehouse_bins` | `inventory` | native | `id` | id, zone_id, warehouse_id, bin_code, bin_type, capacity_kg, is_active, is_blocked, block_reason, tenant_id, created_at, aisle_id |
| `warehouse_transfer_lines` | `inventory` | native | `id` | id, transfer_id, article_id, quantity, batch_number, tenant_id, created_at |
| `warehouse_transfers` | `inventory` | native | `id` | id, transfer_number, from_warehouse_id, to_warehouse_id, status, notes, tenant_id, created_at, updated_at |
| `warehouse_zones` | `inventory` | native | `id` | id, warehouse_id, zone_code, name, zone_type, description, tenant_id, is_active, created_at |
| `warehouses` | `inventory` | native | `id` | id, tenant_id, warehouse_code, name, address, is_active, created_at, updated_at, city, postal_code, country, contact_person, phone, email, warehouse_type, total_capacity, used_capacity, deleted_at |
| `weighing_measurements` | `inventory` | native | `id` | id, ticket_id, metric_key, metric_value, unit, measured_at, tenant_id, created_at |
| `weighing_ticket_lines` | `inventory` | native | `id` | id, ticket_id, article_id, quantity, unit, tenant_id, created_at |
| `weighing_tickets` | `inventory` | native | `id` | id, ticket_number, scale_id, vehicle_plate, gross_weight, tare_weight, net_weight, weighing_date, status, direction, reference_doc, tenant_id, created_at, updated_at, first_weighing_at, second_weighing_at, moisture_pct, protein_pct, impurities_pct, hl_weight, billing_weight, quality_data, contract_id, allocated_quantity_kg, allocation_status, article_group, article_id, notes, gosse, muster_nr, handwiegung, ident_nr, disposition_nr, charge_nr |

## `domain_log`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `log_tour_delivery_notes` | `platform` | native | `id` | id, tour_id, stop_id, dn_no, status, order_id, customer_ref, created_at, loaded_at, delivered_at, items_lines, items_pieces, items_weight_kg, items_volume_m3, created_at_record, tenant_id |
| `log_tour_events` | `platform` | native | `id` | id, tour_id, at, type, message, user_id, user_name, metadata_json, tenant_id |
| `log_tour_stops` | `platform` | native | `id` | id, tour_id, sequence, status, customer_id, customer_name, address_id, address_label, street, zip_code, city, country, time_window_from, time_window_to, notes, totals_json, created_at, updated_at, tenant_id |
| `log_touren` | `platform` | native | `id` | id, tour_no, date, week, type, status, notes, driver_id, vehicle_id, planned_departure_at, actual_departure_at, planned_arrival_at, actual_arrival_at, totals_json, created_at, updated_at, created_by, updated_by, tenant_id |

## `domain_logistics`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `carrier_invoice_tours` | `logistics` | native | `id` | id, tenant_id, invoice_id, tour_id, net_amount_eur, created_at |
| `carrier_invoices` | `logistics` | native | `id` | id, tenant_id, tour_id, carrier_id, invoice_number, invoice_date, net_amount_eur, tax_amount_eur, gross_amount_eur, currency, bemerkung, fibu_journal_ref, status, created_at, belegart, steuersatz |
| `epod_settlements` | `logistics` | native | `id` | id, tour_id, stop_id, settled_at, recipient_name, delivered_at, notes, tenant_id |
| `frachtbriefe` | `logistics` | native | `id` | id, tenant_id, nummer, kennzeichen, artikel, menge, absender, empfaenger, datum, status, tour_id, lieferschein_ref, created_at, updated_at |
| `freight_tariffs` | `logistics` | native | `id` | id, carrier_id, zone_from, zone_to, weight_from_kg, weight_to_kg, price_per_100kg, min_charge, tenant_id, created_at, status, storno_ts, storno_grund |
| `streckengeschaefte` | `logistics` | native | `id` | id, tenant_id, nummer, auftrag_id, beladestelle, entladestelle, spedition, tour_id, fracht_soll_eur, bemerkung, created_at, created_by, updated_at, updated_by |
| `tour_disposition_checks` | `logistics` | native | `id` | id, tour_id, checked_at, total_weight_kg, capacity_kg, utilization_pct, stops_count, result, tenant_id |
| `tour_events` | `logistics` | native | `id` | id, tour_id, event_type, event_ts, lat, lng, notes, driver_ref, tenant_id |
| `tour_stops` | `logistics` | native | `id` | id, tour_id, stop_order, address, lat, lng, customer_id, delivery_note_ref, planned_arrival, actual_arrival, status, pod_data, tenant_id, created_at, epod_status, epod_photo_ref, recipient_name |
| `tours` | `logistics` | native | `id` | id, date, vehicle_id, driver_id, status, notes, tenant_id, created_at |

## `domain_meldewesen`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `meldung_log` | `finance` | native | `id` | id, meldung_id, tenant_id, old_status, new_status, operator, fehler_grund, created_at |
| `meldungen` | `finance` | native | `id` | id, tenant_id, meldung_typ, periode, betrag_eur, waehrung, anzahl_positionen, status, fehler_grund, externe_referenz, operator, created_at, updated_at |

## `domain_mfg`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `bill_of_material` | `inventory` | native | `id` | id, tenant_id, bom_id, created_at, updated_at |
| `production_event` | `inventory` | native | `id` | id, tenant_id, event_ts, created_at, updated_at |
| `production_order` | `inventory` | native | `id` | id, tenant_id, routing_id, created_at, updated_at |

## `domain_nachweisraum`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `gobd_exporte` | `dms-compliance` | native | `id` | id, tenant_id, periode, anzahl_dokumente, status, export_pfad, fehler_grund, operator, created_at, updated_at |
| `nachweisraum_audit_log` | `dms-compliance` | native | `id` | id, dokument_id, tenant_id, old_status, new_status, operator, kommentar, created_at |
| `nachweisraum_dokumente` | `dms-compliance` | native | `id` | id, tenant_id, dokument_typ, bezeichnung, referenz_id, referenz_typ, datei_pfad, version, status, wiedervorlage_datum, operator, created_at, updated_at |

## `domain_ops`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `agent_contexts` | `inventory` | native | `id` | id, context_id, agent_id, tenant_id, delegated_roles, context_expires_at, widerrufen, erstellt_am |
| `betriebs_kennzahlen` | `inventory` | native | `id` | id, kz_id, tenant_id, kz_name, einheit, wert, periode, berechnet_am, created_at |
| `document_control_audit` | `inventory` | legacy | `id` | id, tenant_id, case_id, action, old_value, new_value, actor, reason, created_at |
| `document_control_exceptions` | `inventory` | legacy | `id` | id, tenant_id, exception_type, status, document_ref, document_number, partner_ref, partner_name, assigned_user, due_at, source_route, source_key, notes, created_at, updated_at |
| `edi_nachrichten` | `inventory` | native | `id` | id, nachricht_id, typ, absender_gln, empfaenger_gln, interchange_control_ref, empfangen_am, payload_raw, status, fehler_beschreibung, dokument_id, tenant_id, created_at |
| `edi_partner` | `inventory` | native | `id` | id, partner_id, gln, name, tenant_id, aktive_nachrichtentypen, created_at, updated_at |
| `kon_audit_log` | `inventory` | native | `audit_id` | audit_id, entity_type, entity_id, field_name, old_value, new_value, action, changed_at, changed_by, tenant_id |
| `kon_contract` | `inventory` | native | `contract_id` | contract_id, contract_no, contract_type, branch_id, clerk_id, party_id, debitor_kto, kreditor_kto, contract_date, valid_from, valid_to, quantity_type, total_quantity, unit, allow_overdelivery, status, notes, payment_terms, conditions_json, pricing_model, min_price, premium_type, premium_value, basis_reference, pricing_window_from, pricing_window_to, tenant_id, created_at, created_by, updated_at, updated_by |
| `kon_contract_fixing` | `inventory` | native | `fixing_id` | fixing_id, contract_id, line_id, fixing_no, quantity, matif_price, premium, effective_price, matif_reference, fixing_date, note, is_storniert, storniert_grund, bediener, tenant_id, created_at |
| `kon_contract_line` | `inventory` | native | `line_id` | line_id, contract_id, position_no, article_id, description1, description2, qty_contract, price_unit, unit_price, discount_pct, surcharge, rebate_type, is_bio, is_matif, tenant_id, created_at, created_by, updated_at, updated_by |
| `kon_contract_movement` | `inventory` | native | `movement_id` | movement_id, contract_id, line_id, order_no, delivery_note_no, invoice_no, movement_date, quantity, unit_price, route_no, is_invoiced, is_archived, tenant_id, created_at, created_by, settled_at, is_storniert, storno_grund |
| `kon_contract_reminder` | `inventory` | native | `reminder_id` | reminder_id, contract_id, mahnstufe, offen_menge, text, bediener, tenant_id, created_at |
| `kon_number_range` | `inventory` | native | `id` | id, contract_type, branch_id, prefix, next_number, padding, updated_at, tenant_id |
| `matif_quote` | `inventory` | native | `quote_id` | quote_id, symbol, quote_date, price, unit, source, tenant_id, created_at |
| `mobile_event_queue` | `inventory` | native | `id` | id, tenant_id, device_id, event_type, payload, sync_status, error_message, idempotency_key, created_at, processed_at, retry_count, last_attempt_at |
| `mobile_event_queue_audit` | `inventory` | native | `id` | id, tenant_id, event_id, action, actor, reason, created_at |
| `ops_bankkonten` | `inventory` | prefix | `id` | id, iban, bic, bank, kontoart, saldo, waehrung, status, ist_aktiv, created_at, updated_at, created_by, updated_by, tenant_id |
| `ops_chargen` | `inventory` | prefix | `id` | id, chargen_id, artikel, artikel_id, menge, lagerort, eingang, status, qualitaetsstatus, freigabe_datum, herkunft, bemerkungen, created_at, updated_at, created_by, updated_by, losnummer, produktbezeichnung, herstellungsdatum, rueckverfolgbar_bis_stunden, rohstoffe, lieferant_info, kunden_info, produktionsprozess, digitales_mischbuch, haccp_system, eigenkontrollen, warentrennung_qs_nicht_qs, krisenmanagement, futtermittelmonitoring, qualitaetspersonal, qs_datenbank, mhd, tenant_id, lieferanten_charge, anerkennungs_nr |
| `ops_chargen_audit` | `inventory` | prefix | `id` | id, tenant_id, charge_id, action, old_value, new_value, actor, reason, created_at |
| `ops_compliance_items` | `inventory` | prefix | `id` | id, bereich, anforderung, erfuellt, nachweis, frist, created_at, updated_at, tenant_id |
| `ops_dokument_versionen` | `inventory` | prefix | `id` | id, dokument_id, version, name, groesse, speicherpfad, aenderungsbemerkung, erstellt_am, erstellt_von, tenant_id |
| `ops_dokumente` | `inventory` | prefix | `id` | id, name, typ, kategorie, groesse, speicherpfad, mime_type, beschreibung, schlagwoerter, version, referenz_typ, referenz_id, status, hochgeladen_am, hochgeladen_von, geloescht_am, geloescht_von, created_at, updated_at, created_by, updated_by, tenant_id |
| `ops_enni_meldungen` | `inventory` | prefix | `id` | id, typ, betrieb, vvvo, datum, status, naehrstoff_n, naehrstoff_p, naehrstoff_k, created_at, updated_at, tenant_id |
| `ops_fahrer` | `inventory` | prefix | `id` | id, personalnummer, name, vorname, geburtsdatum, telefon, email, fuehrerschein, fuehrerschein_gueltig_bis, adr_bescheinigung, adr_gueltig_bis, status, aktuelles_fahrzeug_id, touren_heute, touren_woche, kilometer_heute, verfuegbar_ab, created_at, updated_at, created_by, updated_by, tenant_id |
| `ops_fahrzeug_bussgeld` | `inventory` | prefix | `id` | id, fahrzeug_id, fahrer_id, datum, ort, tatbestand, betrag_eur, faellig_am, bezahlt_am, aktenzeichen, status, notiz, created_at, updated_at, tenant_id |
| `ops_fahrzeug_schaeden` | `inventory` | prefix | `id` | id, fahrzeug_id, datum, ort, beschreibung, schadenhoehe_eur, versicherung_gemeldet, versicherungs_nr, gegner_kennzeichen, polizei_aktenzeichen, status, abgeschlossen_am, erstellt_von, created_at, updated_at, tenant_id |
| `ops_fahrzeug_status_historie` | `inventory` | prefix | `id` | id, fahrzeug_id, von_status, zu_status, grund, benutzer, km_stand, timestamp, tenant_id |
| `ops_fahrzeug_touren` | `inventory` | prefix | `id` | id, fahrzeug_id, fahrer_id, tour_nummer, start_zeit, ende_zeit, start_adresse, ziel_adresse, kilometer, status, artikel, menge, created_at, created_by, tenant_id |
| `ops_fahrzeuge` | `inventory` | prefix | `id` | id, kennzeichen, typ, marke, modell, baujahr, kilometerstand, versicherung, naechste_pruefung, naechste_inspektion, letzte_inspektion, status, tank_groesse, aktueller_tank, zulassungsdatum, abmeldedatum, created_at, updated_at, created_by, updated_by, ro_nummer, is_neu, betrieb, bereich, pol_kennzeichen, verwendung, kfz_brief_nummer, schadstoffgruppe, leistung_kw, kraftstoff, fahrgestellnummer, erstzulassung, ausstattung, fahrtenschreiber_vorhanden, ahk_vorhanden, ladekran_vorhanden, fahrer_name, fahrer_vorname, km_stand_alle_eintraege, bestellnummer, bestelldatum, haendler, zustand, kaufsumme_eur, kaufdatum, verkaufsdatum, kostenstelle, abschreibungsart, afa_jahre, afa_eur_jaehrlich, afa_eur_monatlich, leasingdauer_monate, leasinggesellschaft, leasingrate_eur, kfz_steuer_eur, kfz_steuernummer, kontierung, finanzamt, versicherungs_gesellschaft, versicherungsschein_nr, versicherung_satz_eur_monat, versicherung_haftpflicht, versicherung_kasko, naechster_tuev_termin, naechster_asu_termin, leergewicht_kg, nutzlast_kg, gesamtgewicht_kg, anhaengerlast_kg, winterreifen_vorhanden, winterreifen_eingelagert, handy_freisprecheinrichtung, handy_fabrikat, handy_rufnummer, tenant_id, drucker_name |
| `ops_flow_spine_instance_documents` | `inventory` | prefix | `id` | id, instance_id, tenant_id, process_key, document_type, document_id, relation, linked_by, created_at |
| `ops_flow_spine_instance_events` | `inventory` | prefix | `id` | id, instance_id, process_key, tenant_id, event_type, from_lifecycle_status, to_lifecycle_status, from_business_status, to_business_status, node_id, actor_id, reason_category, reason_code, reason_note, payload, created_at |
| `ops_flow_spine_instances` | `inventory` | prefix | `id` | id, case_number, process_key, label, customer_id, customer_name, subject, entry_mode, linked_document_id, linked_document_type, node_statuses, active_node_id, last_actor, last_action_label, tenant_id, created_at, updated_at, lifecycle_status, business_status, resume_node_id, resume_route, resume_payload, assigned_owner, last_activity_at, blocked_until, completion_reason_code, cancellation_reason_category, cancellation_reason_code, failure_reason_category, failure_reason_code, reason_note, closed_at, closed_by, cancelled_at, cancelled_by, failed_at, failed_by, version_no |
| `ops_foerderantraege` | `inventory` | prefix | `id` | id, nummer, programm, antragsdatum, flaeche, betrag, status, created_at, updated_at, tenant_id |
| `ops_fuhrpark_ausgehende_dokumente` | `inventory` | prefix | `id` | id, beleg_typ, formular, ziel_modul, beschreibung, aktiv, letzter_druck, created_at, updated_at, tenant_id |
| `ops_fuhrpark_rechnungen` | `inventory` | prefix | `id` | id, rechnungs_nr, datum, fahrzeug_id, fahrzeug_kennzeichen, sachkonto, kostenart, betrag_eur, notiz, created_at, updated_at, tenant_id |
| `ops_fuhrpark_terminarten` | `inventory` | prefix | `id` | id, terminart, intervall_monate, intervall_km, created_at, updated_at, tenant_id |
| `ops_labor_auftraege` | `inventory` | prefix | `id` | id, chargen_id, labor, analysen, auftragsdatum, status, created_at, updated_at, tenant_id |
| `ops_labor_proben` | `inventory` | prefix | `id` | id, probennummer, typ, artikel, datum, labor, status, created_at, updated_at, tenant_id, analysewerte, grenzwerte, bemerkung |
| `ops_pcn_meldungen` | `inventory` | prefix | `id` | id, produktname, ufi, cas_nummern, gefahrenklassen, verwendungskategorie, pcn_status, tenant_id, created_at, updated_at |
| `ops_projekt_aufgaben` | `inventory` | prefix | `id` | id, projekt_id, titel, beschreibung, verantwortlicher, faellig_am, erledigt_am, status, tenant_id, created_at, updated_at |
| `ops_projekte` | `inventory` | prefix | `id` | id, name, beschreibung, projektleiter, kunde, kunde_id, startdatum, enddatum, fortschritt, budget, ausgaben, kostenstelle, status, prioritaet, notiz, tenant_id, created_at, updated_at, created_by, updated_by |
| `ops_qs_checks` | `inventory` | prefix | `id` | id, bereich, pruefpunkt, erfuellt, bemerkung, geprueft_am, created_at, updated_at, tenant_id |
| `ops_rahmenvertraege` | `inventory` | prefix | `id` | id, nummer, partner, partner_id, typ, artikel, artikel_id, menge, restmenge, preis, laufzeit_bis, status, created_at, updated_at, created_by, updated_by, tenant_id |
| `ops_saatgut_nachbau` | `inventory` | prefix | `id` | id, betrieb, sorte, kultur, flaeche, erntejahr, gebuehr, status, created_at, updated_at, tenant_id |
| `ops_tank_bestand` | `inventory` | prefix | `id` | id, artikel, bestand_liter, kapazitaet_liter, min_bestand, letzte_befuellung, tenant_id, updated_at |
| `ops_verladungen` | `inventory` | prefix | `id` | id, kennzeichen, fahrzeug_id, fahrer, artikel, artikel_id, menge, einheit, lieferschein_nr, lieferschein_id, kunde, kunde_id, ladeort, zielort, geplanter_zeitslot, beginn_verladung, ende_verladung, datum, status, notiz, tenant_id, created_at, updated_at, created_by, updated_by |
| `ops_versicherungen` | `inventory` | prefix | `id` | id, art, versicherer, vertragsnummer, praemie, waehrung, zahlungsweise, ablauf, beginn, selbstbehalt, versicherungssumme, ansprechpartner, telefon, email, notiz, status, tenant_id, created_at, updated_at, created_by, updated_by |
| `ops_vvvo_register` | `inventory` | prefix | `id` | id, betriebsname, vvvo, bundesland, tierart, status, letzte_aktualisierung, created_at, updated_at, tenant_id |
| `ops_waagen` | `inventory` | prefix | `id` | id, standort, typ, max_kapazitaet, letzte_eichung, naechste_eichung, status, hersteller, seriennummer, installiert_am, created_at, updated_at, created_by, updated_by, tenant_id, eichamt, zertifikat_nr |
| `ops_wartung_anlagen` | `inventory` | prefix | `id` | id, name, typ, standort, hersteller, seriennummer, baujahr, letzte_wartung, naechste_wartung, wartungsintervall_monate, verantwortlicher, notiz, status, tenant_id, created_at, updated_at, created_by, updated_by |
| `ops_wartungs_protokolle` | `inventory` | prefix | `id` | id, anlage_id, datum, art, beschreibung, techniker, kosten, naechste_faellig, tenant_id, created_at, created_by |
| `ops_wiegungen` | `inventory` | prefix | `id` | id, kennzeichen, fahrer_name, artikel, brutto, tara, netto, chargennummer, lieferant, kunde, zeitstempel, waage_id, created_at, created_by, tenant_id |
| `ops_zapfungen` | `inventory` | prefix | `id` | id, kennzeichen, fahrzeug_id, fahrer, fahrer_id, artikel, menge, kilometer_stand, zapfsaeule, preis_liter, gesamtpreis, zeitstempel, notiz, tenant_id, created_at, created_by |
| `ops_zertifikate` | `inventory` | prefix | `id` | id, art, standard, nummer, gueltig_bis, audit, status, created_at, updated_at, tenant_id |
| `pos_position_override` | `inventory` | native | `override_id` | override_id, branch_id, article_id, period_key, requested_by, requested_at, reason, status, approved_by, approved_at, valid_until, comment, related_doc_type, related_doc_id, tenant_id, created_at, updated_at |
| `pos_position_rule` | `inventory` | native | `rule_id` | rule_id, scope_type, scope_id, neg_tolerance_qty, max_short_days, yellow_threshold, red_threshold, approval_required, approval_role, active_from, active_to, tenant_id, created_at, created_by, updated_at, updated_by |
| `pos_position_snapshot` | `inventory` | native | `snapshot_id` | snapshot_id, branch_id, as_of_date, period_mode, article_id, period_key, qty_buy_open, qty_sell_open, qty_net, qty_tolerance, severity, tenant_id, created_at |
| `price_hedges` | `inventory` | native | `id` | id, hedge_id, tenant_id, kontrakt_id, produkt, typ, menge_t, basis_preis_eur_t, aktueller_preis_eur_t, verfall_datum, broker_referenz, status, pnl_eur, created_at, updated_at, created_by |
| `pricing_sources` | `inventory` | native | `id` | id, source_id, tenant_id, source_data, created_at, updated_at |
| `process_e2e_chains` | `inventory` | native | `id` | id, tenant_id, ernte_annahme_id, qualitaets_protokoll_id, settlement_id, contract_id, lager_buchung_id, ap_invoice_id, chain_data, is_complete, completeness_pct, created_at, updated_at |
| `production_operation_audit` | `inventory` | native | `id` | id, tenant_id, operation_id, action, old_value, new_value, actor, reason, created_at |
| `production_operations` | `inventory` | native | `id` | id, tenant_id, operation_type, status, source_type, source_ref, source_number, source_route, work_center, article_ref, article_name, batch_ref, quantity, unit, assigned_user, planned_at, notes, created_at, updated_at |
| `quality_lot_profiles` | `inventory` | native | `id` | id, lot_id, tenant_id, acceptance_id, contract_id, protocol_id, moisture_pct, impurities_pct, protein_pct, hl_weight, overall_grade, price_deduction_pct, approval_status, schema_version, created_at, updated_at |
| `quality_release_decisions` | `inventory` | native | `id` | id, lot_id, tenant_id, protocol_id, decision, decided_by, decided_at, reason, price_deduction_applied_pct, schema_version, created_at |
| `recent_documents` | `inventory` | native | `id` | id, tenant_id, user_id, screen_id, document_id, document_type, document_number, partner_id, partner_name, title, route, required_role, opened_at, expires_at |
| `reklamationen` | `inventory` | native | `id` | id, reklamation_id, tenant_id, lieferant_id, typ, positionen, zustaendiger, frist_datum, kontrakt_id, status, crm_referenz, dms_referenzen, gobd_beleg_id, audit_trail, erstellt_am, updated_at, reklamation_nr |
| `service_anfrage_rueckmeldungen` | `inventory` | native | `id` | id, tenant_id, anfrage_id, text, bewertet_von, bewertung, erstellt_von, created_at |
| `service_anfragen` | `inventory` | native | `id` | id, tenant_id, nummer, kunde, betreff, beschreibung, prioritaet, kategorie, status, datum, abschluss_grund, abschluss_notiz, abgeschlossen_am, erstellt_von, created_at, updated_at |
| `strecke_speditionen_frachttarife` | `inventory` | native | `id` | id, plz_von, plz_bis, spediteur, preis_eur_t, aktiv, notiz, created_at, updated_at, created_by, updated_by, tenant_id |
| `tank_adapter_audit` | `inventory` | native | `id` | id, tenant_id, intake_id, action, actor, reason, payload_hash, created_at |
| `tank_adapter_intake` | `inventory` | native | `id` | id, tenant_id, adapter_key, external_id, payload, payload_hash, status, validation_errors, rule_result, zapfung_id, delivery_handover_id, retry_count, received_at, processed_at, updated_at |
| `tank_delivery_note_outbox` | `inventory` | native | `id` | id, tenant_id, intake_id, event_type, idempotency_key, payload, status, created_at, delivered_at, error_message |
| `waage_import_entries` | `inventory` | native | `id` | id, tenant_id, waage_id, raw_text, status, error, ticket_id, retry_count, created_by, created_at |
| `wf_trigger_log` | `inventory` | native | `id` | id, tenant_id, entity_type, entity_id, trigger_status, actions, result, error_detail, fired_at |

## `domain_portal`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `customer_contracts` | `crm` | native | `id` | id, tenant_id, customer_id, article_id, article_number, article_name, contract_number, contract_price, list_price, unit, total_quantity, remaining_quantity, status, valid_from, valid_until, notes, created_at, updated_at, created_by |
| `customer_order_history` | `crm` | native | `id` | id, tenant_id, customer_id, article_id, last_order_date, last_order_quantity, last_order_id, total_orders, total_quantity, average_quantity, created_at, updated_at |
| `customer_order_items` | `crm` | native | `id` | id, order_id, article_id, article_number, article_name, quantity, unit, unit_price, total_price, price_source, contract_id, pre_purchase_id, quantity_from_credit, quantity_at_list_price |
| `customer_orders` | `crm` | native | `id` | id, tenant_id, customer_id, customer_number, customer_name, order_number, order_date, status, total_net, total_gross, delivery_address, delivery_date_requested, customer_notes, internal_notes, created_at, updated_at, idempotency_key |
| `customer_pre_purchases` | `crm` | native | `id` | id, tenant_id, customer_id, article_id, article_number, article_name, pre_purchase_number, pre_purchase_price, current_list_price, unit, total_quantity, remaining_quantity, payment_date, payment_reference, valid_until, is_active, notes, created_at, updated_at |
| `empfehlungen` | `crm` | native | `id` | id, tenant_id, customer_id, typ, prioritaet, titel, beschreibung, cta_label, cta_ziel, kontext_schluessel, kontext_wert, artikel_id, betrag_indikativ, gueltig_bis, herkunft, modell, gesehen_am, gesehen_von, erzeugt_von, erzeugt_am |
| `erklaerungsarten` | `crm` | native | `id` | id, tenant_id, schluessel, fassung, bezeichnung, vordruck, wortlaut, wortlaut_sha256, gueltigkeit, wirkung, erneut_einholen, angelegt_von, angelegt_am, abgeloest_am, abgeloest_von, original, original_dateiname, original_sha256 |
| `kundenerklaerungen` | `crm` | native | `id` | id, tenant_id, customer_id, art_id, schluessel, fassung, wortlaut_sha256, erntejahr, angaben, eingang, unterzeichner, erklaert_am, erfasst_von, erfasst_am, scan, scan_dateiname, scan_sha256, widerrufen_am, widerrufen_von, widerrufen_grund |
| `kundenzugaenge` | `crm` | native | `id` | id, tenant_id, subject, customer_id, rolle, gueltig_bis, angelegt_von, angelegt_am, widerrufen_von, widerrufen_am, schlag_ids |
| `lohndienst_auftraege` | `crm` | native | `id` | id, tenant_id, customer_id, typ, status, schlag_ids, schlag_beschreibung, flaeche_ha, wunsch_datum, geplant_datum, getreide_art, menge_dt, tierart, tiere_anzahl, psm_mittel, kultur, anmerkung, innendienst_notiz, preis_indikativ_eur, dienstleister_subject, version, angelegt_von, angelegt_am, geaendert_von, geaendert_am |
| `lohndienst_ereignisse` | `crm` | native | `id` | id, tenant_id, auftrag_id, aktion, von_status, nach_status, version, akteur, kanal, idempotenz_schluessel, anfrage_hash, daten, erfasst_am |
| `mandant_unterlagen` | `crm` | native | `id` | id, tenant_id, art, bezeichnung, system, nummer, aussteller, gueltig_von, gueltig_bis, erntejahr, dateiname, inhalt, groesse, sha256, angelegt_von, angelegt_am, zurueckgezogen_am, zurueckgezogen_von, zurueckgezogen_grund |

## `domain_pos`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `payment_methods` | `finance` | native | `id` | id, tenant_id, method_code, name, is_active, created_at, updated_at |
| `pos_ebelege` | `finance` | native | `id` | id, tenant_id, bon_id, belegnummer, empfaenger, zustimmung_am, zustimmung_erfasst_von, message_id, versendet_am |
| `pos_gutschein_bewegungen` | `finance` | native | `id` | id, tenant_id, gutschein_id, art, betrag, vorgang, erstellt_am, erstellt_von |
| `pos_gutscheine` | `finance` | native | `id` | id, tenant_id, code, wert, gueltig_bis, kasse, vorgang, ausgegeben_am, ausgegeben_von |
| `pos_kassenbewegungen` | `finance` | native | `id` | id, tenant_id, kassentag_id, vorgang, art, zweck, betrag, grund, erstellt_von, erstellt_am, lfd |
| `pos_klaerfaelle` | `finance` | native | `id` | id, tenant_id, beleg_id, offline_id, anlass, text, erstellt_am, erledigt_am, erledigt_von, erledigung |
| `pos_tagesabschluesse` | `finance` | native | `id` | id, tenant_id, kasse_id, datum, status, z_bon_nr, tse_signatur, tse_serial, dsfinvk_export_pfad, umsatz_brutto_eur, fehler_grund, operator, created_at, updated_at, z_nr, simuliert, anfangsbestand, umsatz_bar, umsatz_karte, einlagen, entnahmen, soll_bestand, gezaehlt, differenz, karte_abgerechnet, begruendung, zaehlung, vorgaenge, steuern, abgeschlossen_von, abgeschlossen_am, journal_id, gutscheine_ausgegeben, gutscheine_eingeloest |
| `pos_tagesabschluss_log` | `finance` | native | `id` | id, abschluss_id, tenant_id, old_status, new_status, operator, created_at |
| `pos_transit_abgleiche` | `finance` | native | `id` | id, tenant_id, bewegung_id, statement_line_id, betrag, journal_id, bestaetigt_von, bestaetigt_am, folge |
| `pos_transit_storni` | `finance` | native | `id` | id, tenant_id, abgleich_id, grund, journal_id, storniert_von, storniert_am |
| `pos_tse_ausfaelle` | `finance` | native | `id` | id, tenant_id, kasse, beginn, ende, grund, vorgaenge |
| `promotions` | `finance` | native | `id` | id, tenant_id, name, promo_type, article_id, article_group, discount_value, min_quantity, valid_from, valid_to, is_active, created_at, updated_at |

## `domain_pricing`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `discount_rules` | `finance` | native | `id` | id, tenant_id, role, discount_percent, bezeichnung, is_active, valid_from, valid_until, created_at, updated_at |
| `price_list_items` | `finance` | native | `id` | id, price_list_id, article_id, article_number, unit_price, min_quantity, max_quantity, discount_percent, valid_from, valid_until, tenant_id |
| `price_lists` | `finance` | native | `id` | id, tenant_id, name, description, currency, price_list_type, valid_from, valid_until, is_active, created_at, updated_at |
| `staffelrabatt_artikel` | `finance` | native | `staffelrabatt_id`, `artikel_id` | staffelrabatt_id, artikel_id, tenant_id, created_at |
| `staffelrabatte` | `finance` | native | `id` | id, tenant_id, artikel_id, artikelgruppe, kunden_id, kundengruppe, gueltig_von, gueltig_bis, stufen, bezeichnung, status, created_at, updated_at |

## `domain_procurement`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `proc_bestellung_status_log` | `procurement` | native | `id` | id, bestellung_id, tenant_id, old_status, new_status, operator, reason, created_at |
| `proc_purchase_orders` | `procurement` | native | `id` | id, tenant_id, status |
| `proc_rechnungspruefungen` | `procurement` | native | `id` | id, bestellung_id, tenant_id, rechnungs_nr, bestell_wert_eur, we_menge, rechnungs_betrag_eur, abweichung_pct, status, freigabe_operator, freigabe_grund, created_at |
| `proc_wareneingaenge` | `procurement` | native | `id` | id, bestellung_id, tenant_id, menge_erhalten, einheit, lager_id, qs_status, gebucht_am, operator, created_at |
| `procurement_match_results` | `procurement` | native | `id` | id, tenant_id, po_id, gr_id, ap_invoice_id, match_status, qty_po, qty_gr, qty_ap, price_po, price_ap, qty_tolerance_pct, price_tolerance_pct, discrepancy_reason, matched_by, matched_at, created_at, wareneingang_ids, eingangsrechnung_ids |

## `domain_reporting`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `l3_bonus_run_lines` | `finance` | native | `id` | id, tenant_id, run_id, line_no, dimension_id, dimension_name, document_count, basis_amount, bonus_amount, currency, created_at |
| `l3_bonus_runs` | `finance` | native | `id` | id, tenant_id, report_id, from_date, to_date, rate_pct, status, total_basis, total_bonus, currency, correction_of, reason, actor, created_at |
| `l3_report_audit` | `finance` | native | `id` | id, tenant_id, report_id, action, actor, reason, parameter_hash, created_at |
| `l3_report_facts` | `finance` | native | `id` | id, tenant_id, source_type, source_ref, source_number, source_route, occurred_on, fact_type, representative_id, representative_name, customer_id, customer_name, article_id, article_name, article_group_id, article_group_name, batch_id, batch_name, harvest_id, harvest_name, route_id, route_name, quantity, net_amount, gross_amount, currency, payload_hash, created_at |
| `query_center_audit` | `finance` | native | `id` | id, tenant_id, definition_id, action, actor, reason, payload_hash, created_at |
| `query_definitions` | `finance` | native | `id` | id, tenant_id, owner_id, name, data_product_id, selected_fields, filter_spec, aggregations, is_favorite, created_at, updated_at |

## `domain_sales`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `blanket_order_releases` | `crm` | native | `id` | id, tenant_id, blanket_order_id, release_quantity, release_date, sales_order_ref, status |
| `blanket_orders` | `crm` | native | `id` | id, tenant_id, customer_id, article_id, total_quantity, unit_price, valid_from, valid_to, status, created_at |
| `sales_ab_status_log` | `crm` | prefix | `id` | id, auftrag_id, tenant_id, old_status, new_status, operator, reason, created_at |
| `sales_lieferschein_close_log` | `crm` | prefix | `id` | id, lieferschein_id, tenant_id, aktion, operator, zeitstempel, created_at |
| `sales_preisabweichungen` | `crm` | prefix | `id` | id, auftrag_id, tenant_id, artikel_id, angebots_preis, rechnungs_preis, abweichung_pct, status, freigabe_operator, freigabe_grund, created_at |
| `sales_returns` | `crm` | prefix | `id` | id, tenant_id, return_number, customer_id, customer_name, delivery_note_reference, invoice_reference, reason, return_type, status, notes, created_at, updated_at |

## `domain_shared`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `admin_api_keys` | `platform` | native | `id` | id, tenant_id, key_hash, name, scopes, expires_at, is_active, last_used_at, created_at, updated_at |
| `admin_connector_configs` | `platform` | native | `id` | id, tenant_id, config_code, name, connector_type, status, auth_type, credentials, scopes, mapping, retry_policy, rate_limit_per_minute, last_health_at, last_error, created_at, updated_at |
| `admin_connector_events` | `platform` | native | `id` | id, tenant_id, connector_id, event_type, status, message, payload, retry_count, next_retry_at, created_at |
| `admin_device_mappings` | `platform` | native | `id` | id, tenant_id, device_id, document_type, process_code, output_format, copies, is_default, settings, created_at, updated_at |
| `admin_devices` | `platform` | native | `id` | id, tenant_id, device_type, name, vendor, model, station_code, connection_uri, capabilities, is_active, created_at, updated_at |
| `admin_mobile_devices` | `platform` | native | `id` | id, tenant_id, device_code, name, device_type, ownership_type, platform, os_version, app_version, station_id, scan_profile_id, status, last_sync_at, capabilities, settings, is_active, created_at, updated_at |
| `admin_output_profiles` | `platform` | native | `id` | id, tenant_id, profile_code, name, document_type, process_code, template_id, device_id, output_channel, archive_mode, archive_retention_days, is_active, settings, created_at, updated_at |
| `admin_output_template_versions` | `platform` | native | `id` | id, tenant_id, template_id, version_no, content, metadata, change_note, created_by, created_at |
| `admin_output_templates` | `platform` | native | `id` | id, tenant_id, template_code, name, document_type, output_format, language, is_active, current_version, created_at, updated_at |
| `admin_report_permissions` | `platform` | native | `id` | id, tenant_id, role_id, report_key, can_view, can_export, allowed_scopes, filters, active, created_at, updated_at |
| `admin_routing_rules` | `platform` | native | `id` | id, tenant_id, rule_code, name, document_type, process_code, priority, is_active, station_id, device_id, output_profile_id, conditions, actions, created_at, updated_at |
| `admin_scan_profiles` | `platform` | native | `id` | id, tenant_id, profile_code, name, source_type, target_action, is_active, barcode_formats, parse_rules, validation_rules, error_mode, created_at, updated_at |
| `admin_station_devices` | `platform` | native | `id` | id, tenant_id, station_id, device_id, device_role, priority, is_fallback, settings, created_at, updated_at |
| `admin_stations` | `platform` | native | `id` | id, tenant_id, station_code, name, station_type, location_name, is_active, settings, created_at, updated_at |
| `agent_autonomy_decisions` | `platform` | native | `id` | id, tenant_id, agent_id, capability, subject_id, policy_version, policy_hash, outcome, risk, reasons, decided_at |
| `agent_delegations` | `platform` | native | `id` | id, tenant_id, agent_id, capability, owner, max_brutto, valid_until, created_at, revoked_at, revoked_by, revoke_reason |
| `agent_policy_approvals` | `platform` | native | `id` | id, tenant_id, policy_id, version, content_hash, approved_by, approved_at, note, revoked_at, revoked_by, revoke_reason |
| `agent_quality_events` | `platform` | native | `id` | id, tenant_id, agent_id, capability, kind, subject_id, detail, recorded_by, recorded_at |
| `agent_workflow_zwischenstaende` | `platform` | native | `tenant_id`, `workflow`, `thread_id` | tenant_id, workflow, thread_id, zustand, aktualisiert_am |
| `agrar_sorten` | `platform` | legacy | `id` | id, tenant_id, variety_number, name, description, crop_type, zuechter, zulassungsjahr, reifezahl, qualitaetsgruppe, aktiv, created_at, updated_at, bsa_kennung, bsa_nr, upov_code, art_botanisch, eu_katalog_kennung, stv_zahlencode, sortenschutz_art, schutzinhaber, bsa_status, bsa_gueltig_bis, bsa_quelle_stand, katalog_eintrag_id |
| `amendment_templates` | `platform` | native | `id` | id, code, name, description, body_markdown, sections_schema, is_active, created_at |
| `api_keys` | `platform` | native | `id` | id, tenant_id, name, key_prefix, key_hash, scopes, ip_allowlist, rate_limit_per_minute, expires_at, last_used_at, status, created_by, revoked_at, created_at, updated_at |
| `artikel_bestandteile_def` | `platform` | native | `id` | id, tenant_id, bestandteil_nr, bezeichnung, einheit, grenzwert_min, grenzwert_max, nutzung, typ_schad_naehr, waage_qualitaet_nr, aktiv, created_at |
| `artikel_bestandteile_zuordnung` | `platform` | native | `id` | id, tenant_id, artikel_nr, bestandteil_nr, sollwert, created_at |
| `artikel_folgeartikel` | `platform` | native | `id` | id, tenant_id, artikel_nr, folge_artikel_nr, gueltig_ab, gueltig_bis, grund, automatisch_ersetzen, aktiv, created_at |
| `artikel_gebindefaktoren` | `platform` | native | `id` | id, tenant_id, einheit_kuerzel, stufe, artikel_id, faktor1, faktor2, faktor3, faktor4, geaendert_von, created_at, updated_at, gueltig_ab, gueltig_bis |
| `artikel_inventurgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, inventur_zyklus, naechste_inventur, aktiv, created_at |
| `artikel_mengeneinheiten` | `platform` | native | `id` | id, tenant_id, einheit_kuerzel, bezeichnung, basis_einheit, umrechnungsfaktor, dezimalstellen, aktiv, created_at, nummer, langtext, iso_name, datanorm_kurz, statistikkennzeichen, preisbezug_einheit, preisbezug_menge, un_code, gebindetyp, ergebniseinheit, faktorherkunft, faktor1, faktor2, faktor3, faktor4, lvs_relevanz, lvs_default_lokalitaet |
| `artikel_mengeneinheitengruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv, created_at, abrechnung_einheit, verpackung_einheit, transport_einheit |
| `artikel_sperren` | `platform` | native | `id` | id, tenant_id, artikel_id, sperrgrund, gesperrt_bis, bemerkung, gesperrt_am, status |
| `artikel_stoffstrom` | `platform` | native | `id` | id, tenant_id, artikel_nr, anbauland, rohstoff_kategorie, co2_aequivalent_kg_per_t, thg_wert, nachhaltig, iscc_zertifiziert, red_konform, gueltig_ab, gueltig_bis, bemerkung, created_at, updated_at |
| `audit_evidence` | `platform` | native | `tenant_id`, `audit_entry_id` | audit_entry_id, tenant_id, aggregate_type, aggregate_id, action, evidence_refs, schema_version, created_at |
| `audit_logs` | `platform` | native | `id` | id, timestamp, user_id, user_email, tenant_id, action, entity_type, entity_id, changes, ip_address, user_agent, correlation_id, prev_hash, hash |
| `beleg_vordrucke` | `platform` | native | `id` | id, tenant_id, name, kategorie, beschreibung, papierformat, ausrichtung, layout, beispieldaten, aktiv, created_at, updated_at |
| `betriebsstaetten` | `platform` | native | `id` | id, tenant_id, filial_nr, bezeichnung, ist_zentrale, zentrale_filial_nr, ident_untergrenze, ident_obergrenze, strasse, plz, ort, land, telefon, email, aktiv, created_at |
| `blockchain_anchors` | `platform` | native | `anchor_id` | anchor_id, tenant_id, subject_type, subject_ref, network_profile, payload_hash_algorithm, canonical_payload_hash, private_payload_hash, anchor_payload, adapter_hint, status, evidence_ref, created_at, updated_at |
| `branches` | `platform` | native | `id` | id, tenant_id, branch_number, name, address, is_active, created_at, updated_at |
| `calendar_ics_tokens` | `platform` | native | `id` | id, tenant_id, user_ref, token_hash, active, created_at, rotated_at |
| `calendar_items` | `platform` | native | `id` | id, tenant_id, source, source_key, layer, item_type, title, starts_at, ends_at, all_day, status, object_type, object_id, object_screen_id, object_route, payload, created_at, updated_at, owner_id, team_id, visibility, response_status |
| `calendar_team_memberships` | `platform` | native | `id` | id, tenant_id, team_id, user_ref, role, active, created_at |
| `channel_process_threads` | `platform` | native | `thread_id` | thread_id, kanal, tenant_id, process_definition_key, command_name, aggregate_type, aggregate_id, rolle, issuer_type, employee_ref, channel_user_id, request_payload, status, execution, approval_requirement, approval_record, message, is_active, created_at, updated_at |
| `channel_thread_audit_items` | `platform` | native | `id` | id, thread_id, position, audit_type, payload, recorded_at, created_at, tenant_id |
| `connectors` | `platform` | native | `id` | id, tenant_id, connector_key, connector_type, display_name, config_json, secrets_encrypted, is_active, created_at, updated_at |
| `contract_amendments` | `platform` | native | `id` | id, contract_id, type, reason, status, changes, tenant_id, created_by, created_at |
| `crm_vertreter` | `platform` | native | `id` | id, tenant_id, vertreter_nr, name, vorname, kuerzel, telefon, email, vertretergruppe_nr, provisionsgruppe_nr, gebiet, aktiv, created_at, updated_at |
| `crm_vertretergruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, aktiv, created_at |
| `dauerauftraege` | `platform` | native | `id` | id, tenant_id, da_nr, kunden_nr, bezeichnung, da_anfang, da_naechster, da_ende, perioden_typ, perioden_wert, aktiv, letzter_lauf, erstellt_von, created_at |
| `dauerauftrag_ausfuehrungen` | `platform` | native | `id` | id, tenant_id, dauerauftrag_id, ausfuehrungs_datum, belegnummer, status, created_at |
| `dauerauftrag_positionen` | `platform` | native | `id` | id, tenant_id, dauerauftrag_id, pos_nr, artikel_nr, menge, mengeneinheit, preis_eur, created_at |
| `dienst_ankuendigung_empfaenger` | `platform` | native | `id` | id, tenant_id, email, name, funktion, aktiv, angelegt_von, angelegt_am, beendet_von, beendet_am |
| `dienst_ankuendigung_kenntnisnahmen` | `platform` | native | `id` | id, tenant_id, ankuendigung_id, zur_kenntnis_von, zur_kenntnis_am |
| `dienst_ankuendigung_versand` | `platform` | native | `id` | id, tenant_id, empfaenger_id, ankuendigung_id, status, message_id, fehler, versucht_am |
| `dienst_ankuendigungen` | `platform` | native | `id` | id, bereich, art, lohn_parameter_id, titel, text, wert_alt, wert_neu, einheit, gueltig_ab, anwendbar_ab_periode, rueckwirkend, rueckrechnung_grundlage, quelle_fundstelle, veroeffentlicht_von, veroeffentlicht_am |
| `direct_debit_items` | `platform` | native | `id` | id, run_id, debitor_name, iban, bic, mandate_id, amount, verwendungszweck, status, created_at, tenant_id, debitor_id, currency |
| `dispatchers` | `platform` | native | `id` | id, name, code, email, phone, is_active, tenant_id, created_at, updated_at |
| `dms_inbox` | `platform` | native | `id` | id, dms_document_id, dms_url, ocr_text, parsed_fields, confidence, status, created_at, tenant_id |
| `entity_notes` | `platform` | native | `id` | id, tenant_id, entity_type, entity_id, body, mentions, created_by, created_at, updated_at, deleted_at |
| `erloeskennziffern` | `platform` | native | `id` | id, tenant_id, ekz_nr, bezeichnung, aktiv, created_at |
| `erloeskontenzuordnung` | `platform` | native | `id` | id, tenant_id, ekz_id, gueltig_ab, steuerschluessel, erlösklasse, steuergruppe, buchungsklasse, konto_erloese, konto_aufwand, konto_umsatzsteuer, konto_vorsteuer, created_at |
| `farmers` | `platform` | native | `id` | id, tenant_id, farmer_number, first_name, last_name, full_name, email, phone, farmer_type, status, portal_access_enabled, created_at, updated_at |
| `feeding_feed_analysis_findings` | `platform` | native | `id` | id, tenant_id, analysis_id, code, severity, message, nutrient_code, observed_value, acknowledged, created_at |
| `feeding_feed_analysis_revisions` | `platform` | native | `id` | id, tenant_id, analysis_id, revision, snapshot, reason, changed_by, changed_at |
| `feeding_feed_analysis_values` | `platform` | native | `id` | id, tenant_id, analysis_id, nutrient_code, original_value, original_unit_code, canonical_value, canonical_unit_code, basis, value_status, method, detection_limit, confidence, source_ref, revision, created_at, created_by |
| `fibu_geschaeftsjahre` | `platform` | native | `id` | id, tenant_id, jahr_nr, bezeichnung, datum_beginn, datum_ende, kleinstes_datum, groesstes_datum, warndatum_von, warndatum_bis, anzahl_perioden_ware, anzahl_perioden_fibu, journal_nummernkreis, status, created_at |
| `fibu_perioden` | `platform` | native | `id` | id, tenant_id, jahr_nr, periode_nr, bezeichnung, datum_von, datum_bis, typ, gesperrt, created_at |
| `fibu_zahlungsmeldungen` | `platform` | native | `id` | id, tenant_id, meldungs_nr, kunden_nr, rechnungs_nr, zahlungsdatum, zahlungsbetrag_eur, skonto_betrag_eur, skonto_erlaubt, teilzahlung, aus_fibu, status, verarbeitet_am, created_at |
| `finance_followup_exports` | `platform` | native | `id` | id, tenant_id, kind, run_id, record_count, dms_document_id, dms_view_url, params_json, created_at |
| `forderungsgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, konto_forderungen, konto_verbindlichkeiten, konto_sammel_1, konto_sammel_2, konto_sammel_3, aktiv, created_at |
| `funktionale_gruppen` | `platform` | native | `id` | id, tenant_id, gruppenart, schluessel, bezeichnung, aktiv, angelegt_am |
| `futtermittel_einzelfutter` | `platform` | native | `id` | id, tenant_id, artikel_nummer, name, art, herkunft, lieferant, protein, energie, faser, fett, asche, trockensubstanz, gvo_status, qs_milch, gmp_plus, bio_zertifiziert, verfuegbar_t, einheit, min_bestand_t, preis_pro_t, aktiv, created_at, updated_at, inventory_article_id, feed_kind, species_scope, conservation_method, approval_status, valid_from, valid_until, revision, created_by, updated_by |
| `futtermittel_haccp_plaene` | `platform` | native | `id` | id, tenant_id, bezeichnung, gueltigkeit_von, gueltigkeit_bis, gefahrenanalyse, ccp_liste, ueberwachung, korrekturen, verifizierung, aktiv, erstellt_am, geaendert_am |
| `futtermittel_mischfutter` | `platform` | native | `id` | id, tenant_id, produkt_code, name, tierart, leistungsstufe, protein, energie, beschreibung, aktiv, created_at, updated_at |
| `futtermittel_produktionsauftraege` | `platform` | native | `id` | id, tenant_id, chargen_id, rezept_id, rezept_name, menge_t, status, bestands_abzug_erfolgt, erstellt_von, freigegeben_von, freigegeben_am, fertig_am, bemerkung, created_at, updated_at, verbrauch, charge_id, fibu_journal_ref |
| `futtermittel_qs_pruefpunkte` | `platform` | native | `id` | id, tenant_id, periode, kategorie, punkt_nr, bezeichnung, anforderung, bestaetigt, abweichung, massnahme, bestaetigt_am, bestaetigt_von, erstellt_am |
| `futtermittel_rezept_komponenten` | `platform` | native | `id` | id, rezept_id, einzelfutter_id, komponente_name, anteil, min_anteil, max_anteil, sortierung, tenant_id, zusatzstoff_kennnummer, zusatzstoff_funktion, zusatzstoff_gehalt, zusatzstoff_einheit |
| `futtermittel_rezepte` | `platform` | native | `id` | id, tenant_id, rezept_code, name, tierart, mischfutter_id, version, protein_ziel, energie_ziel, bemerkung, aktiv, gueltig_ab, gueltig_bis, created_at, updated_at, futtermittelart, haltbarkeit_tage, gebrauchsanweisung |
| `futtermittel_rezepturgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, tierart, nutzungsrichtung, aktiv, created_at |
| `futtermittel_schnellerfassung` | `platform` | native | `id` | id, tenant_id, bezeichnung, rezept_id, rezept_name, standard_menge_t, ziel_lager_id, abteilung, letzter_einsatz, anzahl_auftraege, aktiv, created_at |
| `futtermittel_vlog_meldungen` | `platform` | native | `id` | id, tenant_id, rezeptur_id, meldedatum, menge_kg, rohstoff_liste, gvo_frei, zertifikat_nr, status, notiz, erstellt_am, geaendert_am |
| `geno_ergebnisverwendung_protokoll` | `platform` | native | `id` | id, tenant_id, lauf_id, aktion, von_status, nach_status, akteur, zeitpunkt, bemerkung |
| `geno_ergebnisverwendungen` | `platform` | native | `id` | id, tenant_id, geschaeftsjahr, profil_version, status, eingaben, vorschlag, beschluss, rueckverguetung_journal_id, vorweg_journal_id, beschluss_journal_id, angelegt_von, angelegt_am, geaendert_am |
| `geno_guthabenbewegungen` | `platform` | native | `id` | id, tenant_id, mitglieds_id, datum, art, betrag, journal_entry_id, quelle_id, bemerkung, erfasst_von, erfasst_am |
| `geno_kontenrollen` | `platform` | native | `tenant_id`, `rolle` | tenant_id, rolle, account_number, geaendert_von, geaendert_am |
| `geno_mitgliederabrechnungen` | `platform` | native | `id` | id, tenant_id, lauf_id, mitglieds_id, art, zufluss_datum, basis, satz, brutto, freigestellt, kapitalertragsteuer, solidaritaetszuschlag, kirchensteuer, netto, zuschreibung, auszahlung, hinweis |
| `geno_satzungsprofile` | `platform` | native | `id` | id, tenant_id, version, gueltig_ab, profil, beschluss_datum, beschluss_organ, quelle, erfasst_von, erfasst_am |
| `geno_steuerprofile` | `platform` | native | `tenant_id`, `mitglieds_id`, `gueltig_ab` | tenant_id, mitglieds_id, gueltig_ab, kirchensteuersatz, freistellungsauftrag, nv_bescheinigung_bis, kirchensteuermerkmal_abgefragt, erfasst_von, erfasst_am |
| `genossenschaft_anteilsbewegungen` | `platform` | native | `id` | id, tenant_id, mitglieds_id, bewegungstyp, anzahl_anteile, wert_eur, datum, bemerkung, gegen_mitglieds_id, journal_entry_id, erfasst_durch, created_at |
| `genossenschaft_mitglieder` | `platform` | native | `id` | id, tenant_id, mitglieds_nr, name, adresse, eintrittsdatum, austrittsdatum, anteilswert_eur, status, iban, bank_name, created_at, business_partner_id |
| `governance_abstimmungen` | `platform` | native | `tenant_id`, `beschluss_id`, `organ` | tenant_id, beschluss_id, organ, gremium_id, sitzung_id, mitglieder, mitwirkende_mandate, mitwirkende, ja, nein, enthaltung, ungueltig, beschlussfaehig, angenommen, grund, erfasst_von, erfasst_am |
| `governance_beschluesse` | `platform` | native | `id` | id, tenant_id, gegenstand, geschaeftsjahr, satzungsprofil_id, verfahren, beschluss_datum, inhalt, inhalt_hash, prozess_referenz, abschluss_hash, ersetzt_beschluss, ersetzungsart, status, ergebnis, bedingungen, wirksam_ab, erfasst_von, erfasst_am, bestaetigt_von, bestaetigt_am, ausgefuehrt_von, ausgefuehrt_am, ausfuehrung |
| `governance_beschluss_ereignisse` | `platform` | native | `id` | id, tenant_id, beschluss_id, von, nach, akteur, bemerkung, zeitpunkt |
| `governance_gremien` | `platform` | native | `id` | id, tenant_id, organ, bezeichnung, gueltig_ab, gueltig_bis, erfasst_von, erfasst_am |
| `governance_mandate` | `platform` | native | `id` | id, tenant_id, gremium_id, person_name, partner_id, mitglieds_id, identitaet, funktion, wahlbezirk, stimmrecht, amtsbeginn, amtsende, bestellungsnachweis, erfasst_von, erfasst_am |
| `governance_nachweise` | `platform` | native | `id` | id, tenant_id, art, geschaeftsjahr, abschluss_hash, rolle, aussteller, artifact_id, sha256, erfasst_von, erfasst_am |
| `governance_sitzungen` | `platform` | native | `id` | id, tenant_id, art, datum, gremien, veranlasst_von_mandat, widerspruch, protokoll_nummer, protokoll_artifact_id, protokoll_sha256, erfasst_von, erfasst_am |
| `grundfutter_analysen` | `platform` | native | `id` | id, tenant_id, labor, probe_nr, auftragsnummer, kundennummer, bezeichnung, probenart, erntetermin, eingangsdatum, analyse_datum, probenahme_ort, schnitt, quelle_datei, aussehen, geruch, ph_wert, trockensubstanz_os, rohprotein_ts, rohfaser_ts, rohfett_ts, rohasche_ts, gesamtzucker_ts, sand_ts, nfc_ts, adfom_ts, andfom_ts, adl_ts, hemicellulose_ts, gasbildung_ts, omd_ts, me_rind_gfe2008_ts, nel_ts, me_gfe2023_ts, bruttoenergie_ts, strukturwert_ts, nxp_ts, nxp_udp_ts, rnb_ts, rnb_udp_ts, reineiweis_ts, anteil_reineiweis_ts, xp_fraktion_a_ts, xp_fraktion_b1_ts, xp_fraktion_b2_ts, xp_fraktion_b3_ts, xp_fraktion_c_ts, udp2_ts, udp5_ts, udp8_ts, sidp_ts, sidlys_ts, sidmet_ts, rmd_ts, cp_abbau_a_ts, cp_abbau_b_ts, cp_abbau_c_ts, cp_abbau_lag_ts, calcium_ts, phosphor_ts, natrium_ts, magnesium_ts, kalium_ts, notizen, verifiziert, created_at, updated_at, feed_id, scope_code, status, is_active, method, sampled_at, valid_from, valid_until, original_document_id, original_sha256, revision, released_at, released_by, changed_by |
| `hauptwarengruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, aktiv, created_at |
| `hausbankenstamm` | `platform` | native | `id` | id, tenant_id, bank_nr, bezeichnung, iban, bic, bank_name, kontonummer, blz, waehrung, erechnung_aktiv, sepa_glaeubiger_id, standard, aktiv, created_at, updated_at |
| `individualpreise` | `platform` | native | `id` | id, tenant_id, preis_typ, artikel_nr, partner_nr, gueltig_von, gueltig_bis, preis_eur, mengeneinheit, staffel_menge, waehrung, notiz, erstellt_von, created_at |
| `individuelle_artikelnummern` | `platform` | native | `id` | id, tenant_id, artikel_nr, partner_nr, partner_typ, indiv_artikel_nr, indiv_bezeichnung, gueltig_von, gueltig_bis, aktiv, created_at |
| `internal_messages` | `platform` | native | `id` | id, sender_id, recipient_id, subject, body, is_read, tenant_id, created_at |
| `inventur_piv_abschluesse` | `platform` | native | `id` | id, tenant_id, abschluss_datum, inventurgruppe_nr, lager_nr, status, erfasst_von, abgeschlossen_von, abgeschlossen_am, anzahl_positionen, differenzwert_eur, bemerkung, created_at |
| `inventur_piv_positionen` | `platform` | native | `id` | id, tenant_id, abschluss_id, artikel_nr, lagerplatz, buchbestand, zaehlmenge, differenz, bewertungspreis_eur, differenzwert_eur, erfasst, ignoriert, created_at |
| `job_artifacts` | `platform` | native | `id` | id, job_id, artifact_key, content_type, file_path, file_size_bytes, checksum_sha256, created_at, tenant_id |
| `jobs` | `platform` | native | `id` | id, tenant_id, schedule_id, job_type, status, triggered_at, completed_at, error_message, dry_run, created_at |
| `katalog_dateiquellen` | `platform` | native | `id` | id, tenant_id, quelle, bezeichnung, anbieter, format, eintragstyp, feldzuordnung, einstellungen, wirtschaftsjahr, saison_ab, saison_bis, intervall_tage, benachrichtigen, aktiv, angelegt_von, angelegt_am, geaendert_von, geaendert_am, partner_id |
| `katalog_eintraege` | `platform` | native | `id` | id, tenant_id, quelle, eintragstyp, externe_id, bezeichnung, daten, pruefsumme, gueltig_bis, status, synthetisch, erster_lauf_id, letzter_lauf_id, aktualisiert_am, dateiquelle_id |
| `katalog_importlaeufe` | `platform` | native | `id` | id, tenant_id, quelle, synthetisch, status, quelle_stand, pruefsumme, anzahl_neu, anzahl_geaendert, anzahl_unveraendert, anzahl_entfallen, fehler, gestartet_von, gestartet_am, beendet_am, dateiquelle_id, datei_name, datei_pruefsumme, anzahl_fehlerhaft |
| `katalog_quellen` | `platform` | native | `schluessel` | schluessel, bezeichnung, anbieter, zugriffsart, fundstelle, lizenz, lizenz_fundstelle, kommerziell, speicherung, weitergabe, quellenangabe, mandantenquelle, rechtsklaerung, geprueft_am, aktualisiert_am, rechtestatus, abruf_automatisiert, verarbeitung, veraenderung, datenlizenz_kennung |
| `katalog_quellen_freigaben` | `platform` | native | `tenant_id`, `quelle` | tenant_id, quelle, aktiv, nutzungsrecht_bestaetigt, bemerkung, freigegeben_von, freigegeben_am |
| `katalog_rechteanfragen` | `platform` | native | `id` | id, quelle, adressat, kanal, gegenstand, status, versendet_am, wiedervorlage_am, antwort_am, antwort, nachweis_mandant, nachweis_dokument_id, angelegt_von, angelegt_am, geaendert_von, geaendert_am |
| `knowledge_improvement_proposals` | `platform` | native | `proposal_id` | proposal_id, tenant_id, target_knowledge_id, titel, typ, status, beschreibung, tags, zielrollen, format, inhalt, strukturierte_daten, quelle, vorgeschlagen_von_typ, vorgeschlagen_von_ref, vorgeschlagen_von_rolle, kanal, begruendung, reviewer_ref, reviewer_rolle, review_notiz, reviewed_at, applied_knowledge_id, applied_version, created_at, updated_at |
| `knowledge_objects` | `platform` | native | `knowledge_id` | knowledge_id, tenant_id, titel, typ, status, beschreibung, tags, zielrollen, agentenfreigabe, created_at, updated_at |
| `knowledge_versions` | `platform` | native | `id` | id, knowledge_id, version, format, inhalt, strukturierte_daten, quelle, erstellt_am, tenant_id |
| `kontrakt_mengenzeitraeume` | `platform` | native | `id` | id, tenant_id, kontrakt_nr, zeitraum_von, zeitraum_bis, menge_t, menge_bereits_geliefert_t, menge_restmenge_t, variante, status, bemerkung, created_at, updated_at |
| `kontrakt_zinsabrechnungen` | `platform` | native | `id` | id, tenant_id, kontrakt_nr, lieferant_nr, lieferant_name, zinssatz_prozent, basisbetrag_eur, von_datum, bis_datum, tage, zinsbetrag_eur, mwst_satz, mwst_betrag_eur, status, beleg_nr, buchungs_periode, storno_von_id, bemerkung, created_at, updated_at |
| `kontrakt_zuabschlaege` | `platform` | native | `id` | id, tenant_id, gruppe_id, kontrakt_nr, bezeichnung, betrag_eur, prozent, einheit, gueltig_ab, gueltig_bis, aktiv, created_at |
| `kontrakt_zuabschlagsgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, typ, aktiv, created_at |
| `kunden_bankverbindungen` | `platform` | native | `id` | id, tenant_id, kunden_nr, bezeichnung, iban, bic, bank_name, kontoinhaber, sepa_mandat_ref, sepa_mandat_datum, standard, aktiv, created_at |
| `leergutarten` | `platform` | native | `id` | id, tenant_id, art_nr, bezeichnung, leergut_typ, pfandwert, konto_leergut, aktiv, created_at |
| `lieferavise` | `platform` | native | `id` | id, tenant_id, avis_nr, lieferant_nr, kunden_nr, lieferschein_nr, avis_datum, lieferdatum_erwartet, status, artikel_nr, menge, mengeneinheit, notiz, created_at, lieferschein_id, tour_id, zugestellt_am |
| `loeschauftraege` | `platform` | native | `id` | id, tenant_id, kategorie, satz_ids, anzahl, status, beantragt_von, beantragt_am, entschieden_von, entschieden_am, grund, ausgefuehrt_von, ausgefuehrt_am, nachweis |
| `logistik_frachttabellen` | `platform` | native | `id` | id, tenant_id, tabelle_nr, bezeichnung, einheit, waehrung, aktiv, created_at |
| `logistik_frachttabellen_positionen` | `platform` | native | `id` | id, tenant_id, tabelle_nr, ab_menge, frachtsatz_eur, mindestfracht_eur, created_at |
| `logistik_frachttabellen_zuordnung` | `platform` | native | `id` | id, tenant_id, frachtklasse, frachtgruppe, versandart, tabelle_nr, sperre, gueltig_ab, gueltig_bis, created_at |
| `mailkonten` | `platform` | native | `id` | id, tenant_id, kennung, bezeichnung, anbieter, anmeldung, smtp_host, smtp_port, sicherheit, benutzer, absender_email, absender_name, geheimnis, zugang_von, ist_standard, verwendungen, rollen, benutzer_freigabe, persoenlich_fuer, status, geprueft_am, letzter_fehler, aktiv, created_at, updated_at, geaendert_von |
| `mandantenantraege` | `platform` | native | `id` | id, firmenname, domain, kontakt_email, status, beantragt_von, beantragt_am, entschieden_von, entschieden_am, grund, angelegter_mandant |
| `master_data_entries` | `platform` | native | `id` | id, category, code, label, extra, sort_order, is_active, tenant_id, created_at, updated_at |
| `neuro_step_audit_trace` | `platform` | native | `id` | id, tenant_id, plan_id, step_id, step_order, action, step_type, binding_kind, binding_target, step_status, execution_detail, recorded_at |
| `neuroassist_confidence_ledger` | `platform` | native | `entry_id` | entry_id, tenant_id, case_run_id, state_node_id, confidence_score, risk_level, source, model_id, model_version, input_hash, reason, evidence_refs, context_data, previous_hash, chain_hash, recorded_at, schema_version |
| `neuroassist_state_edges` | `platform` | native | `edge_id` | edge_id, source_node_id, target_node_id, relation, tenant_id, metadata, created_at, schema_version |
| `neuroassist_state_nodes` | `platform` | native | `node_id` | node_id, node_type, phase, tenant_id, aggregate_id, aggregate_type, label, metadata, created_at, updated_at, schema_version |
| `neuroassist_state_transitions` | `platform` | native | `transition_id` | transition_id, node_id, from_phase, to_phase, tenant_id, triggered_by, reason, case_run_id, evidence_refs, context_hash, recorded_at, schema_version |
| `number_ranges` | `platform` | native | `id` | id, tenant_id, range_type, prefix, start_number, current_value, digit_count, reserved_prefix_digits, is_active, created_at, updated_at |
| `nuts2_postal_codes` | `platform` | native | `id` | id, postal_code, city, country_code, nuts2_code, nuts_version, valid_from, valid_to, created_at, updated_at |
| `oberwarengruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, haupt_id, aktiv, created_at |
| `op_auszifferungen` | `platform` | native | `id` | id, tenant_id, op_id, rechnungsnr, zahlungsdatum, zahlungsbetrag_eur, skonto_betrag_eur, skonto_prozent, gesamtbetrag_eur, zahlungsart, buchungstext, fibu_konto, skonto_konto, status, storniert, created_at, journal_entry_id |
| `open_items` | `platform` | native | `id` | id, tenant_id, type, partner_id, partner_name, document_number, document_date, due_date, amount, paid_amount, currency, status, created_at, updated_at |
| `partiegruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, aktiv, created_at |
| `partiestamm` | `platform` | native | `id` | id, tenant_id, partie_nr, bezeichnung, artikel_nr, lager_nr, partie_typ, gruppe_id, erntejahr, herkunftsland, status, aktiv, created_at |
| `periodische_buchungen` | `platform` | native | `id` | id, tenant_id, bezeichnung, vorgangsklasse, konto, gegenkonto, buchungstext, betrag, turnus, gueltig_ab, gueltig_bis, gesperrt, kostenstelle, aktiv, created_at, gebucht_bis, anzahl_erzeugte_belege |
| `policy_rules` | `platform` | native | `id` | id, tenant_id, when_kpi_id, when_severity, action, params, limits, window, approval, auto_execute, auto_suggest, created_at, updated_at |
| `portal_interessenten` | `platform` | native | `interessent_id` | interessent_id, tenant_id, status, vorname, nachname, email, telefon, betrieb_name, betrieb_typ, flaeche_ha, hauptkulturen, tiere_anzahl, tierart, plz, ort, interesse_themen, anmerkung, zugewiesen_an, kunden_nr, qualifiziert_am, konvertiert_am, erstellt_am, aktualisiert_am |
| `portal_preise` | `platform` | native | `preis_id` | preis_id, tenant_id, artikel_id, artikel_name, frucht_gruppe, variante, preis_eur_dt, basis_qualitaet, ernte_jahr, liefermonat, aufschlag_eur_dt, quelle, gueltig_ab, gueltig_bis, hinweis, gepflegt_von, abgeloest_am, erstellt_am, aktualisiert_am |
| `preis_rabattgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, richtung, aktiv, created_at |
| `preis_rabattklassen` | `platform` | native | `id` | id, tenant_id, klasse_nr, bezeichnung, richtung, aktiv, created_at |
| `preis_rabattsaetze` | `platform` | native | `id` | id, tenant_id, rabattgruppe_nr, rabattklasse_nr, richtung, rabatt_prozent, ab_menge, gueltig_ab, gueltig_bis, created_at |
| `process_projection_cursors` | `platform` | native | `tenant_id`, `consumer_id`, `projection_key` | tenant_id, consumer_id, projection_key, schema_version, cursor_token, last_event_id, source_rebuilt_at, replay_from_event_id, replay_to_event_id, status, updated_at |
| `process_projection_registry` | `platform` | native | `tenant_id`, `projection_key` | tenant_id, projection_key, item_count, last_rebuilt_at, last_accessed_at, updated_at |
| `process_projection_snapshots` | `platform` | native | `tenant_id`, `projection_key` | tenant_id, projection_key, schema_version, item_count, payload, rebuilt_at, updated_at |
| `psm_fristen` | `platform` | native | `id` | id, tenant_id, kennnummer, abverkauf_bis, aufbrauch_bis, widerrufen_am, quelle, fundstelle, bemerkung, erfasst_von, erfasst_am |
| `rations_zugang` | `platform` | native | `id` | id, tenant_id, empfaenger_email, empfaenger_name, zugang_typ, share_token, gueltig_ab, gueltig_bis, darf_lesen, darf_rationen_anlegen, darf_grundfutter_anlegen, darf_zugang_verwalten, ist_aktiv, gesperrt_am, gesperrt_durch, sperrgrund, erstellt_von_email, erstellt_von_name, notizen, created_at, updated_at |
| `reporting_units` | `platform` | native | `id` | id, tenant_id, unit_key, display_name, connector_id, config_json, is_active, created_at, updated_at |
| `rohware_abrechnungsschemata` | `platform` | native | `id` | id, tenant_id, schema_nr, bezeichnung, gruppe_id, artikel_nr, aktiv, created_at, gueltig_ab, gueltig_bis, version, status, updated_at |
| `rohware_analysewert_korrektur_zeilen` | `platform` | native | `id` | id, tenant_id, korrektur_id, zeile_nr, index_wert, korrektur_wert, created_at |
| `rohware_analysewert_korrekturen` | `platform` | native | `id` | id, tenant_id, korrektur_nr, bezeichnung, gruppe_id, werte_in, skala_typ, aktiv, created_at |
| `rohware_massebilanz_bewegungen` | `platform` | native | `id` | id, tenant_id, massebilanz_id, beleg_nr, beleg_typ, buchungsdatum, menge_kg, vorzeichen, kontrakt_nr, lieferant_nr, bemerkung, storniert, created_at |
| `rohware_massebilanzen` | `platform` | native | `id` | id, tenant_id, periode, artikel_id, artikel_nr, lager_id, lager_nr, anfangsbestand_kg, zugaenge_kg, abgaenge_kg, endbestand_kg, differenz_kg, status, festgeschrieben_am, festgeschrieben_von, bemerkung, created_at, updated_at |
| `rohware_qualitaeten` | `platform` | native | `id` | id, tenant_id, qualitaet_nr, bezeichnung, gruppe_id, schema_id, basis_wert, basis_wert_bis, einheit, position_typ, aktiv, created_at |
| `rohware_schema_lines` | `platform` | native | `id` | id, tenant_id, schema_id, positions_typ, bezeichnung, berechnungsformel, einheit, sort_order, created_at |
| `rohware_za_staffel_zeilen` | `platform` | native | `id` | id, tenant_id, staffel_id, zeile_nr, bis_wert, umrechnungsfaktor, created_at |
| `rohware_za_staffeln` | `platform` | native | `id` | id, tenant_id, staffel_nr, bezeichnung, gruppe_id, qualitaet_id, ergebnis_typ, abrechnung_typ, basiserweiterung, aktiv, created_at |
| `rohwarengruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, artikel_nr, ek_aktiv, vk_aktiv, waehrung, mengeneinheit, aktiv, created_at |
| `saatzucht_vermehrungsvertraege` | `platform` | native | `id` | id, tenant_id, vertrag_nr, erntejahr, vermehrer_kunden_nr, sorte_nr, sorte_bezeichnung, kategorie, vertragsart, vertrags_menge_t, anbauflaeche_ha, lwk_anerkennungsstelle, vmkz, registriernummer, status, bemerkung, created_at, updated_at |
| `schedules` | `platform` | native | `id` | id, tenant_id, schedule_key, display_name, reporting_unit_id, cron_expr, lead_days, use_workday_rule, output_format, is_active, created_at, updated_at, config_json |
| `screen_definition_drafts` | `platform` | native | `id` | id, tenant_id, screen_id, base_screen_id, definition, status, readiness, created_by, updated_by, updated_at |
| `screen_definition_history` | `platform` | native | `id` | id, tenant_id, draft_id, actor, action, previous_revision, revision, snapshot, recorded_at |
| `sepa_mandates` | `platform` | native | `id` | id, tenant_id, debitor_id, mandate_reference, mandate_valid, mandate_expired_at, created_at, updated_at, partner_id |
| `stuecklisten` | `platform` | native | `id` | id, tenant_id, stueckliste_nr, artikel_nr, bezeichnung, menge_basis, einheit, variable_komp, aktiv, created_at |
| `stuecklisten_positionen` | `platform` | native | `id` | id, tenant_id, stueckliste_id, pos_nr, komponente_nr, komponente_bez, menge, einheit, anteil_prozent, optional, created_at |
| `system_properties` | `platform` | native | `id` | id, tenant_id, property_key, property_value, property_type, category, description |
| `tenants` | `platform` | native | `id` | id, name, domain, is_active, settings, created_at, updated_at |
| `user_screen_overlays` | `platform` | native | `tenant_id`, `user_id`, `screen_id` | tenant_id, user_id, screen_id, schema_version, overlay, updated_at |
| `users` | `platform` | native | `id` | id, keycloak_id, username, email, first_name, last_name, is_active, roles, tenant_id, preferences, created_at, updated_at, last_login, deleted_at |
| `versandprofile` | `platform` | native | `id` | id, tenant_id, profil_nr, bezeichnung, versandart, smtp_server, smtp_port, smtp_benutzer, absender_email, absender_name, cc_email, bcc_email, betreff_vorlage, archiv_kennzeichen, aktiv, created_at |
| `vertreter_provisionsgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, richtung, provisionstyp, provisionssatz, aktiv, created_at |
| `vertreter_provisionsstaffeln` | `platform` | native | `id` | id, gruppe_id, vertreterklasse, created_at, tenant_id |
| `vertreter_staffel_zeilen` | `platform` | native | `id` | id, staffel_id, zeile_nr, ab_wert, provisionssatz, tenant_id |
| `waage_hofliste` | `platform` | native | `id` | id, tenant_id, standort_id, kfz_kennzeichen, fahrer_name, lieferant_nr, lieferant_name, kontrakt_nr, artikel_nr, artikel_name, geplante_menge_t, status, ankunft_zeit, wiegung_start, abfahrt_zeit, wiegeschein_id, bemerkung, partievorerfassung, created_at, updated_at |
| `waage_wiegungsgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, typ, wiegeschein_ids, gesamt_netto_kg, kontrakt_nr, beleg_nr, status, bemerkung, created_at |
| `warengruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, ober_id, aktiv, created_at, mengeneinheitengruppe_id |
| `webhook_deliveries` | `platform` | native | `id` | id, tenant_id, webhook_id, event_area, versucht_am, erfolgreich, status_code, dauer_ms, fehler, signiert |
| `webhook_registrations` | `platform` | native | `id` | id, url, event_area, secret, is_active, tenant_id, created_at, updated_at |
| `webshop_bestellungen` | `platform` | native | `id` | id, tenant_id, externe_bestellnr, shop_system, kunde_email, kunde_name, artikel_positionen, gesamtbetrag_brutto, bestelldatum, status, blockers, imported_at, erp_order_number, processed_at |
| `webshop_configs` | `platform` | native | `id` | id, tenant_id, shop_url, api_key_masked, shop_system, sync_interval_minutes, is_active, created_at |
| `webshop_sync_log` | `platform` | native | `id` | id, tenant_id, shop_system, ereignis, details, erfolgreich, zeitpunkt |
| `zahlungsbedingungen` | `platform` | native | `id` | id, tenant_id, zabd_nr, bezeichnung, zahlungsziel_tage, skonto1_tage, skonto1_prozent, skonto2_tage, skonto2_prozent, netto_tage, manuelles_datum, zahlungsart, aktiv, created_at |
| `zahlungsformulare` | `platform` | native | `id` | id, tenant_id, formular_nr, bezeichnung, formularklasse, bank_blz, bank_iban, formulareinrichtung, aktiv, created_at |
| `zinsgruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, zinssatz, zinsmethode, schwellwert_tage, konto_zinsen, konto_zinsabschlagsteuer, aktiv, created_at |
| `zu_abschlag_konditionen` | `platform` | native | `id` | id, gruppe_id, klasse_id, kondition_typ, wert, gueltig_ab, gueltig_bis, beschreibung, aktiv, created_at, tenant_id |
| `zu_abschlaggruppen` | `platform` | native | `id` | id, tenant_id, gruppe_nr, bezeichnung, richtung, aktiv, created_at |
| `zu_abschlagklassen` | `platform` | native | `id` | id, tenant_id, klasse_nr, bezeichnung, richtung, aktiv, created_at |

## `domain_workflow`

| Tabelle | Domain | Lage | PK | Spalten |
|---|---|---|---|---|
| `wf_cockpit_blockers` | `platform` | native | `id` | id, process_instance_id, tenant_id, blocker_type, message, external_system, retryable, resolved, since, resolved_at, reason, context, resolved_by, created_at |
| `wf_cockpit_events` | `platform` | native | `id` | id, process_instance_id, tenant_id, kind, message, source, payload, occurred_at |
| `wf_cockpit_instances` | `platform` | native | `id` | id, tenant_id, process_key, status, correlation_id, idempotency_key, business_object_ref, current_step, audit_ref, created_at, updated_at, active_blocker_count, replayable, started_at, finished_at |
