"""Kontroll-Worklists Batch 12 (Mask-Route-Migration)."""
from __future__ import annotations

from typing import Any

from app.core.kontroll_worklist_parent import (
    build_kontroll_worklist_screen,
    kontroll_entity_and_queue_sources,
    kontroll_queue_table,
)
from app.core.listen_spalten_aus_antwort import spalten_aus_antwort

_COLS = [
    {"key": "id", "label": "ID", "sortable": True, "filterable": True, "width": 120},
    {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "width": 220},
    {"key": "status", "label": "Status", "renderKind": "status", "sortable": True, "filterable": True, "width": 120},
    {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "width": 130},
]

_ROW_ACTIONS: dict[str, list[dict[str, Any]]] = {
    # LG-10 (25.12.2026): Kette je Charge rueckwaerts und vorwaerts als Leseansicht.
    "charge/chargen-verfolgung": [{
        "key": "kette", "label": "Kette anzeigen", "dangerLevel": "safe", "localEffect": "view",
        "readView": {"endpoint": "/api/v1/chargen/{entity_id}/kette", "columns": [
            {"key": "richtung", "label": "Richtung"}, {"key": "stufe", "label": "Stufe"},
            {"key": "datum", "label": "Datum", "renderKind": "date"}, {"key": "beleg", "label": "Beleg"},
            {"key": "partner", "label": "Lieferant / Kunde"}, {"key": "lager", "label": "Lager"},
            {"key": "menge", "label": "Menge", "renderKind": "number"}, {"key": "einheit", "label": "Einheit"},
            {"key": "charge", "label": "Charge"}]}}],
    "admin/integrationen-quarantaene": [{'key': 'retry', 'label': 'Erneut versuchen', 'permission': 'admin.mobile.connector.retry', 'commandEndpoint': '/api/v1/admin/mobile/connector-events/{entity_id}/retry', 'method': 'POST', 'dangerLevel': 'moderate'}, {'key': 'resolve', 'label': 'Erledigen', 'permission': 'admin.mobile.connector.resolve', 'commandEndpoint': '/api/v1/admin/mobile/connector-events/{entity_id}/resolve', 'method': 'POST', 'dangerLevel': 'moderate'}],
}

# LG-10: Spalten der Chargenliste aus _to_dict in charges.py (die Liste antwortet untypisiert mit items/total).
_CHARGEN_SPALTEN = [
    {"key": "chargenId", "label": "Charge", "sortable": True, "filterable": True, "width": 140},
    {"key": "artikel", "label": "Artikel-Nr.", "sortable": True, "filterable": True, "width": 120},
    {"key": "produktbezeichnung", "label": "Artikel", "sortable": True, "filterable": True, "width": 200},
    {"key": "menge", "label": "Menge", "type": "number", "sortable": True, "width": 100},
    {"key": "lagerort", "label": "Lager", "sortable": True, "filterable": True, "width": 130},
    {"key": "eingang", "label": "Eingang", "type": "datetime", "sortable": True, "width": 140},
    {"key": "mhd", "label": "MHD", "type": "date", "sortable": True, "width": 110},
    {"key": "status", "label": "Status", "renderKind": "status", "sortable": True, "filterable": True, "width": 120},
    {"key": "qualitaetsstatus", "label": "Qualitaet", "renderKind": "status", "sortable": True, "width": 120},
]

BATCH12_SPECS: dict[str, dict[str, Any]] = {
    "admin/control-center/ai-approvals": {"endpoint": "/api/v1/finance/ap/invoices/", "domain": "admin", "title": "Ai approvals", "table_profile": "audit"},
    "admin/control-center/incident-response": {"endpoint": "/api/v1/agents/neuroassist/ops/incidents", "domain": "admin", "title": "Incident response", "table_profile": "audit"},
    "admin/control-center": {"endpoint": "/api/v1/agents/neuroassist/ops/control-center", "domain": "admin", "title": "Control center", "table_profile": "audit"},
    "admin/control-center/operations": {"endpoint": "/api/v1/admin-suite/operations", "domain": "admin", "title": "Operations", "table_profile": "audit"},
    "admin/control-center/security": {"endpoint": "/api/v1/admin-suite/security", "domain": "admin", "title": "Security", "table_profile": "audit"},
    "admin/core/audit-governance": {"endpoint": "/api/v1/governance/audit-trail", "domain": "admin", "title": "Audit governance", "table_profile": "audit"},
    "admin/data-quality": {"endpoint": "/api/v1/admin/data-quality/rules", "domain": "admin", "title": "Data quality", "table_profile": "audit"},
    "admin/devices": {"endpoint": "/api/v1/admin/devices", "domain": "admin", "title": "Devices", "table_profile": "audit"},
    "admin/dms-integration": {"endpoint": "/api/v1/admin/dms/status", "domain": "admin", "title": "Dms integration", "table_profile": "audit"},
    "admin/erntepeak-stabilitaet": {"endpoint": "/api/v1/admin/erntefenster-campaigns", "domain": "admin", "title": "Erntepeak stabilitaet", "table_profile": "audit"},
    "admin/forst/kalkulation": {"endpoint": "/api/v1/agrar/contracts/", "domain": "admin", "title": "Kalkulation", "table_profile": "audit"},
    "admin/integrationen-quarantaene": {"endpoint": "/api/v1/admin/mobile/connector-events/quarantine", "domain": "admin", "title": "Integrationen quarantaene", "table_profile": "audit"},
    "admin/monitoring/alerting": {"endpoint": "/api/v1/admin/monitoring/alerts", "domain": "admin", "title": "Alerting", "table_profile": "audit"},
    "admin/monitoring/historie": {"endpoint": "/api/v1/admin/monitoring/scheduler-jobs", "domain": "admin", "title": "Historie", "table_profile": "audit"},
    "admin/monitoring/regeln": {"endpoint": "/api/v1/admin/monitoring/rules", "domain": "admin", "title": "Regeln", "table_profile": "audit"},
    "admin/omnichannel-handelskonflikt": {"endpoint": "/api/v1/channels/livechat/sessions", "domain": "admin", "title": "Omnichannel handelskonflikt", "table_profile": "audit"},
    "admin/audit-log": {"endpoint": "/api/v1/admin/audit-log", "domain": "admin", "title": "Audit log", "table_profile": "audit"},
    "admin/belegfolgekonfig": {"endpoint": "/api/v1/admin/number-ranges/", "domain": "admin", "title": "Belegfolgekonfig", "table_profile": "audit"},
    "agrar/daily-prices": {"endpoint": "/api/v1/agrar/daily-prices", "domain": "agrar", "title": "Daily prices", "table_profile": "standard"},
    "agrar/duenger-rechner": {"endpoint": "/api/v1/agrar/duenger/stats/overview", "domain": "agrar", "title": "Duenger rechner", "table_profile": "standard"},
    "agrar/ernte/kampagnenabschluss": {"endpoint": "/api/v1/ernte-kampagnen/tenant/{tenant_id}", "domain": "agrar", "title": "Kampagnenabschluss", "table_profile": "standard"},
    "agrar/ernte-kampagne-erfassung": {"endpoint": "/api/v1/ernte-kampagnen/tenant/{tenant_id}", "domain": "agrar", "title": "Ernte kampagne erfassung", "table_profile": "standard"},
    "agrar/ernte-qualitaetsfreigabe": {"endpoint": "/api/v1/agrar/harvest-acceptance/", "domain": "agrar", "title": "Ernte qualitaetsfreigabe", "table_profile": "standard"},
    "agrar/futter/mischfutter-optimierung": {"endpoint": "/api/v1/agrar/rations-optimization/controlling/series", "domain": "agrar", "title": "Mischfutter optimierung", "table_profile": "standard"},
    "agrar/kalkulation/deckungsbeitrag": {"endpoint": "/api/v1/agrar/rations-optimization/controlling/series", "domain": "agrar", "title": "Deckungsbeitrag", "table_profile": "standard"},
    "agrar/maschinen/wartung": {"endpoint": "/api/v1/agrar/maschinen", "domain": "agrar", "title": "Wartung", "table_profile": "standard"},
    "agrar/nawaro-erntemeldung": {"endpoint": "/api/v1/agrar/nawaro/print-notifications", "domain": "agrar", "title": "Nawaro erntemeldung", "table_profile": "standard"},
    "agrar/nawaro-kaskade": {"endpoint": "/api/v1/agrar/nawaro/area-sheets", "domain": "agrar", "title": "Nawaro kaskade", "table_profile": "standard"},
    "agrar/nawaro-vertraege": {"endpoint": "/api/v1/agrar/nawaro/contract-sheets", "domain": "agrar", "title": "Nawaro vertraege", "table_profile": "standard"},
    "agrar/pflanzenschutz-liste": {"endpoint": "/api/v1/agrar/psm/", "domain": "agrar", "title": "Pflanzenschutz liste", "table_profile": "standard"},
    "agrar/planung/duengeplanung": {"endpoint": "/api/v1/agrar/feldbuch/duengemittelmengen", "domain": "agrar", "title": "Duengeplanung", "table_profile": "standard"},
    "agrar/planung/fruchtfolge": {"endpoint": "/api/v1/agrar/kulturen", "domain": "agrar", "title": "Fruchtfolge", "table_profile": "standard"},
    "agrar/psm/anwendungsprotokoll": {"endpoint": "/api/v1/agrar/psm/", "domain": "agrar", "title": "Anwendungsprotokoll", "table_profile": "standard"},
    "agrar/psm/tankmischung": {"endpoint": "/api/v1/agrar/psm/monitoring", "domain": "agrar", "title": "Tankmischung", "table_profile": "standard"},
    "agrar/qualitaet/ausnahmen": {"endpoint": "/api/v1/agrar/quality-lots", "domain": "agrar", "title": "Ausnahmen", "table_profile": "standard"},
    "agrar/qualitaet/laborwerte": {"endpoint": "/api/v1/agrar/quality-lots", "domain": "agrar", "title": "Laborwerte", "table_profile": "standard"},
    "agrar/qualitaet/mykotoxine": {"endpoint": "/api/v1/labor/proben", "domain": "agrar", "title": "Mykotoxine", "table_profile": "standard"},
    "agrar/saatgut/prognose": {"endpoint": "/api/v1/agrar/saatgut/stats/overview", "domain": "agrar", "title": "Prognose", "table_profile": "standard"},
    "agrar/saatgut/vermehrung": {"endpoint": "/api/v1/saatzucht/vermehrungsvertraege", "domain": "agrar", "title": "Vermehrung", "table_profile": "standard"},
    "agrar/sektion-auswahl": {"endpoint": "/api/v1/agrar/kunden", "domain": "agrar", "title": "Sektion auswahl", "table_profile": "standard"},
    "agrar/silo-belegung": {"endpoint": "/api/v1/silo/silos", "domain": "agrar", "title": "Silo belegung", "table_profile": "standard"},
    "agrar/silo-qualitaet": {"endpoint": "/api/v1/agrar/quality-lots", "domain": "agrar", "title": "Silo qualitaet", "table_profile": "standard"},
    "agrar/silo-trocknung": {"endpoint": "/api/v1/agrar/settlements/drying-rules", "domain": "agrar", "title": "Silo trocknung", "table_profile": "standard"},
    "agrar/soil-samples": {"endpoint": "/api/v1/labor/proben", "domain": "agrar", "title": "Soil samples", "table_profile": "standard"},
    "agrar/sorten": {"endpoint": "/api/v1/agrar/kulturen", "domain": "agrar", "title": "Sorten", "table_profile": "standard"},
    "agrar/trocknungsregeln": {"endpoint": "/api/v1/agrar/settlements/drying-rules", "domain": "agrar", "title": "Trocknungsregeln", "table_profile": "standard"},
    "agrar/umwelt/nitrat": {"endpoint": "/api/v1/agrar/feldbuch/duengebilanz", "domain": "agrar", "title": "Nitrat", "table_profile": "standard"},
    "agrar/wetter": {"endpoint": "/api/v1/agrar/wetter/boden", "domain": "agrar", "title": "Wetter", "table_profile": "standard"},
    "charge/chargen-verfolgung": {"endpoint": "/api/v1/chargen", "domain": "charge", "title": "Chargenverfolgung", "table_profile": "inventory", "columns": _CHARGEN_SPALTEN},
    "charge/qualitaets-freigabe": {"endpoint": "/api/v1/chargen", "domain": "charge", "title": "Qualitaets freigabe", "table_profile": "inventory"},
    "charge/rueckruf": {"endpoint": "/api/v1/chargen", "domain": "charge", "title": "Rueckruf", "table_profile": "inventory"},
    "charge/stamm": {"endpoint": "/api/v1/chargen", "domain": "charge", "title": "Stamm", "table_profile": "inventory"},
    "compliance/audit-trail": {"endpoint": "/api/v1/audit/logs", "domain": "compliance", "title": "Audit trail", "table_profile": "audit"},
    "compliance/cross-compliance": {"endpoint": "/api/v1/compliance/cross-compliance", "domain": "compliance", "title": "Cross compliance", "table_profile": "audit"},
    "compliance/duenge-bilanz": {"endpoint": "/api/v1/agrar/feldbuch/duengebilanz", "domain": "compliance", "title": "Duenge bilanz", "table_profile": "audit"},
    "compliance/eudr-meldungen": {"endpoint": "/api/v1/compliance/eudr", "domain": "compliance", "title": "Eudr meldungen", "table_profile": "audit"},
    "compliance/gefahrstoff-verzeichnis": {"endpoint": "/api/v1/compliance/exports/gefahrstoffdoku", "domain": "compliance", "title": "Gefahrstoff verzeichnis", "table_profile": "audit"},
    "compliance/lksg-lieferkette": {"endpoint": "/api/v1/compliance/lksg/supplier-risk-assessments", "domain": "compliance", "title": "Lksg lieferkette", "table_profile": "audit"},
    "compliance/pflanzenschutz-nachweis": {"endpoint": "/api/v1/compliance/bvl-umsaetze", "domain": "compliance", "title": "Pflanzenschutz nachweis", "table_profile": "audit"},
    "compliance/qs-audits": {"endpoint": "/api/v1/admin/quality-evidence/", "domain": "compliance", "title": "Qs audits", "table_profile": "audit"},
    "compliance/schadstoff-monitoring": {"endpoint": "/api/v1/agrar/psm/monitoring", "domain": "compliance", "title": "Schadstoff monitoring", "table_profile": "audit"},
    "compliance/stichtagsmeldung-bestaende": {"endpoint": "/api/v1/intrastat/meldungen", "domain": "compliance", "title": "Stichtagsmeldung bestaende", "table_profile": "audit"},
    "compliance/tierwohl-dokumentation": {"endpoint": "/api/v1/compliance/vvvo-register", "domain": "compliance", "title": "Tierwohl dokumentation", "table_profile": "audit"},
    "compliance/wasserschutz-auflagen": {"endpoint": "/api/v1/agrar/psm/wasserschutz-zonen", "domain": "compliance", "title": "Wasserschutz auflagen", "table_profile": "audit"},
    "compliance/zertifikate": {"endpoint": "/api/v1/zertifikate", "domain": "compliance", "title": "Zertifikate", "table_profile": "audit"},
    "contracts/contract": {"endpoint": "/api/v1/agrar/contracts/", "domain": "contracts", "title": "Contract", "table_profile": "standard"},
    "controlling/abweichungsanalyse": {"endpoint": "/api/v1/controlling/abweichung", "domain": "controlling", "title": "Abweichungsanalyse", "table_profile": "financial"},
    "controlling/agrarkalkulation": {"endpoint": "/api/v1/controlling/kpis", "domain": "controlling", "title": "Agrarkalkulation", "table_profile": "financial"},
    "controlling/berichtswesen": {"endpoint": "/api/v1/controlling/dashboards", "domain": "controlling", "title": "Berichtswesen", "table_profile": "financial"},
    "controlling/bwa": {"endpoint": "/api/v1/finance/financial-reports/bwa", "domain": "controlling", "title": "Bwa", "table_profile": "financial"},
    "controlling/cashflow-prognose": {"endpoint": "/api/v1/finance/liquidity/forecast", "domain": "controlling", "title": "Cashflow prognose", "table_profile": "financial"},
    "controlling/deckungsbeitragsrechnung": {"endpoint": "/api/v1/controlling/abweichung/drill-down", "domain": "controlling", "title": "Deckungsbeitragsrechnung", "table_profile": "financial"},
    "controlling/investitionsrechnung": {"endpoint": "/api/v1/controlling/dashboards", "domain": "controlling", "title": "Investitionsrechnung", "table_profile": "financial"},
    "controlling/kampagnen-controlling": {"endpoint": "/api/v1/ernte-kampagnen/tenant/{tenant_id}", "domain": "controlling", "title": "Kampagnen controlling", "table_profile": "financial"},
    "controlling/kennzahlen": {"endpoint": "/api/v1/controlling/kpis", "domain": "controlling", "title": "Kennzahlen", "table_profile": "financial"},
    "controlling/kostentraegerrechnung": {"endpoint": "/api/v1/controlling/timeseries", "domain": "controlling", "title": "Kostentraegerrechnung", "table_profile": "financial"},
    "controlling/liquiditaetsplanung": {"endpoint": "/api/v1/finance/liquidity/overview", "domain": "controlling", "title": "Liquiditaetsplanung", "table_profile": "financial"},
    "controlling/standort-vergleich": {"endpoint": "/api/v1/benchmark/read-model", "domain": "controlling", "title": "Standort vergleich", "table_profile": "financial"},
    "controlling/unternehmensplanung": {"endpoint": "/api/v1/controlling/kpis", "domain": "controlling", "title": "Unternehmensplanung", "table_profile": "financial"},
}

def build_batch12_kontroll_screen(screen_id: str) -> dict[str, Any]:
    spec = BATCH12_SPECS[screen_id]
    endpoint = spec['endpoint']
    domain = spec['domain']
    title = spec['title']
    queue_key = 'items'
    # Oeffnen laeuft ueber rowRouteTemplate (Zeilenklick, Detailband) und nur, wenn die Zeile ein Ziel hat.
    # Eine eigene Zeilenaktion "open" ohne Ziel war ein toter Knopf (02.12.2026, Ratsche aktionen_nicht_deklariert).
    row_actions = list(_ROW_ACTIONS.get(screen_id, []))
    return build_kontroll_worklist_screen(
        screen_id=screen_id,
        domain=domain,
        title=title,
        subtitle=f'Kontroll-Worklist {title}',
        data_sources=kontroll_entity_and_queue_sources(
            summary_endpoint=endpoint,
            queue_endpoint=endpoint,
            queue_key=queue_key,
        ),
        summary=[
            {'key': 'total', 'label': 'Eintraege', 'tone': 'neutral'},
            {'key': 'offen', 'label': 'Offen', 'tone': 'warning'},
        ],
        tables=[
            kontroll_queue_table(
                table_key=queue_key,
                label=title,
                columns=spec.get('columns') or spalten_aus_antwort(screen_id, _COLS),
                row_actions=row_actions,
            ),
        ],
        no_workflow_reason='Status und Freigaben stehen am Datensatz; die Liste priorisiert nur.',
        table_profile=spec.get('table_profile', 'standard'),
        bundle_group=domain,
        business_purpose=f'{title} mandantensicher als Kontroll-Worklist abarbeiten.',
        example_prompts=[f'Zeige offene {title}.', f'Was ist in {title} faellig?'],
        test_id=screen_id.replace('/', '-'),
    )


BATCH12_BUILDERS: dict[str, Any] = {
    "admin/control-center/ai-approvals": lambda _s="admin/control-center/ai-approvals": build_batch12_kontroll_screen(_s),
    "admin/control-center/incident-response": lambda _s="admin/control-center/incident-response": build_batch12_kontroll_screen(_s),
    "admin/control-center": lambda _s="admin/control-center": build_batch12_kontroll_screen(_s),
    "admin/control-center/operations": lambda _s="admin/control-center/operations": build_batch12_kontroll_screen(_s),
    "admin/control-center/security": lambda _s="admin/control-center/security": build_batch12_kontroll_screen(_s),
    "admin/core/audit-governance": lambda _s="admin/core/audit-governance": build_batch12_kontroll_screen(_s),
    "admin/data-quality": lambda _s="admin/data-quality": build_batch12_kontroll_screen(_s),
    "admin/devices": lambda _s="admin/devices": build_batch12_kontroll_screen(_s),
    "admin/dms-integration": lambda _s="admin/dms-integration": build_batch12_kontroll_screen(_s),
    "admin/erntepeak-stabilitaet": lambda _s="admin/erntepeak-stabilitaet": build_batch12_kontroll_screen(_s),
    "admin/forst/kalkulation": lambda _s="admin/forst/kalkulation": build_batch12_kontroll_screen(_s),
    "admin/integrationen-quarantaene": lambda _s="admin/integrationen-quarantaene": build_batch12_kontroll_screen(_s),
    "admin/monitoring/alerting": lambda _s="admin/monitoring/alerting": build_batch12_kontroll_screen(_s),
    "admin/monitoring/historie": lambda _s="admin/monitoring/historie": build_batch12_kontroll_screen(_s),
    "admin/monitoring/regeln": lambda _s="admin/monitoring/regeln": build_batch12_kontroll_screen(_s),
    "admin/omnichannel-handelskonflikt": lambda _s="admin/omnichannel-handelskonflikt": build_batch12_kontroll_screen(_s),
    "admin/audit-log": lambda _s="admin/audit-log": build_batch12_kontroll_screen(_s),
    "admin/belegfolgekonfig": lambda _s="admin/belegfolgekonfig": build_batch12_kontroll_screen(_s),
    "agrar/daily-prices": lambda _s="agrar/daily-prices": build_batch12_kontroll_screen(_s),
    "agrar/duenger-rechner": lambda _s="agrar/duenger-rechner": build_batch12_kontroll_screen(_s),
    "agrar/ernte/kampagnenabschluss": lambda _s="agrar/ernte/kampagnenabschluss": build_batch12_kontroll_screen(_s),
    "agrar/ernte-kampagne-erfassung": lambda _s="agrar/ernte-kampagne-erfassung": build_batch12_kontroll_screen(_s),
    "agrar/ernte-qualitaetsfreigabe": lambda _s="agrar/ernte-qualitaetsfreigabe": build_batch12_kontroll_screen(_s),
    "agrar/futter/mischfutter-optimierung": lambda _s="agrar/futter/mischfutter-optimierung": build_batch12_kontroll_screen(_s),
    "agrar/kalkulation/deckungsbeitrag": lambda _s="agrar/kalkulation/deckungsbeitrag": build_batch12_kontroll_screen(_s),
    "agrar/maschinen/wartung": lambda _s="agrar/maschinen/wartung": build_batch12_kontroll_screen(_s),
    "agrar/nawaro-erntemeldung": lambda _s="agrar/nawaro-erntemeldung": build_batch12_kontroll_screen(_s),
    "agrar/nawaro-kaskade": lambda _s="agrar/nawaro-kaskade": build_batch12_kontroll_screen(_s),
    "agrar/nawaro-vertraege": lambda _s="agrar/nawaro-vertraege": build_batch12_kontroll_screen(_s),
    "agrar/pflanzenschutz-liste": lambda _s="agrar/pflanzenschutz-liste": build_batch12_kontroll_screen(_s),
    "agrar/planung/duengeplanung": lambda _s="agrar/planung/duengeplanung": build_batch12_kontroll_screen(_s),
    "agrar/planung/fruchtfolge": lambda _s="agrar/planung/fruchtfolge": build_batch12_kontroll_screen(_s),
    "agrar/psm/anwendungsprotokoll": lambda _s="agrar/psm/anwendungsprotokoll": build_batch12_kontroll_screen(_s),
    "agrar/psm/tankmischung": lambda _s="agrar/psm/tankmischung": build_batch12_kontroll_screen(_s),
    "agrar/qualitaet/ausnahmen": lambda _s="agrar/qualitaet/ausnahmen": build_batch12_kontroll_screen(_s),
    "agrar/qualitaet/laborwerte": lambda _s="agrar/qualitaet/laborwerte": build_batch12_kontroll_screen(_s),
    "agrar/qualitaet/mykotoxine": lambda _s="agrar/qualitaet/mykotoxine": build_batch12_kontroll_screen(_s),
    "agrar/saatgut/prognose": lambda _s="agrar/saatgut/prognose": build_batch12_kontroll_screen(_s),
    "agrar/saatgut/vermehrung": lambda _s="agrar/saatgut/vermehrung": build_batch12_kontroll_screen(_s),
    "agrar/sektion-auswahl": lambda _s="agrar/sektion-auswahl": build_batch12_kontroll_screen(_s),
    "agrar/silo-belegung": lambda _s="agrar/silo-belegung": build_batch12_kontroll_screen(_s),
    "agrar/silo-qualitaet": lambda _s="agrar/silo-qualitaet": build_batch12_kontroll_screen(_s),
    "agrar/silo-trocknung": lambda _s="agrar/silo-trocknung": build_batch12_kontroll_screen(_s),
    "agrar/soil-samples": lambda _s="agrar/soil-samples": build_batch12_kontroll_screen(_s),
    "agrar/sorten": lambda _s="agrar/sorten": build_batch12_kontroll_screen(_s),
    "agrar/trocknungsregeln": lambda _s="agrar/trocknungsregeln": build_batch12_kontroll_screen(_s),
    "agrar/umwelt/nitrat": lambda _s="agrar/umwelt/nitrat": build_batch12_kontroll_screen(_s),
    "agrar/wetter": lambda _s="agrar/wetter": build_batch12_kontroll_screen(_s),
    "charge/chargen-verfolgung": lambda _s="charge/chargen-verfolgung": build_batch12_kontroll_screen(_s),
    "charge/qualitaets-freigabe": lambda _s="charge/qualitaets-freigabe": build_batch12_kontroll_screen(_s),
    "charge/rueckruf": lambda _s="charge/rueckruf": build_batch12_kontroll_screen(_s),
    "charge/stamm": lambda _s="charge/stamm": build_batch12_kontroll_screen(_s),
    "compliance/audit-trail": lambda _s="compliance/audit-trail": build_batch12_kontroll_screen(_s),
    "compliance/cross-compliance": lambda _s="compliance/cross-compliance": build_batch12_kontroll_screen(_s),
    "compliance/duenge-bilanz": lambda _s="compliance/duenge-bilanz": build_batch12_kontroll_screen(_s),
    "compliance/eudr-meldungen": lambda _s="compliance/eudr-meldungen": build_batch12_kontroll_screen(_s),
    "compliance/gefahrstoff-verzeichnis": lambda _s="compliance/gefahrstoff-verzeichnis": build_batch12_kontroll_screen(_s),
    "compliance/lksg-lieferkette": lambda _s="compliance/lksg-lieferkette": build_batch12_kontroll_screen(_s),
    "compliance/pflanzenschutz-nachweis": lambda _s="compliance/pflanzenschutz-nachweis": build_batch12_kontroll_screen(_s),
    "compliance/qs-audits": lambda _s="compliance/qs-audits": build_batch12_kontroll_screen(_s),
    "compliance/schadstoff-monitoring": lambda _s="compliance/schadstoff-monitoring": build_batch12_kontroll_screen(_s),
    "compliance/stichtagsmeldung-bestaende": lambda _s="compliance/stichtagsmeldung-bestaende": build_batch12_kontroll_screen(_s),
    "compliance/tierwohl-dokumentation": lambda _s="compliance/tierwohl-dokumentation": build_batch12_kontroll_screen(_s),
    "compliance/wasserschutz-auflagen": lambda _s="compliance/wasserschutz-auflagen": build_batch12_kontroll_screen(_s),
    "compliance/zertifikate": lambda _s="compliance/zertifikate": build_batch12_kontroll_screen(_s),
    "contracts/contract": lambda _s="contracts/contract": build_batch12_kontroll_screen(_s),
    "controlling/abweichungsanalyse": lambda _s="controlling/abweichungsanalyse": build_batch12_kontroll_screen(_s),
    "controlling/agrarkalkulation": lambda _s="controlling/agrarkalkulation": build_batch12_kontroll_screen(_s),
    "controlling/berichtswesen": lambda _s="controlling/berichtswesen": build_batch12_kontroll_screen(_s),
    "controlling/bwa": lambda _s="controlling/bwa": build_batch12_kontroll_screen(_s),
    "controlling/cashflow-prognose": lambda _s="controlling/cashflow-prognose": build_batch12_kontroll_screen(_s),
    "controlling/deckungsbeitragsrechnung": lambda _s="controlling/deckungsbeitragsrechnung": build_batch12_kontroll_screen(_s),
    "controlling/investitionsrechnung": lambda _s="controlling/investitionsrechnung": build_batch12_kontroll_screen(_s),
    "controlling/kampagnen-controlling": lambda _s="controlling/kampagnen-controlling": build_batch12_kontroll_screen(_s),
    "controlling/kennzahlen": lambda _s="controlling/kennzahlen": build_batch12_kontroll_screen(_s),
    "controlling/kostentraegerrechnung": lambda _s="controlling/kostentraegerrechnung": build_batch12_kontroll_screen(_s),
    "controlling/liquiditaetsplanung": lambda _s="controlling/liquiditaetsplanung": build_batch12_kontroll_screen(_s),
    "controlling/standort-vergleich": lambda _s="controlling/standort-vergleich": build_batch12_kontroll_screen(_s),
    "controlling/unternehmensplanung": lambda _s="controlling/unternehmensplanung": build_batch12_kontroll_screen(_s),
}

BATCH12_KONTROLL_TEST_IDS: tuple[str, ...] = tuple(
    sid
    for sid in BATCH12_SPECS
    if sid
    not in {
        'admin/compliance-dashboard',
        'controlling/benchmark-cockpit',
        'compliance/meldewesen-konsole',
    }
)
