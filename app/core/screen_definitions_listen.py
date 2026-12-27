"""Listenmasken als ScreenDefinition (MASK-STUDIO-ROLLOUT-20261020, Welle 1).

Die Listen zu den nativen Objektmasken waren handgebaut oder Altmuster-Konfigurationen. Hier sind sie
ScreenDefinitions: Spalten, Zeilenroute zur nativen Objektmaske und alle Aktionen mit ihrem Kommando-Weg. Die Seite
ist ``NativeListPage`` und enthaelt keinen eigenen Code; Maske, CLI und MCP rufen dieselben Wege.

Shell: ``StammListenParent`` in ``app.core.stamm_list_parent`` (``build_stamm_list_screen``).
"""
from __future__ import annotations

from typing import Any

from app.core.screen_definitions_admin_ops_thin import ADMIN_OPS_THIN_BUILDERS, ADMIN_OPS_THIN_ROUTEN
from app.core.screen_definitions_intake_weighing import build_scale_list, build_weighing_tickets
from app.core.stamm_list_parent import (
    build_stamm_list_screen,
    stamm_list_export_action,
    stamm_list_neu_action,
    stamm_list_status_visible,
)

_EXPORT = stamm_list_export_action()


def _neu(label: str, route: str) -> dict[str, Any]:
    return stamm_list_neu_action(label, route)


def _liste(**kwargs: Any) -> dict[str, Any]:
    return build_stamm_list_screen(**kwargs)


def build_agrar_zinsabrechnung_liste() -> dict[str, Any]:
    """Zinsabrechnung: anlegen (alle Legacy-Felder), buchen, stornieren, drucken.

    Paritaet zur handgebauten Maske ``agrar/zinsabrechnung-legacy.tsx`` —
    Human/CI/MCP nutzen dieselben Endpunkte.
    """
    _create_fields = [
        {"key": "kontrakt_nr", "label": "Kontrakt-Nr.", "type": "text", "required": True},
        {"key": "lieferant_nr", "label": "Lieferant-Nr.", "type": "text", "required": True},
        {"key": "lieferant_name", "label": "Lieferant-Name", "type": "text"},
        {"key": "zinssatz_prozent", "label": "Zinssatz (%)", "type": "number", "required": True},
        {"key": "basisbetrag_eur", "label": "Basisbetrag (€)", "type": "currency", "required": True},
        {"key": "mwst_satz", "label": "MwSt-Satz (%)", "type": "number"},
        {"key": "von_datum", "label": "Von Datum", "type": "date", "required": True},
        {"key": "bis_datum", "label": "Bis Datum", "type": "date", "required": True},
        {"key": "buchungs_periode", "label": "Buchungs-Periode (YYYY-MM)", "type": "period"},
        {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
    ]
    return _liste(
        screen_id="agrar/zinsabrechnung", domain="agrar", title="Zinsabrechnung",
        subtitle="Zinsen auf Kontrakte berechnen, buchen und stornieren",
        endpoint="/api/v1/zinsabrechnung", row_route=None, bundle="agrar",
        columns=[
            {"key": "kontrakt_nr", "label": "Kontrakt-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "lieferant_name", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "basisbetrag_eur", "label": "Basis €", "numeric": True, "renderKind": "currency", "sortable": True, "priority": "secondary"},
            {"key": "zinssatz_prozent", "label": "Zinssatz %", "numeric": True, "priority": "secondary"},
            {"key": "tage", "label": "Tage", "numeric": True, "priority": "tertiary"},
            {"key": "zinsbetrag_eur", "label": "Zinsbetrag €", "numeric": True, "renderKind": "currency", "sortable": True, "priority": "primary"},
            {"key": "mwst_betrag_eur", "label": "MwSt €", "numeric": True, "renderKind": "currency", "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "finance.zinsabrechnung.create",
             "commandEndpoint": "/api/v1/zinsabrechnung", "method": "POST",
             "inputFields": _create_fields},
            _EXPORT,
        ],
        row_actions=[
            {"key": "buchen", "label": "Buchen", "dangerLevel": "moderate",
             "permission": "finance.zinsabrechnung.buchen",
             "commandEndpoint": "/api/v1/zinsabrechnung/{entity_id}/buchen", "method": "POST",
             "requiresConfirmation": True,
             "visibleWhen": {"field": "status", "values": ["berechnet", "offen", "gedruckt"]}},
            {"key": "drucken", "label": "Drucken", "dangerLevel": "safe",
             "permission": "finance.zinsabrechnung.drucken",
             "commandEndpoint": "/api/v1/zinsabrechnung/{entity_id}/drucken", "method": "POST",
             "visibleWhen": {"field": "status", "values": ["berechnet", "offen", "gedruckt", "gebucht"]}},
            {"key": "stornieren", "label": "Stornieren", "dangerLevel": "critical",
             "permission": "finance.zinsabrechnung.stornieren",
             "commandEndpoint": "/api/v1/zinsabrechnung/{entity_id}/stornieren", "method": "POST",
             "requiresConfirmation": True,
             "visibleWhen": {"field": "status", "values": ["berechnet", "offen", "gedruckt", "gebucht"]}},
        ],
        dangerous=[
            {"key": "stornieren", "reason": "Erzeugt Stornobeleg und setzt Status storniert."},
        ],
        purpose="Zinsen auf Rohware-Einlagerungskontrakte berechnen, buchen und stornieren.",
        prompts=["Welche Zinsabrechnungen sind noch nicht gebucht?", "Buche Zinsabrechnung {entity_id}."],
        no_workflow="Status steht an der Zinsabrechnung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_agrar_sammelabrechnung_liste() -> dict[str, Any]:
    """Rohware-Sammelabrechnung — Paritaet zur Wizard-Legacy-Maske.

    Create-Felder und berechnen/buchen/loeschen nutzen dieselben Endpunkte wie
    ``sammelabrechnung-legacy.tsx`` (Human/CI/MCP).
    """
    _create_fields = [
        {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
        {"key": "abrechnungsperiode", "label": "Abrechnungsperiode (YYYY-MM)", "type": "period", "required": True},
        {"key": "sammeldatum", "label": "Sammeldatum", "type": "date"},
        {"key": "abrechnungsschema_id", "label": "Abrechnungsschema-ID", "type": "text"},
        {
            "key": "harvest_acceptance_ids",
            "label": "Ernteannahme-IDs (mind. 2)",
            "type": "multiselect",
            "required": True,
            "optionsEndpoint": "/api/v1/agrar/harvest-acceptance/",
            "optionValueKey": "id",
            "optionLabelKey": "acceptance_number",
        },
    ]
    return _liste(
        screen_id="agrar/sammelabrechnung", domain="agrar", title="Rohware-Sammelabrechnung",
        subtitle="Ernteannahmen sammeln, berechnen und buchen",
        endpoint="/api/v1/agrar/sammelabrechnung", row_route=None, bundle="agrar",
        columns=[
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "abrechnungsperiode", "label": "Periode", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "summe_menge_kg", "label": "Menge kg", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "summe_betrag_eur", "label": "Betrag €", "numeric": True, "renderKind": "currency",
             "sortable": True, "priority": "secondary"},
            {"key": "erstellt_am", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "agrar.sammelabrechnung.create",
             "commandEndpoint": "/api/v1/agrar/sammelabrechnung", "method": "POST",
             "inputFields": _create_fields},
            _EXPORT,
        ],
        row_actions=[
            {"key": "berechnen", "label": "Berechnen", "dangerLevel": "moderate",
             "permission": "agrar.sammelabrechnung.berechnen",
             "commandEndpoint": "/api/v1/agrar/sammelabrechnung/{entity_id}/berechnen", "method": "POST",
             "visibleWhen": {"field": "status", "values": ["ENTWURF", "entwurf"]}},
            {"key": "buchen", "label": "Buchen", "dangerLevel": "moderate",
             "permission": "agrar.sammelabrechnung.buchen",
             "commandEndpoint": "/api/v1/agrar/sammelabrechnung/{entity_id}/buchen", "method": "POST",
             "requiresConfirmation": True,
             "visibleWhen": {"field": "status", "values": ["BERECHNET", "berechnet"]}},
            {"key": "loeschen", "label": "Loeschen", "dangerLevel": "critical",
             "permission": "agrar.sammelabrechnung.delete",
             "commandEndpoint": "/api/v1/agrar/sammelabrechnung/{entity_id}", "method": "DELETE",
             "requiresConfirmation": True,
             "visibleWhen": {"field": "status", "values": ["ENTWURF", "entwurf"]}},
        ],
        dangerous=[
            {"key": "loeschen", "reason": "Loescht den Entwurf unwiderruflich."},
            {"key": "buchen", "reason": "Bucht die Sammelabrechnung fest."},
        ],
        purpose="Mehrere Ernteannahmen zu einer Sammelabrechnung zusammenfassen, berechnen und buchen.",
        prompts=["Lege eine Sammelabrechnung an.", "Berechne Sammelabrechnung {entity_id}."],
        no_workflow="Status steht an der Sammelabrechnung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_agrar_qualitaet_nachtrag_liste() -> dict[str, Any]:
    """Unterbrochene Annahmen — Laborwerte nachtragen (Paritaet zur Legacy-Worklist)."""
    _quality_fields = [
        {"key": "feuchte_prozent", "label": "Feuchte %", "type": "number"},
        {"key": "hektolitergewicht_kg_hl", "label": "hl-Gewicht kg/hl", "type": "number"},
        {"key": "besatz", "label": "Besatz %", "type": "number"},
        {"key": "protein_prozent", "label": "Protein %", "type": "number"},
        {"key": "fallzahl", "label": "Fallzahl", "type": "number"},
        {"key": "bemerkungen", "label": "Bemerkung", "type": "textarea"},
        {"key": "labor_code", "label": "Labor / Geraet", "type": "text"},
        {"key": "analysendatum", "label": "Analysendatum", "type": "date"},
    ]
    return _liste(
        screen_id="agrar/annahmen-qualitaet-nachtrag", domain="agrar",
        title="Qualitaets-Nachtrag",
        subtitle="Annahmescheine ohne Laborwerte — zeilenweise oder per Batch",
        endpoint="/api/v1/agrar/harvest-acceptance/?missing_quality=true",
        row_route=None, bundle="agrar",
        columns=[
            {"key": "acceptance_number", "label": "Annahme-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "delivery_date", "label": "Lieferdatum", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "customer_id", "label": "Kunde", "filterable": True, "priority": "secondary"},
            {"key": "release_status", "label": "Status", "renderKind": "status", "filterable": True,
             "priority": "primary"},
            {"key": "vehicle_plate", "label": "Kennzeichen", "filterable": True, "priority": "tertiary"},
        ],
        actions=[
            {
                "key": "batch_nachtragen",
                "label": "Batch speichern",
                "kind": "primary",
                "dangerLevel": "safe",
                "zone": "header",
                "permission": "agrar.qualitaet_nachtrag.create",
                "commandEndpoint": "/api/v1/agrar/harvest-acceptance/quality-batch",
                "method": "POST",
                "inputFields": [
                    {"key": "labor_code", "label": "Labor / Geraet", "type": "text"},
                    {"key": "analysendatum", "label": "Analysendatum", "type": "date"},
                    {
                        "key": "rows",
                        "label": "Zeilen (JSON: acceptance_id + Messwerte)",
                        "type": "textarea",
                        "required": True,
                    },
                ],
            },
            _EXPORT,
        ],
        row_actions=[
            {
                "key": "nachtragen",
                "label": "Nachtragen",
                "dangerLevel": "safe",
                "permission": "agrar.qualitaet_nachtrag.create",
                "commandEndpoint": "/api/v1/agrar/harvest-acceptance/{entity_id}/qualitaetsprotokoll",
                "method": "POST",
                "inputFields": _quality_fields,
            },
        ],
        purpose="Laborwerte aus dem Laborbuch auf Annahmen ohne Qualitaetsprotokoll nachtragen.",
        prompts=["Welche Annahmen haben noch keine Qualitaetswerte?", "Trage Qualitaet fuer Annahme {entity_id} nach."],
        no_workflow="Worklist ohne eigenen Ablauf; Nachtrag setzt das Qualitaetsprotokoll.",
    )


def build_admin_suite_home_cockpit() -> dict[str, Any]:
    """Admin Suite Home — Go-Live-Readiness (Paritaet zur Legacy-Kartenmaske)."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_nav_tile,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite",
        domain="admin",
        title="VALEO Admin Suite",
        subtitle="Gefuehrte Produktionsvorbereitung mit nachvollziehbarer Evidenz",
        business_purpose=(
            "Go-Live-Readiness und Bereichsnachweise der Admin Suite beobachten "
            "(dieselbe Datenquelle wie die Legacy-Readiness-Karten)."
        ),
        example_prompts=[
            "Wie hoch ist der Go-Live-Readiness-Score?",
            "Welche Evidenzbereiche sind blockiert?",
        ],
        test_id="admin-suite",
        summary=[
            {"key": "score", "label": "Readiness %", "tone": "info"},
            {"key": "ready_count", "label": "Bereit", "tone": "success"},
            {"key": "warning_count", "label": "Warnungen", "tone": "warning"},
            {"key": "blocked_count", "label": "Blockiert", "tone": "warning"},
            {"key": "unchecked_count", "label": "Nicht geprueft", "tone": "neutral"},
            {"key": "evaluated_count", "label": "Bewertet", "tone": "neutral"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/admin-suite/readiness"),
            cockpit_list_source("evidence", "/api/v1/admin-suite/readiness/evidence", page_size=50),
        ],
        tables=[
            {
                "key": "evidence",
                "label": "Evidenzbereiche",
                "dataSourceKey": "evidence",
                "pageSize": 50,
                "columns": [
                    {"key": "label", "label": "Bereich", "filterable": True, "priority": "primary"},
                    {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
                    {"key": "evidence", "label": "Nachweis", "priority": "secondary"},
                    {"key": "source", "label": "Quelle", "filterable": True, "priority": "tertiary"},
                    {"key": "details", "label": "Details", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
        ],
        tiles=[
            cockpit_nav_tile("setup", "Ersteinrichtung", target_route="/admin-suite/setup", tone="info"),
            cockpit_nav_tile("migration", "Migration", target_route="/admin-suite/migration", tone="warning"),
            cockpit_nav_tile("security", "Security", target_route="/admin-suite/security", tone="neutral"),
            cockpit_nav_tile("connectors", "Connectors", target_route="/admin-suite/connectors", tone="neutral"),
            cockpit_nav_tile("connectoren", "Auto-Capture", target_route="/admin-suite/connectoren", tone="neutral"),
            cockpit_nav_tile("ki_anbieter", "KI-Anbieter", target_route="/admin-suite/ki-anbieter", tone="info"),
            cockpit_nav_tile("pos_fiscalization", "POS-Fiskal", target_route="/admin-suite/pos-fiscalization", tone="warning"),
            cockpit_nav_tile("devices", "Hardware", target_route="/admin-suite/devices", tone="neutral"),
            cockpit_nav_tile("compliance", "Compliance", target_route="/admin-suite/compliance", tone="neutral"),
            cockpit_nav_tile("operations", "Operations", target_route="/admin-suite/operations", tone="neutral"),
            cockpit_nav_tile("system_status", "System Status", target_route="/admin-suite/system-status", tone="neutral"),
        ],
        actions=[cockpit_refresh_action(permission="admin.admin_suite.read")],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Read-Model-Cockpit ohne eigenen Objekt-Lebenszyklus.",
    )


def _admin_suite_ops_liste(
    *,
    screen_id: str,
    title: str,
    subtitle: str,
    endpoint: str,
    columns: list[dict[str, Any]],
    purpose: str,
) -> dict[str, Any]:
    return _liste(
        screen_id=screen_id,
        domain="admin",
        title=title,
        subtitle=subtitle,
        endpoint=endpoint,
        row_route=None,
        bundle="admin",
        columns=columns,
        actions=[_EXPORT],
        row_actions=[],
        purpose=purpose,
        prompts=[f"Zeig die Eintraege von {title}."],
        no_workflow="Ops-Evidenzliste ohne eigenen Objekt-Lebenszyklus.",
        table_profile="audit",
    )


def build_admin_suite_connectors_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/connectors",
        title="Connector Hub",
        subtitle="Credential-Metadaten ohne Secret-Werte",
        endpoint="/api/v1/admin-suite/connectors",
        columns=[
            {"key": "label", "label": "Connector", "filterable": True, "priority": "primary"},
            {"key": "config_status", "label": "Config", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "live_status", "label": "Live", "filterable": True, "priority": "secondary"},
            {"key": "credential_status", "label": "Credentials", "filterable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Redigierte Connector-Metadaten ohne Secrets oder Live-Probes.",
    )


def build_admin_suite_devices_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/devices",
        title="Hardware Center",
        subtitle="Geraete-Capabilities und Testaktionen",
        endpoint="/api/v1/admin-suite/devices",
        columns=[
            {"key": "label", "label": "Geraet", "filterable": True, "priority": "primary"},
            {"key": "registration_status", "label": "Registry", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "live_status", "label": "Live", "filterable": True, "priority": "secondary"},
            {"key": "registry_source", "label": "Quelle", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Hardware-Capabilities und Registry-Status der Admin Suite.",
    )


def build_admin_suite_operations_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/operations",
        title="Operations Center",
        subtitle="Backup, Restore und Release-Evidenz",
        endpoint="/api/v1/admin-suite/operations",
        columns=[
            {"key": "label", "label": "Bereich", "filterable": True, "priority": "primary"},
            {"key": "implementation_status", "label": "Implementierung", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "runtime_status", "label": "Runtime", "filterable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Operations-Evidenz ohne Live-Probes.",
    )


def build_admin_suite_compliance_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/compliance",
        title="Compliance Evidence",
        subtitle="GoBD, DSGVO, TSE und Meldewesen",
        endpoint="/api/v1/admin-suite/compliance",
        columns=[
            {"key": "label", "label": "Thema", "filterable": True, "priority": "primary"},
            {"key": "implementation_status", "label": "Implementierung", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "external_gate", "label": "Externes Gate", "filterable": True, "priority": "secondary"},
            {"key": "runtime_status", "label": "Runtime", "filterable": True, "priority": "secondary"},
            {"key": "target_path", "label": "Zielpfad", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Compliance-Evidenzmetadaten ohne externe Live-Erfolgsannahmen.",
    )


def build_admin_suite_system_status_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/system-status",
        title="System Status",
        subtitle="Probe-Metadaten ohne Live-Ausfuehrung",
        endpoint="/api/v1/admin-suite/system-status",
        columns=[
            {"key": "label", "label": "Probe", "filterable": True, "priority": "primary"},
            {"key": "probe_status", "label": "Probe", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "runtime_status", "label": "Runtime", "filterable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "priority": "tertiary"},
            {"key": "target_path", "label": "Zielpfad", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Runtime-Probe-Metadaten der Admin Suite.",
    )


def build_admin_suite_diagnostics_liste() -> dict[str, Any]:
    return _admin_suite_ops_liste(
        screen_id="admin-suite/diagnostics",
        title="Diagnosepaket",
        subtitle="Erlaubte Diagnosekategorien ohne Datensammlung",
        endpoint="/api/v1/admin-suite/diagnostics",
        columns=[
            {"key": "label", "label": "Kategorie", "filterable": True, "priority": "primary"},
            {"key": "collection_status", "label": "Sammlung", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "redaction", "label": "Redaktion", "filterable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "priority": "tertiary"},
            {"key": "notes", "label": "Hinweise", "priority": "secondary"},
        ],
        purpose="Diagnose-Manifest ohne automatische Datensammlung.",
    )


def build_admin_suite_setup_liste() -> dict[str, Any]:
    """Ersteinrichtungs-Assistent — Schritte + Statuswechsel wie Legacy."""
    return _liste(
        screen_id="admin-suite/setup",
        domain="admin",
        title="Ersteinrichtungs-Assistent",
        subtitle="Tenant-Setup-Schritte pruefen und abschliessen",
        endpoint="/api/v1/admin-suite/setup/steps",
        row_route=None,
        bundle="admin",
        columns=[
            {"key": "label", "label": "Schritt", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "evidence", "label": "Evidenz", "priority": "secondary"},
            {"key": "responsible", "label": "Verantwortlich", "priority": "tertiary"},
            {"key": "target_path", "label": "Fachmaske", "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {
                "key": "in_arbeit",
                "label": "In Arbeit",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.setup",
                "commandEndpoint": "/api/v1/admin-suite/setup/steps/{entity_id}",
                "method": "PATCH",
                "inputFields": [
                    {"key": "status", "label": "Status", "type": "text", "required": True, "defaultValue": "in_progress"},
                ],
            },
            {
                "key": "abschliessen",
                "label": "Abschliessen",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.setup",
                "commandEndpoint": "/api/v1/admin-suite/setup/steps/{entity_id}",
                "method": "PATCH",
                "requiresConfirmation": True,
                "inputFields": [
                    {"key": "status", "label": "Status", "type": "text", "required": True, "defaultValue": "completed"},
                ],
            },
        ],
        purpose="Setup-Schritte explizit pruefen und dokumentiert abschliessen.",
        prompts=["Welche Setup-Schritte sind noch offen?", "Schließe Setup-Schritt {entity_id} ab."],
        no_workflow="Setup-Fortschritt wird am Tenant gespeichert; die Liste fuehrt keinen eigenen Workflow.",
        table_profile="audit",
    )


_STANDARDARTIKEL = "/api/v1/stammdaten/standardartikel"


def build_admin_suite_standardartikel_liste() -> dict[str, Any]:
    """Ersteinrichtung: Standardrollen - Vorschlag uebernehmen oder vorhandenen Artikel zuordnen (10.12.2026)."""
    screen = _liste(
        screen_id="admin-suite/standardartikel",
        domain="inventory",
        title="Standardrollen",
        subtitle="Dienstleistungsartikel, ueber die Abrechnungen Fracht, Trocknung, Lagergeld usw. finden",
        endpoint=f"{_STANDARDARTIKEL}/vorschlaege",
        row_route=None,
        bundle="admin",
        columns=[
            {"key": "bezeichnung", "label": "Rolle", "filterable": True, "priority": "primary"},
            {"key": "stand", "label": "Stand", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "artikel_nr_vorhanden", "label": "Artikel", "priority": "primary"},
            {"key": "gruppe", "label": "Bereich", "filterable": True, "priority": "secondary"},
            {"key": "empfehlung", "label": "Empfehlung", "filterable": True, "renderKind": "status",
             "priority": "secondary"},
            {"key": "artikel_nr", "label": "Vorschlag Nr.", "priority": "tertiary"},
            {"key": "einheit", "label": "Einheit", "priority": "tertiary"},
            {"key": "steuerschluessel_verkauf", "label": "Steuerschl. VK", "priority": "tertiary"},
            {"key": "hinweis", "label": "Hinweis", "priority": "secondary"},
        ],
        actions=[
            {"key": "empfohlene_uebernehmen", "label": "Empfohlene uebernehmen", "kind": "primary",
             "dangerLevel": "moderate", "zone": "header", "requiresConfirmation": True,
             "permission": "artikel.create", "commandEndpoint": f"{_STANDARDARTIKEL}/empfohlene-uebernehmen", "method": "POST"},
            _EXPORT,
        ],
        row_actions=[
            {"key": "anpassen_uebernehmen", "label": "Vorschlag anpassen und uebernehmen", "dangerLevel": "safe",
             "permission": "artikel.create", "commandEndpoint": f"{_STANDARDARTIKEL}/{{entity_id}}/uebernehmen", "method": "POST",
             "visibleWhen": {"field": "stand", "values": ["offen"]},
             "inputFields": [
                 {"key": "artikel_nr", "label": "Artikel-Nr.", "type": "text", "required": True},
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
                 {"key": "einheit", "label": "Einheit", "type": "text", "required": True},
                 {"key": "steuerschluessel_verkauf", "label": "Steuerschluessel Verkauf", "type": "text",
                  "required": True},
             ]},
            {"key": "zuordnen", "label": "Vorhandenen Artikel zuordnen", "dangerLevel": "safe",
             "permission": "artikel.create", "commandEndpoint": f"{_STANDARDARTIKEL}/{{entity_id}}/zuordnen", "method": "POST",
             "visibleWhen": {"field": "stand", "values": ["offen"]},
             "inputFields": [{"key": "artikel_nr", "label": "Vorhandene Artikel-Nr.", "type": "text",
                              "required": True, "defaultValue": ""}]},
            {"key": "loesen", "label": "Zuordnung loesen", "dangerLevel": "moderate", "requiresConfirmation": True,
             "permission": "artikel.create", "commandEndpoint": f"{_STANDARDARTIKEL}/{{entity_id}}/loesen", "method": "POST",
             "visibleWhen": {"field": "stand", "values": ["zugeordnet"]}},
        ],
        purpose="Systemfunktionen (Fracht, Trocknung, Lagergeld, ...) eindeutig einem Dienstleistungsartikel zuordnen.",
        prompts=["Welche Standardrollen sind noch nicht zugeordnet?", "Ordne Artikel FR-1 der Rolle Fracht zu."],
        no_workflow="Einmalige Einrichtung; die Artikel selbst pflegt die Artikelmaske.",
    )
    screen["tables"][0]["bulkActions"] = [
        {"key": "auswahl_uebernehmen", "label": "Vorschlaege uebernehmen", "dangerLevel": "moderate",
         "permission": "artikel.create", "commandEndpoint": f"{_STANDARDARTIKEL}/auswahl-uebernehmen", "method": "POST"},
    ]
    return screen


_BRANCHENPROFIL = "/api/v1/stammdaten/branchenprofil/warengruppen"


def build_admin_suite_branchenprofil_warengruppen_liste() -> dict[str, Any]:
    """Ersteinrichtung: Warengruppen-Branchenprofil Agrarhandel - Hauptgruppen an- oder abwaehlen (10.12.2026)."""
    screen = _liste(
        screen_id="admin-suite/branchenprofil-warengruppen",
        domain="inventory",
        title="Warengruppen",
        subtitle="Branchenprofil Agrarhandel: Haupt-, Ober- und Warengruppen als Rahmen fuer das eigene Sortiment",
        endpoint=_BRANCHENPROFIL,
        row_route=None,
        bundle="admin",
        columns=[
            {"key": "gruppe_nr", "label": "Nr.", "priority": "primary"},
            {"key": "bezeichnung", "label": "Hauptwarengruppe", "filterable": True, "priority": "primary"},
            {"key": "stand", "label": "Stand", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "oberwarengruppen", "label": "Oberwarengruppen", "priority": "secondary"},
            {"key": "anzahl_vorhanden", "label": "Vorhanden", "priority": "secondary"},
            {"key": "anzahl_gruppen", "label": "Gruppen im Profil", "priority": "tertiary"},
            {"key": "abweichend", "label": "Abweichend belassen", "priority": "tertiary"},
            {"key": "profil", "label": "Profil", "priority": "tertiary"},
        ],
        actions=[
            {"key": "profil_uebernehmen", "label": "Ganzes Profil uebernehmen", "kind": "primary",
             "dangerLevel": "moderate", "zone": "header", "requiresConfirmation": True,
             "permission": "artikel.create", "commandEndpoint": f"{_BRANCHENPROFIL}/installieren", "method": "POST"},
            _EXPORT,
        ],
        row_actions=[
            {"key": "hauptgruppe_uebernehmen", "label": "Hauptgruppe uebernehmen", "dangerLevel": "safe",
             "permission": "artikel.create", "commandEndpoint": f"{_BRANCHENPROFIL}/{{entity_id}}/installieren",
             "method": "POST", "visibleWhen": {"field": "stand", "values": ["fehlend", "teilweise"]}},
        ],
        purpose="Warengruppenhierarchie fuer einen Landhandel vorschlagen; Vorhandenes bleibt unveraendert.",
        prompts=["Welche Hauptwarengruppen des Profils fehlen noch?", "Uebernimm die Hauptwarengruppe 200."],
        no_workflow="Einmalige Einrichtung; gepflegt werden die Gruppen in der Warengruppenpflege.",
    )
    screen["tables"][0]["bulkActions"] = [
        {"key": "auswahl_uebernehmen", "label": "Hauptgruppen uebernehmen", "dangerLevel": "moderate",
         "permission": "artikel.create", "commandEndpoint": f"{_BRANCHENPROFIL}/auswahl-installieren",
         "method": "POST"},
    ]
    return screen


def build_admin_suite_migration_cockpit() -> dict[str, Any]:
    """Migration Cockpit — Profile + Batches + Dry-Run-Anlage (Paritaet Legacy)."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite/migration",
        domain="admin",
        title="Migration Cockpit",
        subtitle="Dry Run, Mapping-Version und Reconciliation vor jeder produktiven Freigabe",
        business_purpose=(
            "Import-Profile und Dry-Run-Batches der Admin Suite beobachten und freigeben; "
            "Produktivimport bleibt gesperrt bis Reconciliation abgenommen ist."
        ),
        example_prompts=[
            "Welche Migrationsprofile sind verfuegbar?",
            "Lege einen Dry-Run-Batch fuer Profil l3 an.",
        ],
        test_id="admin-suite-migration",
        summary=[
            {"key": "profile_count", "label": "Profile", "tone": "neutral"},
            {"key": "available_profiles", "label": "Verfuegbar", "tone": "success"},
            {"key": "blocked_profiles", "label": "Gesperrt", "tone": "warning"},
            {"key": "batch_count", "label": "Batches", "tone": "info"},
            {"key": "approved_batches", "label": "Freigegeben", "tone": "success"},
            {"key": "execute_locked", "label": "Execute gesperrt", "tone": "warning"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/admin-suite/migration/overview"),
            cockpit_list_source("profiles", "/api/v1/admin-suite/migration/profiles", page_size=50),
            cockpit_list_source("batches", "/api/v1/admin-suite/migration/batches", page_size=50),
        ],
        tables=[
            {
                "key": "profiles",
                "label": "Profile",
                "dataSourceKey": "profiles",
                "pageSize": 50,
                "columns": [
                    {"key": "label", "label": "Profil", "filterable": True, "priority": "primary"},
                    {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
                    {"key": "adapter", "label": "Adapter", "priority": "secondary"},
                    {"key": "notes", "label": "Hinweise", "priority": "secondary"},
                ],
                "rowActions": [],
            },
            {
                "key": "batches",
                "label": "Batches",
                "dataSourceKey": "batches",
                "pageSize": 50,
                "columns": [
                    {"key": "source_profile", "label": "Profil", "filterable": True, "priority": "primary"},
                    {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
                    {"key": "mapping_version", "label": "Mapping", "priority": "secondary"},
                    {"key": "source_hash", "label": "Hash", "priority": "tertiary"},
                    {"key": "reconciliation_ok", "label": "Recon OK", "priority": "secondary"},
                ],
                "rowActions": [
                    {
                        "key": "freigeben",
                        "label": "Freigeben",
                        "dangerLevel": "moderate",
                        "permission": "admin.admin_suite.migration",
                        "commandEndpoint": "/api/v1/admin-suite/migration/batches/{entity_id}/approve",
                        "method": "POST",
                        "requiresConfirmation": True,
                    },
                ],
            },
        ],
        actions=[
            cockpit_refresh_action(permission="admin.admin_suite.read"),
            {
                "key": "dry_run_anlegen",
                "label": "Dry-Run anlegen",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.migration",
                "commandEndpoint": "/api/v1/admin-suite/migration/batches",
                "method": "POST",
                "inputFields": [
                    {"key": "source_profile", "label": "Profil-Key", "type": "text", "required": True},
                    {"key": "source_ref", "label": "Quellen-Referenz", "type": "text", "required": True},
                    {"key": "source_hash", "label": "Quellen-Hash", "type": "text", "required": True},
                    {"key": "mapping_version", "label": "Mapping-Version", "type": "text", "required": True},
                ],
            },
        ],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Migration-Cockpit ohne eigenen Objekt-Lebenszyklus; Execute bleibt gesperrt.",
    )


def build_admin_suite_security_cockpit() -> dict[str, Any]:
    """Security Governance — Menschen-/Agentenrollen + SoD-Simulation."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite/security",
        domain="admin",
        title="Security und Agent Governance",
        subtitle="Lesende Sicht auf RBAC-Pakete; Simulationen aendern keine Rechte",
        business_purpose=(
            "Bestehende Menschen- und Agentenrollen einsehen und effektive Rechte "
            "serverseitig simulieren (SoD-Warnungen), ohne Rechte zu veraendern."
        ),
        example_prompts=[
            "Welche Agentenrollen gibt es?",
            "Simuliere effektive Rechte fuer admin und agent_readonly.",
        ],
        test_id="admin-suite-security",
        summary=[
            {"key": "human_role_count", "label": "Menschenrollen", "tone": "info"},
            {"key": "agent_role_count", "label": "Agentenrollen", "tone": "neutral"},
            {"key": "role_count", "label": "Rollen gesamt", "tone": "neutral"},
            {"key": "sod_simulation_only", "label": "Nur Simulation", "tone": "warning"},
            {"key": "agent_admin_blocked", "label": "Agent-Admin gesperrt", "tone": "success"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/admin-suite/security/overview"),
            cockpit_list_source("roles", "/api/v1/admin-suite/security/roles", page_size=100),
            cockpit_list_source("agent_roles", "/api/v1/admin-suite/security/agent-roles", page_size=50),
        ],
        tables=[
            {
                "key": "roles",
                "label": "Menschenrollen",
                "dataSourceKey": "roles",
                "pageSize": 50,
                "columns": [
                    {"key": "key", "label": "Rolle", "filterable": True, "priority": "primary"},
                    {"key": "permission_count", "label": "Rechte", "priority": "secondary"},
                    {"key": "permissions_text", "label": "Permissions", "priority": "secondary"},
                    {"key": "notes", "label": "Hinweise", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
            {
                "key": "agent_roles",
                "label": "Agentenrollen",
                "dataSourceKey": "agent_roles",
                "pageSize": 50,
                "columns": [
                    {"key": "key", "label": "Rolle", "filterable": True, "priority": "primary"},
                    {"key": "permission_count", "label": "Rechte", "priority": "secondary"},
                    {"key": "permissions_text", "label": "Permissions", "priority": "secondary"},
                    {"key": "notes", "label": "Hinweise", "priority": "secondary"},
                ],
                "rowActions": [],
            },
        ],
        actions=[
            cockpit_refresh_action(permission="admin.admin_suite.read"),
            {
                "key": "simulieren",
                "label": "Rechte simulieren",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.security",
                "commandEndpoint": "/api/v1/admin-suite/security/simulate",
                "method": "POST",
                "inputFields": [
                    {
                        "key": "roles",
                        "label": "Rollen (kommagetrennt)",
                        "type": "text",
                        "required": True,
                        "helpText": "Beispiel: admin,agent_readonly — Server splittet und validiert.",
                    },
                ],
            },
        ],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Security-Cockpit ist Read-Model; Simulation aendert keine Rechte.",
    )


def build_admin_suite_ki_anbieter_cockpit() -> dict[str, Any]:
    """KI-Anbieter (NeuroAI) — LLM-Gateway speichern/testen."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_nav_tile,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite/ki-anbieter",
        domain="admin",
        title="KI-Anbieter (NeuroAI)",
        subtitle="Anbieterunabhaengige LLM-Konfiguration fuer NeuroAI",
        business_purpose=(
            "LLM-Gateway (Anthropic / OpenAI-kompatibel / Ollama) konfigurieren und testen; "
            "API-Keys werden nie ausgegeben."
        ),
        example_prompts=[
            "Welcher KI-Anbieter ist aktiv?",
            "Teste die LLM-Verbindung.",
        ],
        test_id="admin-suite-ki-anbieter",
        summary=[
            {"key": "provider", "label": "Anbieter", "tone": "info"},
            {"key": "model", "label": "Modell", "tone": "neutral"},
            {"key": "enabled", "label": "Aktiviert", "tone": "success"},
            {"key": "available", "label": "Einsatzbereit", "tone": "success"},
            {"key": "api_key_set", "label": "API-Key gesetzt", "tone": "neutral"},
            {"key": "temperature", "label": "Temperatur", "tone": "neutral"},
            {"key": "base_url", "label": "Base-URL", "tone": "tertiary"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/admin-suite/llm-gateway"),
        ],
        tiles=[
            cockpit_nav_tile("home", "Zur Admin Suite", target_route="/admin-suite", tone="neutral"),
        ],
        actions=[
            cockpit_refresh_action(permission="admin.admin_suite.read"),
            {
                "key": "speichern",
                "label": "Speichern",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.ki",
                "commandEndpoint": "/api/v1/admin-suite/llm-gateway",
                "method": "PUT",
                "inputFields": [
                    {"key": "provider", "label": "Anbieter", "type": "text", "required": True,
                     "helpText": "anthropic | openai_compatible | ollama"},
                    {"key": "base_url", "label": "Base-URL", "type": "text", "required": False},
                    {"key": "model", "label": "Modell", "type": "text", "required": False},
                    {"key": "api_key", "label": "API-Key (leer = behalten)", "type": "password", "required": False},
                    {"key": "temperature", "label": "Temperatur", "type": "number", "required": False, "defaultValue": 0.2},
                    {"key": "enabled", "label": "Aktiviert", "type": "boolean", "required": False, "defaultValue": True},
                ],
            },
            {
                "key": "testen",
                "label": "Verbindung testen",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.ki",
                "commandEndpoint": "/api/v1/admin-suite/llm-gateway/test",
                "method": "POST",
            },
        ],
        context_rail="combined",
        requires_virtual_tables=False,
        no_workflow_reason="Konfigurations-Cockpit ohne eigenen Objekt-Lebenszyklus.",
    )


def build_admin_suite_connectoren_cockpit() -> dict[str, Any]:
    """Auto-Capture-Connectoren (STT + IMAP) — flache PUT/Test/Poll-Aktionen."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_nav_tile,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite/connectoren",
        domain="admin",
        title="Auto-Capture-Connectoren",
        subtitle="STT- und IMAP-Einstellungen fuer automatische Kontakt-Erfassung",
        business_purpose=(
            "STT- und IMAP-Connectoren pro Mandant konfigurieren, testen und IMAP abrufen; "
            "Secrets werden nie ausgegeben."
        ),
        example_prompts=[
            "Ist der STT-Server konfiguriert?",
            "Teste das IMAP-Postfach.",
        ],
        test_id="admin-suite-connectoren",
        summary=[
            {"key": "stt_configured", "label": "STT bereit", "tone": "success"},
            {"key": "stt_enabled", "label": "STT aktiv", "tone": "info"},
            {"key": "stt_model", "label": "STT-Modell", "tone": "neutral"},
            {"key": "imap_configured", "label": "IMAP bereit", "tone": "success"},
            {"key": "imap_enabled", "label": "IMAP aktiv", "tone": "info"},
            {"key": "imap_host", "label": "IMAP-Host", "tone": "neutral"},
            {"key": "imap_user", "label": "IMAP-User", "tone": "tertiary"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/admin-suite/capture-connectors/overview"),
        ],
        tiles=[
            cockpit_nav_tile("home", "Zur Admin Suite", target_route="/admin-suite", tone="neutral"),
        ],
        actions=[
            cockpit_refresh_action(permission="admin.admin_suite.read"),
            {
                "key": "stt_speichern",
                "label": "STT speichern",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.connectoren",
                "commandEndpoint": "/api/v1/admin-suite/capture-connectors/stt",
                "method": "PUT",
                "inputFields": [
                    {"key": "enabled", "label": "STT aktiviert", "type": "boolean", "required": False, "defaultValue": True},
                    {"key": "base_url", "label": "Base-URL", "type": "text", "required": False},
                    {"key": "model", "label": "Modell", "type": "text", "required": False},
                    {"key": "language", "label": "Sprache", "type": "text", "required": False, "defaultValue": "de"},
                    {"key": "api_key", "label": "API-Key (leer = behalten)", "type": "password", "required": False},
                ],
            },
            {
                "key": "stt_testen",
                "label": "STT testen",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.connectoren",
                "commandEndpoint": "/api/v1/admin-suite/capture-connectors/stt/test",
                "method": "POST",
            },
            {
                "key": "imap_speichern",
                "label": "IMAP speichern",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.connectoren",
                "commandEndpoint": "/api/v1/admin-suite/capture-connectors/imap",
                "method": "PUT",
                "inputFields": [
                    {"key": "enabled", "label": "IMAP aktiviert", "type": "boolean", "required": False},
                    {"key": "host", "label": "Host", "type": "text", "required": False},
                    {"key": "port", "label": "Port", "type": "number", "required": False, "defaultValue": 993},
                    {"key": "ssl", "label": "SSL", "type": "boolean", "required": False, "defaultValue": True},
                    {"key": "user", "label": "Benutzer", "type": "text", "required": False},
                    {"key": "password", "label": "Passwort (leer = behalten)", "type": "password", "required": False},
                    {"key": "inbox", "label": "Posteingang", "type": "text", "required": False, "defaultValue": "INBOX"},
                    {"key": "sent", "label": "Gesendet-Ordner", "type": "text", "required": False},
                    {"key": "own_addresses", "label": "Eigene Adressen", "type": "text", "required": False},
                    {"key": "poll_seconds", "label": "Poll-Intervall (s)", "type": "number", "required": False, "defaultValue": 60},
                ],
            },
            {
                "key": "imap_testen",
                "label": "IMAP testen",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "admin.admin_suite.connectoren",
                "commandEndpoint": "/api/v1/admin-suite/capture-connectors/imap/test",
                "method": "POST",
            },
            {
                "key": "imap_abrufen",
                "label": "IMAP jetzt abrufen",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.connectoren",
                "commandEndpoint": "/api/v1/admin-suite/capture-connectors/imap/poll",
                "method": "POST",
                "requiresConfirmation": True,
            },
        ],
        context_rail="combined",
        requires_virtual_tables=False,
        no_workflow_reason="Connector-Konfiguration ohne eigenen Objekt-Lebenszyklus.",
    )


def build_admin_suite_pos_fiscalization_cockpit() -> dict[str, Any]:
    """POS-Fiskalisierung — Config speichern + Produkt-Readiness."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_nav_tile,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin-suite/pos-fiscalization",
        domain="admin",
        title="POS-Fiskalisierung",
        subtitle="fiskaly oder Swissbit als TSE; DSFinV-K getrennt konfiguriert",
        business_purpose=(
            "Mandantenkonfiguration der POS-Fiskalisierung speichern und Readiness "
            "(TSE, DSFinV-K, optionale Produkte) beobachten."
        ),
        example_prompts=[
            "Ist die POS-Fiskalisierung bereit?",
            "Speichere die TSE-Konfiguration.",
        ],
        test_id="admin-suite-pos-fiscalization",
        summary=[
            {"key": "ready", "label": "Bereit", "tone": "success"},
            {"key": "configured", "label": "Konfiguriert", "tone": "info"},
            {"key": "provider", "label": "TSE-Provider", "tone": "neutral"},
            {"key": "dsfinvk_provider", "label": "DSFinV-K", "tone": "neutral"},
            {"key": "sign_ready", "label": "Signatur bereit", "tone": "success"},
            {"key": "dsfinvk_ready", "label": "DSFinV-K bereit", "tone": "success"},
            {"key": "blocker_text", "label": "Blocker", "tone": "warning"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/pos/fiscalization/overview"),
            cockpit_list_source("products", "/api/v1/pos/fiscalization/products", page_size=20),
        ],
        tables=[
            {
                "key": "products",
                "label": "Optionale fiskaly-Produkte",
                "dataSourceKey": "products",
                "pageSize": 20,
                "columns": [
                    {"key": "label", "label": "Produkt", "filterable": True, "priority": "primary"},
                    {"key": "ready", "label": "Bereit", "filterable": True, "renderKind": "status", "priority": "primary"},
                    {"key": "blockers", "label": "Blocker", "priority": "secondary"},
                    {"key": "execution_note", "label": "Hinweis", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
        ],
        tiles=[
            cockpit_nav_tile("home", "Zur Admin Suite", target_route="/admin-suite", tone="neutral"),
        ],
        actions=[
            cockpit_refresh_action(permission="admin.admin_suite.read"),
            {
                "key": "speichern",
                "label": "Konfiguration speichern",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "moderate",
                "permission": "admin.admin_suite.pos",
                "commandEndpoint": "/api/v1/pos/fiscalization/config",
                "method": "PUT",
                "inputFields": [
                    {"key": "provider", "label": "TSE-Provider", "type": "text", "required": True,
                     "helpText": "fiskaly | swissbit_cloud | swissbit_gateway | simulation"},
                    {"key": "dsfinvk_provider", "label": "DSFinV-K-Provider", "type": "text", "required": True,
                     "defaultValue": "fiskaly"},
                    {"key": "cash_register_id", "label": "Kassen-/TSS-ID", "type": "text", "required": True},
                    {"key": "client_id", "label": "Client-ID", "type": "text", "required": True},
                    {"key": "terminal_id", "label": "Terminal-ID", "type": "text", "required": False},
                    {"key": "simulation_allowed", "label": "Simulation freigeben", "type": "boolean",
                     "required": False, "defaultValue": False},
                ],
            },
        ],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Fiskalisierungs-Konfiguration ohne eigenen Objekt-Lebenszyklus.",
    )


def build_agrar_kunden_schlagkartei_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_agrar_workbench import build_agrar_kunden_schlagkartei

    return build_agrar_kunden_schlagkartei()


def build_agrar_milchvieh_karte_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_agrar_workbench import build_agrar_milchvieh_karte

    return build_agrar_milchvieh_karte()


def build_agrar_ernte_annahme_erfassung_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_agrar_workbench import build_agrar_ernte_annahme_erfassung

    return build_agrar_ernte_annahme_erfassung()


def build_annahme_abrechnung_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_agrar_workbench import build_annahme_abrechnung

    return build_annahme_abrechnung()


def build_lager_materialfluss_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_lager_workbench import build_lager_materialfluss

    return build_lager_materialfluss()


def build_konditionen_konditionssystem_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_pricing_workbench import build_konditionen_konditionssystem

    return build_konditionen_konditionssystem()


def build_fuhrpark_fahrzeug_vertiefung_workbench() -> dict[str, Any]:
    from app.core.screen_definitions_fleet_workbench import build_fuhrpark_fahrzeug_vertiefung

    return build_fuhrpark_fahrzeug_vertiefung()


def build_admin_externe_gates_cockpit() -> dict[str, Any]:
    """Externe Gates — DATEV/ELSTER/TSE/DMS/Bank Status (Paritaet Legacy-Karten)."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin/externe-gates",
        domain="admin",
        title="Externe Gates",
        subtitle="Integrationsstatus: DATEV · ELSTER · TSE · DMS · Bank/SEPA",
        business_purpose=(
            "Status externer Integrationssysteme beobachten "
            "(dieselbe Datenquelle wie die Legacy-Gate-Karten)."
        ),
        example_prompts=[
            "Welche externen Gates haben Handlungsbedarf?",
            "Ist DATEV OK?",
        ],
        test_id="admin-externe-gates",
        summary=[
            {"key": "gesamt", "label": "Systeme", "tone": "neutral"},
            {"key": "ok_count", "label": "OK", "tone": "success"},
            {"key": "warning_count", "label": "Warnungen", "tone": "warning"},
            {"key": "faellig_count", "label": "Faellig", "tone": "warning"},
            {"key": "fehler_count", "label": "Fehler", "tone": "warning"},
            {"key": "problem_count", "label": "Handlungsbedarf", "tone": "warning"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/external-gates/overview"),
            cockpit_list_source("gates", "/api/v1/external-gates/items", page_size=50),
        ],
        tables=[
            {
                "key": "gates",
                "label": "Systeme",
                "dataSourceKey": "gates",
                "pageSize": 50,
                "columns": [
                    {"key": "label", "label": "System", "filterable": True, "priority": "primary"},
                    {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
                    {"key": "kategorie", "label": "Kategorie", "filterable": True, "priority": "secondary"},
                    {"key": "hinweis", "label": "Hinweis", "priority": "secondary"},
                    {"key": "simulated", "label": "Simuliert", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
        ],
        actions=[cockpit_refresh_action(permission="admin.externe_gates.read")],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Read-Model-Dashboard ohne eigenen Objekt-Lebenszyklus.",
    )


def build_admin_control_center_agent_ops_workbench() -> dict[str, Any]:
    """Agent Ops Unterseite — Surface + Persistence-Read-Model (Paritaet Legacy)."""
    return {
        "schemaVersion": 1,
        "id": "admin/control-center/agent-ops",
        "domain": "admin",
        "mode": "cockpit",
        "title": "Admin Kontrollzentrum: Agent Ops",
        "subtitle": "Ticket-Steuerung, Chain of Command und Persistenz-Nachweis",
        "adapter": {"type": "native", "sourceId": "admin/control-center/agent-ops", "temporary": False},
        "layout": {"floorplan": "cockpit", "density": "compact", "contextRail": "audit", "tableProfile": "audit"},
        "dataSources": [
            {
                "key": "entity",
                "endpoint": "/api/v1/agents/neuroassist/ops/persistence",
                "staleTimeMs": 15_000,
            },
        ],
        "fields": [
            {"key": "tenant_id", "label": "Mandant", "type": "text", "readOnly": True},
            {"key": "persisted", "label": "Persistiert", "type": "boolean", "readOnly": True},
            {"key": "history_count", "label": "History", "type": "number", "readOnly": True},
            {"key": "state_path", "label": "State-Pfad", "type": "text", "readOnly": True},
            {"key": "history_path", "label": "History-Pfad", "type": "text", "readOnly": True},
            {"key": "persisted_at", "label": "Persistiert am", "type": "text", "readOnly": True},
        ],
        "actions": [
            {
                "key": "refresh",
                "label": "Aktualisieren",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "studio.admin-control-center.read",
                "localEffect": "refresh",
            },
        ],
        "specialized": {"type": "admin_workbench", "id": "admin/control-center/agent-ops"},
        "noWorkflowReason": "Ops-Read-Model ohne eigenen Beleg-Lebenszyklus.",
        "noProcessChainReason": "Agent-Ops ist Leitstand, keine Belegkette.",
        "performance": {
            "initialPayloadBudgetKb": 100,
            "requiresLazyTabs": True,
            "requiresVirtualTables": False,
            "lookupMinChars": 2,
            "bundleGroup": "admin",
        },
        "agentContract": {
            "businessPurpose": "Agent-Ops-Zustand und Persistenznachweis einsehen.",
            "examplePrompts": ["Ist Agent Ops persistiert?"],
            "sensitiveFields": [],
            "forbiddenAgentTasks": ["Agent-Ops-Zustand ohne Audit aendern"],
            "testSelectors": {"screenRoot": "[data-testid='native-cockpit-admin-control-center-agent-ops']"},
        },
    }


def build_admin_control_center_superglue_workbench() -> dict[str, Any]:
    """Superglue Unterseite — Connector-/Policy-Surface mit denselben Commands wie Legacy."""
    # OpenAPI deklariert {tenant_id}; Laufzeit nutzt denselben Pfad (z. B. tenant_id=default).
    base = "/api/v1/agent/integrations/providers/superglue/tenants/{tenant_id}"
    return {
        "schemaVersion": 1,
        "id": "admin/control-center/superglue",
        "domain": "admin",
        "mode": "cockpit",
        "title": "Admin Kontrollzentrum: Superglue",
        "subtitle": "Connector- und Policy-Overrides fuer Integrationen",
        "adapter": {"type": "native", "sourceId": "admin/control-center/superglue", "temporary": False},
        "layout": {"floorplan": "cockpit", "density": "compact", "contextRail": "audit", "tableProfile": "audit"},
        "dataSources": [
            {"key": "entity", "endpoint": f"{base}/admin-state", "staleTimeMs": 15_000},
            {"key": "wizard", "endpoint": f"{base}/wizard", "staleTimeMs": 15_000},
        ],
        "fields": [
            {"key": "tenant_id", "label": "Mandant", "type": "text", "readOnly": True},
            {"key": "storage_path", "label": "Storage", "type": "text", "readOnly": True},
            {"key": "connector_key", "label": "Connector", "type": "text"},
            {"key": "system_url", "label": "System-URL", "type": "text"},
            {"key": "run_retention_days", "label": "Run-Retention (Tage)", "type": "number"},
            {"key": "artifact_retention_days", "label": "Artifact-Retention (Tage)", "type": "number"},
            {"key": "execution_enabled", "label": "Execution aktiv", "type": "boolean"},
            {"key": "require_tenant_secrets", "label": "Tenant-Secrets Pflicht", "type": "boolean"},
        ],
        "actions": [
            {
                "key": "refresh",
                "label": "Aktualisieren",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "safe",
                "permission": "studio.admin-control-center.read",
                "localEffect": "refresh",
            },
            {
                "key": "connector_override",
                "label": "Connector Override speichern",
                "kind": "primary",
                "zone": "header",
                "dangerLevel": "moderate",
                "forbiddenForAgents": True,
                "permission": "studio.admin-control-center.superglue",
                "commandEndpoint": f"{base}/connectors/{{connector_key}}/config",
                "method": "POST",
                "surfaceOnly": True,
                "inputFields": [
                    {"key": "connector_key", "label": "Connector", "type": "text", "required": True},
                    {"key": "system_url", "label": "System-URL", "type": "text", "required": True},
                ],
            },
            {
                "key": "policy_override",
                "label": "Policy Override speichern",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "moderate",
                "forbiddenForAgents": True,
                "permission": "studio.admin-control-center.superglue",
                "commandEndpoint": f"{base}/policy",
                "method": "POST",
                "surfaceOnly": True,
                "inputFields": [
                    {"key": "execution_enabled", "label": "Execution aktiv", "type": "boolean"},
                    {"key": "require_tenant_secrets", "label": "Tenant-Secrets Pflicht", "type": "boolean"},
                    {"key": "run_retention_days", "label": "Run-Retention", "type": "number"},
                    {"key": "artifact_retention_days", "label": "Artifact-Retention", "type": "number"},
                ],
            },
            {
                "key": "wizard_apply",
                "label": "Wizard-Schritt anwenden",
                "kind": "secondary",
                "zone": "header",
                "dangerLevel": "moderate",
                "forbiddenForAgents": True,
                "permission": "studio.admin-control-center.superglue",
                "commandEndpoint": f"{base}/wizard/apply",
                "method": "POST",
                "surfaceOnly": True,
                "inputFields": [
                    {"key": "completed_step", "label": "Abgeschlossener Schritt", "type": "text", "required": True},
                    {"key": "next_step", "label": "Naechster Schritt", "type": "text"},
                ],
            },
        ],
        "specialized": {"type": "admin_workbench", "id": "admin/control-center/superglue"},
        "noWorkflowReason": "Integrations-Leitstand ohne eigenen Beleg-Lebenszyklus.",
        "noProcessChainReason": "Superglue ist Connector-Steuerung, keine Belegkette.",
        "performance": {
            "initialPayloadBudgetKb": 100,
            "requiresLazyTabs": True,
            "requiresVirtualTables": False,
            "lookupMinChars": 2,
            "bundleGroup": "admin",
        },
        "agentContract": {
            "businessPurpose": "Superglue-Connector- und Policy-Overrides steuern.",
            "examplePrompts": ["Zeig den Superglue-Status.", "Speichere einen Connector-Override."],
            "sensitiveFields": ["system_url"],
            "forbiddenAgentTasks": ["Connector-Overrides ohne Audit aendern"],
            "testSelectors": {"screenRoot": "[data-testid='native-cockpit-admin-control-center-superglue']"},
        },
    }


def build_agrar_milchvieh_crosssell_cockpit() -> dict[str, Any]:
    """Milchvieh Cross-Sell — KPI-Summary + Kundenliste + Produktgruppen (Legacy-Paritaet)."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="agrar/milchvieh-crosssell",
        domain="agrar",
        title="Milchvieh Cross-Sell",
        subtitle="Hygiene-Bedarf, Kraftfutter- und Umsatzpotenzial",
        business_purpose=(
            "Landhandel-Umsatzpotenzial, Kraftfutter und Eutergesundheit/Hygiene "
            "je Milchvieh-Kunde auswerten (Read-Model)."
        ),
        example_prompts=[
            "Welche Milchvieh-Kunden haben hohen Hygiene-Bedarf?",
            "Zeig das Cross-Sell-Potenzial nach Produktgruppe.",
        ],
        test_id="agrar-milchvieh-crosssell",
        summary=[
            {"key": "kunden", "label": "Milchvieh-Kunden", "tone": "info"},
            {"key": "milchmenge_l_jahr_gesamt", "label": "Milch l/Jahr", "tone": "neutral"},
            {"key": "crosssell_eur_jahr_ziel", "label": "Cross-Sell Ziel €", "tone": "success"},
            {"key": "dippmittel_l_jahr_gesamt", "label": "Dippmittel L/Jahr", "tone": "neutral"},
            {"key": "kraftfutter_t_jahr_gesamt_min", "label": "Kraftfutter t min", "tone": "neutral"},
            {"key": "kraftfutter_t_jahr_gesamt_max", "label": "Kraftfutter t max", "tone": "neutral"},
            {"key": "crosssell_eur_jahr_gewinnbar_min", "label": "Gewinnbar € min", "tone": "warning"},
            {"key": "crosssell_eur_jahr_gewinnbar_max", "label": "Gewinnbar € max", "tone": "warning"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/agrar/milchvieh-crosssell/summary"),
            cockpit_list_source("kunden", "/api/v1/agrar/milchvieh-crosssell", page_size=100),
            cockpit_list_source(
                "produktgruppen",
                "/api/v1/agrar/milchvieh-crosssell/produktgruppen",
                page_size=50,
            ),
        ],
        tables=[
            {
                "key": "kunden",
                "label": "Kunden",
                "dataSourceKey": "kunden",
                "pageSize": 50,
                "virtualized": True,
                "rowHeight": 40,
                "columns": [
                    {"key": "name", "label": "Betrieb", "filterable": True, "priority": "primary"},
                    {"key": "kunden_nr", "label": "Kunden-Nr.", "filterable": True, "priority": "secondary"},
                    {"key": "plz", "label": "PLZ", "filterable": True, "priority": "tertiary"},
                    {"key": "ort", "label": "Ort", "filterable": True, "priority": "secondary"},
                    {"key": "herd_size_kuehe", "label": "Kühe", "numeric": True, "sortable": True,
                     "priority": "primary"},
                    {"key": "milchmenge_l_jahr", "label": "Milch l/J", "numeric": True, "sortable": True,
                     "priority": "secondary"},
                    {"key": "zellzahl_tsd_ml", "label": "Zellzahl", "numeric": True, "priority": "secondary"},
                    {"key": "hygiene_bedarf", "label": "Hygiene", "filterable": True, "renderKind": "status",
                     "priority": "primary"},
                    {"key": "kraftfutter_t_jahr_min", "label": "KF t min", "numeric": True, "priority": "tertiary"},
                    {"key": "kraftfutter_t_jahr_max", "label": "KF t max", "numeric": True, "priority": "tertiary"},
                    {"key": "crosssell_ziel_eur", "label": "Ziel €", "numeric": True, "renderKind": "currency",
                     "sortable": True, "priority": "primary"},
                    {"key": "crosssell_gewinnbar_eur_min", "label": "Gewinnbar min", "numeric": True,
                     "renderKind": "currency", "priority": "secondary"},
                    {"key": "crosssell_gewinnbar_eur_max", "label": "Gewinnbar max", "numeric": True,
                     "renderKind": "currency", "priority": "secondary"},
                ],
                "rowActions": [],
            },
            {
                "key": "produktgruppen",
                "label": "Produktgruppen",
                "dataSourceKey": "produktgruppen",
                "pageSize": 25,
                "columns": [
                    {"key": "label", "label": "Produktgruppe", "filterable": True, "priority": "primary"},
                    {"key": "key", "label": "Key", "filterable": True, "priority": "tertiary"},
                    {"key": "eur_jahr_min", "label": "€/Jahr min", "numeric": True, "renderKind": "currency",
                     "priority": "secondary"},
                    {"key": "eur_jahr_max", "label": "€/Jahr max", "numeric": True, "renderKind": "currency",
                     "priority": "secondary"},
                ],
                "rowActions": [],
            },
        ],
        actions=[cockpit_refresh_action(permission="agrar.milchvieh_crosssell.read")],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Read-Model-Cockpit ohne eigenen Objekt-Lebenszyklus.",
    )


def build_agrar_erntefenster_konfig_liste() -> dict[str, Any]:
    """Erntefenster-Kampagnen — Paritaet zur Legacy-Konfig-Maske."""
    _create_fields = [
        {
            "key": "template_id",
            "label": "Vorlage",
            "type": "select",
            "required": True,
            "optionsEndpoint": "/api/v1/admin/erntefenster-templates",
            "optionValueKey": "id",
            "optionLabelKey": "name",
        },
        {"key": "name", "label": "Kampagnenname", "type": "text", "required": True},
        {"key": "year", "label": "Jahr", "type": "number", "required": True},
        {"key": "start_mmdd", "label": "Start (MM-DD)", "type": "text"},
        {"key": "end_mmdd", "label": "Ende (MM-DD)", "type": "text"},
    ]
    return _liste(
        screen_id="agrar/erntefenster-konfig", domain="agrar",
        title="Erntefenster-Konfiguration",
        subtitle="Saisonale Kampagnen aus Vorlagen anlegen und Alt-Daten zuordnen",
        endpoint="/api/v1/admin/erntefenster-campaigns", row_route=None, bundle="agrar",
        columns=[
            {"key": "name", "label": "Kampagne", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "start_date", "label": "Start", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "end_date", "label": "Ende", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "process_key", "label": "Prozess", "filterable": True, "priority": "secondary"},
            {"key": "template_id", "label": "Vorlage", "filterable": True, "priority": "tertiary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Kampagne aus Vorlage", "kind": "primary", "dangerLevel": "safe",
             "zone": "header", "permission": "agrar.erntefenster.create",
             "commandEndpoint": "/api/v1/admin/erntefenster-from-template", "method": "POST",
             "inputFields": _create_fields},
            _EXPORT,
        ],
        row_actions=[
            {"key": "settlement_pruefen", "label": "Settlement-Abschluss pruefen", "dangerLevel": "safe",
             "permission": "agrar.erntefenster.read",
             "navigationRoute": "/annahme/abrechnung?campaignId={id}&campaignName={name}&campaignStart={start_date}&campaignEnd={end_date}"},
            {"key": "sandbox", "label": "In Sandbox pruefen", "dangerLevel": "safe",
             "permission": "agrar.erntefenster.read",
             "navigationRoute": "/workflow/workflow-sandbox?process={process_key}&date={start_date}&campaign={id}"},
            {"key": "alt_daten_zuordnen", "label": "Alt-Daten zuordnen", "dangerLevel": "moderate",
             "permission": "agrar.erntefenster.backfill",
             "commandEndpoint": "/api/v1/agrar/settlements/campaign-reference/backfill/{entity_id}",
             "method": "POST", "requiresConfirmation": True},
        ],
        purpose="Erntefenster-Kampagnen aus Vorlagen anlegen, Settlements pruefen und Alt-Daten zuordnen.",
        prompts=["Lege eine Erntefenster-Kampagne an.", "Ordne Alt-Settlements der Kampagne {entity_id} zu."],
        no_workflow="Kampagnen sind Konfiguration; der Ernteprozess laeuft in den Fachmasken.",
    )


def build_kontrakte_mengenzeitraeume_liste() -> dict[str, Any]:
    """Kontrakt-Mengenzeiträume + Zu-/Abschläge — volle Legacy-Aktionsparitaet.

    Ersetzt den reduzierten Stamm-Stub; Human/CI/MCP nutzen dieselben pfadgebundenen
    Endpunkte wie ``mengenzeitraeume-legacy.tsx``.
    """
    _zeitraum_fields = [
        {"key": "kontrakt_nr", "label": "Kontrakt-Nr.", "type": "text", "required": True},
        {"key": "zeitraum_von", "label": "Von", "type": "date", "required": True},
        {"key": "zeitraum_bis", "label": "Bis", "type": "date", "required": True},
        {"key": "menge_t", "label": "Menge t", "type": "number", "required": True},
        {"key": "variante", "label": "Variante", "type": "text"},
        {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
    ]
    _gen_fields = [
        {"key": "kontrakt_nr", "label": "Kontrakt-Nr.", "type": "text", "required": True},
        {"key": "von_datum", "label": "Von Datum", "type": "date", "required": True},
        {"key": "bis_datum", "label": "Bis Datum", "type": "date", "required": True},
        {"key": "gesamt_menge_t", "label": "Gesamtmenge t", "type": "number", "required": True},
        {"key": "variante", "label": "Variante", "type": "text"},
    ]
    _gruppe_fields = [
        {"key": "gruppe_nr", "label": "Gruppe-Nr.", "type": "text", "required": True},
        {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
        {"key": "typ", "label": "Typ", "type": "text", "required": True},
    ]
    _abschlag_fields = [
        {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
        {"key": "betrag_eur", "label": "Betrag €", "type": "currency"},
        {"key": "prozent", "label": "Prozent", "type": "number"},
        {"key": "einheit", "label": "Einheit", "type": "text"},
        {"key": "kontrakt_nr", "label": "Kontrakt-Nr. (optional)", "type": "text"},
    ]
    return _liste(
        screen_id="kontrakte/mengenzeitraeume", domain="kontrakte",
        title="Kontrakt-Mengenzeiträume und Zu-/Abschläge",
        subtitle="Abnahme-Staffeln und kontraktbezogene Zu-/Abschläge",
        endpoint="/api/v1/kontrakte/zuabschlagsgruppen", row_route=None, bundle="kontrakte",
        columns=[
            {"key": "gruppe_nr", "label": "Gruppe-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "priority": "tertiary"},
        ],
        actions=[
            # surfaceOnly: Kontrakt-/Zeitraum-Kontext aus der Listenoberflaeche; CLI-Pfadparameter mehrteilig.
            {"key": "zeitraum_anlegen", "label": "Mengenzeitraum anlegen", "kind": "primary",
             "dangerLevel": "safe", "zone": "header", "surfaceOnly": True,
             "permission": "kontrakte.mengenzeitraum.create",
             "commandEndpoint": "/api/v1/kontrakte/{kontrakt_nr}/mengenzeitraeume", "method": "POST",
             "inputFields": _zeitraum_fields},
            {"key": "zeitraeume_generieren", "label": "Mengenzeiträume generieren",
             "dangerLevel": "moderate", "zone": "header", "surfaceOnly": True,
             "permission": "kontrakte.mengenzeitraum.create",
             "commandEndpoint": "/api/v1/kontrakte/{kontrakt_nr}/mengenzeitraeume/generieren",
             "method": "POST", "inputFields": _gen_fields},
            {"key": "gruppe_anlegen", "label": "Zu-/Abschlagsgruppe anlegen",
             "dangerLevel": "safe", "zone": "header",
             "permission": "kontrakte.zuabschlag.create",
             "commandEndpoint": "/api/v1/kontrakte/zuabschlagsgruppen", "method": "POST",
             "inputFields": _gruppe_fields},
            {"key": "zeitraum_loeschen", "label": "Mengenzeitraum loeschen",
             "dangerLevel": "critical", "zone": "header", "surfaceOnly": True,
             "permission": "kontrakte.mengenzeitraum.delete",
             "commandEndpoint": "/api/v1/kontrakte/{kontrakt_nr}/mengenzeitraeume/{zeitraum_id}",
             "method": "DELETE", "requiresConfirmation": True,
             "inputFields": [
                 {"key": "kontrakt_nr", "label": "Kontrakt-Nr.", "type": "text", "required": True},
                 {"key": "zeitraum_id", "label": "Zeitraum-ID", "type": "text", "required": True},
             ]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "abschlag_anlegen", "label": "Zu-/Abschlag anlegen", "dangerLevel": "safe",
             "permission": "kontrakte.zuabschlag.create",
             "commandEndpoint": "/api/v1/kontrakte/zuabschlagsgruppen/{entity_id}/positionen",
             "method": "POST", "inputFields": _abschlag_fields},
        ],
        dangerous=[
            {"key": "zeitraum_loeschen", "reason": "Loescht einen offenen Mengenzeitraum."},
        ],
        purpose="Abnahme-Staffeln je Kontrakt pflegen und Zu-/Abschläge zuordnen.",
        prompts=["Lege Mengenzeitraum fuer Kontrakt an.", "Generiere monatliche Staffeln."],
        no_workflow="Workspace ohne eigenen Ablauf; Aktionen schreiben direkt auf die Kontrakt-APIs.",
    )


def build_einkauf_anfragen_liste() -> dict[str, Any]:
    """Bedarfsanforderungen: senden, in Bestellung ueberfuehren, Entwurf loeschen."""
    return _liste(
        screen_id="einkauf/anfragen", domain="einkauf", title="Anfragen", subtitle="Bedarfsanforderungen an Lieferanten",
        endpoint="/api/v1/einkauf/anfragen", row_route="/einkauf/anfrage/{id}", bundle="einkauf",
        columns=[
            {"key": "anfrageNummer", "label": "Anfrage-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "anforderer", "label": "Anforderer", "filterable": True, "priority": "secondary"},
            {"key": "prioritaet", "label": "Prioritaet", "filterable": True, "priority": "secondary"},
            {"key": "faelligkeit", "label": "Faellig", "renderKind": "date", "sortable": True, "priority": "tertiary"},
            {"key": "createdAt", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neue Anfrage", "/einkauf/anfrage-erfassung"),
                 _EXPORT],
        row_actions=[
            {"key": "senden", "label": "Senden", "dangerLevel": "moderate", "permission": "einkauf.anfrage.senden",
             "commandEndpoint": "/api/v1/einkauf/anfragen/{entity_id}/actions/senden", "method": "POST",
             "requiresConfirmation": True, "humanApprovalRequired": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "status", "values": ["ENTWURF", "OFFEN", "FREIGEGEBEN", "offen", "entwurf"]},
             "inputFields": [{"key": "lieferanten", "label": "Lieferanten", "type": "multiselect", "required": True,
                              "optionsSource": {"endpoint": "/api/v1/einkauf/lieferanten", "valueKey": "id",
                                                "labelKey": "firmenname"}}]},
            {"key": "in_bestellung", "label": "In Bestellung", "dangerLevel": "moderate",
             "permission": "einkauf.anfrage.bestellen", "requiresConfirmation": True,
             "commandEndpoint": "/api/v1/einkauf/anfragen/{entity_id}/actions/in_bestellung", "method": "POST",
             "visibleWhen": {"field": "status", "values": ["FREIGEGEBEN", "ANGEBOTSPHASE"]}},
            {"key": "loeschen", "label": "Loeschen", "dangerLevel": "high", "permission": "einkauf.anfrage.loeschen",
             "commandEndpoint": "/api/v1/einkauf/anfragen/{entity_id}/actions/loeschen", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "status", "values": ["ENTWURF", "OFFEN", "offen", "entwurf"]}},
        ],
        dangerous=[
            {"key": "senden", "reason": "Versendet E-Mails an Lieferanten im Namen des Hauses; nur Mensch."},
            {"key": "loeschen", "reason": "Entfernt eine Anfrage endgueltig; nur Mensch mit Begruendung."},
        ],
        purpose="Bedarfsanforderungen des Einkaufs finden, an Lieferanten senden und in Bestellungen ueberfuehren.",
        prompts=["Welche Anfragen sind noch im Entwurf?", "Zeige dringende Anfragen."],
        no_workflow="Der Status steht an der Anfrage; die Liste fuehrt keinen eigenen Ablauf.",
    )



def _status(*werte: str) -> dict[str, Any]:
    return stamm_list_status_visible(*werte)


def build_einkauf_angebote_liste() -> dict[str, Any]:
    """Lieferantenangebote: pruefen, genehmigen, ablehnen, in Bestellung ueberfuehren."""
    pfad = "/api/v1/einkauf/angebote/{entity_id}/actions/"
    return _liste(
        screen_id="einkauf/angebote", domain="einkauf", title="Angebote", subtitle="Lieferantenangebote zu Anfragen",
        endpoint="/api/v1/einkauf/angebote", row_route="/einkauf/angebot/{id}", bundle="einkauf",
        columns=[
            {"key": "angebotNummer", "label": "Angebot-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "secondary"},
            {"key": "preis", "label": "Betrag", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "gueltigBis", "label": "Gueltig bis", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "lieferzeit", "label": "Lieferzeit (Tage)", "numeric": True, "priority": "tertiary"},
            {"key": "createdAt", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neues Angebot", "/einkauf/angebot"),
                 _EXPORT],
        row_actions=[
            {"key": "pruefen", "label": "Pruefen", "dangerLevel": "safe", "permission": "einkauf.angebot.review",
             "commandEndpoint": pfad + "pruefen", "method": "POST", "requiresConfirmation": True,
             "visibleWhen": _status("ERFASST", "OFFEN", "ENTWURF")},
            {"key": "genehmigen", "label": "Genehmigen", "dangerLevel": "moderate",
             "permission": "einkauf.angebot.approve", "commandEndpoint": pfad + "genehmigen", "method": "POST",
             "requiresConfirmation": True, "humanApprovalRequired": True, "forbiddenForAgents": True,
             "visibleWhen": _status("GEPRUEFT")},
            {"key": "bestellen", "label": "In Bestellung", "dangerLevel": "moderate",
             "permission": "einkauf.angebot.order", "commandEndpoint": pfad + "bestellen", "method": "POST",
             "requiresConfirmation": True, "visibleWhen": _status("GEPRUEFT", "GENEHMIGT")},
            {"key": "ablehnen", "label": "Ablehnen", "dangerLevel": "high", "permission": "einkauf.angebot.reject",
             "commandEndpoint": pfad + "ablehnen", "method": "POST", "requiresConfirmation": True,
             "auditReasonRequired": True, "visibleWhen": _status("ERFASST", "OFFEN", "ENTWURF", "GEPRUEFT", "GENEHMIGT")},
        ],
        dangerous=[{"key": "genehmigen", "reason": "Gibt ein Angebot zur Bestellung frei; nur Mensch."}],
        purpose="Lieferantenangebote vergleichen, pruefen, genehmigen und in Bestellungen ueberfuehren.",
        prompts=["Welche Angebote warten auf Pruefung?", "Welche Angebote laufen diese Woche ab?"],
        no_workflow="Der Status steht am Angebot; die Liste fuehrt keinen eigenen Ablauf.",
    )



def build_einkauf_anlieferavis_liste() -> dict[str, Any]:
    """Lieferavise: senden, bestaetigen, stornieren, Wareneingang buchen."""
    pfad = "/api/v1/einkauf/anlieferavis/{entity_id}/actions/"
    return _liste(
        screen_id="einkauf/anlieferavis-liste", domain="einkauf", title="Anlieferavis",
        subtitle="Lieferavise fuer die Wareneingangsvorbereitung", endpoint="/api/v1/einkauf/anlieferavis",
        row_route="/einkauf/anlieferavis/{id}", bundle="einkauf",
        columns=[
            {"key": "avisNummer", "label": "Avis-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "bestellung", "label": "Bestellung", "filterable": True, "priority": "secondary"},
            {"key": "geplantesAnlieferDatum", "label": "Geplant", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "createdAt", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "senden", "label": "Senden", "dangerLevel": "safe", "permission": "einkauf.avis.senden",
             "commandEndpoint": pfad + "senden", "method": "POST", "requiresConfirmation": True,
             "visibleWhen": _status("OFFEN", "ANGEKUENDIGT")},
            {"key": "bestaetigen", "label": "Bestaetigen", "dangerLevel": "safe",
             "permission": "einkauf.avis.bestaetigen", "commandEndpoint": pfad + "bestaetigen", "method": "POST",
             "requiresConfirmation": True, "visibleWhen": _status("OFFEN", "ANGEKUENDIGT", "GESENDET")},
            {"key": "wareneingang", "label": "Wareneingang buchen", "dangerLevel": "moderate",
             "permission": "lager.wareneingang.create", "commandEndpoint": pfad + "wareneingang", "method": "POST",
             "requiresConfirmation": True, "visibleWhen": _status("BESTAETIGT", "GESENDET", "OFFEN"),
             "inputFields": [
                 {"key": "lieferschein_nr", "label": "Lieferschein-Nr.", "type": "text", "required": True},
                 {"key": "lager_id", "label": "Lager", "type": "select", "required": True,
                  "optionsSource": {"endpoint": "/api/v1/inventory/warehouses/", "valueKey": "id",
                                    "labelKey": "name"}}]},
            {"key": "stornieren", "label": "Stornieren", "dangerLevel": "high",
             "permission": "einkauf.avis.stornieren", "commandEndpoint": pfad + "stornieren", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True,
             "visibleWhen": _status("OFFEN", "ANGEKUENDIGT", "GESENDET", "BESTAETIGT")},
        ],
        purpose="Angekuendigte Lieferungen verfolgen, bestaetigen und als Wareneingang buchen.",
        prompts=["Welche Lieferungen sind fuer diese Woche angekuendigt?", "Welche Avise sind noch offen?"],
        no_workflow="Der Status steht am Avis; die Liste fuehrt keinen eigenen Ablauf.",
    )



def build_einkauf_auftragsbestaetigungen_liste() -> dict[str, Any]:
    """Auftragsbestaetigungen der Lieferanten: erfassen, pruefen, bestaetigen (Wege der Objektmaske)."""
    pfad = "/api/v1/einkauf/auftragsbestaetigungen/{entity_id}/actions/"
    return _liste(
        screen_id="einkauf/auftragsbestaetigungen", domain="einkauf", title="Auftragsbestaetigungen",
        subtitle="Bestaetigungen der Lieferanten zu Bestellungen", endpoint="/api/v1/einkauf/auftragsbestaetigungen",
        row_route="/einkauf/auftragsbestaetigung/{id}", bundle="einkauf",
        columns=[
            {"key": "bestaetigungsNummer", "label": "AB-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "bestellung", "label": "Bestellung", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "sortable": True, "priority": "secondary"},
            {"key": "createdAt", "label": "Erfasst", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("AB erfassen", "/einkauf/auftragsbestaetigung/neu"),
                 _EXPORT],
        row_actions=[
            {"key": "pruefen", "label": "Pruefen", "dangerLevel": "safe",
             "permission": "einkauf.auftragsbestaetigung.review", "commandEndpoint": pfad + "pruefen",
             "method": "POST", "requiresConfirmation": True,
             "visibleWhen": _status("OFFEN")},
            {"key": "bestaetigen", "label": "Bestaetigen", "dangerLevel": "moderate",
             "permission": "einkauf.auftragsbestaetigung.confirm", "commandEndpoint": pfad + "bestaetigen",
             "method": "POST", "requiresConfirmation": True,
             "visibleWhen": _status("OFFEN", "GEPRUEFT")},
        ],
        purpose="Lieferanten-Bestaetigungen gegen Bestellungen pruefen und bestaetigen.",
        prompts=["Welche Auftragsbestaetigungen sind noch ungeprueft?", "Zeige Bestaetigungen mit Abweichung."],
        no_workflow="Der Status steht an der Auftragsbestaetigung; die Liste fuehrt keinen eigenen Ablauf.",
    )



def build_einkauf_lieferanten_liste() -> dict[str, Any]:
    """Lieferanten aus derselben Quelle wie die Objektmaske ``einkauf/supplier``."""
    return _liste(
        screen_id="einkauf/lieferanten", domain="einkauf", title="Lieferanten", subtitle="Lieferanten suchen und oeffnen",
        endpoint="/api/v1/einkauf/lieferanten", row_route="/einkauf/lieferanten/{id}", bundle="einkauf",
        columns=[
            {"key": "firmenname", "label": "Lieferant", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "lieferantennummer", "label": "Lieferantennr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "ort", "label": "Ort", "filterable": True, "sortable": True, "priority": "secondary"},
            {"key": "telefon", "label": "Telefon", "priority": "tertiary"},
            {"key": "email", "label": "E-Mail", "priority": "tertiary"},
            {"key": "lieferzeit_tage", "label": "Lieferzeit (Tage)", "numeric": True, "priority": "tertiary"},
            {"key": "bewertung", "label": "Bewertung", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "secondary"},
        ],
        actions=[_neu("Neuer Lieferant", "/einkauf/lieferant/neu"),
                 _EXPORT],
        row_actions=[],
        purpose="Lieferanten finden und ihre Stammdaten, Bestellungen und Kontakte oeffnen.",
        prompts=["Finde den Lieferanten Muehle Nord.", "Welche Lieferanten sind inaktiv?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )




def build_agrar_saatgut_liste() -> dict[str, Any]:
    """Saatgut-Stammdaten; Zeile oeffnet die native Objektmaske ``agrar/saatgut``."""
    return _liste(
        screen_id="agrar/saatgut-liste", domain="agrar", title="Saatgut", subtitle="Sorten, Zulassungen und Zuechter",
        endpoint="/api/v1/agrar/saatgut/", row_route="/agrar/saatgut/{id}", bundle="agrar", fetch_limit=200,
        columns=[
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikelnummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "sorte", "label": "Sorte", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "art", "label": "Kultur", "filterable": True, "priority": "secondary"},
            {"key": "zuechter", "label": "Zuechter", "filterable": True, "priority": "secondary"},
            {"key": "bsa_zulassung", "label": "BSA", "renderKind": "boolean", "priority": "tertiary"},
            {"key": "eu_zulassung", "label": "EU", "renderKind": "boolean", "priority": "tertiary"},
        ],
        actions=[_neu("Neues Saatgut", "/agrar/saatgut-stamm"), _EXPORT],
        row_actions=[],
        purpose="Saatgut-Sorten mit Zulassung und Zuechter finden; Preis und Bestand fuehrt der Artikel.",
        prompts=["Welche Weizensorten haben BSA-Zulassung?", "Welche Sorten sind von Zuechter X?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )



def build_agrar_duenger_liste() -> dict[str, Any]:
    """Duenger-Stammdaten; Zeile oeffnet die native Objektmaske ``agrar/duenger``."""
    return _liste(
        screen_id="agrar/duenger-liste", domain="agrar", title="Duenger", subtitle="Duengemittel mit Naehrstoffen",
        endpoint="/api/v1/agrar/duenger/", row_route="/agrar/duenger/{id}", bundle="agrar", fetch_limit=200,
        columns=[
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikelnummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "hersteller", "label": "Hersteller", "filterable": True, "priority": "secondary"},
            {"key": "n_gehalt", "label": "N %", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "p_gehalt", "label": "P %", "numeric": True, "priority": "secondary"},
            {"key": "k_gehalt", "label": "K %", "numeric": True, "priority": "secondary"},
            {"key": "wassergefaehrdend", "label": "Wassergefaehrdend", "renderKind": "boolean", "priority": "tertiary"},
            {"key": "ist_aktiv", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neuer Duenger", "/agrar/duenger-stamm"), _EXPORT],
        row_actions=[
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "high",
             "permission": "agrar.duenger.deactivate",
             "commandEndpoint": "/api/v1/agrar/duenger/{entity_id}/actions/deaktivieren", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True,
             "visibleWhen": {"field": "ist_aktiv", "values": [True]}},
        ],
        purpose="Duengemittel mit Naehrstoffgehalten finden, oeffnen und nicht mehr gefuehrte deaktivieren.",
        prompts=["Welche Stickstoffduenger fuehren wir?", "Welche Duenger sind wassergefaehrdend?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )



def build_futtermittel_einzelfuttermittel_liste() -> dict[str, Any]:
    """Einzelfuttermittel aus dem Futterkatalog, derselben Quelle wie die Objektmaske."""
    return _liste(
        screen_id="futtermittel/einzelfuttermittel-liste", domain="futtermittel", title="Einzelfuttermittel",
        subtitle="Futterkatalog mit Freigabe und Revision",
        endpoint="/api/v1/agrar/rations-optimization/feed-catalog/feeds",
        row_route="/futtermittel/einzelfuttermittel/{id}", bundle="futtermittel",
        columns=[
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikel_nummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "art", "label": "Art", "filterable": True, "priority": "primary"},
            {"key": "approval_status", "label": "Freigabe", "renderKind": "status", "filterable": True,
             "priority": "secondary"},
            {"key": "trockensubstanz", "label": "TS g/kg", "numeric": True, "priority": "secondary"},
            {"key": "preis_pro_t", "label": "Preis/t", "numeric": True, "renderKind": "currency",
             "priority": "secondary"},
            {"key": "revision", "label": "Revision", "numeric": True, "priority": "tertiary"},
            {"key": "updated_at", "label": "Geaendert", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neues Einzelfuttermittel", "/futtermittel/einzelfuttermittel/stamm/new"), _EXPORT],
        row_actions=[
            {"key": "stilllegen", "label": "Stilllegen", "dangerLevel": "high",
             "permission": "futtermittel.einzelfutter.retire",
             "commandEndpoint": "/api/v1/futter/einzelfuttermittel/{entity_id}/actions/stilllegen", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True,
             "visibleWhen": {"field": "aktiv", "values": [True]}},
        ],
        purpose="Einzelfuttermittel des Futterkatalogs finden, oeffnen und nicht mehr gefuehrte stilllegen.",
        prompts=["Welche Einzelfuttermittel sind freigegeben?", "Welche Futtermittel haben keinen Preis?"],
        no_workflow="Freigabe und Revision stehen am Katalogeintrag; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_futtermittel_mischfuttermittel_liste() -> dict[str, Any]:
    """Mischfuttermittel; dieselbe Quelle wie die Objektmaske ``futtermittel/mischfuttermittel``."""
    return _liste(
        screen_id="futtermittel/mischfuttermittel-liste", domain="futtermittel", title="Mischfuttermittel",
        subtitle="Mischfutter je Tierart und Leistungsstufe", endpoint="/api/v1/futter/mischfuttermittel",
        row_route="/futtermittel/mischfuttermittel/{id}", bundle="futtermittel",
        columns=[
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "produkt_code", "label": "Produkt-Code", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "tierart", "label": "Tierart", "filterable": True, "priority": "primary"},
            {"key": "leistungsstufe", "label": "Leistungsstufe", "filterable": True, "priority": "secondary"},
            {"key": "protein", "label": "Protein %", "numeric": True, "priority": "secondary"},
            {"key": "energie", "label": "Energie MJ", "numeric": True, "priority": "secondary"},
        ],
        actions=[_neu("Neues Mischfuttermittel", "/futtermittel/mischfuttermittel/stamm/new"), _EXPORT],
        row_actions=[
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "high",
             "permission": "futtermittel.mischfutter.deactivate",
             "commandEndpoint": "/api/v1/futter/mischfuttermittel/{entity_id}/actions/deaktivieren", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True,
             "visibleWhen": {"field": "aktiv", "values": [True]}},
        ],
        purpose="Mischfuttermittel je Tierart finden, oeffnen und nicht mehr gefuehrte deaktivieren.",
        prompts=["Welche Mischfutter fuehren wir fuer Milchkuehe?", "Zeige Mischfutter mit ueber 18 % Protein."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )



def build_finance_debitoren_liste() -> dict[str, Any]:
    """Debitoren mit offenem Betrag und Mahnstufe; dieselbe Quelle wie die Objektmaske ``finance/debitor``."""
    pfad = "/api/v1/finance/debitoren/{entity_id}/actions/"
    return _liste(
        screen_id="finance/debitoren-liste", domain="finance", title="Debitoren",
        subtitle="Kunden mit Forderungen, Kreditlimit und Mahnstufe", endpoint="/api/v1/finance/debitoren",
        row_route="/finance/debitor/{id}", bundle="finance", table_profile="financial",
        columns=[
            {"key": "name", "label": "Debitor", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "debitoren_nr", "label": "Debitoren-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "kundennummer", "label": "Kunden-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "geschaeftspartner_nr", "label": "Geschaeftspartner", "filterable": True, "priority": "tertiary"},
            {"key": "offenerBetrag", "label": "Offen", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
            {"key": "mahnstufe", "label": "Mahnstufe", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "faelligkeit", "label": "Faellig", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "kreditlimit", "label": "Kreditlimit", "numeric": True, "renderKind": "currency",
             "priority": "secondary"},
            {"key": "zahlungsbedingungen", "label": "Zahlungsbedingungen", "priority": "tertiary"},
            {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neuer Debitor", "/finance/debitoren/new"), _EXPORT,
                 {"key": "mahnwesen", "label": "Mahnwesen", "kind": "secondary", "dangerLevel": "safe",
                  "zone": "header", "navigationRoute": "/finance/mahnwesen", "localEffect": "navigation",
                  "stubReason": "Oeffnet das Mahnwesen; Mahnlaeufe laufen dort mit Vorschau und Freigabe."}],
        row_actions=[
            {"key": "sperren", "label": "Sperren", "dangerLevel": "high", "permission": "finance.debitor.sperren",
             "commandEndpoint": pfad + "sperren", "method": "POST", "requiresConfirmation": True,
             "auditReasonRequired": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "is_active", "values": [True]}},
            {"key": "entsperren", "label": "Entsperren", "dangerLevel": "moderate",
             "permission": "finance.debitor.entsperren", "commandEndpoint": pfad + "entsperren", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "is_active", "values": [False]}},
        ],
        dangerous=[{"key": "sperren", "reason": "Sperrt einen Kunden fuer Verkauf und Zahlung; nur Mensch."}],
        purpose="Debitoren mit offenen Forderungen und Mahnstufe finden, oeffnen und sperren.",
        prompts=["Welche Debitoren haben Mahnstufe 2 oder hoeher?", "Welche Kunden haben die hoechsten offenen Posten?"],
        no_workflow="Mahnungen laufen im Mahnwesen; die Liste fuehrt keinen eigenen Ablauf.",
    )



def build_finance_kreditoren_liste() -> dict[str, Any]:
    """Kreditoren (die Lieferanten des Einkaufs); dieselbe Quelle wie die Objektmaske ``finance/kreditor``."""
    return _liste(
        screen_id="finance/kreditoren-liste", domain="finance", title="Kreditoren",
        subtitle="Lieferanten als Kreditoren mit Steuer- und Zahlungsdaten", endpoint="/api/v1/finance/kreditoren",
        row_route="/finance/kreditor/{id}", bundle="finance", table_profile="financial",
        columns=[
            {"key": "name", "label": "Kreditor", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kreditoren_nr", "label": "Kreditoren-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "lieferantennummer", "label": "Lieferanten-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "geschaeftspartner_nr", "label": "Geschaeftspartner", "filterable": True, "priority": "tertiary"},
            {"key": "city", "label": "Ort", "filterable": True, "priority": "secondary"},
            {"key": "ust_id", "label": "USt-IdNr.", "filterable": True, "priority": "secondary"},
            {"key": "zahlungsbedingungen", "label": "Zahlungsbedingungen", "priority": "tertiary"},
            {"key": "email", "label": "E-Mail", "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "secondary"},
        ],
        actions=[_neu("Neuer Kreditor", "/finance/kreditoren-stamm"), _EXPORT],
        row_actions=[],
        purpose="Kreditoren finden und ihre Stamm-, Steuer- und Bankdaten oeffnen.",
        prompts=["Welche Kreditoren haben keine USt-IdNr.?", "Finde den Kreditor Muehle Nord."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf; Kreditoren sind die Lieferanten des Einkaufs.",
    )


def build_crm_kampagnen_liste() -> dict[str, Any]:
    """Marketing-Kampagnen mit Versand- und Oeffnungszahlen."""
    return _liste(
        screen_id="crm/kampagnen-liste", domain="crm", title="Kampagnen", subtitle="Marketing-Kampagnen und Reichweite",
        endpoint="/api/v1/crm/campaigns", row_route="/crm/campaign/{id}", bundle="crm",
        columns=[
            {"key": "name", "label": "Kampagne", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "campaign_type", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "state", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "campaign_channel", "label": "Kanal", "filterable": True, "priority": "secondary"},
            {"key": "start_date", "label": "Beginn", "renderKind": "date", "priority": "secondary"},
            {"key": "end_date", "label": "Ende", "renderKind": "date", "priority": "secondary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neue Kampagne", "/crm/campaign/new"), _EXPORT],
        row_actions=[{"key": "bearbeiten", "label": "Details und Aktionen", "dangerLevel": "safe", "localEffect": "navigation", "navigationRoute": "/crm/campaign/{id}"}],
        purpose="Kampagnen finden und fuer Kennzahlen und Aktionen oeffnen.",
        prompts=["Welche Kampagnen sind noch im Entwurf?", "Welche Kampagne hat die meisten Klicks?"],
        no_workflow="Der Status steht an der Kampagne; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_crm_kampagnenvorlagen_liste() -> dict[str, Any]:
    """Vorlagen fuer Kampagnen; aktivieren, deaktivieren, duplizieren und loeschen in der Detailmaske."""
    return _liste(
        screen_id="crm/kampagnenvorlagen-liste", domain="crm", title="Kampagnenvorlagen",
        subtitle="Vorlagen fuer E-Mail-, Brief- und SMS-Kampagnen", endpoint="/api/v1/crm/campaigns/templates",
        row_route="/crm/campaign-template/{id}", bundle="crm",
        columns=[
            {"key": "name", "label": "Vorlage", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "campaign_type", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "subject_line", "label": "Betreff", "filterable": True, "priority": "secondary"},
            {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "primary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neue Vorlage", "/crm/campaign-template/new"), _EXPORT],
        row_actions=[{"key": "bearbeiten", "label": "Details und Aktionen", "dangerLevel": "safe", "localEffect": "navigation", "navigationRoute": "/crm/campaign-template/{id}"}],
        purpose="Kampagnenvorlagen pflegen: aktivieren, deaktivieren, duplizieren.",
        prompts=["Welche Vorlagen sind aktiv?", "Welche Vorlage wird am haeufigsten verwendet?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_crm_einwilligungen_liste() -> dict[str, Any]:
    """Einwilligungen (Art. 7 DSGVO): widerrufen mit Grund; Loeschen wird nicht angeboten (Nachweispflicht)."""
    return _liste(
        screen_id="crm/einwilligungen-liste", domain="crm", title="Einwilligungen",
        subtitle="Einwilligungen je Kontakt und Kanal mit Double-Opt-in", endpoint="/api/v1/crm/consents",
        row_route="/crm/consent/{id}", bundle="crm",
        columns=[
            {"key": "contact_id", "label": "Kontakt", "filterable": True, "priority": "primary"},
            {"key": "channel", "label": "Kanal", "filterable": True, "priority": "primary"},
            {"key": "consent_type", "label": "Zweck", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "granted_at", "label": "Erteilt", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Einwilligung erfassen", "/crm/consent/new"), _EXPORT],
        row_actions=[{"key": "bearbeiten", "label": "Details und Aktionen", "dangerLevel": "safe", "localEffect": "navigation", "navigationRoute": "/crm/consent/{id}"}],
        purpose="Einwilligungen je Kontakt und Kanal nachweisen und auf Wunsch widerrufen.",
        prompts=["Welche Einwilligungen warten auf Double-Opt-in?", "Welche Einwilligungen wurden widerrufen?"],
        no_workflow="Der Status steht an der Einwilligung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_dsgvo_anfragen_liste() -> dict[str, Any]:
    """Betroffenenanfragen (Art. 15, 17, 20): pruefen, Auskunft, Daten loeschen, ablehnen."""
    pfad = "/api/v1/gdpr/requests/{entity_id}/"
    return _liste(
        screen_id="crm/dsgvo-anfragen-liste", domain="crm", title="DSGVO-Anfragen",
        subtitle="Auskunft, Loeschung und Datenuebertragung", endpoint="/api/v1/gdpr/requests",
        row_route="/crm/gdpr-request/{id}", bundle="crm",
        columns=[
            {"key": "subject_email", "label": "Betroffene Person", "filterable": True, "priority": "primary"},
            {"key": "request_type", "label": "Art", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "created_at", "label": "Eingegangen", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "verified_at", "label": "Geprueft", "renderKind": "date", "priority": "secondary"},
            {"key": "completed_at", "label": "Abgeschlossen", "renderKind": "date", "priority": "secondary"},
            {"key": "rejection_reason", "label": "Ablehnungsgrund", "priority": "tertiary"},
        ],
        actions=[_neu("Anfrage erfassen", "/crm/gdpr-request/new")],
        row_actions=[
            {"key": "pruefen", "label": "Identitaet bestaetigt", "dangerLevel": "moderate",
             "permission": "dsgvo.anfrage.pruefen", "commandEndpoint": pfad + "verify", "method": "POST",
             "requiresConfirmation": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "status", "values": ["PENDING"]}},
            {"key": "verarbeiten", "label": "Datenbereich pruefen und verarbeiten", "dangerLevel": "safe",
             "localEffect": "navigation", "navigationRoute": "/crm/gdpr-request/{id}", "forbiddenForAgents": True,
             "visibleWhen": {"field": "status", "values": ["VERIFIED"]}},
            {"key": "ablehnen", "label": "Ablehnen", "dangerLevel": "high", "permission": "dsgvo.anfrage.ablehnen",
             "commandEndpoint": pfad + "reject", "method": "POST", "requiresConfirmation": True,
             "auditReasonRequired": True, "forbiddenForAgents": True,
             "visibleWhen": {"field": "status", "values": ["PENDING", "VERIFIED", "PROCESSING"]}},
        ],
        dangerous=[
            {"key": "ablehnen", "reason": "Lehnt eine Betroffenenanfrage ab; nur Mensch mit Begruendung."},
        ],
        purpose="Betroffenenanfragen fristgerecht pruefen, beantworten, loeschen oder begruendet ablehnen.",
        prompts=["Welche DSGVO-Anfragen sind noch offen?", "Welche Loeschanfragen sind geprueft?"],
        no_workflow="Der Ablauf (eingegangen, geprueft, abgeschlossen) steht an der Anfrage selbst.",
    )


def build_crm_segmente_liste() -> dict[str, Any]:
    """Kundensegmente: Mitglieder neu berechnen, loeschen."""
    return _liste(
        screen_id="crm/segmente-liste", domain="crm", title="Segmente",
        subtitle="Kundensegmente mit Mitgliederzahl", endpoint="/api/v1/crm/segments",
        row_route="/crm/segment/{id}", bundle="crm", fetch_limit=200,
        columns=[
            {"key": "name", "label": "Segment", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "segment_type", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "member_count", "label": "Mitglieder", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "updated_at", "label": "Geaendert", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neues Segment", "/crm/segment/new"), _EXPORT],
        row_actions=[{"key": "bearbeiten", "label": "Details und Aktionen", "dangerLevel": "safe", "localEffect": "navigation", "navigationRoute": "/crm/segment/{id}"}],
        purpose="Kundensegmente finden, Mitglieder neu berechnen und nicht mehr genutzte entfernen.",
        prompts=["Wie viele Mitglieder hat jedes Segment?", "Welche Segmente wurden zuletzt geaendert?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_crm_opportunities_liste() -> dict[str, Any]:
    """Verkaufschancen; Zeile oeffnet die native Objektmaske ``crm/opportunity``."""
    pfad = "/api/v1/crm/opportunities/{entity_id}/actions/"
    return _liste(
        screen_id="crm/opportunities-liste", domain="crm", title="Verkaufschancen",
        subtitle="Pipeline mit Phase, Betrag und Wahrscheinlichkeit", endpoint="/api/v1/crm/opportunities/",
        row_route="/crm/opportunity/{id}", bundle="crm", fetch_limit=200,
        columns=[
            {"key": "name", "label": "Chance", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "stage", "label": "Phase", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "amount", "label": "Betrag", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
            {"key": "probability", "label": "Wahrscheinlichkeit %", "numeric": True, "sortable": True,
             "priority": "secondary"},
            {"key": "expected_close_date", "label": "Abschluss geplant", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "assigned_to", "label": "Verantwortlich", "filterable": True, "priority": "tertiary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neue Chance", "/crm/opportunity/new"), _EXPORT,
                 {"key": "kanban", "label": "Pipeline-Ansicht", "kind": "secondary", "dangerLevel": "safe",
                  "zone": "header", "navigationRoute": "/crm/opportunities-kanban", "localEffect": "navigation",
                  "stubReason": "Oeffnet die Pipeline als Kanban."}],
        row_actions=[
            {"key": "angebot", "label": "Angebot erstellen", "dangerLevel": "safe",
             "navigationRoute": "/sales/angebot-erstellen?opportunityId={id}", "localEffect": "navigation",
             "stubReason": "Oeffnet die Angebotserfassung mit dieser Chance."},
            {"key": "gewonnen", "label": "Gewonnen", "dangerLevel": "moderate", "permission": "crm.chance.gewonnen",
             "commandEndpoint": pfad + "gewonnen", "method": "POST", "requiresConfirmation": True,
             "forbiddenForAgents": True},
            {"key": "verloren", "label": "Verloren", "dangerLevel": "moderate", "permission": "crm.chance.verloren",
             "commandEndpoint": pfad + "verloren", "method": "POST", "requiresConfirmation": True,
             "auditReasonRequired": True, "forbiddenForAgents": True},
        ],
        purpose="Verkaufschancen nach Phase und Betrag steuern, Angebote erstellen und abschliessen.",
        prompts=["Welche Chancen schliessen diesen Monat?", "Welche Chancen haben ueber 70 % Wahrscheinlichkeit?"],
        no_workflow="Die Phase steht an der Chance; die Pipeline-Ansicht zeigt den Ablauf.",
    )


def build_agrar_psm_liste() -> dict[str, Any]:
    """Pflanzenschutzmittel aus dem regulatorischen PSM-Stamm, neuester BVL-Datenstand (ADR artikelvarianten-
    katalogquellen-20261215, Punkt 33; A4b). Kein Live-Abruf mehr: der Stamm kommt ueber den Import."""
    return _liste(
        screen_id="agrar/psm-liste", domain="agrar", title="Pflanzenschutzmittel",
        subtitle="Zulassungen des BVL mit Wirkstoffen und Zulassungsende (neuester Datenstand)",
        endpoint="/api/v1/stammdaten/psm-stamm/mittel", row_route="/agrar/psm/stamm/{id}", bundle="agrar",
        fetch_limit=1000,
        columns=[
            {"key": "mittelname", "label": "Mittel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kennr", "label": "Zulassungsnr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "wirkstoffe", "label": "Wirkstoffe", "filterable": True, "priority": "primary"},
            {"key": "formulierung_art", "label": "Formulierung", "filterable": True, "priority": "tertiary"},
            {"key": "zul_ende", "label": "Zulassung bis", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "aufbrauchfrist", "label": "Aufbrauchfrist", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "secondary"},
        ],
        actions=[
            {"key": "bvl_importieren", "label": "Daten vom BVL uebernehmen", "kind": "primary",
             "dangerLevel": "moderate", "permission": "stammdaten.psm_stamm.importieren",
             "commandEndpoint": "/api/v1/stammdaten/psm-stamm/actions/importieren", "method": "POST",
             "requiresConfirmation": True},
            _EXPORT,
        ],
        row_actions=[],
        purpose="Zugelassene und abgelaufene Pflanzenschutzmittel des BVL-Datenstands finden und oeffnen.",
        prompts=["Welche Mittel laufen dieses Jahr aus?", "Welche Mittel enthalten Glyphosat?"],
        no_workflow="Verzeichnisliste ohne eigenen Ablauf.",
    )


def build_artikel_liste() -> dict[str, Any]:
    """Artikelstamm mit Warengruppe, Preis und Bestand."""
    return _liste(
        screen_id="artikel/liste", domain="lager", title="Artikel", subtitle="Artikelstamm mit Preis und Bestand",
        endpoint="/api/v1/articles/", row_route="/artikel/{id}", bundle="lager", fetch_limit=200,
        columns=[
            {"key": "article_number", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "category", "label": "Warengruppe", "filterable": True, "priority": "primary"},
            {"key": "sales_price", "label": "VK-Preis", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "current_stock", "label": "Bestand", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "unit", "label": "Einheit", "priority": "tertiary"},
            {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neuer Artikel", "/artikel/neu"), _EXPORT],
        row_actions=[],
        purpose="Artikel mit Warengruppe, Preis und Bestand finden und oeffnen.",
        prompts=["Welche Artikel der Warengruppe Duenger fuehren wir?", "Welche Artikel haben keinen Bestand?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_chargen_liste() -> dict[str, Any]:
    """Chargen mit Artikel, Menge, Lagerort und Status."""
    return _liste(
        screen_id="charge/liste", domain="lager", title="Chargen", subtitle="Chargen mit Lagerort und Freigabestatus",
        endpoint="/api/v1/chargen", row_route="/charge/stamm/{id}", bundle="lager",
        columns=[
            {"key": "chargenId", "label": "Charge", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge (t)", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "lagerort", "label": "Lagerort", "filterable": True, "priority": "secondary"},
            {"key": "eingang", "label": "Eingang", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Wareneingang erfassen", "/charge/wareneingang"), _EXPORT],
        row_actions=[],
        purpose="Chargen nach Artikel, Lagerort und Status finden und ihre Spur oeffnen.",
        prompts=["Welche Chargen sind noch in Pruefung?", "Welche Chargen liegen in Silo 3?"],
        no_workflow="Der Status steht an der Charge; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_personal_mitarbeiter_liste() -> dict[str, Any]:
    """Mitarbeitende; Zugriff und Felder wie der Personalweg."""
    return _liste(
        screen_id="personal/mitarbeiter-liste", domain="personal", title="Mitarbeitende",
        subtitle="Mitarbeitende mit Abteilung und Position", endpoint="/api/v1/personal/mitarbeiter",
        row_route="/personal/mitarbeiter/{id}", bundle="personal",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "abteilung", "label": "Abteilung", "filterable": True, "priority": "primary"},
            {"key": "position", "label": "Position", "filterable": True, "priority": "secondary"},
            {"key": "email", "label": "E-Mail", "priority": "tertiary"},
            {"key": "eintrittsdatum", "label": "Eintritt", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neue Mitarbeiterin / neuer Mitarbeiter", "/personal/mitarbeiter/neu"), _EXPORT],
        row_actions=[],
        purpose="Mitarbeitende nach Abteilung und Status finden und ihre Personalakte oeffnen.",
        prompts=["Wer arbeitet im Lager?", "Wer ist seit diesem Jahr dabei?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


#: Diese Bereiche haben noch keine Detail- oder Anlageseite: Ihre Routen zeigten die Liste selbst. Die Listen
#: verlinken deshalb nichts, bis es eine Objektmaske gibt (MASK-STUDIO-ROLLOUT, keine toten Links).


def build_crm_partner_klaerfaelle_liste() -> dict[str, Any]:
    """Klaerliste der Partnerzuordnung (ADR Geschaeftspartnerstamm, Stufe 2): Kunden und Lieferanten, die die
    Rueckfuellung nicht eindeutig einem Geschaeftspartner zuordnen konnte; entschieden als Zeilenaktion (Stufe 3)."""
    pfad = "/api/v1/crm/partner-klaerfaelle/{entity_id}/actions/"
    return _liste(
        screen_id="crm/partner-klaerfaelle-liste", domain="crm", title="Partner-Klaerfaelle",
        subtitle="Kunden und Lieferanten ohne eindeutigen Geschaeftspartner",
        endpoint="/api/v1/crm/partner-klaerfaelle", row_route=None, bundle="crm", table_profile="audit",
        columns=[
            {"key": "quelle", "label": "Rolle", "filterable": True, "priority": "primary"},
            {"key": "nummer", "label": "Nummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "grund", "label": "Grund", "filterable": True, "priority": "primary"},
            {"key": "kandidaten_text", "label": "Kandidaten", "priority": "secondary"},
            {"key": "erstellt_am", "label": "Erfasst", "renderKind": "datetime", "sortable": True,
             "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "zuordnen", "label": "Partner zuordnen", "dangerLevel": "moderate",
             "permission": "crm.partner.klaeren", "commandEndpoint": pfad + "zuordnen", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True, "forbiddenForAgents": True,
             "inputFields": [{"key": "partner_id", "label": "Geschaeftspartner-ID (aus den Kandidaten)",
                              "type": "text", "required": True}]},
            {"key": "neuer-partner", "label": "Neuer Partner", "dangerLevel": "moderate",
             "permission": "crm.partner.klaeren", "commandEndpoint": pfad + "neuer-partner", "method": "POST",
             "requiresConfirmation": True, "auditReasonRequired": True, "forbiddenForAgents": True},
        ],
        purpose="Zweifelsfaelle der Partnerzuordnung entscheiden: vorhandenem Partner zuordnen oder neuen anlegen.",
        prompts=["Welche Kunden haben noch keinen Geschaeftspartner?", "Welche Dubletten hat die Partnerzuordnung gefunden?"],
        dangerous=[{"key": "zuordnen", "reason": "Verknuepft Kunde oder Lieferant dauerhaft mit einem Partner."},
                   {"key": "neuer-partner", "reason": "Legt einen weiteren Geschaeftspartner an."}],
        no_workflow="Jeder Klaerfall wird einzeln entschieden und ist danach erledigt; kein Belegablauf.",
    )


def build_versicherungen_liste() -> dict[str, Any]:
    """Versicherungsvertraege mit Praemie und Ablauf."""
    return _liste(
        screen_id="versicherungen/liste", domain="finance", title="Versicherungen",
        subtitle="Vertraege mit Praemie, Summe und Ablauf", endpoint="/api/v1/versicherungen", row_route=None,
        bundle="finance", table_profile="financial",
        columns=[
            {"key": "art", "label": "Art", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "versicherer", "label": "Versicherer", "filterable": True, "priority": "primary"},
            {"key": "vertragsnummer", "label": "Vertrag", "filterable": True, "priority": "secondary"},
            {"key": "praemie", "label": "Praemie", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
            {"key": "versicherungssumme", "label": "Summe", "numeric": True, "renderKind": "currency",
             "priority": "secondary"},
            {"key": "ablauf", "label": "Ablauf", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Versicherungsvertraege mit Praemie und Ablauf im Blick behalten.",
        prompts=["Welche Versicherungen laufen dieses Jahr aus?", "Was kosten alle Praemien zusammen?"],
        no_workflow="Vertragsliste ohne eigenen Ablauf.",
    )


def build_wartung_anlagen_liste() -> dict[str, Any]:
    """Anlagen mit letzter und naechster Wartung."""
    return _liste(
        screen_id="wartung/anlagen-liste", domain="lager", title="Wartung", subtitle="Anlagen und Wartungstermine",
        endpoint="/api/v1/wartung/anlagen", row_route=None, bundle="lager",
        columns=[
            {"key": "name", "label": "Anlage", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "standort", "label": "Standort", "filterable": True, "priority": "secondary"},
            {"key": "letzte_wartung", "label": "Letzte Wartung", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "naechste_wartung", "label": "Naechste Wartung", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "verantwortlicher", "label": "Verantwortlich", "filterable": True, "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Faellige Wartungen der Anlagen finden.",
        prompts=["Welche Anlagen sind diesen Monat zur Wartung faellig?", "Welche Anlagen sind defekt?"],
        no_workflow="Anlagenliste ohne eigenen Ablauf.",
    )


def build_projekte_liste() -> dict[str, Any]:
    """Projekte mit Fortschritt und Budget."""
    return _liste(
        screen_id="projekte/liste", domain="controlling", title="Projekte",
        subtitle="Projekte mit Fortschritt, Budget und Ausgaben", endpoint="/api/v1/projekte", row_route=None,
        bundle="controlling",
        columns=[
            {"key": "name", "label": "Projekt", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "projektleiter", "label": "Leitung", "filterable": True, "priority": "secondary"},
            {"key": "kunde", "label": "Kunde", "filterable": True, "priority": "secondary"},
            {"key": "fortschritt", "label": "Fortschritt %", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "budget", "label": "Budget", "numeric": True, "renderKind": "currency", "priority": "primary"},
            {"key": "ausgaben", "label": "Ausgaben", "numeric": True, "renderKind": "currency", "priority": "secondary"},
            {"key": "enddatum", "label": "Ende", "renderKind": "date", "sortable": True, "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Projekte nach Fortschritt, Budget und Ausgaben steuern.",
        prompts=["Welche Projekte liegen ueber Budget?", "Welche Projekte enden diesen Monat?"],
        no_workflow="Projektliste ohne eigenen Ablauf.",
    )


def build_labor_proben_liste() -> dict[str, Any]:
    """Laborproben mit Typ, Artikel und Status."""
    return _liste(
        screen_id="labor/proben-liste", domain="qualitaet", title="Laborproben", subtitle="Proben und ihr Bearbeitungsstand",
        endpoint="/api/v1/labor/proben", row_route=None, bundle="qualitaet",
        columns=[
            {"key": "probennummer", "label": "Probe", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "secondary"},
            {"key": "labor", "label": "Labor", "filterable": True, "priority": "secondary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Laborproben und ihren Bearbeitungsstand verfolgen.",
        prompts=["Welche Proben sind noch ausstehend?", "Welche Proben gingen diese Woche ans Labor?"],
        no_workflow="Probenliste ohne eigenen Ablauf.",
    )


def build_foerder_antraege_liste() -> dict[str, Any]:
    """Foerderantraege; Zeile oeffnet den Antrag."""
    return _liste(
        screen_id="foerderung/liste", domain="agrar", title="Foerderantraege",
        subtitle="Antraege mit Programm, Flaeche und Betrag", endpoint="/api/v1/foerderung/antraege",
        row_route="/foerderung/antrag/{id}", bundle="agrar",
        columns=[
            {"key": "nummer", "label": "Antrag", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "programm", "label": "Programm", "filterable": True, "priority": "primary"},
            {"key": "antragsdatum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "flaeche", "label": "Flaeche (ha)", "numeric": True, "priority": "secondary"},
            {"key": "betrag", "label": "Betrag", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neuer Antrag", "/foerderung/antrag"), _EXPORT],
        row_actions=[],
        purpose="Foerderantraege nach Programm und Stand verfolgen.",
        prompts=["Welche Antraege sind eingereicht?", "Welche Foerdersumme ist bewilligt?"],
        no_workflow="Der Stand steht am Antrag; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_schaeden_liste() -> dict[str, Any]:
    """Schadenmeldungen mit Frist; Zeile oeffnet die Meldung."""
    return _liste(
        screen_id="schaeden/liste", domain="finance", title="Schadenmeldungen",
        subtitle="Schaeden mit Meldefrist und Regulierung", endpoint="/api/v1/schaeden/meldungen",
        row_route="/schaeden/{id}", bundle="finance", table_profile="financial",
        columns=[
            {"key": "meldungsnummer", "label": "Meldung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "art", "label": "Art", "filterable": True, "priority": "primary"},
            {"key": "schadendatum", "label": "Schadendatum", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "melden_bis", "label": "Melden bis", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "schadenhoehe", "label": "Schadenhoehe", "numeric": True, "renderKind": "currency",
             "priority": "secondary"},
            {"key": "regulierungsbetrag", "label": "Reguliert", "numeric": True, "renderKind": "currency",
             "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Schaden melden", "/schaeden/meldung"), _EXPORT],
        row_actions=[],
        purpose="Schadenmeldungen mit Meldefrist und Regulierungsstand verfolgen.",
        prompts=["Welche Schaeden muessen diese Woche gemeldet werden?", "Welche Schaeden sind reguliert?"],
        no_workflow="Der Stand steht an der Meldung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_admin_benutzer_liste(*, screen_id: str = "admin/benutzer-liste") -> dict[str, Any]:
    """Benutzer des Mandanten; Detail- und Anlage-Route zeigten die Liste selbst, deshalb ohne Links."""
    return _liste(
        screen_id=screen_id, domain="admin", title="Benutzer", subtitle="Benutzer mit Rolle und letzter Anmeldung",
        endpoint="/api/v1/admin/benutzer", row_route=None, bundle="admin",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "primary"},
            {"key": "rolle", "label": "Rolle", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "secondary"},
            {"key": "letzteAnmeldung", "label": "Letzte Anmeldung", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Benutzer mit Rolle und letzter Anmeldung pruefen.",
        prompts=["Wer hat sich seit drei Monaten nicht angemeldet?", "Welche Benutzer sind Administratoren?"],
        no_workflow="Benutzerliste ohne eigenen Ablauf.",
    )


def build_compliance_pcn_liste() -> dict[str, Any]:
    """PCN-Meldungen (Giftinformationszentren) mit UFI und Status."""
    return _liste(
        screen_id="compliance/pcn-liste", domain="compliance", title="PCN-Meldungen",
        subtitle="Meldungen an die Giftinformationszentren mit UFI", endpoint="/api/v1/compliance/pcn-meldungen",
        row_route=None, bundle="compliance", fetch_limit=200,
        columns=[
            {"key": "produktname", "label": "Produkt", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "ufi", "label": "UFI", "filterable": True, "priority": "primary"},
            {"key": "verwendungskategorie", "label": "Verwendung", "filterable": True, "priority": "secondary"},
            {"key": "cas_nummern", "label": "CAS-Nummern", "priority": "tertiary"},
            {"key": "pcnStatus", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "created_at", "label": "Erstellt", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_neu("Neue PCN-Meldung", "/compliance/pcn-ufi"), _EXPORT],
        row_actions=[],
        purpose="PCN-Meldungen mit UFI und Uebermittlungsstand nachweisen.",
        prompts=["Welche PCN-Meldungen sind noch Entwurf?", "Welche UFI hat Produkt X?"],
        no_workflow="Der Status steht an der Meldung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_personal_stundenzettel_liste() -> dict[str, Any]:
    """Stundenzettel der Fahrer mit Arbeitszeit und Ueberstunden."""
    return _liste(
        screen_id="personal/stundenzettel-liste", domain="personal", title="Stundenzettel",
        subtitle="Fahrer-Stundenzettel mit Arbeitszeit und Ueberstunden", endpoint="/api/v1/personal/stundenzettel",
        row_route=None, bundle="personal",
        columns=[
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "fahrer", "label": "Fahrer", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "kennzeichen", "label": "Kennzeichen", "filterable": True, "priority": "secondary"},
            {"key": "gesamtArbeitszeit", "label": "Arbeitszeit (h)", "numeric": True, "sortable": True,
             "priority": "primary"},
            {"key": "ueberstunden", "label": "Ueberstunden (h)", "numeric": True, "sortable": True,
             "priority": "primary"},
            {"key": "erstelltAm", "label": "Erfasst", "renderKind": "date", "priority": "tertiary"},
        ],
        actions=[_neu("Stundenzettel erfassen", "/personal/stundenzettel"), _EXPORT],
        row_actions=[],
        purpose="Fahrer-Stundenzettel mit Arbeitszeit und Ueberstunden auswerten.",
        prompts=["Wer hatte diese Woche Ueberstunden?", "Wie viele Stunden fuhr Fahrer X im Monat?"],
        no_workflow="Erfassungsliste ohne eigenen Ablauf.",
    )


def build_finance_wechselkurse_liste() -> dict[str, Any]:
    """Wechselkurse je Waehrungspaar und Stichtag; anlegen, deaktivieren und aktivieren mit Begruendung."""
    pfad = "/api/v1/finance/exchange-rates/{entity_id}/actions/"
    aktiv = {"field": "active", "values": [True]}
    inaktiv = {"field": "active", "values": [False]}
    return _liste(
        screen_id="finance/wechselkurse", domain="finance", title="Wechselkurse",
        subtitle="Kurse je Waehrungspaar und Stichtag",         endpoint="/api/v1/finance/exchange-rates?active_only=false",
        row_route=None, bundle="finance", table_profile="financial",
        columns=[
            {"key": "from_currency", "label": "Von", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "to_currency", "label": "Nach", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "rate", "label": "Kurs", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "rate_date", "label": "Stichtag", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "rate_type", "label": "Kursart", "filterable": True, "priority": "secondary"},
            {"key": "source", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "secondary"},
        ],
        actions=[
            {"key": "neu", "label": "Kurs erfassen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "finance.wechselkurs.create", "commandEndpoint": "/api/v1/finance/exchange-rates",
             "method": "POST", "inputFields": [
                 {"key": "from_currency", "label": "Von (ISO)", "type": "text", "required": True},
                 {"key": "to_currency", "label": "Nach (ISO)", "type": "text", "required": True},
                 {"key": "rate", "label": "Kurs", "type": "number", "required": True},
                 {"key": "rate_date", "label": "Stichtag", "type": "date", "required": True},
                 {"key": "rate_type", "label": "Kursart", "type": "select", "options": [
                     {"value": "SPOT", "label": "Tageskurs"}, {"value": "AVERAGE", "label": "Durchschnitt"},
                     {"value": "FORWARD", "label": "Terminkurs"}]},
                 {"key": "source", "label": "Quelle", "type": "text"},
             ]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "moderate",
             "permission": "finance.wechselkurs.deaktivieren", "commandEndpoint": pfad + "deaktivieren",
             "method": "POST", "requiresConfirmation": True, "auditReasonRequired": True, "visibleWhen": aktiv},
            {"key": "aktivieren", "label": "Aktivieren", "dangerLevel": "safe",
             "permission": "finance.wechselkurs.aktivieren", "commandEndpoint": pfad + "aktivieren",
             "method": "POST", "requiresConfirmation": True, "auditReasonRequired": True, "visibleWhen": inaktiv},
        ],
        purpose="Wechselkurse fuer Fremdwaehrungsbelege pflegen und nachweisen.",
        prompts=["Welcher USD-Kurs galt am Monatsende?", "Welche Kurse sind deaktiviert?"],
        no_workflow="Kurse sind Referenzdaten ohne eigenen Ablauf.",
    )


def build_finance_buchungsvorlagen_liste() -> dict[str, Any]:
    """Buchungsvorlagen: anwenden (erzeugt einen Buchungsentwurf) und loeschen, wie die bisherige Seite."""
    return _liste(
        screen_id="finance/buchungsvorlagen", domain="finance", title="Buchungsvorlagen",
        subtitle="Wiederkehrende Buchungen als Vorlage",         endpoint="/api/v1/finance/booking-templates?active_only=false",
        row_route=None, bundle="finance", table_profile="financial",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "category", "label": "Kategorie", "filterable": True, "priority": "primary"},
            {"key": "trigger_type", "label": "Ausloeser", "filterable": True, "priority": "secondary"},
            {"key": "default_amount", "label": "Standardbetrag", "numeric": True, "renderKind": "currency",
             "priority": "secondary"},
            {"key": "currency", "label": "Waehrung", "priority": "tertiary"},
            {"key": "active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "secondary"},
            {"key": "shared", "label": "Gemeinsam", "renderKind": "boolean", "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "anwenden", "label": "Anwenden", "dangerLevel": "moderate", "permission": "finance.buchung.create",
             "commandEndpoint": "/api/v1/finance/booking-templates/{entity_id}/apply", "method": "POST",
             "requiresConfirmation": True, "visibleWhen": {"field": "active", "values": [True]},
             "inputFields": [
                 {"key": "entry_date", "label": "Belegdatum", "type": "date", "required": True},
                 {"key": "amount", "label": "Betrag (leer: Standardbetrag)", "type": "number"},
                 {"key": "reference", "label": "Referenz", "type": "text"},
                 {"key": "description", "label": "Buchungstext (leer: aus der Vorlage)", "type": "text"},
             ]},
            {"key": "loeschen", "label": "Loeschen", "dangerLevel": "high", "permission": "finance.buchungsvorlage.delete",
             "commandEndpoint": "/api/v1/finance/booking-templates/{entity_id}", "method": "DELETE",
             "requiresConfirmation": True, "visibleWhen": {"field": "shared", "values": [False]}},
        ],
        purpose="Wiederkehrende Buchungen als Entwurf erzeugen; der Entwurf geht durch die normale Buchungspruefung.",
        prompts=["Welche Buchungsvorlagen gibt es fuer Abschreibungen?", "Wende die Mietvorlage fuer Oktober an."],
        dangerous=[{"key": "loeschen", "reason": "Entfernt die Vorlage dauerhaft."}],
        no_workflow="Anwenden erzeugt einen Buchungsentwurf; Freigabe und Buchung laufen im Journal.",
    )


_DAUERAUFTRAEGE_LISTE = "verkauf/dauerauftraege-liste"


def build_verkauf_dauerauftraege_liste() -> dict[str, Any]:
    """Dauerauftraege finden und oeffnen (Abnahme 15.12.2026, Befund M2-VERKAUF-FACHVERTRAEGE): ohne Liste war ein
    angelegter Dauerauftrag in der Oberflaeche nicht wieder auffindbar und die Deaktivierung nicht erreichbar.
    Zeigt auch deaktivierte Auftraege (Spalte Aktiv); Deaktivieren steht in der Detailmaske."""
    return _liste(
        screen_id=_DAUERAUFTRAEGE_LISTE, domain="verkauf", title="Dauerauftraege",
        subtitle="Wiederkehrende Auftraege je Kunde mit naechstem Termin",
        endpoint="/api/v1/dauerauftraege?nur_aktive=false", row_route="/verkauf/dauerauftraege/{da_nr}",
        bundle="verkauf",
        columns=[
            {"key": "da_nr", "label": "Dauerauftragsnummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kunden_nr", "label": "Kundennummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "da_naechster", "label": "Naechster Termin", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "perioden_typ", "label": "Turnus", "sortable": True, "filterable": True, "priority": "secondary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "priority": "secondary"},
        ],
        actions=[
            _neu("Dauerauftrag anlegen", "/verkauf/dauerauftraege"),
            _EXPORT,
        ],
        row_actions=[],
        purpose="Dauerauftraege finden, den naechsten Termin sehen und den Auftrag zum Pruefen oder Deaktivieren oeffnen.",
        prompts=["Welche Dauerauftraege sind diesen Monat faellig?", "Zeige die Dauerauftraege von Kunde 10001."],
        no_workflow="Liste ohne eigenen Ablauf; Deaktivieren erfolgt in der Detailmaske des Dauerauftrags.",
    )


def build_einkauf_warengruppen_liste() -> dict[str, Any]:
    """Warengruppen (dritte Ebene unter Haupt- und Oberwarengruppe): anlegen, bearbeiten, deaktivieren."""
    pfad = "/api/v1/stammdaten/warengruppen/{entity_id}/actions/"
    ober = {"key": "ober_id", "label": "Oberwarengruppe", "type": "select", "required": True,
            "optionsSource": {"endpoint": "/api/v1/stammdaten/warengruppen/ober", "valueKey": "id",
                              "labelKey": "bezeichnung"}}
    # Vorschlag fuer neue Artikel der Gruppe (Spec preisbezug-saatguteinheiten-20261210), am Artikel anpassbar.
    me_gruppe = {"key": "mengeneinheitengruppe_nr", "label": "Mengeneinheitengruppe (Vorschlag)", "type": "select",
                 "optionsSource": {"endpoint": "/api/v1/artikel/mengeneinheiten/gruppen", "valueKey": "gruppe_nr",
                                   "labelKey": "bezeichnung"}}
    return _liste(
        screen_id="einkauf/warengruppen", domain="einkauf", title="Warengruppen",
        subtitle="Warengruppen unter Haupt- und Oberwarengruppe", endpoint="/api/v1/stammdaten/warengruppen",
        row_route=None, bundle="einkauf",
        columns=[
            {"key": "gruppe_nr", "label": "Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "ober_id", "label": "Oberwarengruppe", "filterable": True, "priority": "secondary"},
            {"key": "mengeneinheitengruppe_nr", "label": "ME-Gruppe (Vorschlag)", "filterable": True,
             "priority": "secondary"},
            {"key": "created_at", "label": "Angelegt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[
            {"key": "neu", "label": "Warengruppe anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "stammdaten.warengruppe.create", "commandEndpoint": "/api/v1/stammdaten/warengruppen",
             "method": "POST", "inputFields": [
                 {"key": "gruppe_nr", "label": "Nr.", "type": "text", "required": True},
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True}, ober,
                 me_gruppe]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "bearbeiten", "label": "Bearbeiten", "dangerLevel": "safe",
             "permission": "stammdaten.warengruppe.update", "commandEndpoint": pfad + "bearbeiten", "method": "POST",
             "inputFields": [{"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True}, ober,
                             me_gruppe]},
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "moderate",
             "permission": "stammdaten.warengruppe.deaktivieren", "commandEndpoint": pfad + "deaktivieren",
             "method": "POST", "requiresConfirmation": True, "auditReasonRequired": True},
        ],
        purpose="Warengruppen fuer Artikel, Auswertungen und Einkauf pflegen.",
        prompts=["Welche Warengruppen gehoeren zu Saatgut?", "Lege die Warengruppe Biostimulanzien an."],
        no_workflow="Warengruppen sind Referenzdaten ohne eigenen Ablauf.",
    )


def build_einkauf_funktionale_gruppen_liste() -> dict[str, Any]:
    """Funktionale Gruppen des Artikels (ADR artikelmodell-20261210 Punkt 3; Plan 15.12.2026, Paket 2.2): anlegen,
    Bezeichnung aendern, deaktivieren. Der Schluessel der Kontenfindungsgruppe steht in den Kontierungsregeln."""
    pfad = "/api/v1/stammdaten/funktionale-gruppen/{entity_id}/actions/"
    arten = [{"value": wert, "label": anzeige} for wert, anzeige in (
        ("kontenfindung", "Kontenfindung"), ("rabatt", "Rabatt"), ("statistik", "Statistik"),
        ("kalkulation", "Kalkulation"), ("qualitaet", "Qualitaet"), ("disposition", "Disposition"))]
    return _liste(
        screen_id="einkauf/funktionale-gruppen", domain="einkauf", title="Funktionale Gruppen",
        subtitle="Kontenfindung, Rabatt, Statistik und weitere Gruppen des Artikels",
        endpoint="/api/v1/stammdaten/funktionale-gruppen", row_route=None, bundle="einkauf",
        columns=[
            {"key": "gruppenart", "label": "Gruppenart", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "schluessel", "label": "Schluessel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "priority": "secondary"},
        ],
        actions=[
            {"key": "neu", "label": "Gruppe anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "stammdaten.funktionale_gruppe.create",
             "commandEndpoint": "/api/v1/stammdaten/funktionale-gruppen", "method": "POST", "inputFields": [
                 {"key": "gruppenart", "label": "Gruppenart", "type": "select", "required": True, "options": arten},
                 {"key": "schluessel", "label": "Schluessel", "type": "text", "required": True},
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text"}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "bearbeiten", "label": "Bearbeiten", "dangerLevel": "safe",
             "permission": "stammdaten.funktionale_gruppe.update", "commandEndpoint": pfad + "bearbeiten",
             "method": "POST", "inputFields": [{"key": "bezeichnung", "label": "Bezeichnung", "type": "text",
                                                 "required": True}]},
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "moderate",
             "permission": "stammdaten.funktionale_gruppe.deaktivieren", "commandEndpoint": pfad + "deaktivieren",
             "method": "POST", "requiresConfirmation": True, "auditReasonRequired": True},
        ],
        purpose="Funktionale Gruppen des Artikels pflegen; die Kontenfindungsgruppe steuert die Kontierung.",
        prompts=["Welche Kontenfindungsgruppen gibt es?", "Lege die Kontenfindungsgruppe Saatgut an."],
        no_workflow="Funktionale Gruppen sind Referenzdaten ohne eigenen Ablauf.",
    )


_KATALOG = "/api/v1/stammdaten/katalog"
_KATALOGQUELLEN = "einkauf/katalogquellen"
_KATALOG_IMPORTLAEUFE = "einkauf/katalog-importlaeufe"
_KATALOG_EINTRAEGE = "einkauf/katalog-eintraege"
_KATALOG_RECHTEANFRAGEN = "einkauf/katalog-rechteanfragen"
_KATALOG_DATEIQUELLEN = "einkauf/katalog-dateiquellen"
_KATALOG_ABGLEICH = "einkauf/katalog-abgleich"
_KATALOG_VORSCHLAEGE = "einkauf/katalog-aenderungsvorschlaege"
_KATALOG_LIEFERANTENPREISE = "einkauf/katalog-lieferantenpreise"
_KATALOG_SORTENGEBUEHREN = "einkauf/katalog-sortengebuehren"
_RECHTE_OPTIONEN = [{"value": w, "label": w} for w in ("ja", "nein", "ungeklaert")]
_RECHTESTATUS_OPTIONEN = [{"value": w, "label": t} for w, t in (
    ("open_data", "Offene Daten"), ("permission_required", "Zustimmung erforderlich"),
    ("permission_requested", "Zustimmung angefragt"), ("permission_granted", "Zustimmung erteilt"),
    ("contract_required", "Vertrag erforderlich"), ("restricted", "Eingeschraenkt"), ("revoked", "Widerrufen"))]
_RECHT = {"renderKind": "status", "sortable": True, "filterable": True}


def build_einkauf_katalogquellen_liste() -> dict[str, Any]:
    """Datenquellen- und Lizenzregister (ADR artikelvarianten-katalogquellen-20261215, K1): Rechtelage je Quelle,
    Freischaltung je Mandant (nur Plattformverwaltung, nur bei geklaerten Rechten) und protokollierter Import."""
    pfad = _KATALOG + "/quellen/{entity_id}/"
    return _liste(
        screen_id=_KATALOGQUELLEN, domain="einkauf", title="Katalogquellen",
        subtitle="Externe Datenquellen mit Lizenz, Nutzungsrechten und Freischaltung",
        endpoint=_KATALOG + "/quellen", row_route=None, bundle="einkauf",
        columns=[
            {"key": "bezeichnung", "label": "Quelle", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "anbieter", "label": "Anbieter", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "rechtestatus", "label": "Rechtestatus", **_RECHT, "priority": "primary"},
            {"key": "kommerziell", "label": "Kommerzielle Nutzung", **_RECHT, "priority": "primary"},
            {"key": "abruf_automatisiert", "label": "Automatisierter Abruf", **_RECHT, "priority": "secondary"},
            {"key": "speicherung", "label": "Speicherung", **_RECHT, "priority": "secondary"},
            {"key": "verarbeitung", "label": "Verarbeitung (auch KI)", **_RECHT, "priority": "secondary"},
            {"key": "veraenderung", "label": "Veraenderung", **_RECHT, "priority": "tertiary"},
            {"key": "weitergabe", "label": "Weitergabe", **_RECHT, "priority": "secondary"},
            {"key": "datenlizenz_kennung", "label": "Datenlizenz", "priority": "tertiary"},
            {"key": "freischaltbar", "label": "Freischaltbar", "renderKind": "boolean", "priority": "primary"},
            {"key": "freigeschaltet", "label": "Freigeschaltet", "renderKind": "boolean", "priority": "primary"},
            {"key": "rechtsklaerung", "label": "Rechtsklaerung", "priority": "tertiary"},
            {"key": "lizenz", "label": "Lizenz", "priority": "tertiary"},
            {"key": "geprueft_am", "label": "Geprueft am", "renderKind": "date", "sortable": True,
             "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "freischalten", "label": "Freischalten", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogquelle.freischalten", "commandEndpoint": pfad + "freischaltung",
             "method": "POST", "requiresConfirmation": True, "inputFields": [
                 {"key": "nutzungsrecht_bestaetigt", "label": "Nutzungsrecht aus der Lieferbeziehung bestaetigt",
                  "type": "boolean"},
                 {"key": "bemerkung", "label": "Bemerkung (Rechtsgrundlage)", "type": "textarea"}]},
            {"key": "sperren", "label": "Freischaltung aufheben", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogquelle.sperren", "commandEndpoint": pfad + "freischaltung",
             "method": "DELETE", "requiresConfirmation": True},
            {"key": "importieren", "label": "Importieren", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogquelle.importieren", "commandEndpoint": pfad + "import",
             "method": "POST", "requiresConfirmation": True},
            {"key": "rechte_setzen", "label": "Rechtelage setzen", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogquelle.rechte", "commandEndpoint": pfad + "rechte",
             "method": "PUT", "requiresConfirmation": True, "inputFields": [
                 {"key": "rechtestatus", "label": "Rechtestatus", "type": "select", "required": True,
                  "options": _RECHTESTATUS_OPTIONEN},
                 *({"key": k, "label": t, "type": "select", "options": _RECHTE_OPTIONEN} for k, t in (
                     ("kommerziell", "Kommerzielle Nutzung"), ("abruf_automatisiert", "Automatisierter Abruf"),
                     ("speicherung", "Speicherung"), ("verarbeitung", "Verarbeitung (auch KI)"),
                     ("veraenderung", "Veraenderung"), ("weitergabe", "Weitergabe"))),
                 {"key": "datenlizenz_kennung", "label": "Datenlizenz (Kennung)", "type": "text"},
                 {"key": "begruendung", "label": "Begründung (Nachweis, Fundstelle)", "type": "textarea",
                  "required": True}]},
        ],
        purpose="Sehen, welche externe Quelle mit welchen Rechten genutzt werden darf, sie freischalten und "
                "protokolliert importieren. Katalogdaten werden nie automatisch Handelsartikel.",
        prompts=["Welche Katalogquellen sind freigeschaltet?", "Warum ist die STV-Vertragssortenliste gesperrt?"],
        no_workflow="Register ohne eigenen Ablauf; Freischaltung und Import sind Einzelaktionen je Quelle.",
    )


def build_einkauf_katalog_importlaeufe_liste() -> dict[str, Any]:
    """Protokollierte Katalogimporte mit Pruefsumme und Zaehlern (ADR artikelvarianten-katalogquellen-20261215)."""
    return _liste(
        screen_id=_KATALOG_IMPORTLAEUFE, domain="einkauf", title="Katalog-Importlaeufe",
        subtitle="Importe je Quelle mit Datenstand, SHA-256 und Aenderungen",
        endpoint=_KATALOG + "/importlaeufe?limit=200", row_route=None, bundle="einkauf",
        columns=[
            {"key": "gestartet_am", "label": "Gestartet", "renderKind": "datetime", "sortable": True,
             "priority": "primary"},
            {"key": "quelle", "label": "Quelle", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "quelle_stand", "label": "Datenstand", "priority": "secondary"},
            {"key": "anzahl_neu", "label": "Neu", "numeric": True, "priority": "primary"},
            {"key": "anzahl_geaendert", "label": "Geaendert", "numeric": True, "priority": "primary"},
            {"key": "anzahl_unveraendert", "label": "Unveraendert", "numeric": True, "priority": "secondary"},
            {"key": "anzahl_entfallen", "label": "Entfallen", "numeric": True, "priority": "secondary"},
            {"key": "anzahl_fehlerhaft", "label": "Fehlerhafte Zeilen", "numeric": True, "priority": "secondary"},
            {"key": "datei_name", "label": "Datei", "priority": "secondary"},
            {"key": "synthetisch", "label": "Testdaten", "renderKind": "boolean", "priority": "secondary"},
            {"key": "pruefsumme", "label": "SHA-256", "priority": "tertiary"},
            {"key": "fehler", "label": "Fehler", "priority": "tertiary"},
            {"key": "gestartet_von", "label": "Gestartet von", "priority": "tertiary"},
        ],
        actions=[_EXPORT], row_actions=[],
        purpose="Nachvollziehen, wann welche Quelle mit welchem Stand importiert wurde und was sich geaendert hat.",
        prompts=["Wann wurde die BVL-Liste zuletzt importiert?", "Welche Importe sind gescheitert?"],
        no_workflow="Protokoll ohne eigenen Ablauf; importiert wird im Register der Katalogquellen.",
    )


def build_einkauf_katalog_eintraege_liste() -> dict[str, Any]:
    """Katalogeintraege als Referenzdaten (ADR artikelvarianten-katalogquellen-20261215): nicht bebuchbar."""
    return _liste(
        screen_id=_KATALOG_EINTRAEGE, domain="einkauf", title="Katalogeintraege",
        subtitle="Referenzdaten externer Quellen (z. B. Pflanzenschutzmittel-Zulassungen)",
        endpoint=_KATALOG + "/eintraege?limit=200", row_route=None, bundle="einkauf",
        columns=[
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "externe_id", "label": "Externe Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "quelle", "label": "Quelle", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "eintragstyp", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "gueltig_bis", "label": "Gueltig bis", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "synthetisch", "label": "Testdaten", "renderKind": "boolean", "priority": "tertiary"},
            {"key": "quellenangabe", "label": "Quellenangabe", "priority": "tertiary"},
            {"key": "aktualisiert_am", "label": "Aktualisiert", "renderKind": "datetime", "sortable": True,
             "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "sorte_uebernehmen", "label": "Als Sorte uebernehmen", "dangerLevel": "moderate",
             "permission": "agrar.sorte.uebernehmen", "requiresIdempotencyKey": True,
             "commandEndpoint": _KATALOG + "/eintraege/{entity_id}/actions/sorte-uebernehmen", "method": "POST",
             "visibleWhen": {"field": "quelle", "values": ["bsa_sortenzulassung", "bsa_sortenschutz"]},
             "inputFields": [
                 {"key": "sortennummer", "label": "Sortennummer (nur neue Sorte)", "type": "text",
                  "helpText": "Leer = Antragsnummer des Bundessortenamts. Sortenschutz ergaenzt die schon "
                              "uebernommene Sorte gleicher Bezeichnung."}]},
        ],
        purpose="Externe Referenzdaten finden, etwa Zulassungsnummer und Zulassungsende eines Pflanzenschutzmittels.",
        prompts=["Welche Pflanzenschutzmittel laufen dieses Jahr ab?", "Suche das Mittel mit Kennnummer 024567-00."],
        no_workflow="Referenzdaten ohne eigenen Ablauf; uebernommen werden sie erst mit dem Importassistenten (K4).",
    )


def build_einkauf_katalog_rechteanfragen_liste() -> dict[str, Any]:
    """Rechteanfragen an Rechteinhaber mit Wiedervorlage und Nachweis im DMS (ADR Punkt 27; R1). Der Versand
    geschieht ausserhalb des Systems; hier wird festgehalten, was angefragt, versendet und beantwortet ist."""
    pfad = _KATALOG + "/rechteanfragen/{entity_id}/actions/"
    return _liste(
        screen_id=_KATALOG_RECHTEANFRAGEN, domain="einkauf", title="Rechteanfragen",
        subtitle="Offene Anfragen an Rechteinhaber und faellige Wiedervorlagen",
        endpoint=_KATALOG + "/rechteanfragen", row_route=None, bundle="einkauf",
        columns=[
            {"key": "quelle_bezeichnung", "label": "Quelle", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "adressat", "label": "Adressat", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "faellig", "label": "Wiedervorlage faellig", "renderKind": "boolean", "filterable": True,
             "priority": "primary"},
            {"key": "wiedervorlage_am", "label": "Wiedervorlage", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "versendet_am", "label": "Versendet", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "kanal", "label": "Kanal", "filterable": True, "priority": "secondary"},
            {"key": "rechtestatus", "label": "Rechtestatus der Quelle", **_RECHT, "priority": "secondary"},
            {"key": "antwort_am", "label": "Antwort am", "renderKind": "date", "priority": "tertiary"},
            {"key": "antwort", "label": "Antwort", "priority": "tertiary"},
            {"key": "nachweis_dokument_id", "label": "Nachweis (DMS)", "priority": "tertiary"},
            {"key": "gegenstand", "label": "Gegenstand", "priority": "tertiary"},
        ],
        actions=[
            _EXPORT,
            {"key": "anfrage_anlegen", "label": "Anfrage vorbereiten", "kind": "primary", "dangerLevel": "safe",
             "permission": "stammdaten.rechteanfrage.create", "commandEndpoint": _KATALOG + "/rechteanfragen",
             "method": "POST", "inputFields": [
                 {"key": "quelle", "label": "Quelle (Schluessel)", "type": "select", "required": True,
                  "optionsSource": {"endpoint": _KATALOG + "/quellen", "valueKey": "schluessel",
                                    "labelKey": "bezeichnung"}},
                 {"key": "adressat", "label": "Adressat (Organisation)", "type": "text", "required": True},
                 {"key": "kanal", "label": "Kanal", "type": "select", "required": True, "options": [
                     {"value": k, "label": t} for k, t in (("email", "E-Mail"), ("brief", "Brief"),
                                                           ("formular", "Kontaktformular"), ("telefon", "Telefon"))]},
                 {"key": "gegenstand", "label": "Gegenstand (Datensatz, Nutzungsarten)", "type": "textarea",
                  "required": True},
                 {"key": "wiedervorlage_am", "label": "Wiedervorlage", "type": "date"}]},
        ],
        row_actions=[
            {"key": "versendet", "label": "Als versendet festhalten", "dangerLevel": "safe",
             "permission": "stammdaten.rechteanfrage.versenden", "commandEndpoint": pfad + "versendet",
             "method": "POST", "inputFields": [
                 {"key": "versendet_am", "label": "Versendet am", "type": "date"},
                 {"key": "wiedervorlage_am", "label": "Wiedervorlage (Standard 4 Wochen)", "type": "date"}]},
            {"key": "beantworten", "label": "Antwort festhalten", "dangerLevel": "moderate",
             "permission": "stammdaten.rechteanfrage.beantworten", "commandEndpoint": pfad + "beantworten",
             "method": "POST", "requiresConfirmation": True, "inputFields": [
                 {"key": "erteilt", "label": "Freigabe erteilt", "type": "boolean"},
                 {"key": "antwort", "label": "Antwort (Umfang der Freigabe)", "type": "textarea", "required": True},
                 {"key": "antwort_am", "label": "Antwort am", "type": "date"},
                 {"key": "nachweis_dokument_id", "label": "Nachweisdokument im DMS (Pflicht bei Erteilung)",
                  "type": "text"},
                 *({"key": k, "label": t, "type": "select", "options": _RECHTE_OPTIONEN} for k, t in (
                     ("kommerziell", "Kommerzielle Nutzung"), ("abruf_automatisiert", "Automatisierter Abruf"),
                     ("speicherung", "Speicherung"), ("verarbeitung", "Verarbeitung (auch KI)"),
                     ("veraenderung", "Veraenderung"), ("weitergabe", "Weitergabe")))]},
        ],
        purpose="Rechteklaerung fuer Datenquellen fuehren: Anfragen vorbereiten, Versand festhalten, Wiedervorlagen "
                "abarbeiten und Antworten mit Nachweis im DMS ablegen. Erteilt schaltet die Quelle frei schaltbar.",
        prompts=["Welche Rechteanfragen sind faellig?", "Was hat die STV auf unsere Anfrage geantwortet?"],
        no_workflow="Jede Anfrage durchlaeuft vorbereitet, versendet, erteilt oder abgelehnt als Einzelaktionen.",
    )


def _dateiquelle_felder(neu: bool) -> list[dict[str, Any]]:
    felder: list[dict[str, Any]] = []
    if neu:
        felder += [
            {"key": "quelle", "label": "Registerquelle", "type": "select", "required": True,
             "optionsSource": {"endpoint": _KATALOG + "/quellen", "valueKey": "schluessel", "labelKey": "bezeichnung"},
             "helpText": "Herstellerliste oder Lieferantenpreisliste - Quellen mit Dateizugriff."},
            {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
            {"key": "eintragstyp", "label": "Eintragstyp", "type": "select", "required": True, "options": [
                {"value": "sorte", "label": "Saatgut/Sorte"}, {"value": "psm_mittel", "label": "Pflanzenschutzmittel"},
                {"value": "produkt", "label": "Produkt"}, {"value": "preis", "label": "Preis"}]}]
    felder += [
        {"key": "anbieter", "label": "Hersteller/Lieferant (Organisation)", "type": "text"},
        {"key": "format", "label": "Format", "type": "select", "required": neu, "options": [
            {"value": "csv", "label": "CSV"}, {"value": "xlsx", "label": "Excel (xlsx)"},
            {"value": "json", "label": "JSON"}, {"value": "xml", "label": "XML"},
            {"value": "pdf", "label": "PDF (Tabelle oder KI-Vorschlag)"}]},
        {"key": "feldzuordnung", "label": "Feldzuordnung (JSON: Zielfeld -> Spalte)", "type": "textarea",
         "required": neu, "helpText": 'Beispiel: {"externe_id": "Art.-Nr.", "bezeichnung": "Bezeichnung", '
                                      '"koerner_je_eh": "Koerner/EH"}; Merkmale als "merkmal:<name>".'},
        {"key": "einstellungen", "label": "Leseeinstellungen (JSON)", "type": "textarea",
         "helpText": "trennzeichen, kodierung, kopfzeile, blatt, datensatzpfad, datensatz, dezimal; PDF: "
                     "lesart tabelle oder ki (KI-Vorschlag ueber das LLM-Gateway, Uebernahme erst im Abgleich)"},
        {"key": "partner_id", "label": "Lieferant (nur Preisdateien)", "type": "select",
         "optionsSource": {"endpoint": "/api/v1/einkauf/lieferanten", "valueKey": "partner_id",
                           "labelKey": "firmenname"},
         "helpText": "Preise dieser Datei gehen nach Vorschau in die Einkaufskonditionen dieses Lieferanten."},
        {"key": "wirtschaftsjahr", "label": "Wirtschaftsjahr (JJJJ/JJ)", "type": "text"},
        {"key": "saison_ab", "label": "Saison ab", "type": "date"},
        {"key": "saison_bis", "label": "Saison bis", "type": "date"},
        {"key": "intervall_tage", "label": "Aktualisierung alle ... Tage", "type": "number"},
        {"key": "benachrichtigen", "label": "Bei Aenderung benachrichtigen", "type": "boolean"},
    ]
    if not neu:
        felder.append({"key": "aktiv", "label": "Aktiv", "type": "boolean"})
    return felder


def build_einkauf_katalog_dateiquellen_liste() -> dict[str, Any]:
    """Herstellerkatalog-Framework K3a (ADR Punkt 30): konfigurierte Katalogdateien je Mandant mit Feldzuordnung,
    Wirtschaftsjahr und Intervall; Import als protokollierter Lauf mit Versionserkennung per SHA-256."""
    basis = _KATALOG + "/dateiquellen"
    return _liste(
        screen_id=_KATALOG_DATEIQUELLEN, domain="einkauf", title="Katalogdateien",
        subtitle="Hersteller- und Lieferantenlisten mit Feldzuordnung, Wirtschaftsjahr und Aktualisierung",
        endpoint=basis, row_route=None, bundle="einkauf",
        columns=[
            {"key": "bezeichnung", "label": "Katalogdatei", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "anbieter", "label": "Hersteller/Lieferant", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "quelle_bezeichnung", "label": "Registerquelle", "filterable": True, "priority": "secondary"},
            {"key": "eintragstyp", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "format", "label": "Format", "filterable": True, "priority": "secondary"},
            {"key": "wirtschaftsjahr", "label": "Wirtschaftsjahr", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "letzter_status", "label": "Letzter Import", "renderKind": "status", "priority": "primary"},
            {"key": "letzter_lauf_am", "label": "Importiert am", "renderKind": "datetime", "sortable": True,
             "priority": "secondary"},
            {"key": "aktualisierung_faellig", "label": "Aktualisierung faellig", "renderKind": "boolean",
             "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "secondary"},
            {"key": "preisaenderungen", "label": "Preisaenderungen", "numeric": True, "priority": "primary"},
            {"key": "intervall_tage", "label": "Intervall (Tage)", "numeric": True, "priority": "tertiary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "priority": "tertiary"},
        ],
        actions=[
            _EXPORT,
            {"key": "dateiquelle_anlegen", "label": "Katalogdatei konfigurieren", "kind": "primary",
             "dangerLevel": "safe", "permission": "stammdaten.katalogdatei.create", "commandEndpoint": basis,
             "method": "POST", "inputFields": _dateiquelle_felder(True)},
        ],
        row_actions=[
            {"key": "dateiquelle_aendern", "label": "Konfiguration aendern", "dangerLevel": "safe",
             "permission": "stammdaten.katalogdatei.update", "commandEndpoint": basis + "/{entity_id}",
             "method": "PUT", "inputFields": _dateiquelle_felder(False)},
            {"key": "katalog_importieren", "label": "Textdatei importieren", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogdatei.import",
             "commandEndpoint": basis + "/{entity_id}/actions/import-text", "method": "POST",
             "visibleWhen": {"field": "format", "values": ["csv", "json", "xml"]},
             "requiresConfirmation": True, "requiresIdempotencyKey": True, "inputFields": [
                 {"key": "inhalt", "label": "Katalogdatei", "type": "file", "required": True,
                  "helpText": "UTF-8-Text (CSV, JSON oder XML) bis 1 MB; groessere Dateien ueber die Schnittstelle.",
                  "fileContent": {"encoding": "utf-8", "accept": [".csv", ".txt"], "maxBytes": 1048576}},
                 {"key": "synthetisch", "label": "Nur Testdaten (ohne Freischaltung)", "type": "boolean"}]},
            {"key": "katalog_dokument_importieren", "label": "Excel importieren", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogdatei.import",
             "commandEndpoint": basis + "/{entity_id}/actions/import-dokument", "method": "POST",
             "visibleWhen": {"field": "format", "values": ["xlsx"]},
             "requiresConfirmation": True, "requiresIdempotencyKey": True, "inputFields": [
                 {"key": "inhalt", "label": "Excel-Datei", "type": "file", "required": True,
                  "helpText": "Excel-Arbeitsmappe (.xlsx) bis 10 MB; die Feldzuordnung der Konfiguration gilt.",
                  "fileContent": {"encoding": "base64", "accept": [".xlsx"], "maxBytes": 10485760}},
                 {"key": "synthetisch", "label": "Nur Testdaten (ohne Freischaltung)", "type": "boolean"}]},
            {"key": "katalog_pdf_importieren", "label": "PDF importieren", "dangerLevel": "moderate",
             "permission": "stammdaten.katalogdatei.import",
             "commandEndpoint": basis + "/{entity_id}/actions/import-dokument", "method": "POST",
             "visibleWhen": {"field": "format", "values": ["pdf"]},
             "requiresConfirmation": True, "requiresIdempotencyKey": True, "inputFields": [
                 {"key": "inhalt", "label": "PDF-Datei", "type": "file", "required": True,
                  "helpText": "Preisliste oder Datenblatt (.pdf) bis 10 MB; Tabellen werden direkt gelesen, mit "
                              "Lesart ki schlaegt das Sprachmodell die Datensaetze vor.",
                  "fileContent": {"encoding": "base64", "accept": [".pdf"], "maxBytes": 10485760}},
                 {"key": "synthetisch", "label": "Nur Testdaten (ohne Freischaltung)", "type": "boolean"}]},
            {"key": "preise_uebernehmen", "label": "Preise uebernehmen", "dangerLevel": "moderate",
             "permission": "stammdaten.katalog.preise", "requiresConfirmation": True, "requiresIdempotencyKey": True,
             "commandEndpoint": basis + "/{entity_id}/actions/preise-uebernehmen", "method": "POST",
             "visibleWhen": {"field": "eintragstyp", "values": ["preis"]}, "inputFields": [
                 {"key": "erwartet", "label": "Preisaenderungen laut Vorschau", "type": "number", "required": True,
                  "helpText": "Zahl aus der Spalte 'Preisaenderungen'; Einzelheiten in der Liste Lieferantenpreise. "
                              "Weicht sie ab, wird nichts geschrieben."}]},
        ],
        purpose="Hersteller- und Lieferantenkataloge ohne Programmierung anbinden: Feldzuordnung je Datei, "
                "Wirtschaftsjahr, Intervall; Importe erkennen neue Versionen und melden fehlerhafte Zeilen.",
        prompts=["Welche Katalogdateien sind faellig?", "Lege die Maisliste 2027 eines Herstellers als Katalogdatei an."],
        no_workflow="Konfiguration ohne eigenen Ablauf; jeder Import ist ein protokollierter Lauf.",
    )


def build_einkauf_katalog_abgleich_liste() -> dict[str, Any]:
    """Katalogabgleich K3b (ADR Punkte 21, 22, 30): je Katalogeintrag der beste Artikelkandidat aus der
    Dublettenpruefung und die Zahl der Aenderungen laut Vorschau; Uebernahme nur mit dieser bestaetigten Zahl."""
    return _liste(
        screen_id=_KATALOG_ABGLEICH, domain="einkauf", title="Katalogabgleich",
        subtitle="Katalogeintraege mit Artikelkandidat, Trefferart und Aenderungen laut Vorschau",
        endpoint=_KATALOG + "/abgleich", row_route=None, bundle="einkauf",
        columns=[
            {"key": "bezeichnung", "label": "Katalogeintrag", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "externe_id", "label": "Nummer der Quelle", "filterable": True, "priority": "secondary"},
            {"key": "quelle", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "eintragstyp", "label": "Typ", "filterable": True, "priority": "tertiary"},
            {"key": "sicherheit", "label": "Treffer", "renderKind": "status", "filterable": True,
             "priority": "primary"},
            {"key": "artikelnummer", "label": "Artikel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikelbezeichnung", "priority": "secondary"},
            {"key": "treffer", "label": "Trefferbegruendung", "priority": "secondary"},
            {"key": "anzahl_kandidaten", "label": "Kandidaten", "numeric": True, "priority": "tertiary"},
            {"key": "anzahl_aenderungen", "label": "Aenderungen laut Vorschau", "numeric": True,
             "priority": "primary"},
            {"key": "offene_vorschlaege", "label": "Offene Vorschlaege", "numeric": True, "priority": "secondary"},
            {"key": "synthetisch", "label": "Testdaten", "renderKind": "boolean", "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "katalog_uebernehmen", "label": "In Artikel uebernehmen", "dangerLevel": "moderate",
             "permission": "stammdaten.katalog.uebernehmen",
             "commandEndpoint": _KATALOG + "/eintraege/{entity_id}/actions/uebernehmen", "method": "POST",
             "requiresConfirmation": True, "requiresIdempotencyKey": True, "inputFields": [
                 {"key": "artikelnummer", "label": "Artikelnummer (leer = eindeutiger Treffer)", "type": "text"},
                 {"key": "erwartet", "label": "Aenderungen laut Vorschau", "type": "number", "required": True,
                  "helpText": "Zahl aus der Spalte 'Aenderungen laut Vorschau'; weicht sie ab, wird nichts "
                              "geschrieben. Preise und Bezeichnungen gehen nur als Vorschlag in den Pruefkorb."}]},
        ],
        purpose="Katalogdaten kontrolliert in Artikel uebernehmen: Dubletten ueber GTIN, BVL-, STV- und "
                "Herstellernummer erkennen, Aenderungen vorab zaehlen, Feldherkunft festhalten.",
        prompts=["Welche Katalogeintraege haben einen eindeutigen Artikel?",
                 "Uebernimm die Maisliste in die passenden Artikel."],
        no_workflow="Abgleich ohne eigenen Ablauf; kaufmaennische Aenderungen landen im Pruefkorb.",
    )


def build_einkauf_katalog_aenderungsvorschlaege_liste() -> dict[str, Any]:
    """Pruefkorb des Katalogs (ADR Punkt 22): Aenderungen an kaufmaennischen oder von Hand gepflegten
    Artikelfeldern, die ein Katalog nie still schreibt."""
    basis = _KATALOG + "/aenderungsvorschlaege"
    return _liste(
        screen_id=_KATALOG_VORSCHLAEGE, domain="einkauf", title="Katalog-Aenderungsvorschlaege",
        subtitle="Pruefkorb: Katalogwerte fuer gepflegte Artikelfelder uebernehmen oder ablehnen",
        endpoint=basis, row_route=None, bundle="einkauf",
        columns=[
            {"key": "artikelnummer", "label": "Artikel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikelbezeichnung", "priority": "secondary"},
            {"key": "feld", "label": "Feld", "filterable": True, "priority": "primary"},
            {"key": "ist", "label": "Ist", "priority": "primary"},
            {"key": "soll", "label": "Katalogwert", "priority": "primary"},
            {"key": "grund", "label": "Grund", "filterable": True, "priority": "secondary"},
            {"key": "quelle_bezeichnung", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "quelle_stand", "label": "Stand", "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "angelegt_am", "label": "Vorgeschlagen am", "renderKind": "datetime", "sortable": True,
             "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "vorschlag_uebernehmen", "label": "Uebernehmen", "dangerLevel": "moderate",
             "permission": "stammdaten.katalog.uebernehmen", "commandEndpoint": basis + "/{entity_id}/actions/uebernehmen",
             "method": "POST", "requiresConfirmation": True, "requiresIdempotencyKey": True,
             "inputFields": [{"key": "bemerkung", "label": "Bemerkung", "type": "text"}]},
            {"key": "vorschlag_ablehnen", "label": "Ablehnen", "dangerLevel": "safe",
             "permission": "stammdaten.katalog.uebernehmen", "commandEndpoint": basis + "/{entity_id}/actions/ablehnen",
             "method": "POST", "requiresIdempotencyKey": True, "inputFields": [
                 {"key": "bemerkung", "label": "Warum gilt der Katalogwert nicht?", "type": "text",
                  "required": True}]},
        ],
        purpose="Gepflegte Artikelfelder schuetzen: Katalogwerte fuer Bezeichnung, Beschreibung und von Hand "
                "gepflegte Merkmale nur nach Pruefung uebernehmen; Abgelehntes wird nicht erneut vorgeschlagen.",
        prompts=["Welche Katalogvorschlaege sind offen?", "Zeige die Vorschlaege zu Artikel K3B-1."],
        no_workflow="Einzelentscheidung je Vorschlag; Uebernahme protokolliert Feld, Quelle und Bearbeiter.",
    )


def build_einkauf_katalog_lieferantenpreise_liste() -> dict[str, Any]:
    """Lieferantenpreise K3c (ADR Punkte 22, 30): Preisvorschau der Lieferantenpreislisten gegen die
    Einkaufskonditionen; uebernommen wird in der Maske Katalogdateien mit der bestaetigten Zahl."""
    return _liste(
        screen_id=_KATALOG_LIEFERANTENPREISE, domain="einkauf", title="Lieferantenpreise",
        subtitle="Preisvorschau: Einkaufskondition alt und neu je Eintrag der Lieferantenpreislisten",
        endpoint=_KATALOG + "/lieferantenpreise", row_route=None, bundle="einkauf",
        columns=[
            {"key": "lieferant", "label": "Lieferant", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "dateiquelle", "label": "Preisliste", "filterable": True, "priority": "secondary"},
            {"key": "externe_id", "label": "Lieferanten-Nr.", "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "filterable": True, "priority": "secondary"},
            {"key": "artikelnummer", "label": "Artikel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "ek_alt", "label": "EK bisher", "renderKind": "currency", "numeric": True, "priority": "primary"},
            {"key": "ek_neu", "label": "EK neu", "renderKind": "currency", "numeric": True, "priority": "primary"},
            {"key": "aenderung_prozent", "label": "Aenderung %", "numeric": True, "priority": "primary"},
            {"key": "gueltig_ab", "label": "Gueltig ab", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "aktion", "label": "Aktion", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "grund", "label": "Hinweis", "priority": "secondary"},
            {"key": "synthetisch", "label": "Testdaten", "renderKind": "boolean", "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Preisaenderungen der Lieferanten vor der Uebernahme pruefen: alter und neuer Einkaufspreis, "
                "Aenderung in Prozent, Hinweise zu Fremdwaehrung, Staffel und kuenftigen Preisen.",
        prompts=["Welche Lieferantenpreise steigen um mehr als 5 Prozent?",
                 "Zeige die neuen Einkaufspreise des Duengerlieferanten."],
        no_workflow="Nur Vorschau; die Uebernahme laeuft je Preisliste in der Maske Katalogdateien.",
    )



def build_einkauf_katalog_sortengebuehren_liste() -> dict[str, Any]:
    """Lizenz- und Nachbaugebuehren je Sorte und Wirtschaftsjahr (ADR Punkt 24; K4b). Das Wirtschaftsjahr beginnt am
    1. Juli; ein Folgejahr bekommt eine eigene Zeile, ein Jahr wird nur berichtigt."""
    basis = "/api/v1/stammdaten/sorten/gebuehren"
    return _liste(
        screen_id=_KATALOG_SORTENGEBUEHREN, domain="einkauf", title="Sortengebuehren",
        subtitle="Lizenz- und Nachbaugebuehr je Sorte und Wirtschaftsjahr in EUR/dt",
        endpoint=basis, row_route=None, bundle="einkauf",
        columns=[
            {"key": "sorte", "label": "Sorte", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "variety_number", "label": "Sortennummer", "filterable": True, "priority": "secondary"},
            {"key": "wirtschaftsjahr", "label": "Wirtschaftsjahr", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "lizenzgebuehr_eur_dt", "label": "Lizenz EUR/dt", "numeric": True, "priority": "primary"},
            {"key": "nachbaugebuehr_eur_dt", "label": "Nachbau EUR/dt", "numeric": True, "priority": "primary"},
            {"key": "ust_satz", "label": "USt %", "numeric": True, "priority": "secondary"},
            {"key": "quelle", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "angelegt_am", "label": "Erfasst", "renderKind": "datetime", "sortable": True,
             "priority": "tertiary"},
        ],
        actions=[
            _EXPORT,
            {"key": "gebuehr_setzen", "label": "Gebuehr erfassen", "kind": "primary", "dangerLevel": "safe",
             "permission": "agrar.sortengebuehr.create", "commandEndpoint": basis, "method": "POST",
             "inputFields": [
                 {"key": "sorte_id", "label": "Sorte", "type": "select", "required": True,
                  "optionsSource": {"endpoint": "/api/v1/agrar/varieties/", "valueKey": "id", "labelKey": "name"}},
                 {"key": "wirtschaftsjahr", "label": "Wirtschaftsjahr (JJJJ/JJ)", "type": "text", "required": True,
                  "helpText": "Beginnt am 1. Juli, z. B. 2026/27. Ein vorhandenes Jahr wird berichtigt."},
                 {"key": "lizenzgebuehr_eur_dt", "label": "Lizenzgebuehr EUR/dt", "type": "number"},
                 {"key": "nachbaugebuehr_eur_dt", "label": "Nachbaugebuehr EUR/dt", "type": "number"},
                 {"key": "ust_satz", "label": "USt-Satz %", "type": "number"},
                 {"key": "quelle", "label": "Quelle", "type": "text", "required": True,
                  "helpText": "Woher die Gebuehr stammt, z. B. Gebuehrenliste des Rechteinhabers 2026/27."}]},
        ],
        row_actions=[],
        purpose="Lizenz- und Nachbaugebuehren je Sorte und Wirtschaftsjahr fuehren; massgeblich ist das "
                "Wirtschaftsjahr des Liefertags.",
        prompts=["Welche Nachbaugebuehr gilt 2026/27 fuer die Wintergerste?",
                 "Erfasse die Lizenzgebuehr 2027/28 einer Sorte."],
        no_workflow="Stammdaten ohne eigenen Ablauf; jede Aenderung behaelt Quelle und Erfasser.",
    )

_PSM_FRISTEN = "einkauf/psm-fristen"
_PSM_FAELLIG = "einkauf/psm-faellig"


def build_einkauf_psm_fristen_liste() -> dict[str, Any]:
    """Pflanzenschutz-Fristen aus Bescheid (ADR artikelvarianten-katalogquellen-20261215, K2): Abverkaufs- und
    Aufbrauchfrist, Widerruf je BVL-Kennnummer; die API liefert Abverkaufsfrist und Widerruf nicht."""
    return _liste(
        screen_id=_PSM_FRISTEN, domain="einkauf", title="Pflanzenschutz-Fristen",
        subtitle="Abverkaufs- und Aufbrauchfrist, Widerruf je BVL-Kennnummer",
        endpoint="/api/v1/stammdaten/psm-fristen", row_route=None, bundle="einkauf",
        columns=[
            {"key": "kennnummer", "label": "Kennnummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "mittel", "label": "Mittel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "zulassung_bis", "label": "Zulassung bis", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "abverkauf_bis", "label": "Abverkauf bis", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "aufbrauch_bis", "label": "Aufbrauch bis", "renderKind": "date", "priority": "secondary"},
            {"key": "widerrufen_am", "label": "Widerrufen am", "renderKind": "date", "priority": "secondary"},
            {"key": "quelle", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "fundstelle", "label": "Fundstelle", "priority": "tertiary"},
            {"key": "erfasst_von", "label": "Erfasst von", "priority": "tertiary"},
        ],
        actions=[
            {"key": "erfassen", "label": "Frist erfassen", "kind": "primary", "dangerLevel": "moderate",
             "zone": "header", "permission": "stammdaten.psm_frist.erfassen",
             "commandEndpoint": "/api/v1/stammdaten/psm-fristen", "method": "POST", "inputFields": [
                 {"key": "kennnummer", "label": "BVL-Kennnummer", "type": "text", "required": True},
                 {"key": "quelle", "label": "Quelle", "type": "select", "required": True, "options": [
                     {"value": "bescheid", "label": "Bescheid"}, {"value": "bvl", "label": "BVL"},
                     {"value": "manuell", "label": "Manuell"}]},
                 {"key": "abverkauf_bis", "label": "Abverkauf bis", "type": "date"},
                 {"key": "aufbrauch_bis", "label": "Aufbrauch bis", "type": "date"},
                 {"key": "widerrufen_am", "label": "Widerrufen am", "type": "date"},
                 {"key": "fundstelle", "label": "Fundstelle (Aktenzeichen oder Link)", "type": "text"},
                 {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"}]},
            _EXPORT,
        ],
        row_actions=[],
        purpose="Fristen aus Widerrufs- oder Ablaufbescheid erfassen; sie steuern Hinweis und Sperre im Verkauf.",
        prompts=["Bis wann darf das Mittel 024567-00 verkauft werden?", "Welche Mittel sind widerrufen?"],
        no_workflow="Referenzdaten ohne eigenen Ablauf; die Wirkung tritt bei der Belegfreigabe ein.",
    )


def build_einkauf_psm_faellig_liste() -> dict[str, Any]:
    """Arbeitsliste: Pflanzenschutz-Artikel mit Hinweis (Frist in 60 Tagen), Klaerfall oder Sperre (K2)."""
    return _liste(
        screen_id=_PSM_FAELLIG, domain="einkauf", title="Pflanzenschutz: Fristen faellig",
        subtitle="Artikel mit Hinweis, Klaerfall oder Sperre zum heutigen Tag",
        endpoint="/api/v1/stammdaten/psm-fristen/faellig", row_route="/artikel/{id}", bundle="einkauf",
        columns=[
            {"key": "stufe", "label": "Stufe", "renderKind": "status", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "artikelnummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kennnummer", "label": "Kennnummer", "filterable": True, "priority": "primary"},
            {"key": "meldung", "label": "Meldung", "priority": "primary"},
            {"key": "zulassung_bis", "label": "Zulassung bis", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "abverkauf_bis", "label": "Abverkauf bis", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
        ],
        actions=[_EXPORT], row_actions=[],
        purpose="Pflanzenschutzmittel finden, deren Zulassung oder Abverkaufsfrist endet oder die gesperrt sind.",
        prompts=["Welche Pflanzenschutzmittel duerfen nicht mehr verkauft werden?",
                 "Wo fehlt die Abverkaufsfrist?"],
        no_workflow="Arbeitsliste ohne eigenen Ablauf; Fristen werden in der Fristenliste erfasst.",
    )


_MERKMALE = "lager/merkmale"
_ARTIKELVORLAGEN = "lager/artikelvorlagen"
_VORLAGEN_VORSCHAU = "lager/artikelvorlagen-vorschau"


def build_lager_merkmale_liste() -> dict[str, Any]:
    """Typisierte Artikelmerkmale (ADR artikelvarianten-katalogquellen-20261215, Punkt 3; A2a)."""
    return _liste(
        screen_id=_MERKMALE, domain="lager", title="Artikelmerkmale",
        subtitle="Typisierte Merkmale mit Merkmalsart (Identitaet, Spezifikation, Information, Regulatorik)",
        endpoint="/api/v1/stammdaten/merkmale", row_route=None, bundle="lager",
        columns=[
            {"key": "schluessel", "label": "Schluessel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "merkmalsart", "label": "Art", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "datentyp", "label": "Datentyp", "filterable": True, "priority": "secondary"},
            {"key": "einheit", "label": "Einheit", "priority": "secondary"},
            {"key": "referenz_auf", "label": "Referenz", "priority": "tertiary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Merkmal anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "stammdaten.merkmal.create", "commandEndpoint": "/api/v1/stammdaten/merkmale",
             "method": "POST", "inputFields": [
                 {"key": "schluessel", "label": "Schluessel (klein, z. B. sorte)", "type": "text", "required": True},
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
                 {"key": "datentyp", "label": "Datentyp", "type": "select", "required": True, "options": [
                     {"value": v, "label": v} for v in ("text", "zahl", "zahl_einheit", "auswahl", "janein",
                                                        "datum", "referenz")]},
                 {"key": "merkmalsart", "label": "Merkmalsart", "type": "select", "required": True, "options": [
                     {"value": "identitaet", "label": "Identitaet (unterscheidet Varianten)"},
                     {"value": "spezifikation", "label": "Spezifikation"},
                     {"value": "information", "label": "Information"},
                     {"value": "regulatorik", "label": "Regulatorik"}]},
                 {"key": "einheit", "label": "Einheit (bei zahl_einheit)", "type": "text"},
                 {"key": "auswahlwerte_text", "label": "Auswahlwerte (einer je Zeile)", "type": "textarea"},
                 {"key": "referenz_auf", "label": "Referenz auf", "type": "select", "options": [
                     {"value": "sorte", "label": "Sorte"}, {"value": "zulassung", "label": "Zulassung"}]}]},
            _EXPORT,
        ],
        row_actions=[],
        purpose="Merkmale definieren, aus denen Artikelvorlagen ihr Profil bilden; Istwerte gehoeren zur Charge.",
        prompts=["Welche Merkmale unterscheiden Varianten?", "Lege das Merkmal Beizung als Auswahl an."],
        no_workflow="Stammdaten ohne eigenen Ablauf.",
    )


def build_lager_artikelvorlagen_liste() -> dict[str, Any]:
    """Artikelvorlagen je Warengruppe mit Varianten (ADR artikelvarianten-katalogquellen-20261215, A2a)."""
    return _liste(
        screen_id=_ARTIKELVORLAGEN, domain="lager", title="Artikelvorlagen",
        subtitle="Nicht bebuchbare Vorlage je Warengruppe; Varianten sind Handelsartikel",
        endpoint="/api/v1/stammdaten/artikelvorlagen", row_route=None, bundle="lager",
        columns=[
            {"key": "bezeichnung", "label": "Vorlage", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "warengruppe", "label": "Warengruppe", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "varianten", "label": "Varianten", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "aktiv", "label": "Aktiv", "renderKind": "boolean", "priority": "secondary"},
            {"key": "angelegt_von", "label": "Angelegt von", "priority": "tertiary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Vorlage anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "stammdaten.artikelvorlage.create", "commandEndpoint": "/api/v1/stammdaten/artikelvorlagen",
             "method": "POST", "inputFields": [
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
                 {"key": "warengruppe_id", "label": "Warengruppe (ID)", "type": "text", "required": True}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "merkmal_zuordnen", "label": "Merkmal zuordnen", "kind": "secondary", "dangerLevel": "safe",
             "permission": "stammdaten.artikelvorlage.update",
             "commandEndpoint": "/api/v1/stammdaten/artikelvorlagen/{entity_id}/merkmale", "method": "POST",
             "inputFields": [
                 {"key": "merkmal", "label": "Merkmal (Schluessel)", "type": "text", "required": True},
                 {"key": "regel", "label": "Regel", "type": "select", "required": True, "options": [
                     {"value": "je_variante", "label": "je Variante"}, {"value": "vorbelegt", "label": "vorbelegt"},
                     {"value": "fest", "label": "fest"}]},
                 {"key": "wert", "label": "Vorlagenwert (bei fest/vorbelegt)", "type": "text"},
                 {"key": "pflicht", "label": "Pflicht", "type": "boolean"},
                 {"key": "grund", "label": "Grund", "type": "text"}]},
            {"key": "vorbelegung_setzen", "label": "Vorbelegung setzen", "kind": "secondary", "dangerLevel": "safe",
             "permission": "stammdaten.artikelvorlage.update",
             "commandEndpoint": "/api/v1/stammdaten/artikelvorlagen/{entity_id}/vorbelegungen", "method": "POST",
             "inputFields": [
                 {"key": "feld", "label": "Feld", "type": "select", "required": True, "options": [
                     {"value": f, "label": f} for f in ("unit", "category", "mengeneinheitengruppe_id",
                                                        "steuerschluessel_verkauf", "steuerschluessel_einkauf",
                                                        "chargenpflicht", "qs_pruefung_erforderlich",
                                                        "gefahrgutklasse")]},
                 {"key": "wert", "label": "Wert", "type": "text", "required": True},
                 {"key": "regel", "label": "Regel", "type": "select", "required": True, "options": [
                     {"value": "vorbelegt", "label": "vorbelegt"}, {"value": "fest", "label": "fest"}]},
                 {"key": "grund", "label": "Grund", "type": "text"}]},
            {"key": "variante_anlegen", "label": "Variante anlegen", "kind": "secondary", "dangerLevel": "safe",
             "permission": "stammdaten.artikelvorlage.variante",
             "commandEndpoint": "/api/v1/stammdaten/artikelvorlagen/{entity_id}/varianten", "method": "POST",
             "inputFields": [
                 {"key": "artikelnummer", "label": "Artikelnummer", "type": "text", "required": True},
                 {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
                 {"key": "merkmale_text", "label": "Merkmale (schluessel=wert je Zeile)", "type": "textarea"}]},
            {"key": "anwenden", "label": "Vorlage anwenden", "kind": "secondary", "dangerLevel": "moderate",
             "permission": "stammdaten.artikelvorlage.anwenden", "requiresConfirmation": True,
             "commandEndpoint": "/api/v1/stammdaten/artikelvorlagen/{entity_id}/actions/anwenden", "method": "POST",
             "inputFields": [
                 {"key": "erwartet", "label": "Aenderungen laut Vorschau", "type": "number", "required": True},
                 {"key": "grund", "label": "Grund", "type": "text"}]},
        ],
        purpose="Vorlagen mit Merkmalprofil und Vorbelegungen pflegen und Varianten einzeln anlegen.",
        prompts=["Welche Varianten hat die Vorlage Winterweizen Z-Saatgut?",
                 "Lege die Variante RGT Reform ungebeizt an."],
        no_workflow="Stammdaten; Vorlagenaenderungen wirken erst nach bestaetigter Vorschau.",
    )


def build_lager_artikelvorlagen_vorschau_liste() -> dict[str, Any]:
    """Vorschau: was 'Vorlage anwenden' an den Varianten aendern wuerde (A2a, Entscheidung 5)."""
    return _liste(
        screen_id=_VORLAGEN_VORSCHAU, domain="lager", title="Vorlagenaenderungen (Vorschau)",
        subtitle="Feste Vorlagenwerte, die in Varianten noch abweichen",
        endpoint="/api/v1/stammdaten/artikelvorlagen/anwenden-vorschau", row_route=None, bundle="lager",
        columns=[
            {"key": "vorlage", "label": "Vorlage", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikelnummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "feld", "label": "Feld", "filterable": True, "priority": "primary"},
            {"key": "ist", "label": "Ist", "priority": "primary"},
            {"key": "soll", "label": "Soll (Vorlage)", "priority": "primary"},
        ],
        actions=[_EXPORT], row_actions=[],
        purpose="Vor dem Anwenden einer Vorlage sehen, welche Varianten und Felder sich aendern.",
        prompts=["Was aendert sich, wenn ich die Vorlage anwende?"],
        no_workflow="Vorschau ohne eigenen Ablauf; angewendet wird in den Artikelvorlagen.",
    )


def build_einkauf_zahlungsbedingungen_liste() -> dict[str, Any]:
    """Zahlungsbedingungen mit Ziel und zwei Skontostufen: anlegen, bearbeiten, deaktivieren."""
    pfad = "/api/v1/fibu/zahlungsbedingungen/{entity_id}/actions/"
    art = {"key": "zahlungsart", "label": "Zahlungsart", "type": "select", "options": [
        {"value": "ueberweisung", "label": "Ueberweisung"}, {"value": "lastschrift", "label": "Lastschrift"},
        {"value": "scheck", "label": "Scheck"}, {"value": "kasse", "label": "Kasse"},
        {"value": "vorkasse", "label": "Vorkasse"}]}
    werte = [
        {"key": "bezeichnung", "label": "Bezeichnung", "type": "text", "required": True},
        {"key": "zahlungsziel_tage", "label": "Zahlungsziel (Tage)", "type": "number", "required": True},
        {"key": "skonto1_tage", "label": "Skonto 1 Tage", "type": "number"},
        {"key": "skonto1_prozent", "label": "Skonto 1 %", "type": "number"},
        {"key": "skonto2_tage", "label": "Skonto 2 Tage", "type": "number"},
        {"key": "skonto2_prozent", "label": "Skonto 2 %", "type": "number"},
        {"key": "netto_tage", "label": "Netto (Tage)", "type": "number"},
        art,
    ]
    return _liste(
        screen_id="einkauf/zahlungsbedingungen", domain="finance", title="Zahlungsbedingungen",
        subtitle="Zahlungsziel und Skontostufen", endpoint="/api/v1/fibu/zahlungsbedingungen",
        row_route=None, bundle="finance", table_profile="financial",
        columns=[
            {"key": "zabd_nr", "label": "Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "zahlungsziel_tage", "label": "Ziel (Tage)", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "skonto1_tage", "label": "Skonto 1 Tage", "numeric": True, "priority": "secondary"},
            {"key": "skonto1_prozent", "label": "Skonto 1 %", "numeric": True, "priority": "secondary"},
            {"key": "skonto2_tage", "label": "Skonto 2 Tage", "numeric": True, "priority": "tertiary"},
            {"key": "skonto2_prozent", "label": "Skonto 2 %", "numeric": True, "priority": "tertiary"},
            {"key": "zahlungsart", "label": "Zahlungsart", "filterable": True, "priority": "secondary"},
        ],
        actions=[
            {"key": "neu", "label": "Zahlungsbedingung anlegen", "kind": "primary", "dangerLevel": "safe",
             "zone": "header", "permission": "finance.zahlungsbedingung.create",
             "commandEndpoint": "/api/v1/fibu/zahlungsbedingungen", "method": "POST",
             "inputFields": [{"key": "zabd_nr", "label": "Nr.", "type": "text", "required": True}, *werte]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "bearbeiten", "label": "Bearbeiten", "dangerLevel": "safe",
             "permission": "finance.zahlungsbedingung.update", "commandEndpoint": pfad + "bearbeiten",
             "method": "POST", "inputFields": werte},
            {"key": "deaktivieren", "label": "Deaktivieren", "dangerLevel": "moderate",
             "permission": "finance.zahlungsbedingung.deaktivieren", "commandEndpoint": pfad + "deaktivieren",
             "method": "POST", "requiresConfirmation": True, "auditReasonRequired": True},
        ],
        purpose="Zahlungsbedingungen fuer Kunden, Lieferanten und Belege pflegen.",
        prompts=["Welche Zahlungsbedingungen gewaehren 2 % Skonto?", "Lege 30 Tage netto, 10 Tage 2 % an."],
        no_workflow="Zahlungsbedingungen sind Referenzdaten ohne eigenen Ablauf.",
    )


def build_agrar_biostimulanzien_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/biostimulanzien-liste", domain="agrar", title="Biostimulanzien",
        subtitle="Agrarprodukte mit Zulassung und Bestand", endpoint="/api/v1/agrar/biostimulanzien",
        row_route="/agrar/biostimulanzien-stamm/{id}", bundle="agrar",
        columns=[
            {"key": "artikelnummer", "label": "Artikel-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "hersteller", "label": "Hersteller", "filterable": True, "priority": "secondary"},
            {"key": "vk_preis", "label": "VK-Preis", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "lagerbestand", "label": "Bestand", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "ist_aktiv", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Biostimulanzien und Agrarprodukte mit Zulassung und Verfuegbarkeit finden.",
        prompts=["Welche Biostimulanzien sind aktiv?", "Welche Zulassungen laufen ab?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_agrar_ernte_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/ernte-liste", domain="agrar", title="Ernte", subtitle="Ernten nach Schlag, Kultur und Menge",
        endpoint="/api/v1/agrar/ernte", row_route="/agrar/ernte/{id}", bundle="agrar",
        columns=[
            {"key": "schlag", "label": "Schlag", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "menge", "label": "Menge", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "ertrag", "label": "Ertrag", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Ernte erfassen", "/agrar/ernte/neu"), _EXPORT],
        row_actions=[],
        purpose="Ernten nach Schlag und Kultur verfolgen.",
        prompts=["Welche Ernten laufen heute?", "Welche Schlaege sind abgeschlossen?"],
        no_workflow="Der Stand steht an der Ernte; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_agrar_kulturpflanzen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/kulturpflanzen-liste", domain="agrar", title="Kulturpflanzen",
        subtitle="Kulturen mit Flaeche, Ertrag und Deckungsbeitrag", endpoint="/api/v1/agrar/kulturen",
        row_route=None, bundle="agrar",
        columns=[
            {"key": "name", "label": "Kultur", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kategorie", "label": "Kategorie", "filterable": True, "priority": "primary"},
            {"key": "flaeche", "label": "Flaeche (ha)", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "ertrag", "label": "Ertrag", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "preis", "label": "Preis", "numeric": True, "renderKind": "currency", "priority": "secondary"},
            {"key": "deckungsbeitrag", "label": "DB", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kulturen nach Flaeche und Deckungsbeitrag vergleichen.",
        prompts=["Welche Kulturen haben den hoechsten Deckungsbeitrag?", "Wie viel Flaeche ist Weizen?"],
        no_workflow="Auswertungsliste ohne eigenen Ablauf.",
    )


def build_zertifikate_liste() -> dict[str, Any]:
    return _liste(
        screen_id="zertifikate/liste", domain="qualitaet", title="Zertifikate",
        subtitle="Zertifikate mit Standard, Nummer und Gueltigkeit", endpoint="/api/v1/zertifikate", row_route=None,
        bundle="qualitaet",
        columns=[
            {"key": "art", "label": "Art", "filterable": True, "priority": "primary"},
            {"key": "standard", "label": "Standard", "filterable": True, "priority": "primary"},
            {"key": "nummer", "label": "Nummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "gueltigBis", "label": "Gueltig bis", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "audit", "label": "Audit", "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zertifikate und ablaufende Nachweise im Blick behalten.",
        prompts=["Welche Zertifikate laufen dieses Quartal ab?", "Welche QS-Nachweise sind gueltig?"],
        no_workflow="Nachweisliste ohne eigenen Ablauf.",
    )


def build_benachrichtigungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="benachrichtigungen/liste", domain="platform", title="Benachrichtigungen",
        subtitle="System- und Prozesshinweise — Lesestatus nur bis zum Verlassen dieser Ansicht", endpoint="/api/v1/benachrichtigungen", row_route=None,
        bundle="platform",
        columns=[
            {"key": "titel", "label": "Titel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "nachricht", "label": "Nachricht", "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "zeitstempel", "label": "Zeit", "renderKind": "datetime", "sortable": True, "priority": "primary"},
            {"key": "gelesen", "label": "Gelesen", "renderKind": "boolean", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[{
            "key": "mark_read_local", "label": "Als gelesen markieren",
            "localEffect": "view", "readOnly": True, "dangerLevel": "safe",
            "visibleWhen": {"field": "gelesen", "values": [False]},
            "localRowPatch": {"identityField": "id", "field": "gelesen", "value": True},
        }],
        purpose="Offene Hinweise und Warnungen sichten.",
        prompts=["Welche Warnungen sind ungelesen?", "Was ist heute eingegangen?"],
        no_workflow="Posteingang ohne eigenen Ablauf.",
    )


def build_qualitaet_labor_liste() -> dict[str, Any]:
    return _liste(
        screen_id="qualitaet/labor-liste", domain="qualitaet", title="Laborauftraege",
        subtitle="Laborauftraege zu Chargen und Analysen", endpoint="/api/v1/qualitaet/labor-auftraege",
        row_route="/qualitaet/labor-auftrag/{id}", bundle="qualitaet",
        columns=[
            {"key": "id", "label": "Auftrag", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "chargenId", "label": "Charge", "filterable": True, "priority": "primary"},
            {"key": "labor", "label": "Labor", "filterable": True, "priority": "secondary"},
            {"key": "analysen", "label": "Analysen", "numeric": True, "priority": "secondary"},
            {"key": "auftragsdatum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Laborauftrag anlegen", "/qualitaet/labor-auftrag"), _EXPORT],
        row_actions=[],
        purpose="Laborauftraege und Befunde nachverfolgen.",
        prompts=["Welche Laborauftraege sind offen?", "Welche Charge wartet auf Befund?"],
        no_workflow="Der Stand steht am Laborauftrag; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_crm_kontakte_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/kontakte-liste", domain="crm", title="Kontakte",
        subtitle="Kontakte zu Kunden, Lieferanten und Landwirten", endpoint="/api/v1/crm/contacts",
        row_route="/crm/kontakt/{id}", bundle="crm",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "company", "label": "Unternehmen", "filterable": True, "priority": "primary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "secondary"},
            {"key": "phone", "label": "Telefon", "priority": "tertiary"},
            {"key": "type", "label": "Typ", "filterable": True, "priority": "secondary"},
        ],
        actions=[_neu("Neuer Kontakt", "/crm/kontakt/neu"), _EXPORT],
        row_actions=[],
        purpose="Kontakte finden und die Kontaktakte oeffnen.",
        prompts=["Welche Kontakte gehoeren zu diesem Kunden?", "Zeige Lieferanten-Kontakte."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_crm_betriebsprofile_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/betriebsprofile-liste", domain="crm", title="Betriebsprofile",
        subtitle="Landwirtschaftliche Betriebe mit Flaeche und Zertifizierung",
        endpoint="/api/v1/crm/betriebsprofile", row_route="/crm/betriebsprofile/{id}", bundle="crm",
        columns=[
            {"key": "farmName", "label": "Betrieb", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "owner", "label": "Inhaber", "filterable": True, "priority": "primary"},
            {"key": "totalArea", "label": "Flaeche (ha)", "numeric": True, "sortable": True, "priority": "secondary"},
            {"key": "createdAt", "label": "Angelegt", "renderKind": "date", "sortable": True, "priority": "tertiary"},
        ],
        actions=[_neu("Neues Betriebsprofil", "/crm/betriebsprofile/neu"), _EXPORT],
        row_actions=[],
        purpose="Betriebsprofile fuer Agrarberatung und CRM finden.",
        prompts=["Welche Betriebe haben mehr als 200 ha?", "Zeige Betriebe mit Bio-Zertifikat."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )






def build_service_anfragen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="service/anfragen-liste", domain="service", title="Serviceanfragen",
        subtitle="Tickets mit Kunde, Prioritaet und Bearbeitungsstand", endpoint="/api/v1/service/anfragen",
        row_route="/service/anfrage/{id}", bundle="service",
        columns=[
            {"key": "nummer", "label": "Ticket-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kunde", "label": "Kunde", "filterable": True, "priority": "primary"},
            {"key": "betreff", "label": "Betreff", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "prioritaet", "label": "Prioritaet", "renderKind": "status", "filterable": True,
             "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neue Anfrage", "/service/anfrage-neu"), _EXPORT],
        row_actions=[],
        purpose="Service-Tickets nach Prioritaet und Status abarbeiten.",
        prompts=["Welche Tickets sind hoch priorisiert?", "Was ist heute neu eingegangen?"],
        no_workflow="Der Stand steht an der Anfrage; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_compliance_enni_meldungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/enni-meldungen-liste", domain="compliance", title="ENNI-Meldungen",
        subtitle="Duenge-Meldungen mit VVVO und Naehrstoffen",         endpoint="/api/v1/compliance/enni-meldungen",
        row_route=None, bundle="compliance",
        columns=[
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "betrieb", "label": "Betrieb", "filterable": True, "priority": "primary"},
            {"key": "vvvo", "label": "VVVO", "filterable": True, "priority": "secondary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neue Meldung", "/compliance/enni-neu"), _EXPORT],
        row_actions=[],
        purpose="ENNI-Meldungen und offene Entwuerfe verfolgen.",
        prompts=["Welche Meldungen sind noch Entwurf?", "Welche VVVO-Meldungen sind faellig?"],
        no_workflow="Der Status steht an der Meldung; die Liste fuehrt keinen eigenen Ablauf.",
    )


def build_qualitaet_reklamationen_liste() -> dict[str, Any]:
    definition = _liste(
        screen_id="qualitaet/reklamationen-liste", domain="qualitaet", title="Reklamationen",
        subtitle="Beanstandungen mit Lieferant, Artikel und Bearbeitungsstand", endpoint="/api/v1/qualitaet/reklamationen",
        row_route="/qualitaet/reklamation/{id}", bundle="qualitaet",
        columns=[
            {"key": "nummer", "label": "Reklamation-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kunde", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "secondary"},
            {"key": "grund", "label": "Grund", "filterable": True, "priority": "secondary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "prioritaet", "label": "Prioritaet", "renderKind": "status", "filterable": True,
             "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neue Reklamation", "/qualitaet/reklamation/neu"), _EXPORT],
        row_actions=[],
        purpose="Reklamationen nach Prioritaet und Bearbeitungsstand steuern.",
        prompts=["Welche Reklamationen sind offen?", "Welche Faelle sind hoch priorisiert?"],
        no_workflow="Die Liste verwaltet keinen eigenen Ablauf; uebergebener Prozesskontext bleibt erhalten.",
    )

    definition["listExperience"] = {
        "workflowResume": {"resumeNodeId": "complaint", "businessStatus": "reklamation_in_bearbeitung",
                           "actionLabelPrefix": "Reklamation fortsetzen: ", "createScreen": "complaint-create",
                           "detailScreen": "complaint-detail"},
        "searchFields": ["nummer", "kunde", "grund", "artikel"],
        "aggregates": [
            {"key": "total", "label": "Reklamationen Gesamt", "conditions": []},
            {"key": "neu", "label": "Neu", "conditions": [{"field": "status", "op": "eq", "value": "neu"}]},
            {"key": "inBearbeitung", "label": "In Bearbeitung", "conditions": [{"field": "status", "op": "eq", "value": "in-bearbeitung"}]},
            {"key": "geloest", "label": "Gelöst", "conditions": [{"field": "status", "op": "eq", "value": "geloest"}]},
            {"key": "unbekanntePrioritaet", "label": "Ohne Prioritätsangabe", "conditions": [{"field": "prioritaet", "op": "eq", "value": ""}]},
            {"key": "hochprio", "label": "Hohe Priorität offen", "conditions": [
                {"field": "prioritaet", "op": "eq", "value": "hoch"},
                {"field": "status", "op": "neq", "value": "geloest"},
                {"field": "status", "op": "neq", "value": "abgelehnt"}]},
        ],
        "export": {"filenamePrefix": "Reklamationen_", "delimiter": ";", "columns": [
            {"key": "nummer", "label": "Nummer"}, {"key": "kunde", "label": "Lieferant"},
            {"key": "artikel", "label": "Artikel"}, {"key": "grund", "label": "Grund"},
            {"key": "datum", "label": "Datum"}, {"key": "prioritaet", "label": "Prioritaet"},
            {"key": "status", "label": "Status"}]},
        "notice": {"aggregate": "neu", "text": "{neu} neue Reklamation(en)"},
        "insightLines": [
            {"label": "Stand", "variants": [{"when": {"aggregate": "neu", "op": "gt", "value": 0}, "text": "{neu} neue Reklamation(en)"}, {"when": {"aggregate": "inBearbeitung", "op": "gt", "value": 0}, "text": "Bearbeitung läuft"}, {"text": "Kein Fall mit Status Neu oder In Bearbeitung"}]},
            {"label": "Rückstand", "variants": [{"when": {"aggregate": "neu", "op": "gt", "value": 0}, "text": "{neu} unbearbeitete Reklamation(en)"}, {"text": "Keine als neu markierten Fälle"}]},
            {"label": "Risikobild", "variants": [{"when": {"aggregate": "hochprio", "op": "gt", "value": 0}, "text": "{hochprio} mit hoher Priorität – SLA beachten"}, {"when": {"aggregate": "unbekanntePrioritaet", "op": "gt", "value": 0}, "text": "{unbekanntePrioritaet} ohne Prioritätsangabe"}, {"text": "Kein erhöhtes Prioritätsrisiko erfasst"}]},
            {"label": "Nächste Sammelaktion", "variants": [{"when": {"aggregate": "neu", "op": "gt", "value": 0}, "text": "Neue Reklamationen sichten und zuweisen"}, {"when": {"aggregate": "inBearbeitung", "op": "gt", "value": 0}, "text": "Laufende Fälle prüfen"}, {"text": "Fallstände bei Bedarf prüfen"}]},
            {"label": "Datenbasis", "variants": [{"text": "Auswertung der bis zu 200 zuletzt erfassten Fälle."}]},
        ],
    }
    return definition


def build_crm_leads_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/leads-liste", domain="crm", title="Leads", subtitle="Vertriebs-Leads und Qualifizierung",
        # Detail und Anlage laufen ueber crm/lead (pages/crm/lead-detail): /crm/lead/{id}, /crm/leads/new.
        endpoint="/api/v1/crm/leads", row_route="/crm/lead/{id}", bundle="crm",
        columns=[
            {"key": "company_name", "label": "Firma", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "contact_person", "label": "Ansprechpartner", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "priority", "label": "Prioritaet", "filterable": True, "priority": "secondary"},
            {"key": "estimated_value", "label": "Potenzial", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "source", "label": "Quelle", "filterable": True, "priority": "secondary"},
            {"key": "phone", "label": "Telefon", "priority": "secondary"},
            {"key": "email", "label": "E-Mail", "priority": "secondary"},
            {"key": "created_at", "label": "Angelegt", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_neu("Neu", "/crm/leads/new"), _EXPORT],
        row_actions=[],
        purpose="Leads: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Leads?", "Zeige aktuelle Leads."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_crm_aktivitaeten_liste() -> dict[str, Any]:
    columns=[
        {"key":"type","label":"Typ","filterable":True,"priority":"primary"},
        {"key":"title","label":"Betreff","sortable":True,"filterable":True,"priority":"primary"},
        {"key":"customer","label":"Kunde","sortable":True,"filterable":True,"priority":"primary"},
        {"key":"contact_person","label":"Ansprechpartner","filterable":True,"priority":"secondary"},
        {"key":"date","label":"Termin","renderKind":"date","sortable":True,"priority":"primary"},
        {"key":"status","label":"Status","renderKind":"status","filterable":True,"priority":"primary"},
        {"key":"assigned_to","label":"Zustaendig","filterable":True,"priority":"secondary"},
        {"key":"overdue","label":"Ueberfaellig","renderKind":"boolean","priority":"secondary"},
    ]
    definition=_liste(screen_id="crm/aktivitaeten-liste",domain="crm",title="Aktivitaeten",
        subtitle="Kontakte, Termine und naechste Schritte",endpoint="/api/v1/crm/activities",
        row_route="/crm/aktivitaet/{id}",bundle="crm",columns=columns,
        actions=[_neu("Neue Aktivitaet","/crm/aktivitaet/neu"),_EXPORT],row_actions=[],
        purpose="Aktivitaeten vollstaendig suchen, filtern, auswerten und versioniert bearbeiten.",
        prompts=["Welche offenen Aktivitaeten?","Zeige meine Termine dieser Woche."],
        no_workflow="Aktivitaeten sind keine Buchungsbelege; Folgeaufgaben werden dokumentiert.")
    def preset(key,label,field,kind,options,**extra):
        return {"key":key,"label":label,"field":field,"kind":kind,
                "options":[{"value":value,"label":text} for value,text in options],**extra}
    definition["listExperience"]={"searchFields":["title","customer","contact_person","assigned_to"],
        "presets":[
            preset("type","Typ","type","choice",[("all","Alle Typen"),("call","Anruf"),("meeting","Besprechung"),("visit","Besuch"),("email","E-Mail"),("task","Aufgabe"),("note","Notiz")]),
            preset("status","Status","status","choice",[("all","Alle Status"),("planned","Geplant"),("completed","Erledigt"),("cancelled","Abgesagt")]),
            preset("owner","Zustaendigkeit","assigned_to","actor",[("all","Alle Aktivitaeten"),("mine","Meine Aktivitaeten")]),
            preset("when","Zeitraum","date","date",[("all","Alle Termine"),("today","Heute"),("week","Diese Woche"),("overdue","Ueberfaellig")],
                   completionField="status",completionValues=["completed","cancelled"]),
        ],
        "aggregates":[{"key":"total","label":"Aktivitaeten Gesamt","conditions":[]},
            {"key":"planned","label":"Geplant","conditions":[{"field":"status","op":"eq","value":"planned"}]},
            {"key":"completed","label":"Erledigt","conditions":[{"field":"status","op":"eq","value":"completed"}]},
            {"key":"overdue","label":"Ueberfaellig","conditions":[{"field":"overdue","op":"eq","value":"true"}]}],
        "export":{"filenamePrefix":"aktivitaeten-","delimiter":";","columns":[{"key":c["key"],"label":c["label"]} for c in columns]},
    }
    return definition


def build_fibu_buchungsjournal_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/buchungsjournal-liste", domain="finance", title="Buchungsjournal", subtitle="Journalbuchungen und Belegnummern",
        endpoint="/api/v1/journal-entries/", row_route="/fibu/buchungsjournal/{id}", bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Buchungsjournal: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Buchungsjournal?", "Zeige aktuelle Buchungsjournal."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fibu_offene_posten_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/offene-posten-liste", domain="finance", title="Offene Posten", subtitle="Forderungen und Verbindlichkeiten offen",
        endpoint="/api/v1/finance/open-items", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Offene Posten: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Offene Posten?", "Zeige aktuelle Offene Posten."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fibu_zahlungslaeufe_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/zahlungslaeufe-liste", domain="finance", title="Zahlungslaeufe", subtitle="SEPA-Laeufe und Freigaben",
        endpoint="/api/v1/finance/payment-runs", row_route="/fibu/zahlungslaeufe/{id}", bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zahlungslaeufe: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Zahlungslaeufe?", "Zeige aktuelle Zahlungslaeufe."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fibu_kostenstellen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/kostenstellen-liste", domain="finance", title="Kostenstellen", subtitle="Kostenstellen und Zuordnungen",
        endpoint="/api/v1/kostenrechnung/kostenstellen", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kostenstellen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Kostenstellen?", "Zeige aktuelle Kostenstellen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fibu_zahlungseingaenge_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/zahlungseingaenge-liste", domain="finance", title="Zahlungseingaenge", subtitle="Bankkonten und Eingaenge",
        endpoint="/api/v1/finance/bank-accounts", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zahlungseingaenge: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Zahlungseingaenge?", "Zeige aktuelle Zahlungseingaenge."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fibu_kontenplan_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/kontenplan-liste", domain="finance", title="Kontenplan", subtitle="Sachkonten und Kontenklassen",
        endpoint="/api/v1/finance/chart-of-accounts/", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kontenplan: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Kontenplan?", "Zeige aktuelle Kontenplan."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_genossenschaft_mitglieder_liste() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/mitglieder-liste", domain="genossenschaft", title="Mitglieder", subtitle="Genossenschaftsmitglieder und Anteile",
        endpoint="/api/v1/genossenschaft/mitglieder", row_route="/genossenschaft/mitglieder/{id}", bundle="genossenschaft",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Mitglieder: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Mitglieder?", "Zeige aktuelle Mitglieder."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_kontrakte_kontraktklassen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="kontrakte/kontraktklassen-liste", domain="agrar", title="Kontraktklassen", subtitle="Klassen fuer Kontraktarten",
        endpoint="/api/v1/kontrakt-klassen", row_route=None, bundle="agrar",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kontraktklassen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Kontraktklassen?", "Zeige aktuelle Kontraktklassen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


def build_lager_umlagerung() -> dict[str, Any]:
    endpoint = "/api/v1/warehouses/transfers/"
    lager = {"endpoint": "/api/v1/inventory/warehouses/", "valueKey": "id", "labelKey": "name"}
    return _liste(
        screen_id="lager/umlagerung", domain="lager", title="Umlagerungen", subtitle="Entwürfe und gebuchte Umlagerungen",
        endpoint=endpoint, row_route=None, bundle="lager", table_profile="inventory",
        columns=[
            {"key": "transfer_number", "label": "Umlagerungsnummer", "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "priority": "primary"},
            {"key": "from_warehouse_name", "label": "Quelllager", "priority": "secondary"},
            {"key": "to_warehouse_name", "label": "Ziellager", "priority": "secondary"},
            {"key": "notes", "label": "Notiz", "priority": "tertiary"},
        ],
        actions=[{
            "key": "anlegen", "label": "Umlagerung anlegen", "kind": "primary", "dangerLevel": "safe",
            "permission": "lager.umlagerung.anlegen", "commandEndpoint": endpoint, "method": "POST",
            "forbiddenForAgents": True,
            "inputFields": [
                {"key": "transfer_number", "label": "Umlagerungsnummer", "type": "text", "required": True},
                {"key": "from_warehouse_id", "label": "Quelllager", "type": "select", "required": True, "optionsSource": lager},
                {"key": "to_warehouse_id", "label": "Ziellager", "type": "select", "required": True, "optionsSource": lager},
                {"key": "notes", "label": "Notiz", "type": "textarea"},
                {"key": "lines", "label": "Positionen", "type": "table", "required": True,
                 "tableEditing": {"allowAdd": True, "allowDelete": True}, "rowFields": [
                    {"key": "article_id", "label": "Artikel", "type": "lookup", "required": True,
                     "lookupEndpoint": "/api/v1/articles/lookup"},
                    {"key": "quantity", "label": "Menge in Lagereinheit", "type": "number", "required": True},
                    {"key": "batch_number", "label": "Charge", "type": "text"},
                 ]},
            ],
        }, _EXPORT],
        row_actions=[{
            "key": "positionen", "label": "Positionen anzeigen", "dangerLevel": "safe", "localEffect": "view",
            "readView": {"endpoint": endpoint + "{entity_id}/lines", "columns": [
                {"key": "article_number", "label": "Artikel"},
                {"key": "article_name", "label": "Bezeichnung"},
                {"key": "quantity", "label": "Menge in Lagereinheit", "renderKind": "quantity"},
                {"key": "batch_number", "label": "Charge"},
            ]},
        }, {
            "key": "buchen", "label": "Umlagerung buchen", "dangerLevel": "moderate",
            "permission": "lager.umlagerung.buchen", "commandEndpoint": endpoint + "{entity_id}/post",
            "method": "POST", "requiresConfirmation": True, "forbiddenForAgents": True,
            "visibleWhen": {"field": "status", "values": ["draft"]},
        }],
        purpose="Umlagerungen mit Quelllager, Ziellager und Positionen anlegen und buchen.",
        prompts=["Welche Umlagerungen sind noch offen?", "Zeige die Umlagerung {entity_id}."],
        no_workflow="Der Transfer führt den Status am Beleg.",
    )


def build_lager_lagerbewegungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="lager/lagerbewegungen-liste", domain="lager", title="Lagerbewegungen", subtitle="Zugaenge, Abgaenge und Umbuchungen",
        # LG-02 (25.12.2026): vorher Platzhalterspalten id/name/status/datum und ein Zeilenweg ohne Seite.
        endpoint="/api/v1/inventory/stock-movements/", row_route="/lager/stock-movement/{id}", bundle="lager",
        columns=[
            {"key": "movement_date", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "movement_number", "label": "Bewegung", "filterable": True, "priority": "secondary"},
            {"key": "richtung", "label": "Richtung", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "movement_type", "label": "Bewegungsart", "filterable": True, "priority": "secondary"},
            {"key": "article_number", "label": "Artikel-Nr.", "filterable": True, "priority": "primary"},
            {"key": "article_name", "label": "Artikel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "warehouse_name", "label": "Lager", "filterable": True, "priority": "primary"},
            {"key": "quantity", "label": "Menge", "numeric": True, "renderKind": "quantity", "sortable": True,
             "priority": "primary"},
            {"key": "unit", "label": "Einheit", "priority": "secondary"},
            {"key": "charge", "label": "Charge", "filterable": True, "priority": "secondary"},
            {"key": "reference_number", "label": "Beleg", "filterable": True, "priority": "primary"},
            {"key": "booking_user", "label": "Gebucht von", "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Bewegungsbuch: Zugaenge, Abgaenge und Umbuchungen je Artikel und Lager mit Charge und Beleg; "
                "Zeile oeffnet die Bewegung.",
        prompts=["Welche offenen Lagerbewegungen?", "Zeige aktuelle Lagerbewegungen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_lager_inventur_liste() -> dict[str, Any]:
    """LG-07: Inventur anlegen, zaehlen (Soll vom Buchbestand), Positionen pruefen und Differenzen verbuchen."""
    endpoint = "/api/v1/inventory/counts/"
    offen = {"field": "status", "values": ["open", "draft", "in_progress"]}
    return _liste(
        screen_id="lager/inventur-liste", domain="lager", title="Inventur", subtitle="Zaehlbelege und Differenzen",
        endpoint=endpoint, row_route=None, bundle="lager",
        columns=[
            {"key": "id", "label": "Inventur", "filterable": True, "priority": "secondary"},
            {"key": "warehouse_id", "label": "Lager", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "total_items", "label": "Positionen", "renderKind": "number", "sortable": True, "priority": "secondary"},
            {"key": "discrepancies_found", "label": "Verbuchte Differenzen", "renderKind": "number", "priority": "secondary"},
            {"key": "notes", "label": "Notiz", "priority": "tertiary"},
        ],
        actions=[{
            "key": "anlegen", "label": "Inventur anlegen", "kind": "primary", "dangerLevel": "safe",
            "permission": "lager.inventur.anlegen", "commandEndpoint": endpoint, "method": "POST",
            "forbiddenForAgents": True,
            "inputFields": [
                {"key": "warehouse_id", "label": "Lager", "type": "select", "required": True,
                 "optionsSource": {"endpoint": "/api/v1/inventory/warehouses/", "valueKey": "id", "labelKey": "name"}},
                {"key": "notes", "label": "Notiz", "type": "textarea"},
            ],
        }, _EXPORT],
        row_actions=[{
            "key": "zaehlen", "label": "Zaehlung erfassen", "dangerLevel": "safe",
            "permission": "lager.inventur.zaehlen", "commandEndpoint": endpoint + "{entity_id}/zaehlen",
            "method": "POST", "forbiddenForAgents": True, "visibleWhen": offen,
            "inputFields": [
                {"key": "article_id", "label": "Artikel", "type": "lookup", "required": True,
                 "lookupEndpoint": "/api/v1/articles/lookup"},
                {"key": "counted_qty", "label": "Gezaehlte Menge in Lagereinheit", "type": "number", "required": True},
                {"key": "batch_number", "label": "Charge", "type": "text"},
                {"key": "bin_location_id", "label": "Lagerfach", "type": "text"},
            ],
        }, {
            "key": "positionen", "label": "Positionen anzeigen", "dangerLevel": "safe", "localEffect": "view",
            "readView": {"endpoint": endpoint + "{entity_id}/lines", "columns": [
                {"key": "article_id", "label": "Artikel-ID"},
                {"key": "batch_number", "label": "Charge"},
                {"key": "expected_qty", "label": "Soll", "renderKind": "quantity"},
                {"key": "counted_qty", "label": "Gezählt", "renderKind": "quantity"},
                {"key": "difference", "label": "Differenz", "renderKind": "quantity"},
                {"key": "unit", "label": "Lagereinheit"},
            ]},
        }, {
            "key": "verbuchen", "label": "Differenzen verbuchen", "dangerLevel": "moderate",
            "permission": "lager.inventur.verbuchen", "commandEndpoint": endpoint + "{entity_id}/post",
            "method": "POST", "requiresConfirmation": True, "forbiddenForAgents": True, "visibleWhen": offen,
        }],
        purpose="Inventur: Zaehlbeleg je Lager anlegen, Artikel mit Charge und Lagerfach zaehlen (Soll und Differenz "
                "rechnet der Server aus dem Buchbestand), Positionen pruefen und die Differenzen bewertet verbuchen.",
        prompts=["Welche offenen Inventur?", "Zeige aktuelle Inventur."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_lager_partiestamm_liste() -> dict[str, Any]:
    return _liste(
        screen_id="lager/partiestamm-liste", domain="lager", title="Partiestamm", subtitle="Partien und Chargenstamm",
        endpoint="/api/v1/lager/partien", row_route="/lager/partiestamm/{id}", bundle="lager",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Partiestamm: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Partiestamm?", "Zeige aktuelle Partiestamm."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_lager_silo_uebersicht_liste() -> dict[str, Any]:
    return _liste(
        screen_id="lager/silo-uebersicht-liste", domain="lager", title="Silo-Uebersicht", subtitle="Silozellen und Fuellstaende",
        endpoint="/api/v1/lager/wms/agri/silo-cells", row_route=None, bundle="lager",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Silo-Uebersicht: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Silo-Uebersicht?", "Zeige aktuelle Silo-Uebersicht."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_qualitaet_ausnahmen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="qualitaet/ausnahmen-liste", domain="qualitaet", title="Betriebsausnahmen", subtitle="Prozess- und Systemausnahmen",
        endpoint="/api/v1/operations/exceptions", row_route=None, bundle="qualitaet",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Betriebsausnahmen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Betriebsausnahmen?", "Zeige aktuelle Betriebsausnahmen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_transporte_fahrer_liste() -> dict[str, Any]:
    return _liste(
        screen_id="transporte/fahrer-liste", domain="logistik", title="Fahrer", subtitle="Fahrerstamm fuer Transporte",
        endpoint="/api/v1/transporte/fahrer", row_route="/transporte/fahrer/{id}", bundle="logistik",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Fahrer: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Fahrer?", "Zeige aktuelle Fahrer."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


def build_einkauf_frachtauftraege_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/frachtauftraege-liste", domain="einkauf", title="Frachtauftraege", subtitle="Fracht zu Einkaufslieferscheinen",
        # LO-05 (25.12.2026): vorher nur Export - Anlegen und Aendern waren im Browser nicht moeglich. Spalten kommen
        # aus der Antwortzeile (config/listen_spalten_aus_antwort.json).
        endpoint="/api/v1/einkauf/frachtauftraege", row_route=None, bundle="einkauf",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Frachtauftrag anlegen", "kind": "primary", "dangerLevel": "safe",
             "zone": "header", "permission": "einkauf.frachtauftrag.create",
             "commandEndpoint": "/api/v1/einkauf/frachtauftraege", "method": "POST",
             "inputFields": [{"key": "frachtauftrag_nr", "label": "Frachtauftrag-Nr.", "type": "text", "required": True},
                             *[
                 {"key": "belegnummer", "label": "Lieferschein / Beleg", "type": "text"},
                 {"key": "niederlassung", "label": "Niederlassung", "type": "text"},
                 {"key": "spediteur_nr", "label": "Spediteur-Nr.", "type": "text"},
                 {"key": "spediteur_name", "label": "Spediteur", "type": "text"},
                 {"key": "email", "label": "E-Mail Spediteur", "type": "email"},
                 {"key": "telefon", "label": "Telefon Spediteur", "type": "text"},
                 {"key": "kunde_name", "label": "Kunde / Empfaenger", "type": "text"},
                 {"key": "lade_datum", "label": "Ladedatum", "type": "date"},
                 {"key": "liefertermin", "label": "Liefertermin", "type": "date"}]]},
            {"key": "aus_lieferschein", "label": "Aus Lieferschein", "kind": "secondary", "dangerLevel": "safe",
             "zone": "header", "permission": "einkauf.frachtauftrag.create",
             "commandEndpoint": "/api/v1/einkauf/frachtauftraege/aus-lieferschein", "method": "POST",
             "inputFields": [
                 {"key": "lieferschein_nr", "label": "Einkaufslieferschein", "type": "text", "required": True},
                 {"key": "spediteur_nr", "label": "Spediteur-Nr.", "type": "text"},
                 {"key": "spediteur_name", "label": "Spediteur", "type": "text"},
                 {"key": "email", "label": "E-Mail Spediteur", "type": "email"},
                 {"key": "fracht_preis", "label": "Frachtpreis EUR", "type": "number", "min": 0}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "aendern", "label": "Ändern", "dangerLevel": "safe", "permission": "einkauf.frachtauftrag.update",
             "commandEndpoint": "/api/v1/einkauf/frachtauftraege/{entity_id}", "method": "PATCH",
             "inputFields": [
                 {"key": "belegnummer", "label": "Lieferschein / Beleg", "type": "text"},
                 {"key": "niederlassung", "label": "Niederlassung", "type": "text"},
                 {"key": "spediteur_nr", "label": "Spediteur-Nr.", "type": "text"},
                 {"key": "spediteur_name", "label": "Spediteur", "type": "text"},
                 {"key": "email", "label": "E-Mail Spediteur", "type": "email"},
                 {"key": "telefon", "label": "Telefon Spediteur", "type": "text"},
                 {"key": "kunde_name", "label": "Kunde / Empfaenger", "type": "text"},
                 {"key": "lade_datum", "label": "Ladedatum", "type": "date"},
                 {"key": "liefertermin", "label": "Liefertermin", "type": "date"}]},
            {"key": "fracht_ermitteln", "label": "Fracht ermitteln", "dangerLevel": "safe",
             "permission": "einkauf.frachtauftrag.update",
             "commandEndpoint": "/api/v1/einkauf/frachtauftraege/{entity_id}/fracht-ermitteln", "method": "POST",
             "inputFields": [
                 {"key": "plz_von", "label": "PLZ Beladestelle", "type": "text", "required": True},
                 {"key": "plz_nach", "label": "PLZ Entladestelle", "type": "text", "required": True},
                 {"key": "entfernung_km", "label": "Entfernung km", "type": "number", "min": 0}]},
        ],
        purpose="Frachtauftraege an Spediteure anlegen und pflegen (Beleg, Spediteur, Lade- und Liefertermin).",
        prompts=["Welche offenen Frachtauftraege?", "Zeige aktuelle Frachtauftraege."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_compliance_intrastat_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/intrastat-liste", domain="compliance", title="Intrastat", subtitle="Intrastat-Meldungen",
        endpoint="/api/v1/intrastat/meldungen", row_route=None, bundle="compliance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Intrastat: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Intrastat?", "Zeige aktuelle Intrastat."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_compliance_gelangensbestaetigung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/gelangensbestaetigung-liste", domain="compliance", title="Gelangensbestaetigungen", subtitle="Gelangensnachweise fuer innergemeinschaftliche Lieferungen",
        endpoint="/api/v1/gelangensbestaetigung", row_route=None, bundle="compliance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Gelangensbestaetigungen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Gelangensbestaetigungen?", "Zeige aktuelle Gelangensbestaetigungen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_compliance_lksg_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/lksg-liste", domain="compliance", title="LKSG Lieferanten", subtitle="Lieferanten-Risikobewertungen LKSG",
        endpoint="/api/v1/compliance/lksg/supplier-risk-assessments", row_route=None, bundle="compliance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="LKSG Lieferanten: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen LKSG Lieferanten?", "Zeige aktuelle LKSG Lieferanten."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_compliance_qs_checkliste_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/qs-checkliste-liste", domain="compliance", title="QS-Checkliste", subtitle="QS-Pruefpunkte und Nachweise",
        endpoint="/api/v1/compliance/qs-checkliste", row_route=None, bundle="compliance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="QS-Checkliste: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen QS-Checkliste?", "Zeige aktuelle QS-Checkliste."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_admin_audit_log_liste() -> dict[str, Any]:
    return _liste(
        screen_id="admin/audit-log-liste", domain="admin", title="Audit-Log", subtitle="System-Aktivitaeten und Aenderungen",
        endpoint="/api/v1/admin/audit-log", row_route=None, bundle="admin",
        columns=[
            {"key": "zeitstempel", "label": "Zeitstempel", "sortable": True, "priority": "primary"},
            {"key": "benutzer", "label": "Benutzer", "filterable": True, "priority": "primary"},
            {"key": "aktion", "label": "Aktion", "filterable": True, "priority": "secondary"},
            {"key": "objekt", "label": "Objekt", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Audit-Ereignisse nachvollziehen und exportieren.",
        prompts=["Welche Aenderungen gab es heute?", "Wer hat den Datensatz geaendert?"],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_admin_webhooks_liste() -> dict[str, Any]:
    from app.core.screen_definitions_admin_workbench import build_webhooks_workbench
    return build_webhooks_workbench()

def build_finance_audit_trail_liste() -> dict[str, Any]:
    return _liste(
        screen_id="finance/audit-trail-liste", domain="finance", title="Audit-Trail", subtitle="Pruefpfad fuer Finanzbelege",
        endpoint="/api/v1/audit/logs", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Audit-Trail: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Audit-Trail?", "Zeige aktuelle Audit-Trail."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


def build_finance_payment_matching_liste() -> dict[str, Any]:
    return _liste(
        screen_id="finance/payment-matching-liste", domain="finance", title="Zahlungsabgleich", subtitle="Unzugeordnete Zahlungen",
        endpoint="/api/v1/finance/payments/unmatched", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zahlungsabgleich: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Zahlungsabgleich?", "Zeige aktuelle Zahlungsabgleich."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_finance_periods_liste() -> dict[str, Any]:
    return _liste(
        screen_id="finance/periods-liste", domain="finance", title="Buchungsperioden", subtitle="Offene und geschlossene Perioden",
        endpoint="/api/v1/finance/periods/", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Buchungsperioden: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Buchungsperioden?", "Zeige aktuelle Buchungsperioden."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_finance_skonto_optimizer_liste() -> dict[str, Any]:
    return _liste(
        screen_id="finance/skonto-optimizer-liste", domain="finance", title="Skonto-Optimierung", subtitle="Skontofaehige offene Posten",
        endpoint="/api/v1/finance/open-items", row_route=None, bundle="finance",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Skonto-Optimierung: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Skonto-Optimierung?", "Zeige aktuelle Skonto-Optimierung."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_agrar_saatzucht_partien_liste() -> dict[str, Any]:
    """Saatgutpartien von der Anlage bis zur Anerkennung (S1b); die Anerkennung bleibt, wie sie erteilt wurde."""
    kategorien = [{"value": k, "label": k} for k in ("BS", "VS", "Z1", "Z2", "Z3", "ZA", "Z", "ST", "HS", "BH")]
    status = [{"value": k, "label": k.capitalize()} for k in ("ANBAU", "ERNTE", "AUFBEREITUNG", "ABGELEHNT",
                                                              "VERKAUFT", "GESPERRT")]
    prozent = {"type": "number", "min": 0, "max": 100}
    return _liste(
        screen_id="agrar/saatzucht-partien-liste", domain="agrar", title="Saatgutpartien",
        subtitle="Vermehrung, Aufbereitung und Anerkennung", endpoint="/api/v1/saatzucht/partien", row_route=None,
        bundle="agrar",
        columns=[
            {"key": "partie_nr", "label": "Partie", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "sorte_bezeichnung", "label": "Sorte", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "art_code", "label": "Art", "filterable": True, "priority": "secondary"},
            {"key": "z_stufe", "label": "Kategorie", "filterable": True, "priority": "primary"},
            {"key": "vermehrungsbetrieb", "label": "Vermehrer", "filterable": True, "priority": "secondary"},
            {"key": "saatgutmenge_kg", "label": "Menge kg", "renderKind": "number", "priority": "secondary"},
            {"key": "keimfaehigkeit_prozent", "label": "Keimf. %", "renderKind": "number", "priority": "tertiary"},
            {"key": "anerkennungsnr", "label": "Anerkennungs-Nr.", "filterable": True, "priority": "primary"},
            {"key": "anerkennungsdatum", "label": "Anerkannt am", "renderKind": "date", "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Partie anlegen", "kind": "primary", "dangerLevel": "moderate",
             "zone": "header", "permission": "agrar.saatgut_partie.anlegen",
             "commandEndpoint": "/api/v1/saatzucht/partien", "method": "POST", "inputFields": [
                 {"key": "sorte_bezeichnung", "label": "Sorte", "type": "text", "required": True},
                 {"key": "art_code", "label": "Art", "type": "text", "required": True},
                 {"key": "z_stufe", "label": "Kategorie", "type": "select", "required": True, "options": kategorien},
                 {"key": "vermehrungsbetrieb", "label": "Vermehrungsbetrieb", "type": "text", "required": True},
                 {"key": "anbauflaeche_ha", "label": "Anbauflaeche ha", "type": "number", "required": True, "min": 0},
                 {"key": "saatgutmenge_kg", "label": "Saatgutmenge kg", "type": "number", "required": True, "min": 0},
                 {"key": "partie_nr", "label": "Partie-Nr. (leer = fortlaufend)", "type": "text"}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "werte", "label": "Status und Laborwerte", "dangerLevel": "moderate",
             "permission": "agrar.saatgut_partie.aendern",
             "commandEndpoint": "/api/v1/saatzucht/partien/{entity_id}", "method": "PATCH", "inputFields": [
                 {"key": "status", "label": "Status", "type": "select", "options": status},
                 {"key": "keimfaehigkeit_prozent", "label": "Keimfaehigkeit %", **prozent},
                 {"key": "sortenreinheit_prozent", "label": "Sortenreinheit %", **prozent},
                 {"key": "tkg_gramm", "label": "TKG g", "type": "number", "min": 0},
                 {"key": "saatgutmenge_kg", "label": "Saatgutmenge kg", "type": "number", "min": 0}],
             "visibleWhen": {"field": "status", "values": ["ANBAU", "ERNTE", "AUFBEREITUNG", "ANERKANNT"]}},
            {"key": "anerkennen", "label": "Anerkennung festhalten", "dangerLevel": "moderate",
             "permission": "agrar.saatgut_partie.anerkennen", "requiresConfirmation": True,
             "commandEndpoint": "/api/v1/saatzucht/partien/{entity_id}/anerkennung", "method": "POST",
             "inputFields": [
                 {"key": "anerkennungsnr", "label": "Anerkennungsnummer", "type": "text", "required": True},
                 {"key": "anerkennungsdatum", "label": "Anerkannt am", "type": "date"}],
             "visibleWhen": {"field": "status", "values": ["ANBAU", "ERNTE", "AUFBEREITUNG"]}},
        ],
        purpose="Saatgutpartien anlegen, Laborwerte und Status pflegen und die erteilte Anerkennung festhalten; "
                "die Anerkennungsnummer fuehrt die Aufzeichnung nach SaatAufzV.",
        prompts=["Welche Partien warten auf die Anerkennung?", "Welche Partien sind gesperrt?"],
        no_workflow="Der Status steht an der Partie; Anerkennung einmalig ueber die Zeilenaktion.",
    )

def build_agrar_vermehrungsvertraege_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/vermehrungsvertraege-liste", domain="agrar", title="Vermehrungsvertraege", subtitle="Saatzucht-Vermehrungsvertraege",
        endpoint="/api/v1/saatzucht/vermehrungsvertraege", row_route=None, bundle="agrar",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Vermehrungsvertraege: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Vermehrungsvertraege?", "Zeige aktuelle Vermehrungsvertraege."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_agrar_feldbuch_massnahmen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/feldbuch-massnahmen-liste", domain="agrar", title="Feldbuch-Massnahmen", subtitle="Massnahmen je Schlag",
        endpoint="/api/v1/agrar/feldbuch/massnahmen", row_route=None, bundle="agrar",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Feldbuch-Massnahmen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Feldbuch-Massnahmen?", "Zeige aktuelle Feldbuch-Massnahmen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_agrar_feldbuch_schlagkartei_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/feldbuch-schlagkartei-liste", domain="agrar", title="Schlagkartei", subtitle="Schlaege und Flaechen",
        endpoint="/api/v1/agrar/schlaege", row_route="/agrar/feldbuch/schlag/{id}", bundle="agrar",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Schlagkartei: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Schlagkartei?", "Zeige aktuelle Schlagkartei."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


def build_personal_zeiterfassung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="personal/zeiterfassung-liste", domain="personal", title="Zeiterfassung", subtitle="Erfasste Arbeitszeiten",
        endpoint="/api/v1/personal/zeiterfassung", row_route=None, bundle="personal",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zeiterfassung: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Zeiterfassung?", "Zeige aktuelle Zeiterfassung."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


def build_verladung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="verladung/liste", domain="logistik", title="Verladungen", subtitle="Verladungen und Rampen",
        # LO-07 (25.12.2026): vorher nur Export und ein Zeilenweg ohne Seite; Anlegen, Rampe, Fahrzeug und Menge waren
        # im Browser nicht bedienbar. Spalten kommen aus der Antwortzeile (config/listen_spalten_aus_antwort.json).
        endpoint="/api/v1/verladung", row_route=None, bundle="logistik",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[
            {"key": "anlegen", "label": "Verladung anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
             "permission": "logistik.verladung.create", "commandEndpoint": "/api/v1/verladung", "method": "POST",
             "inputFields": [
                 {"key": "datum", "label": "Datum", "type": "datetime", "required": True},
                 {"key": "kennzeichen", "label": "Kennzeichen", "type": "text", "required": True},
                 {"key": "fahrer", "label": "Fahrer", "type": "text"},
                 {"key": "artikel", "label": "Artikel", "type": "text", "required": True},
                 {"key": "menge", "label": "Menge", "type": "number", "required": True, "min": 0},
                 {"key": "einheit", "label": "Einheit", "type": "select", "defaultValue": "t",
                  "options": [{"value": "t", "label": "t"}, {"value": "dt", "label": "dt"}, {"value": "kg", "label": "kg"}]},
                 {"key": "ladeort", "label": "Ladeort / Rampe", "type": "text"},
                 {"key": "kunde", "label": "Kunde", "type": "text"},
                 {"key": "zielort", "label": "Zielort", "type": "text"},
                 {"key": "lieferschein_nr", "label": "Lieferschein", "type": "text"},
                 {"key": "geplanter_zeitslot", "label": "Zeitslot", "type": "datetime"},
                 {"key": "notiz", "label": "Notiz", "type": "textarea"}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "aendern", "label": "Ändern", "dangerLevel": "safe", "permission": "logistik.verladung.update",
             "commandEndpoint": "/api/v1/verladung/{entity_id}", "method": "PATCH",
             "visibleWhen": {"field": "status", "values": ["geplant", "in-verladung"]},
             "inputFields": [
                 {"key": "kennzeichen", "label": "Kennzeichen", "type": "text"},
                 {"key": "fahrer", "label": "Fahrer", "type": "text"},
                 {"key": "menge", "label": "Menge", "type": "number", "min": 0},
                 {"key": "geplanter_zeitslot", "label": "Zeitslot", "type": "datetime"},
                 {"key": "notiz", "label": "Notiz", "type": "textarea"}]},
            {"key": "beginnen", "label": "Verladung beginnen", "dangerLevel": "safe",
             "permission": "logistik.verladung.update",
             "commandEndpoint": "/api/v1/verladung/{entity_id}", "method": "PATCH",
             "visibleWhen": {"field": "status", "values": ["geplant"]},
             "inputFields": [{"key": "status", "label": "Status", "type": "text", "required": True,
                              "defaultValue": "in-verladung"}]},
            {"key": "verladen", "label": "Verladen melden", "dangerLevel": "moderate", "requiresConfirmation": True,
             "permission": "logistik.verladung.update",
             "commandEndpoint": "/api/v1/verladung/{entity_id}", "method": "PATCH",
             "visibleWhen": {"field": "status", "values": ["geplant", "in-verladung"]},
             "inputFields": [{"key": "status", "label": "Status", "type": "text", "required": True,
                              "defaultValue": "verladen"}]},
        ],
        purpose="Verladungen anlegen, Fahrzeug, Menge und Zeitslot pflegen und verladen melden (erzeugt den Frachtbrief).",
        prompts=["Welche offenen Verladungen?", "Zeige aktuelle Verladungen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_waage_hofliste_liste() -> dict[str, Any]:
    """EW-01 (25.12.2026): Arbeitsliste der Waage - offene Wiegungen, von dort die Zweitwiegung (wie L3-Hofliste)."""
    return _liste(
        screen_id="waage/hofliste", domain="agrar", title="Hofliste Waage",
        subtitle="Fahrzeuge mit Erstwiegung, Zweitwiegung offen",
        endpoint="/api/v1/waage/hofliste/offene-wiegungen", row_route=None, bundle="agrar",
        columns=[
            {"key": "erstwiegung_am", "label": "Uhrzeit", "renderKind": "datetime", "sortable": True,
             "priority": "primary"},
            {"key": "wiegeschein_nr", "label": "Wiegeschein-Nr.", "sortable": True, "filterable": True,
             "priority": "primary"},
            {"key": "kennzeichen", "label": "Kennzeichen", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "erstgewicht_kg", "label": "Erstgewicht kg", "numeric": True, "sortable": True,
             "priority": "primary"},
            {"key": "lieferant_name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "fahrer_name", "label": "Fahrer", "filterable": True, "priority": "secondary"},
            {"key": "richtung", "label": "Richtung", "filterable": True, "priority": "secondary"},
            {"key": "artikelgruppe", "label": "Artikelgruppe", "filterable": True, "priority": "secondary"},
            {"key": "kontrakt_nr", "label": "Kontrakt", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "zweitwiegung", "label": "Zweitwiegung", "dangerLevel": "moderate", "requiresConfirmation": True,
             "permission": "waage.zweitwiegung.create",
             "commandEndpoint": "/api/v1/waage/hofliste/offene-wiegungen/{entity_id}/zweitwiegung", "method": "POST",
             "inputFields": [{"key": "gewicht_kg", "label": "Gewicht Zweitwiegung (kg)", "type": "number",
                              "required": True, "min": 0}]},
        ],
        purpose="Hofliste der Waage: offene Wiegungen sehen und die Zweitwiegung buchen.",
        prompts=["Welche Fahrzeuge warten auf die Zweitwiegung?", "Seit wann steht das Fahrzeug auf dem Hof?"],
        no_workflow="Arbeitsliste: eine Zeile verschwindet mit der gebuchten Zweitwiegung (Wiegeschein geschlossen).",
    )

def build_waage_waagen_liste() -> dict[str, Any]:
    return build_scale_list("waage/waagen-liste")


def build_fuhrpark_rechnungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fuhrpark/rechnungen-liste", domain="logistik", title="Fuhrpark-Rechnungen", subtitle="Rechnungen zum Fuhrpark",
        endpoint="/api/v1/fuhrpark/rechnungen", row_route=None, bundle="logistik",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Fuhrpark-Rechnungen: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Fuhrpark-Rechnungen?", "Zeige aktuelle Fuhrpark-Rechnungen."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_fuhrpark_fahrzeuge_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fuhrpark/fahrzeuge-liste", domain="logistik", title="Fuhrpark", subtitle="Fahrzeuge und Status",
        endpoint="/api/v1/fuhrpark/fahrzeuge", row_route="/fuhrpark/fahrzeug/{id}", bundle="logistik",
        columns=[
            {"key": "id", "label": "ID", "filterable": True, "priority": "secondary"},
            {"key": "name", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Fuhrpark: Eintraege finden und Details oeffnen.",
        prompts=["Welche offenen Fuhrpark?", "Zeige aktuelle Fuhrpark."],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )

def build_waage_wiegungen_liste() -> dict[str, Any]:
    return build_weighing_tickets("waage/wiegungen-liste")


def build_crm_kunden_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/kunden-liste", domain="crm", title="Kunden",
        subtitle="Operativer Kundenstamm",
        endpoint="/api/v1/crm/customers/", row_route="/crm/kunden/{id}", bundle="crm",
        columns=[
            {"key": "company_name", "label": "Firma / Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "customer_number", "label": "Kunden-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "city", "label": "Ort", "filterable": True, "priority": "secondary"},
            {"key": "postal_code", "label": "PLZ", "filterable": True, "priority": "tertiary"},
            {"key": "phone", "label": "Telefon", "priority": "tertiary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "secondary"},
            {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neuer Kunde", "/verkauf/kunde/neu"), _EXPORT],
        row_actions=[],
        purpose="Kunden im operativen Stamm finden und die Kundenakte oeffnen.",
        prompts=["Welche Kunden sind in Hamburg?", "Zeige gesperrte Kunden."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_crm_lieferanten_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/lieferanten-liste", domain="crm", title="Lieferanten",
        subtitle="Lieferanten und Einkaufskonditionen", endpoint="/api/v1/crm/suppliers",
        row_route="/crm/lieferanten/{id}", bundle="crm",
        columns=[
            {"key": "firma", "label": "Firma", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "ort", "label": "Ort", "filterable": True, "priority": "secondary"},
            {"key": "plz", "label": "PLZ", "filterable": True, "priority": "tertiary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "secondary"},
            {"key": "zahlungsbedingungen", "label": "Zahlungsbedingungen", "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_neu("Neuer Lieferant", "/crm/lieferanten/stamm/new"), _EXPORT],
        row_actions=[
            # EK-07 26.12.2026: Vorgabe fuer den 3-Wege-Abgleich; ohne Vorgabe gilt Menge 2 %, Wert 1 %.
            {"key": "abgleichstoleranz", "label": "Abgleichstoleranz festlegen", "dangerLevel": "moderate",
             "permission": "einkauf.drei_wege_abgleich.schreiben", "requiresConfirmation": True,
             "forbiddenForAgents": True,
             "commandEndpoint": "/api/v1/procurement/match/suppliers/{entity_id}/tolerance", "method": "PUT",
             "inputFields": [
                 {"key": "menge_pct", "label": "Mengentoleranz in %", "type": "number", "required": True},
                 {"key": "wert_pct", "label": "Werttoleranz in %", "type": "number", "required": True},
                 {"key": "begruendung", "label": "Begründung", "type": "text", "required": True},
             ]},
        ],
        purpose="Lieferanten finden, Stammdaten oeffnen und die Abgleichstoleranz je Lieferant festlegen.",
        prompts=["Welche Lieferanten sind aktiv?", "Zeige Lieferanten mit Skonto."],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_banken_konten_liste() -> dict[str, Any]:
    return _liste(
        screen_id="banken/konten-liste", domain="finance", title="Bankkonten",
        subtitle="Hausbankkonten mit Saldo und Status", endpoint="/api/v1/banken/konten",
        row_route="/finance/bankkonto/{id}", bundle="finance", table_profile="financial",
        columns=[
            {"key": "iban", "label": "IBAN", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "bank", "label": "Bank", "filterable": True, "priority": "primary"},
            {"key": "kontoart", "label": "Kontoart", "filterable": True, "priority": "secondary"},
            {"key": "saldo", "label": "Saldo", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Bankkonten und Salden im Blick behalten.",
        prompts=["Welches Konto hat den hoechsten Saldo?", "Welche Konten sind inaktiv?"],
        no_workflow="Kontenliste ohne eigenen Ablauf.",
    )


def build_dokumente_ablage_liste() -> dict[str, Any]:
    return _liste(
        screen_id="dokumente/ablage-liste", domain="dms", title="Dokumentenablage",
        subtitle="Dokumente nach Kategorie und Typ", endpoint="/api/v1/dokumente", row_route=None, bundle="dms",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "kategorie", "label": "Kategorie", "filterable": True, "priority": "secondary"},
            {"key": "groesse", "label": "Groesse", "numeric": True, "priority": "tertiary"},
            {"key": "hochgeladen", "label": "Hochgeladen", "renderKind": "datetime", "sortable": True,
             "priority": "secondary"},
            {"key": "benutzer", "label": "Benutzer", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Dokumente in der Ablage finden und herunterladen.",
        prompts=["Welche Dokumente wurden heute hochgeladen?", "Zeige Vertraege in der Ablage."],
        no_workflow="DMS-Ablage ohne eigenen Ablauf.",
    )


def build_vertrag_rahmenvertraege_liste() -> dict[str, Any]:
    return _liste(
        screen_id="vertrag/rahmenvertraege-liste", domain="agrar", title="Rahmenvertraege",
        subtitle="Kontraktuelle Rahmen mit Restmenge und Laufzeit", endpoint="/api/v1/vertrag/rahmenvertraege",
        row_route=None, bundle="agrar",
        columns=[
            {"key": "nummer", "label": "Vertrag-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "partner", "label": "Partner", "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "secondary"},
            {"key": "menge", "label": "Menge", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "restmenge", "label": "Restmenge", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "laufzeitBis", "label": "Laufzeit bis", "renderKind": "date", "sortable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Rahmenvertraege mit Restmenge und Laufzeit verfolgen.",
        prompts=["Welche Rahmenvertraege laufen aus?", "Welche Restmengen sind kritisch?"],
        no_workflow="Vertragsliste ohne eigenen Ablauf.",
    )


def build_tankstelle_zapfungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="tankstelle/zapfungen-liste", domain="logistik", title="Zapfungen",
        subtitle="Tankstellen-Zapfungen mit Fahrer und Menge", endpoint="/api/v1/tankstelle/zapfungen",
        row_route=None, bundle="logistik",
        columns=[
            {"key": "kennzeichen", "label": "Kennzeichen", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "fahrer", "label": "Fahrer", "filterable": True, "priority": "secondary"},
            {"key": "zeitstempel", "label": "Zeit", "renderKind": "datetime", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Zapfungen der Tankstelle nachvollziehen.",
        prompts=["Welche Zapfungen gab es heute?", "Welches Fahrzeug tankte Diesel?"],
        no_workflow="Buchungsliste ohne eigenen Ablauf.",
    )


def build_waage_liste() -> dict[str, Any]:
    return build_scale_list()


def build_compliance_cross_compliance_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/cross-compliance-liste", domain="compliance", title="Cross-Compliance",
        subtitle="Anforderungen und Nachweise je Bereich", endpoint="/api/v1/compliance/cross-compliance",
        row_route=None, bundle="compliance",
        columns=[
            {"key": "bereich", "label": "Bereich", "filterable": True, "priority": "primary"},
            {"key": "anforderung", "label": "Anforderung", "filterable": True, "priority": "primary"},
            {"key": "erfuellt", "label": "Erfuellt", "renderKind": "boolean", "filterable": True, "priority": "primary"},
            {"key": "nachweis", "label": "Nachweis", "priority": "secondary"},
            {"key": "frist", "label": "Frist", "renderKind": "date", "sortable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Cross-Compliance-Anforderungen und offene Nachweise pruefen.",
        prompts=["Welche Anforderungen sind nicht erfuellt?", "Was ist diese Woche faellig?"],
        no_workflow="Checklisten-Register ohne eigenen Ablauf.",
    )


def build_compliance_zulassungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/zulassungen-liste", domain="compliance", title="PSM-Zulassungen",
        subtitle="Zulassungsnummer und Ablauf aus dem PSM-Stamm",
        endpoint="/api/v1/agrar/psm/zulassungen", row_route=None, bundle="compliance",
        columns=[
            {"key": "artikelnummer", "label": "Artikelnummer", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "name", "label": "Mittel", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "wirkstoff", "label": "Wirkstoff", "filterable": True, "priority": "secondary"},
            {"key": "mittel_typ", "label": "Mitteltyp", "filterable": True, "priority": "secondary"},
            {"key": "bvl_nummer", "label": "BVL-Nummer", "filterable": True, "priority": "primary"},
            {"key": "zulassung_ablauf", "label": "Zulassung bis", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "ist_aktiv", "label": "Im Stamm aktiv", "renderKind": "boolean", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT], row_actions=[],
        purpose="PSM-Zulassungsnummern und Ablaufdaten im eigenen Stamm pruefen.",
        prompts=["Welche PSM-Zulassungen laufen ab?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_compliance_vvvo_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/vvvo-liste", domain="compliance", title="VVVO-Register",
        subtitle="Betriebe mit VVVO-Nummer und Tierart", endpoint="/api/v1/compliance/vvvo-register",
        row_route=None, bundle="compliance",
        columns=[
            {"key": "betriebsname", "label": "Betrieb", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "vvvo", "label": "VVVO", "filterable": True, "priority": "primary"},
            {"key": "bundesland", "label": "Bundesland", "filterable": True, "priority": "secondary"},
            {"key": "tierart", "label": "Tierart", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "letzteAktualisierung", "label": "Aktualisiert", "renderKind": "date", "sortable": True,
             "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="VVVO-registrierte Betriebe finden und pruefen.",
        prompts=["Welche Betriebe sind inaktiv?", "Zeige Betriebe in Niedersachsen."],
        no_workflow="Registerliste ohne eigenen Ablauf.",
    )


def build_compliance_sachkunde_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/sachkunde-liste", domain="compliance", title="Sachkundenachweise",
        subtitle="PSM-Sachkunde der Erwerber je Kunde mit Wiedervorlage (Paragraf 23 PflSchG)",
        endpoint="/api/v1/stammdaten/psm-sachkunde", row_route="/crm/kunden/{customer_id}", bundle="compliance",
        columns=[
            {"key": "kunde", "label": "Kunde", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kundennr", "label": "Kunden-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "inhaber_name", "label": "Sachkundige Person", "filterable": True, "priority": "primary"},
            {"key": "rolle", "label": "Rolle", "filterable": True, "priority": "tertiary"},
            {"key": "dienstleister_firma", "label": "Dienstleister", "filterable": True, "priority": "tertiary"},
            {"key": "nachweis_nr", "label": "Nachweis-Nr.", "filterable": True, "priority": "primary"},
            {"key": "ausstellende_stelle", "label": "Ausgestellt von", "filterable": True, "priority": "tertiary"},
            {"key": "vorgelegt_am", "label": "Vorgelegt", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "wiedervorlage_am", "label": "Wiedervorlage", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Sachkundenachweise und Ablaufdaten verfolgen.",
        prompts=["Welche Nachweise laufen ab?", "Welche Kunden haben gueltige Sachkunde?"],
        no_workflow="Registerliste ohne eigenen Ablauf.",
    )


def build_compliance_saatgut_nachbau_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/saatgut-nachbau-liste", domain="compliance", title="Saatgut-Nachbau",
        subtitle="Nachbauflaechen und Gebuehren je Betrieb", endpoint="/api/v1/compliance/saatgut-nachbau",
        row_route=None, bundle="compliance",
        columns=[
            {"key": "betrieb", "label": "Betrieb", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "sorte", "label": "Sorte", "filterable": True, "priority": "primary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "secondary"},
            {"key": "flaeche", "label": "Flaeche (ha)", "numeric": True, "sortable": True, "priority": "primary"},
            {"key": "erntejahr", "label": "Erntejahr", "sortable": True, "filterable": True, "priority": "secondary"},  # Kennung, kein Tausenderpunkt
            {"key": "gebuehr", "label": "Gebuehr", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Saatgut-Nachbauflaechen und offene Gebuehren verfolgen.",
        prompts=["Welche Nachbaugebuehren sind offen?", "Welche Sorten wurden nachgebaut?"],
        no_workflow="Meldeliste ohne eigenen Ablauf.",
    )


def build_crm_wiedervorlagen_liste() -> dict[str, Any]:
    """Offene Wiedervorlagen ueber alle Kunden; erledigen mit optionalem Ergebnis (haengt an die Kontaktnotiz)."""
    return _liste(
        screen_id="crm/wiedervorlagen", domain="crm", title="Wiedervorlagen",
        subtitle="Offene Wiedervorlagen und Aufgaben ueber alle Kunden",
        endpoint="/api/v1/crm/kunden-kontakte/wiedervorlagen?tage=365", row_route="/crm/kunden/{kunden_nr}",
        bundle="crm",
        columns=[
            {"key": "wiedervorlage", "label": "Faellig", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "ueberfaellig", "label": "Ueberfaellig", "renderKind": "boolean", "filterable": True,
             "priority": "primary"},
            {"key": "kunde", "label": "Kunde", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kunden_nr", "label": "Kunden-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "art", "label": "Art", "filterable": True, "priority": "secondary"},
            {"key": "kurzinfo", "label": "Kurzinfo", "filterable": True, "priority": "primary"},
            {"key": "bediener", "label": "Bediener", "filterable": True, "priority": "tertiary"},
        ],
        actions=[_EXPORT],
        row_actions=[
            {"key": "erledigen", "label": "Erledigen", "dangerLevel": "safe", "permission": "crm.kontakt.erledigen",
             "commandEndpoint": "/api/v1/crm/kunden-kontakte/{entity_id}/erledigt", "method": "POST",
             "inputFields": [{"key": "ergebnis", "label": "Ergebnis (optional)", "type": "textarea"}]},
        ],
        purpose="Faellige Rueckrufe und Aufgaben abarbeiten; das Ergebnis wird an die Kontaktnotiz angehaengt.",
        prompts=["Welche Wiedervorlagen sind ueberfaellig?", "Was steht diese Woche fuer Kunde X an?"],
        no_workflow="Erledigen schliesst die Wiedervorlage am Kontakt; kein eigener Ablauf.",
    )


def build_agrar_bodenproben_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/bodenproben-liste", domain="agrar", title="Bodenproben",
        subtitle="Proben je Schlag und Labor", endpoint="/api/v1/labor/proben", row_route="/agrar/bodenprobe/{id}", bundle="agrar",
        columns=[
            {"key": "schlag", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "sortable": True, "renderKind": "date", "priority": "primary"},
            {"key": "labor", "label": "Labor", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Bodenproben finden und Ergebnisse oeffnen.",
        prompts=['Welche Proben warten auf Labor?', 'Zeige Proben fuer Schlag X.'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_ernte_annahme_energiemais_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/ernte-annahme-energiemais-liste", domain="agrar", title="Ernte Annahme Energiemais",
        subtitle="Annahmen Energiemais", endpoint="/api/v1/agrar/ernte", row_route="/agrar/ernte/{id}", bundle="agrar",
        columns=[
            {"key": "schlag", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "sortable": True, "numeric": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Energiemais-Ernten in der Annahme verfolgen.",
        prompts=['Welche Energiemais-Lieferungen sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_feldbuch_flurstueck_kataster_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/feldbuch-flurstueck-kataster-liste", domain="agrar", title="Flurstueck-Kataster",
        subtitle="Flurstuecke und Geometrie", endpoint="/api/v1/agrar/schlaege", row_route=None, bundle="agrar",
        columns=[
            {"key": "flurstueck", "label": "Flurstueck", "filterable": True, "priority": "primary"},
            {"key": "schlag", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "flaeche", "label": "Flaeche", "numeric": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Flurstuecke im Kataster finden.",
        prompts=['Welche Flurstuecke gehoeren zu Schlag X?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_kultur_stamm_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/kultur-stamm-liste", domain="agrar", title="Kulturen",
        subtitle="Kultur-Stamm und Fruchtfolge", endpoint="/api/v1/agrar/kulturen", row_route="/agrar/kultur/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Kultur", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "code", "label": "Code", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kulturen im Stamm finden.",
        prompts=['Welche Kulturen sind aktiv?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_maschinen_auslastung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/maschinen-auslastung-liste", domain="agrar", title="Maschinenauslastung",
        subtitle="Maschinen und Stunden", endpoint="/api/v1/agrar/maschinen", row_route="/agrar/maschine/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Maschine", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Maschinenauslastung im Blick behalten.",
        prompts=['Welche Maschinen sind in Wartung?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_nachhaltigkeit_eudr_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/nachhaltigkeit-eudr-liste", domain="agrar", title="EUDR Nachhaltigkeit",
        subtitle="Sorgfaltserklaerungen und Risiko", endpoint="/api/v1/eudr/sorgfaltserklaerungen", row_route=None, bundle="agrar",
        columns=[
            {"key": "referenz", "label": "Referenz", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
            {"key": "datum", "label": "Datum", "sortable": True, "renderKind": "date", "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="EUDR-Sorgfaltserklaerungen verfolgen.",
        prompts=['Welche Erklaerungen sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_pflanzenschutz_applikationen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/pflanzenschutz-applikationen-liste", domain="agrar", title="Pflanzenschutz-Applikationen",
        subtitle="Ausbringungen je Schlag", endpoint="/api/v1/agrar/feldbuch/massnahmen", row_route=None, bundle="agrar",
        columns=[
            {"key": "schlag", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "mittel", "label": "Mittel", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "sortable": True, "renderKind": "date", "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Pflanzenschutz-Applikationen dokumentieren und finden.",
        prompts=['Welche Applikationen diese Woche?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_psm_abgabedokumentation_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/psm-abgabedokumentation-liste", domain="agrar", title="PSM Abgabedokumentation",
        subtitle="Abgaben und Nachweise", endpoint="/api/v1/agrar/psm/", row_route="/agrar/psm/abgabedokumentation/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Mittel", "filterable": True, "priority": "primary"},
            {"key": "kunde", "label": "Kunde", "filterable": True, "priority": "primary"},
            {"key": "datum", "label": "Datum", "sortable": True, "renderKind": "date", "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="PSM-Abgabedokumentation finden.",
        prompts=['Welche Abgaben fehlen noch?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_psm_beratung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/psm-beratung-liste", domain="agrar", title="PSM Beratung",
        subtitle="Beratungsvorgaenge Pflanzenschutz", endpoint="/api/v1/agrar/psm/", row_route=None, bundle="agrar",
        columns=[
            {"key": "name", "label": "Mittel", "filterable": True, "priority": "primary"},
            {"key": "wirkstoff", "label": "Wirkstoff", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="PSM-Beratung mit Sortimentsdaten.",
        prompts=['Welche Mittel fuer Weizen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
_SAATGUT_AUFZEICHNUNGEN = "agrar/saatgut/aufzeichnungen"


def build_agrar_saatgut_aufzeichnungen_liste() -> dict[str, Any]:
    """Ein- und Ausgaenge von Saatgut nach SaatAufzV aus den freigegebenen Belegen (S1a); Zeile fuehrt zum Beleg."""
    return _liste(
        screen_id=_SAATGUT_AUFZEICHNUNGEN, domain="agrar", title="Saatgut-Aufzeichnungen",
        subtitle="Ein- und Ausgaenge nach SaatAufzV", endpoint="/api/v1/saatgut/aufzeichnungen",
        row_route="/belege/{doc_type}/{beleg_id}", bundle="agrar",
        columns=[
            {"key": "datum", "label": "Tag", "renderKind": "date", "sortable": True, "priority": "primary"},
            {"key": "richtung", "label": "Richtung", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "beleg_nr", "label": "Beleg", "filterable": True, "priority": "secondary"},
            {"key": "partner", "label": "Lieferant / Empfaenger", "filterable": True, "priority": "primary"},
            {"key": "sortenbezeichnung", "label": "Sorte", "filterable": True, "priority": "primary"},
            {"key": "art", "label": "Art", "filterable": True, "priority": "secondary"},
            {"key": "kategorie", "label": "Kategorie", "filterable": True, "priority": "secondary"},
            {"key": "nummer", "label": "Anerkennungs-/Partie-Nr.", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "renderKind": "number", "priority": "primary"},
            {"key": "einheit", "label": "Einheit", "priority": "secondary"},
            {"key": "kg", "label": "kg", "renderKind": "number", "priority": "tertiary"},
            {"key": "charge", "label": "Charge", "filterable": True, "priority": "tertiary"},
            {"key": "fehlt", "label": "Fehlende Angaben", "filterable": True, "priority": "primary"},
        ],
        actions=[{
            "key": "csv", "label": "CSV fuer die Saatgutverkehrskontrolle", "kind": "secondary", "dangerLevel": "safe",
            "permission": "agrar.saatgut.aufzeichnung.export",
            "localEffect": "download",
            "download": {"endpoint": "/api/v1/saatgut/aufzeichnungen/export", "contentField": "csv",
                         "filenameField": "filename", "mediaType": "text/csv;charset=utf-8"},
            "inputFields": [
                {"key": "von", "label": "Von", "type": "date"},
                {"key": "bis", "label": "Bis", "type": "date"},
                {"key": "richtung", "label": "Richtung", "type": "select",
                 "options": [{"value": "eingang", "label": "Eingaenge"}, {"value": "ausgang", "label": "Ausgaenge"}]}],
        }],
        row_actions=[],
        purpose="Aufzeichnungen ueber Ein- und Ausgaenge von Saatgut (Paragraf 1 SaatAufzV) pruefen und fuer die "
                "Kontrolle ausgeben; gefuehrt wird ueber die Belege.",
        prompts=["Welche Saatgutausgaenge haben keine Anerkennungsnummer?"],
        no_workflow="Auswertung der freigegebenen Belege; geaendert wird am Beleg.",
    )


_SAATGUT_LIZENZABRECHNUNG = "agrar/saatgut/lizenzabrechnung"


def build_agrar_saatgut_lizenzabrechnung_liste() -> dict[str, Any]:
    """Lizenzgebuehren fuer Z-Saatgut je Sorte und Wirtschaftsjahr aus der SaatAufzV-Aufzeichnung (S1c)."""
    festgeschrieben = {"field": "stand", "values": ["festgeschrieben", "abweichend"]}
    return _liste(
        screen_id=_SAATGUT_LIZENZABRECHNUNG, domain="agrar", title="Saatgut-Lizenzabrechnung",
        subtitle="Lizenzgebuehren je Sorte im zuletzt abgelaufenen Wirtschaftsjahr",
        endpoint="/api/v1/saatgut/lizenzabrechnung", row_route=None, bundle="agrar",
        columns=[
            {"key": "sorte", "label": "Sorte", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "wirtschaftsjahr", "label": "WJ", "priority": "secondary"},
            {"key": "menge_dt", "label": "Menge dt", "renderKind": "number", "sortable": True, "priority": "primary"},
            {"key": "positionen", "label": "Positionen", "renderKind": "number", "priority": "tertiary"},
            {"key": "ohne_gewicht", "label": "Ohne Gewicht", "renderKind": "number", "priority": "secondary"},
            {"key": "gebuehr_eur_dt", "label": "EUR/dt", "renderKind": "number", "priority": "primary"},
            {"key": "betrag", "label": "Betrag", "renderKind": "currency", "sortable": True, "priority": "primary"},
            {"key": "festgeschrieben_betrag", "label": "Festgeschrieben", "renderKind": "currency",
             "priority": "secondary"},
            {"key": "stand", "label": "Stand", "renderKind": "status", "filterable": True, "priority": "primary"},
            {"key": "gebuehr_quelle", "label": "Quelle des Satzes", "priority": "tertiary"},
            {"key": "bezahlt_am", "label": "Bezahlt am", "renderKind": "date", "priority": "secondary"},
        ],
        actions=[
            {"key": "festschreiben", "label": "Wirtschaftsjahr festschreiben", "kind": "primary",
             "dangerLevel": "moderate", "zone": "header", "permission": "agrar.saatgut.lizenz.festschreiben",
             "requiresConfirmation": True, "commandEndpoint": "/api/v1/saatgut/lizenzabrechnung/festschreiben",
             "method": "POST", "inputFields": [
                 {"key": "wirtschaftsjahr", "label": "Wirtschaftsjahr (JJJJ/JJ)", "type": "text", "required": True},
                 {"key": "anzahl", "label": "Offene Sorten laut Liste", "type": "number", "required": True,
                  "min": 1}]},
            _EXPORT,
        ],
        row_actions=[
            {"key": "bezahlt", "label": "Zahlung vermerken", "dangerLevel": "moderate",
             "permission": "agrar.saatgut.lizenz.bezahlt",
             "commandEndpoint": "/api/v1/saatgut/lizenzabrechnung/{entity_id}/bezahlt", "method": "POST",
             "inputFields": [{"key": "bezahlt_am", "label": "Bezahlt am", "type": "date"}],
             "visibleWhen": festgeschrieben},
            {"key": "verwerfen", "label": "Verwerfen und neu berechnen", "dangerLevel": "critical",
             "permission": "agrar.saatgut.lizenz.verwerfen", "requiresConfirmation": True,
             "commandEndpoint": "/api/v1/saatgut/lizenzabrechnung/{entity_id}/verwerfen", "method": "POST",
             "visibleWhen": festgeschrieben},
        ],
        purpose="Lizenzgebuehren fuer abgegebenes Z-Saatgut je Sorte berechnen, festschreiben und die Zahlung "
                "vermerken; Menge aus der Aufzeichnung nach SaatAufzV, Satz aus den Sortengebuehren.",
        prompts=["Welche Sorten haben noch keine Lizenzgebuehr?", "Welche Lizenzabrechnungen sind unbezahlt?"],
        no_workflow="Stand je Sorte: offen, festgeschrieben, abweichend, bezahlt; Satz in den Sortengebuehren.",
    )


def build_agrar_psm_sachkunde_register_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/psm-sachkunde-register-liste", domain="agrar", title="PSM Sachkunde",
        subtitle="Sachkundenachweise Kunden", endpoint="/api/v1/stammdaten/psm-sachkunde", row_route="/crm/kunden/{customer_id}", bundle="agrar",
        columns=[
            {"key": "kunde", "label": "Kunde", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kundennr", "label": "Kunden-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "inhaber_name", "label": "Sachkundige Person", "filterable": True, "priority": "primary"},
            {"key": "rolle", "label": "Rolle", "filterable": True, "priority": "tertiary"},
            {"key": "dienstleister_firma", "label": "Dienstleister", "filterable": True, "priority": "tertiary"},
            {"key": "nachweis_nr", "label": "Nachweis-Nr.", "filterable": True, "priority": "primary"},
            {"key": "ausstellende_stelle", "label": "Ausgestellt von", "filterable": True, "priority": "tertiary"},
            {"key": "vorgelegt_am", "label": "Vorgelegt", "renderKind": "date", "sortable": True,
             "priority": "secondary"},
            {"key": "wiedervorlage_am", "label": "Wiedervorlage", "renderKind": "date", "sortable": True,
             "priority": "primary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Sachkundenachweise der Erwerber fuer die PSM-Abgabe pruefen; erfasst wird in der Kundenakte.",
        prompts=['Welche Nachweise laufen ab?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_psm_wasserschutz_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/psm-wasserschutz-liste", domain="agrar", title="Wasserschutz",
        subtitle="Wasserschutz-Zonen und Auflagen", endpoint="/api/v1/agrar/psm/wasserschutz-zonen", row_route=None, bundle="agrar",
        columns=[
            {"key": "zone", "label": "Zone", "filterable": True, "priority": "primary"},
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Wasserschutzzonen und PSM-Auflagen pruefen.",
        prompts=['Welche Zonen sind betroffen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_saatgut_bestellungen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/saatgut-bestellungen-liste", domain="agrar", title="Saatgut-Bestellungen",
        subtitle="Bestellungen Sorten und Mengen", endpoint="/api/v1/agrar/saatgut/", row_route="/agrar/saatgut/bestellung/{id}", bundle="agrar",
        columns=[
            {"key": "sorte", "label": "Sorte", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "sortable": True, "numeric": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Saatgut-Bestellungen verfolgen.",
        prompts=['Welche Bestellungen sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_saatgut_sortenregister_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/saatgut-sortenregister-liste", domain="agrar", title="Sortenregister",
        subtitle="Zugelassene Sorten", endpoint="/api/v1/agrar/varieties/", row_route="/agrar/saatgut/sorte/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Sorte", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "crop_type", "label": "Kultur", "filterable": True, "priority": "primary"},
            {"key": "zuechter", "label": "Zuechter", "filterable": True, "priority": "secondary"},
            {"key": "aktiv", "label": "Aktiv", "filterable": True, "renderKind": "boolean", "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Sortenregister durchsuchen.",
        prompts=['Welche Sorten sind aktiv?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_schlaege_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/schlaege-liste", domain="agrar", title="Schlaege",
        subtitle="Schlagstamm und Flaechen", endpoint="/api/v1/agrar/schlaege", row_route="/agrar/schlag/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Schlag", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "flaeche", "label": "Flaeche", "sortable": True, "numeric": True, "priority": "primary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Schlaege finden und oeffnen.",
        prompts=['Welche Schlaege haben Weizen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_schlaege_karte_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/schlaege-karte-liste", domain="agrar", title="Schlagkarte",
        subtitle="Schlaege auf der Karte", endpoint="/api/v1/agrar/schlaege", row_route="/agrar/schlag/{id}", bundle="agrar",
        columns=[
            {"key": "name", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "flaeche", "label": "Flaeche", "numeric": True, "priority": "secondary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Schlaege fuer die Kartenansicht laden.",
        prompts=['Zeige alle Schlaege mit Geometrie.'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_schlaege_kulturhistorie_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/schlaege-kulturhistorie-liste", domain="agrar", title="Kulturhistorie",
        subtitle="Fruchtfolge je Schlag", endpoint="/api/v1/agrar/schlaege", row_route="/agrar/schlag/{id}", bundle="agrar",
        columns=[
            {"key": "schlag", "label": "Schlag", "filterable": True, "priority": "primary"},
            {"key": "kultur", "label": "Kultur", "filterable": True, "priority": "primary"},
            {"key": "jahr", "label": "Jahr", "sortable": True, "filterable": True, "priority": "secondary"},  # Kennung, kein Tausenderpunkt
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kulturhistorie der Schlaege einsehen.",
        prompts=['Welche Kultur war letztes Jahr auf Schlag X?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_agrar_vertrag_kontingente_liste() -> dict[str, Any]:
    return _liste(
        screen_id="agrar/vertrag-kontingente-liste", domain="agrar", title="Vertrag-Kontingente",
        subtitle="Restmengen und Kontingente", endpoint="/api/v1/kontrakte", row_route="/agrar/kontrakt/{id}", bundle="agrar",
        columns=[
            {"key": "nummer", "label": "Kontrakt", "filterable": True, "priority": "primary"},
            {"key": "partner", "label": "Partner", "filterable": True, "priority": "primary"},
            {"key": "restmenge", "label": "Restmenge", "sortable": True, "numeric": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kontrakt-Kontingente und Restmengen pruefen.",
        prompts=['Welche Kontingente sind ausgeschoepft?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_charge_wareneingang_liste() -> dict[str, Any]:
    return _liste(
        screen_id="charge/wareneingang-liste", domain="lager", title="Wareneingang Chargen",
        subtitle="Chargen aus Wareneingaengen", endpoint="/api/v1/chargen", row_route="/charge/stamm/{id}", bundle="lager",
        columns=[
            {"key": "charge", "label": "Charge", "filterable": True, "priority": "primary"},
            {"key": "artikel", "label": "Artikel", "filterable": True, "priority": "primary"},
            {"key": "menge", "label": "Menge", "sortable": True, "numeric": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Wareneingaenge als Chargen erfassen und finden.",
        prompts=['Welche Chargen kamen heute rein?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_compliance_bvl_umsatzmeldung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/bvl-umsatzmeldung-liste", domain="compliance", title="BVL Umsatzmeldung",
        subtitle="Pflanzenschutz-Umsatzmeldungen", endpoint="/api/v1/compliance/bvl-umsaetze", row_route=None, bundle="compliance",
        columns=[
            {"key": "periode", "label": "Periode", "filterable": True, "priority": "primary"},
            {"key": "umsatz", "label": "Umsatz", "numeric": True, "renderKind": "currency", "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="BVL-Umsatzmeldungen verfolgen.",
        prompts=['Welche Meldungen sind faellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_compliance_eudr_compliance_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/eudr-compliance-liste", domain="compliance", title="EUDR Compliance",
        subtitle="Sorgfalt und Lieferketten", endpoint="/api/v1/eudr/sorgfaltserklaerungen", row_route=None, bundle="compliance",
        columns=[
            {"key": "referenz", "label": "Referenz", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="EUDR-Compliance-Faelle finden.",
        prompts=['Welche Lieferketten sind ungeprueft?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_compliance_export_pruefung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/export-pruefung-liste", domain="compliance", title="Export-Pruefung",
        subtitle="Exportfaehigkeit pruefen", endpoint="/api/v1/export/entities", row_route=None, bundle="compliance",
        columns=[
            {"key": "entity", "label": "Entitaet", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Export-Pruefungen nachvollziehen.",
        prompts=['Welche Exporte sind blockiert?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_compliance_gefahrstoff_doku_liste() -> dict[str, Any]:
    return _liste(
        screen_id="compliance/gefahrstoff-doku-liste", domain="compliance", title="Gefahrstoff-Doku",
        subtitle="Gefahrstoffdokumentation", endpoint="/api/v1/compliance/exports/gefahrstoffdoku", row_route=None, bundle="compliance",
        columns=[
            {"key": "produkt", "label": "Produkt", "filterable": True, "priority": "primary"},
            {"key": "klasse", "label": "Klasse", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Gefahrstoffdokumentation einsehen.",
        prompts=['Welche Produkte brauchen Update?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_controlling_plan_ist_liste() -> dict[str, Any]:
    return _liste(
        screen_id="controlling/plan-ist-liste", domain="controlling", title="Plan-Ist",
        subtitle="KPIs Plan vs. Ist", endpoint="/api/v1/controlling/kpis", row_route=None, bundle="controlling",
        columns=[
            {"key": "name", "label": "KPI", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "kpi_code", "label": "Code", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Plan-Ist-KPIs vergleichen.",
        prompts=['Wo weicht Ist vom Plan ab?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_crm_contact_detail_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/contact-detail-liste", domain="crm", title="Kontakte",
        subtitle="Kontaktliste zur Detailansicht", endpoint="/api/v1/crm/contacts", row_route="/crm/kontakt/{id}", bundle="crm",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "secondary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kontakte finden und Detail oeffnen.",
        prompts=['Welche Kontakte haben offene Aufgaben?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_crm_kontakt_management_liste() -> dict[str, Any]:
    return _liste(
        screen_id="crm/kontakt-management-liste", domain="crm", title="Kontakt-Management",
        subtitle="Kontakte und Follow-ups", endpoint="/api/v1/crm/contacts", row_route="/crm/kontakt/{id}", bundle="crm",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "firma", "label": "Firma", "filterable": True, "priority": "primary"},
            {"key": "email", "label": "E-Mail", "filterable": True, "priority": "secondary"},
            {"key": "prioritaet", "label": "Prioritaet", "filterable": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kontakte im Management finden.",
        prompts=['Welche Kontakte sind ueberfaellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_anfragen_create_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/anfragen-create-liste", domain="einkauf", title="Anfragen",
        subtitle="Bedarfsanforderungen anlegen", endpoint="/api/v1/einkauf/anfragen", row_route="/einkauf/anfrage/{id}", bundle="einkauf",
        columns=[
            {"key": "anfrageNummer", "label": "Anfrage-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Anfragen vor Anlage finden.",
        prompts=['Welche Anfragen sind Entwurf?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_angebote_vergleich_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/angebote-vergleich-liste", domain="einkauf", title="Angebotsvergleich",
        subtitle="Lieferantenangebote vergleichen", endpoint="/api/v1/einkauf/angebote", row_route="/einkauf/angebot/{id}", bundle="einkauf",
        columns=[
            {"key": "angebotNummer", "label": "Angebot-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "preis", "label": "Preis", "numeric": True, "renderKind": "currency", "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Angebote zum Vergleich finden.",
        prompts=['Welche Angebote zur Anfrage X?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_dienstleistungen_haltung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/dienstleistungen-haltung-liste", domain="einkauf", title="Dienstleistungen Haltung",
        subtitle="DL-Bestellungen Tierhaltung", endpoint="/api/v1/belege/purchase_order", row_route="/belege/purchase_order/{id}", bundle="einkauf",
        columns=[
            {"key": "beleg_nr", "label": "Bestell-Nr.", "filterable": True, "priority": "primary"},
            {"key": "partner_name", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Dienstleistungsbestellungen finden.",
        prompts=['Welche DL-Bestellungen sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_einkauf_vorgang_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/einkauf-vorgang-liste", domain="einkauf", title="Einkaufsvorgaenge",
        subtitle="Vorgaenge im Einkauf", endpoint="/api/v1/belege/purchase_order", row_route="/belege/purchase_order/{id}", bundle="einkauf",
        columns=[
            {"key": "beleg_nr", "label": "Vorgang", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Einkaufsvorgaenge finden.",
        prompts=['Welche Vorgaenge warten auf Freigabe?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_kontrakte_service_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/kontrakte-service-liste", domain="einkauf", title="Kontrakte Service",
        subtitle="Einkaufskontrakte Service", endpoint="/api/v1/kontrakte", row_route="/einkauf/kontrakt/{id}", bundle="einkauf",
        columns=[
            {"key": "nummer", "label": "Kontrakt", "filterable": True, "priority": "primary"},
            {"key": "partner", "label": "Partner", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Service-Kontrakte im Einkauf finden.",
        prompts=['Welche Kontrakte laufen aus?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_rechnung_abgleich_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/rechnung-abgleich-liste", domain="einkauf", title="Rechnungsabgleich",
        subtitle="Eingangsrechnungen abgleichen", endpoint="/api/v1/einkauf/rechnungseingaenge", row_route="/belege/purchase_invoice/{id}", bundle="einkauf",
        columns=[
            {"key": "rechnungsNummer", "label": "Rechnung-Nr.", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Rechnungen zum Abgleich finden.",
        prompts=['Welche Rechnungen passen nicht zur Bestellung?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_einkauf_retouren_liste() -> dict[str, Any]:
    return _liste(
        screen_id="einkauf/retouren-liste", domain="einkauf", title="Retouren",
        subtitle="Einkaufsretouren", endpoint="/api/v1/einkauf/retouren", row_route="/einkauf/retouren/{id}", bundle="einkauf",
        columns=[
            {"key": "nummer", "label": "Retoure-Nr.", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Retouren verfolgen.",
        prompts=['Welche Retouren sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_etiketten_druck_liste() -> dict[str, Any]:
    return _liste(
        screen_id="etiketten/druck-liste", domain="lager", title="Etikettendruck",
        subtitle="Druckauftraege Etiketten", endpoint="/api/v1/etiketten/druckauftrag", row_route=None, bundle="lager",
        columns=[
            {"key": "auftrag", "label": "Auftrag", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Etikettendruck-Auftraege finden.",
        prompts=['Welche Druckauftraege sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_export_intrastat_meldung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="export/intrastat-meldung-liste", domain="compliance", title="Intrastat-Meldung",
        subtitle="Intrastat Meldezeitraeume", endpoint="/api/v1/intrastat/meldungen", row_route=None, bundle="compliance",
        columns=[
            {"key": "periode", "label": "Periode", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Intrastat-Meldungen verfolgen.",
        prompts=['Welche Meldungen sind faellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_export_umsatzsteuer_voranmeldung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="export/umsatzsteuer-voranmeldung-liste", domain="finance", title="USt-Voranmeldung",
        subtitle="Umsatzsteuer-Voranmeldungen", endpoint="/api/v1/compliance/ustva", row_route=None, bundle="finance",
        columns=[
            {"key": "periode", "label": "Periode", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="USt-Voranmeldungen einsehen.",
        prompts=['Welche Voranmeldung ist faellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_anlagen_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/anlagen-liste", domain="finance", title="Anlagen",
        subtitle="Anlagevermoegen", endpoint="/api/v1/finance/fixed-assets/detail", row_route="/fibu/anlage/{id}", bundle="finance",
        table_profile="financial",
        columns=[
            {"key": "anlagennr", "label": "Anlage-Nr.", "filterable": True, "priority": "primary"},
            {"key": "bezeichnung", "label": "Bezeichnung", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "buchwert", "label": "Buchwert", "numeric": True, "renderKind": "currency", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Anlagen finden und oeffnen.",
        prompts=['Welche Anlagen haben niedrigen Buchwert?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_debitoren_liste() -> dict[str, Any]:
    back_navigation = _neu("Zurück zur OP-Verwaltung", "/fibu/op-verwaltung")
    back_navigation.update({"key": "zurueck-op-verwaltung", "kind": "secondary"})
    back_navigation["stubReason"] = "Oeffnet die OP-Verwaltung; deren Leseweg prueft Rolle und Mandant."
    screen = _liste(
        screen_id="fibu/debitoren-liste", domain="finance", title="Debitoren OP",
        subtitle="Offene Posten Debitoren",
        endpoint="/api/v1/finance/open-items?konto_typ=debitoren&only_open=true",
        row_route="/finance/ar-open-item/{id}", bundle="finance",
        table_profile="financial", table_page_size=50,
        columns=[
            {"key": "rechnungsnr", "label": "Rechnung", "filterable": True, "sortable": True, "priority": "primary"},
            {"key": "kunde_name", "label": "Kunde", "filterable": True, "priority": "primary"},
            {"key": "konto_nr", "label": "Konto-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "rechnungsdatum", "label": "Rechnungsdatum", "sortable": True, "renderKind": "date", "priority": "secondary"},
            {"key": "faelligkeit", "label": "Fälligkeit", "sortable": True, "renderKind": "date", "priority": "primary"},
            {"key": "op_betrag", "label": "OP-Betrag", "numeric": True, "renderKind": "currency", "currencyField": "waehrung", "sortable": True, "priority": "secondary"},
            {"key": "offen", "label": "Offen", "numeric": True, "renderKind": "currency", "currencyField": "waehrung", "sortable": True, "priority": "primary"},
            {"key": "mahn_stufe", "label": "Mahnstufe", "numeric": True, "renderKind": "number", "sortable": True, "priority": "secondary"},
            {"key": "ueberfaellig", "label": "Überfällig", "renderKind": "boolean", "sortable": True, "priority": "primary"},
            {"key": "waehrung", "label": "Währung", "filterable": True, "priority": "secondary"},
        ],
        actions=[back_navigation, _EXPORT], row_actions=[],
        purpose="Offene Debitorenposten finden und Rechnungen oeffnen.",
        prompts=['Welche Posten sind ueberfaellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
    screen["listExperience"] = {
        "searchFields": ["rechnungsnr", "kunde_name", "konto_nr"],
        "aggregates": [
            {"key": "all", "label": "Offene Posten", "conditions": [], "kind": "count"},
            {"key": "open_amount", "label": "Gesamt offen", "conditions": [], "kind": "sum", "field": "offen", "format": "currency", "currencyField": "waehrung"},
            {"key": "overdue", "label": "Überfällig", "conditions": [{"field": "ueberfaellig", "op": "eq", "value": "true"}], "kind": "count"},
            {"key": "dunning", "label": "In Mahnung", "conditions": [{"field": "mahn_stufe", "op": "neq", "value": "0"}], "kind": "count"},
        ],
        "notice": {"aggregate": "overdue", "text": "{overdue} überfällige Rechnung(en)!"},
        "export": {
            "filenamePrefix": "debitoren-",
            "delimiter": ";",
            "columns": [
                {"key": "rechnungsnr", "label": "Rechnung"},
                {"key": "kunde_name", "label": "Kunde"},
                {"key": "konto_nr", "label": "Konto-Nr."},
                {"key": "rechnungsdatum", "label": "Rechnungsdatum"},
                {"key": "faelligkeit", "label": "Fälligkeit"},
                {"key": "op_betrag", "label": "OP-Betrag"},
                {"key": "offen", "label": "Offen"},
                {"key": "mahn_stufe", "label": "Mahnstufe"},
                {"key": "waehrung", "label": "Währung"},
            ],
        },
    }
    return screen
def build_fibu_hauptbuch_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/hauptbuch-liste", domain="finance", title="Hauptbuch",
        subtitle="Hauptbuch-Buchungen", endpoint="/api/v1/journal-entries/", row_route=None, bundle="finance",
        table_profile="financial",
        columns=[
            {"key": "belegnummer", "label": "Beleg", "filterable": True, "priority": "primary"},
            {"key": "konto", "label": "Konto", "filterable": True, "priority": "primary"},
            {"key": "soll", "label": "Soll", "numeric": True, "priority": "secondary"},
            {"key": "haben", "label": "Haben", "numeric": True, "priority": "secondary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Hauptbuch-Buchungen einsehen.",
        prompts=['Welche Buchungen auf Konto 1200?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_kassenbuch_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/kassenbuch-liste", domain="finance", title="Kassenbuch",
        subtitle="Bargeldbestand je Kassentag", endpoint="/api/v1/pos/kassentag/abschluesse", row_route=None, bundle="finance",
        table_profile="financial",
        columns=[
            {"key": "datum", "label": "Datum", "sortable": True, "renderKind": "date", "priority": "primary"},
            {"key": "z_bon_nr", "label": "Beleg", "filterable": True, "priority": "primary"},
            {"key": "anfangsbestand", "label": "Anfangsbestand", "numeric": True, "renderKind": "currency", "priority": "primary"},
            {"key": "umsatz_bar", "label": "Bareinnahmen", "numeric": True, "renderKind": "currency", "priority": "primary"},
            {"key": "einlagen", "label": "Einlagen", "numeric": True, "renderKind": "currency", "priority": "secondary"},
            {"key": "entnahmen", "label": "Entnahmen", "numeric": True, "renderKind": "currency", "priority": "secondary"},
            {"key": "differenz", "label": "Differenz", "numeric": True, "renderKind": "currency", "priority": "secondary"},
            {"key": "gezaehlt", "label": "Endbestand", "numeric": True, "renderKind": "currency", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Kassenbuch: Anfangsbestand, Einnahmen, Einlagen, Entnahmen und Endbestand je Kassentag.",
        prompts=['Zeige das Kassenbuch dieses Monats.'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_kreditoren_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/kreditoren-liste", domain="finance", title="Kreditoren OP",
        subtitle="Offene Posten Kreditoren", endpoint="/api/v1/finance/open-items?typ=kreditor", row_route="/belege/purchase_invoice/{id}", bundle="finance",
        table_profile="financial",
        columns=[
            {"key": "rechnungsnr", "label": "Rechnung", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "offen", "label": "Offen", "numeric": True, "renderKind": "currency", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Offene Kreditorenposten finden.",
        prompts=['Welche Verbindlichkeiten sind faellig?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_schnittstelle_fibu_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/schnittstelle-fibu-liste", domain="finance", title="FIBU-Schnittstelle",
        subtitle="Buchungsuebergabe Exporte", endpoint="/api/v1/finance/connectors/profiles", row_route=None, bundle="finance",
        columns=[
            {"key": "typ", "label": "Typ", "filterable": True, "priority": "primary"},
            {"key": "status", "label": "Status", "filterable": True, "renderKind": "status", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="FIBU-Schnittstellen-Exporte verfolgen.",
        prompts=['Welcher Export ist fehlgeschlagen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )
def build_fibu_verbindlichkeiten_liste() -> dict[str, Any]:
    return _liste(
        screen_id="fibu/verbindlichkeiten-liste", domain="finance", title="Verbindlichkeiten",
        subtitle="Offene Verbindlichkeiten", endpoint="/api/v1/finance/open-items?typ=kreditor", row_route="/fibu/verbindlichkeit/{id}", bundle="finance",
        table_profile="financial",
        columns=[
            {"key": "rechnungsNr", "label": "Rechnung", "filterable": True, "priority": "primary"},
            {"key": "lieferant", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "offen", "label": "Offen", "numeric": True, "renderKind": "currency", "priority": "primary"},
        ],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Verbindlichkeiten finden.",
        prompts=['Welche Verbindlichkeiten sind offen?'],
        no_workflow="Listenmaske ohne eigenen Ablauf; Status steht am Datensatz.",
    )


LISTEN_SCREEN_BUILDERS = {
    "einkauf/anfragen": build_einkauf_anfragen_liste,
    "einkauf/angebote": build_einkauf_angebote_liste,
    "einkauf/anlieferavis-liste": build_einkauf_anlieferavis_liste,
    "einkauf/auftragsbestaetigungen": build_einkauf_auftragsbestaetigungen_liste,
    "einkauf/lieferanten": build_einkauf_lieferanten_liste,
    "agrar/saatgut-liste": build_agrar_saatgut_liste,
    "agrar/duenger-liste": build_agrar_duenger_liste,
    "futtermittel/einzelfuttermittel-liste": build_futtermittel_einzelfuttermittel_liste,
    "futtermittel/mischfuttermittel-liste": build_futtermittel_mischfuttermittel_liste,
    "finance/debitoren-liste": build_finance_debitoren_liste,
    "finance/kreditoren-liste": build_finance_kreditoren_liste,
    "crm/kampagnen-liste": build_crm_kampagnen_liste,
    "crm/kampagnenvorlagen-liste": build_crm_kampagnenvorlagen_liste,
    "crm/einwilligungen-liste": build_crm_einwilligungen_liste,
    "crm/partner-klaerfaelle-liste": build_crm_partner_klaerfaelle_liste,
    "crm/dsgvo-anfragen-liste": build_dsgvo_anfragen_liste,
    "crm/segmente-liste": build_crm_segmente_liste,
    "crm/opportunities-liste": build_crm_opportunities_liste,
    "agrar/psm-liste": build_agrar_psm_liste,
    "artikel/liste": build_artikel_liste,
    "finance/wechselkurse": build_finance_wechselkurse_liste,
    "finance/buchungsvorlagen": build_finance_buchungsvorlagen_liste,
    "einkauf/warengruppen": build_einkauf_warengruppen_liste,
    _DAUERAUFTRAEGE_LISTE: build_verkauf_dauerauftraege_liste,
    "einkauf/funktionale-gruppen": build_einkauf_funktionale_gruppen_liste,
    _KATALOGQUELLEN: build_einkauf_katalogquellen_liste,
    _KATALOG_IMPORTLAEUFE: build_einkauf_katalog_importlaeufe_liste,
    _KATALOG_EINTRAEGE: build_einkauf_katalog_eintraege_liste,
    _KATALOG_RECHTEANFRAGEN: build_einkauf_katalog_rechteanfragen_liste,
    _KATALOG_DATEIQUELLEN: build_einkauf_katalog_dateiquellen_liste,
    _KATALOG_ABGLEICH: build_einkauf_katalog_abgleich_liste,
    _KATALOG_VORSCHLAEGE: build_einkauf_katalog_aenderungsvorschlaege_liste,
    _KATALOG_LIEFERANTENPREISE: build_einkauf_katalog_lieferantenpreise_liste,
    _KATALOG_SORTENGEBUEHREN: build_einkauf_katalog_sortengebuehren_liste,
    _PSM_FRISTEN: build_einkauf_psm_fristen_liste,
    _PSM_FAELLIG: build_einkauf_psm_faellig_liste,
    _MERKMALE: build_lager_merkmale_liste,
    _ARTIKELVORLAGEN: build_lager_artikelvorlagen_liste,
    _VORLAGEN_VORSCHAU: build_lager_artikelvorlagen_vorschau_liste,
    "einkauf/zahlungsbedingungen": build_einkauf_zahlungsbedingungen_liste,
    "crm/wiedervorlagen": build_crm_wiedervorlagen_liste,
    "charge/liste": build_chargen_liste,
    "personal/mitarbeiter-liste": build_personal_mitarbeiter_liste,
    "versicherungen/liste": build_versicherungen_liste,
    "wartung/anlagen-liste": build_wartung_anlagen_liste,
    "projekte/liste": build_projekte_liste,
    "labor/proben-liste": build_labor_proben_liste,
    "foerderung/liste": build_foerder_antraege_liste,
    "schaeden/liste": build_schaeden_liste,
    "admin/benutzer-liste": build_admin_benutzer_liste,
    "compliance/pcn-liste": build_compliance_pcn_liste,
    "personal/stundenzettel-liste": build_personal_stundenzettel_liste,
    "agrar/biostimulanzien-liste": build_agrar_biostimulanzien_liste,
    "agrar/ernte-liste": build_agrar_ernte_liste,
    "agrar/kulturpflanzen-liste": build_agrar_kulturpflanzen_liste,
    "zertifikate/liste": build_zertifikate_liste,
    "benachrichtigungen/liste": build_benachrichtigungen_liste,
    "qualitaet/labor-liste": build_qualitaet_labor_liste,
    "crm/kontakte-liste": build_crm_kontakte_liste,
    "crm/betriebsprofile-liste": build_crm_betriebsprofile_liste,
    "service/anfragen-liste": build_service_anfragen_liste,
    "compliance/enni-meldungen-liste": build_compliance_enni_meldungen_liste,
    "qualitaet/reklamationen-liste": build_qualitaet_reklamationen_liste,
    "crm/kunden-liste": build_crm_kunden_liste,
    "crm/lieferanten-liste": build_crm_lieferanten_liste,
    "banken/konten-liste": build_banken_konten_liste,
    "dokumente/ablage-liste": build_dokumente_ablage_liste,
    "vertrag/rahmenvertraege-liste": build_vertrag_rahmenvertraege_liste,
    "tankstelle/zapfungen-liste": build_tankstelle_zapfungen_liste,
    "waage/liste": build_waage_liste,
    "compliance/cross-compliance-liste": build_compliance_cross_compliance_liste,
    "compliance/zulassungen-liste": build_compliance_zulassungen_liste,
    "compliance/vvvo-liste": build_compliance_vvvo_liste,
    "compliance/sachkunde-liste": build_compliance_sachkunde_liste,
    "compliance/saatgut-nachbau-liste": build_compliance_saatgut_nachbau_liste,
    "admin/audit-log-liste": build_admin_audit_log_liste,
    "admin/webhooks-liste": build_admin_webhooks_liste,
    "agrar/zinsabrechnung": build_agrar_zinsabrechnung_liste,
    "agrar/sammelabrechnung": build_agrar_sammelabrechnung_liste,
    "agrar/annahmen-qualitaet-nachtrag": build_agrar_qualitaet_nachtrag_liste,
    "agrar/erntefenster-konfig": build_agrar_erntefenster_konfig_liste,
    "agrar/milchvieh-crosssell": build_agrar_milchvieh_crosssell_cockpit,
    "agrar/kunden-schlagkartei": build_agrar_kunden_schlagkartei_workbench,
    "agrar/milchvieh-karte": build_agrar_milchvieh_karte_workbench,
    "agrar/ernte-annahme-erfassung": build_agrar_ernte_annahme_erfassung_workbench,
    "annahme/abrechnung": build_annahme_abrechnung_workbench,
    "lager/materialfluss": build_lager_materialfluss_workbench,
    "konditionen/konditionssystem": build_konditionen_konditionssystem_workbench,
    "fuhrpark/fahrzeug-vertiefung": build_fuhrpark_fahrzeug_vertiefung_workbench,
    "admin/externe-gates": build_admin_externe_gates_cockpit,
    "admin/control-center/agent-ops": build_admin_control_center_agent_ops_workbench,
    "admin/control-center/superglue": build_admin_control_center_superglue_workbench,
    "admin-suite": build_admin_suite_home_cockpit,
    "admin-suite/connectors": build_admin_suite_connectors_liste,
    "admin-suite/devices": build_admin_suite_devices_liste,
    "admin-suite/operations": build_admin_suite_operations_liste,
    "admin-suite/compliance": build_admin_suite_compliance_liste,
    "admin-suite/system-status": build_admin_suite_system_status_liste,
    "admin-suite/diagnostics": build_admin_suite_diagnostics_liste,
    "admin-suite/setup": build_admin_suite_setup_liste,
    "admin-suite/standardartikel": build_admin_suite_standardartikel_liste,
    "admin-suite/branchenprofil-warengruppen": build_admin_suite_branchenprofil_warengruppen_liste,
    "admin-suite/migration": build_admin_suite_migration_cockpit,
    "admin-suite/security": build_admin_suite_security_cockpit,
    "admin-suite/ki-anbieter": build_admin_suite_ki_anbieter_cockpit,
    "admin-suite/connectoren": build_admin_suite_connectoren_cockpit,
    "admin-suite/pos-fiscalization": build_admin_suite_pos_fiscalization_cockpit,
    "kontrakte/mengenzeitraeume": build_kontrakte_mengenzeitraeume_liste,
    "agrar/feldbuch-massnahmen-liste": build_agrar_feldbuch_massnahmen_liste,
    "agrar/feldbuch-schlagkartei-liste": build_agrar_feldbuch_schlagkartei_liste,
    "agrar/saatzucht-partien-liste": build_agrar_saatzucht_partien_liste,
    "agrar/vermehrungsvertraege-liste": build_agrar_vermehrungsvertraege_liste,
    "compliance/gelangensbestaetigung-liste": build_compliance_gelangensbestaetigung_liste,
    "compliance/intrastat-liste": build_compliance_intrastat_liste,
    "compliance/lksg-liste": build_compliance_lksg_liste,
    "compliance/qs-checkliste-liste": build_compliance_qs_checkliste_liste,
    "crm/aktivitaeten-liste": build_crm_aktivitaeten_liste,
    "crm/leads-liste": build_crm_leads_liste,
    "einkauf/frachtauftraege-liste": build_einkauf_frachtauftraege_liste,
    "fibu/buchungsjournal-liste": build_fibu_buchungsjournal_liste,
    "fibu/kontenplan-liste": build_fibu_kontenplan_liste,
    "fibu/kostenstellen-liste": build_fibu_kostenstellen_liste,
    "fibu/offene-posten-liste": build_fibu_offene_posten_liste,
    "fibu/zahlungseingaenge-liste": build_fibu_zahlungseingaenge_liste,
    "fibu/zahlungslaeufe-liste": build_fibu_zahlungslaeufe_liste,
    "finance/audit-trail-liste": build_finance_audit_trail_liste,
    "finance/payment-matching-liste": build_finance_payment_matching_liste,
    "finance/periods-liste": build_finance_periods_liste,
    "finance/skonto-optimizer-liste": build_finance_skonto_optimizer_liste,
    "fuhrpark/fahrzeuge-liste": build_fuhrpark_fahrzeuge_liste,
    "fuhrpark/rechnungen-liste": build_fuhrpark_rechnungen_liste,
    "genossenschaft/mitglieder-liste": build_genossenschaft_mitglieder_liste,
    "kontrakte/kontraktklassen-liste": build_kontrakte_kontraktklassen_liste,
    "lager/inventur-liste": build_lager_inventur_liste,
    "lager/lagerbewegungen-liste": build_lager_lagerbewegungen_liste,
    "lager/umlagerung": build_lager_umlagerung,
    "lager/partiestamm-liste": build_lager_partiestamm_liste,
    "lager/silo-uebersicht-liste": build_lager_silo_uebersicht_liste,
    "personal/zeiterfassung-liste": build_personal_zeiterfassung_liste,
    "qualitaet/ausnahmen-liste": build_qualitaet_ausnahmen_liste,
    "transporte/fahrer-liste": build_transporte_fahrer_liste,
    "verladung/liste": build_verladung_liste,
    "waage/hofliste": build_waage_hofliste_liste,
    "waage/waagen-liste": build_waage_waagen_liste,
    "waage/wiegungen-liste": build_waage_wiegungen_liste,
    "agrar/bodenproben-liste": build_agrar_bodenproben_liste,
    "agrar/ernte-annahme-energiemais-liste": build_agrar_ernte_annahme_energiemais_liste,
    "agrar/feldbuch-flurstueck-kataster-liste": build_agrar_feldbuch_flurstueck_kataster_liste,
    "agrar/kultur-stamm-liste": build_agrar_kultur_stamm_liste,
    "agrar/maschinen-auslastung-liste": build_agrar_maschinen_auslastung_liste,
    "agrar/nachhaltigkeit-eudr-liste": build_agrar_nachhaltigkeit_eudr_liste,
    "agrar/pflanzenschutz-applikationen-liste": build_agrar_pflanzenschutz_applikationen_liste,
    "agrar/psm-abgabedokumentation-liste": build_agrar_psm_abgabedokumentation_liste,
    "agrar/psm-beratung-liste": build_agrar_psm_beratung_liste,
    "agrar/psm-sachkunde-register-liste": build_agrar_psm_sachkunde_register_liste,
    _SAATGUT_AUFZEICHNUNGEN: build_agrar_saatgut_aufzeichnungen_liste,
    _SAATGUT_LIZENZABRECHNUNG: build_agrar_saatgut_lizenzabrechnung_liste,
    "agrar/psm-wasserschutz-liste": build_agrar_psm_wasserschutz_liste,
    "agrar/saatgut-bestellungen-liste": build_agrar_saatgut_bestellungen_liste,
    "agrar/saatgut-sortenregister-liste": build_agrar_saatgut_sortenregister_liste,
    "agrar/schlaege-liste": build_agrar_schlaege_liste,
    "agrar/schlaege-karte-liste": build_agrar_schlaege_karte_liste,
    "agrar/schlaege-kulturhistorie-liste": build_agrar_schlaege_kulturhistorie_liste,
    "agrar/vertrag-kontingente-liste": build_agrar_vertrag_kontingente_liste,
    "charge/wareneingang-liste": build_charge_wareneingang_liste,
    "compliance/bvl-umsatzmeldung-liste": build_compliance_bvl_umsatzmeldung_liste,
    "compliance/eudr-compliance-liste": build_compliance_eudr_compliance_liste,
    "compliance/export-pruefung-liste": build_compliance_export_pruefung_liste,
    "compliance/gefahrstoff-doku-liste": build_compliance_gefahrstoff_doku_liste,
    "controlling/plan-ist-liste": build_controlling_plan_ist_liste,
    "crm/contact-detail-liste": build_crm_contact_detail_liste,
    "crm/kontakt-management-liste": build_crm_kontakt_management_liste,
    "einkauf/anfragen-create-liste": build_einkauf_anfragen_create_liste,
    "einkauf/angebote-vergleich-liste": build_einkauf_angebote_vergleich_liste,
    "einkauf/dienstleistungen-haltung-liste": build_einkauf_dienstleistungen_haltung_liste,
    "einkauf/einkauf-vorgang-liste": build_einkauf_einkauf_vorgang_liste,
    "einkauf/kontrakte-service-liste": build_einkauf_kontrakte_service_liste,
    "einkauf/rechnung-abgleich-liste": build_einkauf_rechnung_abgleich_liste,
    "einkauf/retouren-liste": build_einkauf_retouren_liste,
    "etiketten/druck-liste": build_etiketten_druck_liste,
    "export/intrastat-meldung-liste": build_export_intrastat_meldung_liste,
    "export/umsatzsteuer-voranmeldung-liste": build_export_umsatzsteuer_voranmeldung_liste,
    "fibu/anlagen-liste": build_fibu_anlagen_liste,
    "fibu/debitoren-liste": build_fibu_debitoren_liste,
    "fibu/hauptbuch-liste": build_fibu_hauptbuch_liste,
    "fibu/kassenbuch-liste": build_fibu_kassenbuch_liste,
    "fibu/kreditoren-liste": build_fibu_kreditoren_liste,
    "fibu/schnittstelle-fibu-liste": build_fibu_schnittstelle_fibu_liste,
    "fibu/verbindlichkeiten-liste": build_fibu_verbindlichkeiten_liste,
}


LISTEN_SCREEN_BUILDERS.update(ADMIN_OPS_THIN_BUILDERS)

LISTEN_ROUTEN = {"einkauf/anfragen": "/einkauf/anfragen", "einkauf/angebote": "/einkauf/angebote",
                "einkauf/anlieferavis-liste": "/einkauf/anlieferavis",
                "einkauf/auftragsbestaetigungen": "/einkauf/auftragsbestaetigungen",
                "einkauf/lieferanten": "/einkauf/lieferanten",
                "agrar/saatgut-liste": "/agrar/saatgut",
                "agrar/duenger-liste": "/agrar/duenger",
                "futtermittel/einzelfuttermittel-liste": "/futtermittel/einzelfuttermittel-liste",
                "futtermittel/mischfuttermittel-liste": "/futtermittel/mischfuttermittel-liste",
                "finance/debitoren-liste": "/finance/debitoren-liste",
                "finance/kreditoren-liste": "/finance/kreditoren",
                "crm/kampagnen-liste": "/crm/campaigns",
                "crm/kampagnenvorlagen-liste": "/crm/campaign-templates",
                "crm/einwilligungen-liste": "/crm/consents",
                "crm/partner-klaerfaelle-liste": "/crm/partner-klaerfaelle",
                "crm/dsgvo-anfragen-liste": "/crm/gdpr-requests",
                "crm/segmente-liste": "/crm/segments",
                "crm/opportunities-liste": "/crm/opportunities",
                "agrar/psm-liste": "/agrar/psm",
                "artikel/liste": "/artikel",
                "finance/wechselkurse": "/finance/wechselkurse",
                "finance/buchungsvorlagen": "/finance/buchungsvorlagen",
                "einkauf/warengruppen": "/einkauf/warengruppen",
                _DAUERAUFTRAEGE_LISTE: "/" + _DAUERAUFTRAEGE_LISTE,
                "einkauf/funktionale-gruppen": "/einkauf/funktionale-gruppen",
                _KATALOGQUELLEN: "/" + _KATALOGQUELLEN,
                _KATALOG_IMPORTLAEUFE: "/" + _KATALOG_IMPORTLAEUFE,
                _KATALOG_EINTRAEGE: "/" + _KATALOG_EINTRAEGE,
                _KATALOG_RECHTEANFRAGEN: "/" + _KATALOG_RECHTEANFRAGEN,
                _KATALOG_DATEIQUELLEN: "/" + _KATALOG_DATEIQUELLEN,
                _KATALOG_ABGLEICH: "/" + _KATALOG_ABGLEICH,
                _KATALOG_VORSCHLAEGE: "/" + _KATALOG_VORSCHLAEGE,
                _KATALOG_LIEFERANTENPREISE: "/" + _KATALOG_LIEFERANTENPREISE,
                _KATALOG_SORTENGEBUEHREN: "/" + _KATALOG_SORTENGEBUEHREN,
                _PSM_FRISTEN: "/" + _PSM_FRISTEN,
                _PSM_FAELLIG: "/" + _PSM_FAELLIG,
                _MERKMALE: "/" + _MERKMALE,
                _ARTIKELVORLAGEN: "/" + _ARTIKELVORLAGEN,
                _VORLAGEN_VORSCHAU: "/" + _VORLAGEN_VORSCHAU,
                "einkauf/zahlungsbedingungen": "/einkauf/zahlungsbedingungen",
                "crm/wiedervorlagen": "/crm/wiedervorlagen",
                "charge/liste": "/charge/liste",
                "personal/mitarbeiter-liste": "/personal/mitarbeiter",
                "versicherungen/liste": "/versicherungen",
                "wartung/anlagen-liste": "/wartung/anlagen",
                "projekte/liste": "/projekte",
                "labor/proben-liste": "/labor/proben",
                "foerderung/liste": "/foerderung",
                "schaeden/liste": "/schaeden",
                "admin/benutzer-liste": "/admin/benutzer",
                "compliance/pcn-liste": "/compliance/pcn-liste",
                "personal/stundenzettel-liste": "/personal/stundenzettel-liste",
                "agrar/biostimulanzien-liste": "/agrar/biostimulanzien",
                "agrar/ernte-liste": "/agrar/ernte",
                "agrar/kulturpflanzen-liste": "/agrar/kulturpflanzen",
                "zertifikate/liste": "/zertifikate",
                "benachrichtigungen/liste": "/benachrichtigungen",
                "qualitaet/labor-liste": "/qualitaet/labor-liste",
                "crm/kontakte-liste": "/crm/kontakte-liste",
                "crm/betriebsprofile-liste": "/crm/betriebsprofile",
                "service/anfragen-liste": "/service/anfragen",
                "compliance/enni-meldungen-liste": "/compliance/enni-meldungen",
                "qualitaet/reklamationen-liste": "/qualitaet/reklamationen",
                "crm/kunden-liste": "/crm/kunden-liste",
                "crm/lieferanten-liste": "/crm/lieferanten-liste",
                "banken/konten-liste": "/banken/konten",
                "fuhrpark/rechnungen-liste": "/fuhrpark/fuhrpark-rechnungen",
                "agrar/feldbuch-massnahmen-liste": "/agrar/feldbuch/massnahmen",
                "agrar/saatzucht-partien-liste": "/agrar/saatzucht",
                "einkauf/frachtauftraege-liste": "/einkauf/frachtauftraege-eingang",
                "finance/payment-matching-liste": "/finance/payment-matching",
                "finance/bookings/new": "/finance/bookings/new",
                "dokumente/ablage-liste": "/dokumente/ablage",
                "vertrag/rahmenvertraege-liste": "/vertrag/rahmenvertraege",
                "tankstelle/zapfungen-liste": "/tankstelle/zapfungen",
                "waage/liste": "/waage/liste",
                "compliance/cross-compliance-liste": "/compliance/cross-compliance",
                "compliance/zulassungen-liste": "/compliance/zulassungen-register",
                "compliance/vvvo-liste": "/compliance/vvvo-register",
                "compliance/sachkunde-liste": "/compliance/sachkunde-register",
                "compliance/saatgut-nachbau-liste": "/compliance/saatgut-nachbau",
                "admin/audit-log-liste": "/admin/audit-log",
                "agrar/bodenproben-liste": "/agrar/bodenproben/liste",
                "agrar/ernte-annahme-energiemais-liste": "/agrar/ernte-annahme-energiemais",
                "agrar/zinsabrechnung": "/agrar/zinsabrechnung",
                "agrar/sammelabrechnung": "/agrar/sammelabrechnung",
                "agrar/annahmen-qualitaet-nachtrag": "/agrar/annahmen-qualitaet-nachtrag",
                "agrar/erntefenster-konfig": "/agrar/erntefenster-konfig",
                "agrar/milchvieh-crosssell": "/agrar/milchvieh-crosssell",
                "agrar/kunden-schlagkartei": "/agrar/kunden-schlagkartei",
                "agrar/milchvieh-karte": "/agrar/milchvieh-karte",
                "agrar/ernte-annahme-erfassung": "/agrar/ernte-annahme-erfassung",
                "annahme/abrechnung": "/annahme/abrechnung",
                "lager/materialfluss": "/lager/materialfluss",
                "konditionen/konditionssystem": "/konditionen/konditionssystem",
                "fuhrpark/fahrzeug-vertiefung": "/fuhrpark/fahrzeug-vertiefung",
                "admin/externe-gates": "/admin/externe-gates",
                "admin/control-center/agent-ops": "/admin/control-center/agent-ops",
                "admin/control-center/superglue": "/admin/control-center/superglue",
                "admin-suite": "/admin-suite",
                "admin-suite/connectors": "/admin-suite/connectors",
                "admin-suite/devices": "/admin-suite/devices",
                "admin-suite/operations": "/admin-suite/operations",
                "admin-suite/compliance": "/admin-suite/compliance",
                "admin-suite/system-status": "/admin-suite/system-status",
                "admin-suite/diagnostics": "/admin-suite/diagnostics",
                "admin-suite/setup": "/admin-suite/setup",
                "admin-suite/standardartikel": "/admin-suite/standardartikel",
                "admin-suite/branchenprofil-warengruppen": "/admin-suite/branchenprofil-warengruppen",
                "admin-suite/migration": "/admin-suite/migration",
                "admin-suite/security": "/admin-suite/security",
                "admin-suite/ki-anbieter": "/admin-suite/ki-anbieter",
                "admin-suite/connectoren": "/admin-suite/connectoren",
                "admin-suite/pos-fiscalization": "/admin-suite/pos-fiscalization",
                "kontrakte/mengenzeitraeume": "/kontrakte/mengenzeitraeume",
                "agrar/feldbuch-schlagkartei-liste": "/agrar/feldbuch/ackerschlagkartei",
                "agrar/feldbuch-flurstueck-kataster-liste": "/agrar/feldbuch/flurstueck-kataster",
                "agrar/kultur-stamm-liste": "/agrar/kultur-stamm",
                "agrar/maschinen-auslastung-liste": "/agrar/maschinen-auslastung",
                "agrar/nachhaltigkeit-eudr-liste": "/agrar/nachhaltigkeit-eudr",
                "agrar/pflanzenschutz-applikationen-liste": "/agrar/pflanzenschutz-applikationen",
                "agrar/psm-abgabedokumentation-liste": "/agrar/psm/abgabedokumentation",
                "agrar/psm-beratung-liste": "/agrar/psm/beratung",
                "agrar/psm-sachkunde-register-liste": "/agrar/psm/sachkunde-register",
                "agrar/psm-wasserschutz-liste": "/agrar/psm/wasserschutz",
                "agrar/saatgut-bestellungen-liste": "/agrar/saatgut/bestellungen",
                "agrar/saatgut-sortenregister-liste": "/agrar/saatgut/sortenregister",
                "agrar/schlaege-liste": "/agrar/schlaege",
                "agrar/schlaege-karte-liste": "/agrar/schlaege/karte",
                "agrar/schlaege-kulturhistorie-liste": "/agrar/schlaege/kulturhistorie",
                "agrar/vertrag-kontingente-liste": "/agrar/vertrag-kontingente",
                "charge/wareneingang-liste": "/charge/wareneingang",
                "compliance/bvl-umsatzmeldung-liste": "/compliance/bvl-umsatzmeldung",
                "compliance/eudr-compliance-liste": "/compliance/eudr-compliance",
                "compliance/export-pruefung-liste": "/compliance/export-pruefung",
                "compliance/gefahrstoff-doku-liste": "/compliance/gefahrstoff-doku",
                "compliance/qs-checkliste-liste": "/compliance/qs-checkliste",
                "controlling/plan-ist-liste": "/controlling/plan-ist",
                "crm/contact-detail-liste": "/crm/contact-detail",
                "crm/kontakt-management-liste": "/crm/kontakt-management",
                "crm/leads-liste": "/crm/lead-detail",
                "einkauf/anfragen-create-liste": "/einkauf/anfragen-create",
                "einkauf/angebote-vergleich-liste": "/einkauf/angebote-vergleich",
                "einkauf/bestellvorschlaege-liste": "/einkauf/bestellvorschlaege",
                "einkauf/dienstleistungen-haltung-liste": "/einkauf/dienstleistungen-haltung",
                "einkauf/einkauf-vorgang-liste": "/einkauf/vorgang",
                "einkauf/kontrakte-service-liste": "/einkauf/kontrakte-service",
                "einkauf/rechnung-abgleich-liste": "/einkauf/rechnung-abgleich",
                "einkauf/retouren-liste": "/einkauf/retouren",
                "etiketten/druck-liste": "/etiketten/druck",
                "export/intrastat-meldung-liste": "/export/intrastat-meldung",
                "export/umsatzsteuer-voranmeldung-liste": "/export/umsatzsteuer-voranmeldung",
                "fibu/anlagen-liste": "/fibu/anlagen",
                "fibu/buchungsjournal-liste": "/fibu/buchungsjournal",
                "fibu/debitoren-liste": "/fibu/debitoren",
                "fibu/hauptbuch-liste": "/fibu/hauptbuch",
                "fibu/kassenbuch-liste": "/fibu/kassenbuch",
                "fibu/kostenstellen-liste": "/fibu/kostenstellenrechnung",
                "fibu/kreditoren-liste": "/fibu/kreditoren",
                "fibu/offene-posten-liste": "/fibu/offene-posten",
                "fibu/schnittstelle-fibu-liste": "/fibu/schnittstelle-fibu",
                "fibu/verbindlichkeiten-liste": "/fibu/verbindlichkeiten",
                "fibu/zahlungslaeufe-liste": "/fibu/zahlungslaeufe"}
LISTEN_ROUTEN.update(ADMIN_OPS_THIN_ROUTEN)
LISTEN_SYNONYME = {"admin/GapPipelineConsole": ["admin/gap-pipeline", "gap-pipeline", "gap pipeline"],
                   "agrar/zinsabrechnung": ["zinsabrechnung", "zib", "kontraktzinsen"],
                   "agrar/sammelabrechnung": ["sammelabrechnung", "rohware sammelabrechnung", "ernte sammeln"],
                   "agrar/annahmen-qualitaet-nachtrag": ["qualitaets nachtrag", "laborbuch nachtrag", "fehlende qualitaet"],
                   "agrar/erntefenster-konfig": ["erntefenster", "erntekampagne", "saisonale kampagne"],
                   "agrar/milchvieh-crosssell": ["milchvieh cross sell", "kraftfutter potenzial", "hygiene bedarf"],
                   "kontrakte/mengenzeitraeume": ["mengenzeitraum", "zu abschlag", "abnahme staffel"],
                   "einkauf/anfragen": ["anfragen", "bedarfsanforderungen", "banf"],
                   "einkauf/angebote": ["angebote", "lieferantenangebote", "preisvergleich"],
                   "einkauf/anlieferavis-liste": ["avise", "lieferavise", "anlieferungen"],
                   "einkauf/auftragsbestaetigungen": ["auftragsbestaetigungen", "ab", "ordrsp"],
                   "einkauf/lieferanten": ["lieferanten", "lieferantenliste", "kreditoren einkauf"],
                   "beleg-liste/purchase-order": ["bestellungen", "einkaufsbestellungen", "po"],
                   "agrar/saatgut-liste": ["saatgut", "sorten", "saatgutliste"],
                   "agrar/duenger-liste": ["duenger", "duengemittel", "duengerliste"],
                   "futtermittel/einzelfuttermittel-liste": ["einzelfuttermittel", "futterkatalog", "futtermittel"],
                   "futtermittel/mischfuttermittel-liste": ["mischfuttermittel", "mischfutter", "kraftfutter"],
                   "finance/debitoren-liste": ["debitoren", "debitorenliste", "forderungen"],
                   "finance/kreditoren-liste": ["kreditoren", "kreditorenliste", "verbindlichkeiten stamm"],
                   "crm/kampagnen-liste": ["kampagnen", "marketing", "campaigns", "marketing kampagnen", "werbekampagnen"],
                   "crm/kampagnenvorlagen-liste": ["kampagnenvorlagen", "vorlagen", "templates"],
                   "crm/einwilligungen-liste": ["einwilligungen", "consent", "opt-in"],
                   "crm/partner-klaerfaelle-liste": ["partner-klaerfaelle", "partnerzuordnung", "dubletten"],
                   "crm/dsgvo-anfragen-liste": ["dsgvo-anfragen", "betroffenenanfragen", "gdpr"],
                   "crm/segmente-liste": ["segmente", "kundensegmente", "zielgruppen"],
                   "crm/opportunities-liste": ["verkaufschancen", "opportunities", "pipeline"],
                   "agrar/psm-liste": ["psm", "pflanzenschutzmittel", "pflanzenschutz"],
                   "artikel/liste": ["artikel", "artikelstamm", "produkte"],
                   "charge/liste": ["chargen", "partien", "lose"],
                   "personal/mitarbeiter-liste": ["mitarbeiter", "mitarbeitende", "personal"],
                   "versicherungen/liste": ["versicherungen", "policen", "versicherungsvertraege"],
                   "wartung/anlagen-liste": ["wartung", "anlagen", "instandhaltung"],
                   "projekte/liste": ["projekte", "projektliste", "vorhaben"],
                   "labor/proben-liste": ["laborproben", "proben", "labor"],
                   "foerderung/liste": ["foerderantraege", "foerderung", "antraege"],
                   "schaeden/liste": ["schaeden", "schadenmeldungen", "versicherungsschaeden"],
                   "admin/benutzer-liste": ["benutzer", "nutzer", "konten"],
                   "compliance/pcn-liste": ["pcn", "ufi", "giftinformation"],
                   "personal/stundenzettel-liste": ["stundenzettel", "fahrerzeiten", "arbeitszeit"],
                   "agrar/biostimulanzien-liste": ["biostimulanzien", "agrarprodukte", "stimulanzien"],
                   "agrar/ernte-liste": ["ernte", "ernten", "ernteliste"],
                   "agrar/kulturpflanzen-liste": ["kulturpflanzen", "kulturen", "fruchtfolge"],
                   "zertifikate/liste": ["zertifikate", "zertifizierung", "qs nachweis"],
                   "benachrichtigungen/liste": ["benachrichtigungen", "hinweise", "warnungen inbox"],
                   "qualitaet/labor-liste": ["laborauftraege", "labor liste", "analysenauftrag"],
                   "crm/kontakte-liste": ["kontakte", "ansprechpartner", "kontaktliste"],
                   "crm/betriebsprofile-liste": ["betriebsprofile", "landwirt", "farm profile"],
                   "beleg-liste/sales-offer": ["verkaufsangebote", "kundenangebote", "sales offers"],
                   "beleg-liste/sales-order": ["verkaufsauftraege", "kundenauftraege", "sales orders", "verkaufsauftrag",
                                               "auftrag", "kundenauftrag"],
                   "beleg-liste/sales-delivery": ["lieferscheine", "auslieferungen", "delivery notes", "lieferschein",
                                                  "lieferung", "warenausgang"],
                   "beleg-liste/purchase-invoice": ["rechnungseingang", "eingangsrechnungen", "ap liste"],
                   "service/anfragen-liste": ["service", "tickets", "serviceanfragen"],
                   "compliance/enni-meldungen-liste": ["enni", "duengemeldung", "naehrstoffmeldung"],
                   "qualitaet/reklamationen-liste": ["reklamationen", "beanstandungen", "maengel"],
                   "crm/kunden-liste": ["kundenliste", "kundenstamm", "kunden"],
                   "crm/lieferanten-liste": ["lieferantenliste", "lieferanten crm", "einkaufspartner"],
                   "banken/konten-liste": ["bankkonten", "hausbank", "konten"],
                   "dokumente/ablage-liste": ["dokumentenablage", "dms ablage", "dokumente"],
                   "vertrag/rahmenvertraege-liste": ["rahmenvertraege", "kontrakt rahmen", "restmenge"],
                   "tankstelle/zapfungen-liste": ["tankstelle", "zapfungen", "diesel zapfung"],
                   "waage/liste": ["waagen", "eichung", "brueckenwaage"],
                   "compliance/cross-compliance-liste": ["cross compliance", "direktzahlungen", "gaep"],
                   "compliance/zulassungen-liste": ["zulassungsregister", "produktzulassung"],
                   "compliance/vvvo-liste": ["vvvo register", "tierhaltung register"],
                   "compliance/sachkunde-liste": ["sachkundenachweis", "psm sachkunde"],
                   "compliance/saatgut-nachbau-liste": ["saatgut nachbau", "nachbauflaeche"],
                   "admin/audit-log-liste": ['audit-log', 'audit-log'],
                   "agrar/bodenproben-liste": ['Bodenproben', 'bodenproben-liste'],
                   "agrar/ernte-annahme-energiemais-liste": ['Ernte Annahme Energiemais', 'ernte-annahme-energiemais-liste'],
                   "agrar/feldbuch-schlagkartei-liste": ['Ackerschlagkartei', 'feldbuch-schlagkartei-liste'],
                   "agrar/feldbuch-flurstueck-kataster-liste": ['Flurstueck-Kataster', 'feldbuch-flurstueck-kataster-liste'],
                   "agrar/kultur-stamm-liste": ['Kulturen', 'kultur-stamm-liste'],
                   "agrar/maschinen-auslastung-liste": ['Maschinenauslastung', 'maschinen-auslastung-liste'],
                   "agrar/nachhaltigkeit-eudr-liste": ['EUDR Nachhaltigkeit', 'nachhaltigkeit-eudr-liste'],
                   "agrar/pflanzenschutz-applikationen-liste": ['Pflanzenschutz-Applikationen', 'pflanzenschutz-applikationen-liste'],
                   "agrar/psm-abgabedokumentation-liste": ['PSM Abgabedokumentation', 'psm-abgabedokumentation-liste'],
                   "agrar/psm-beratung-liste": ['PSM Beratung', 'psm-beratung-liste'],
                   "agrar/psm-sachkunde-register-liste": ['PSM Sachkunde', 'psm-sachkunde-register-liste'],
                   "agrar/psm-wasserschutz-liste": ['Wasserschutz', 'psm-wasserschutz-liste'],
                   "agrar/saatgut-bestellungen-liste": ['Saatgut-Bestellungen', 'saatgut-bestellungen-liste'],
                   "agrar/saatgut-sortenregister-liste": ['Sortenregister', 'saatgut-sortenregister-liste'],
                   "agrar/schlaege-liste": ['Schlaege', 'schlaege-liste'],
                   "agrar/schlaege-karte-liste": ['Schlagkarte', 'schlaege-karte-liste'],
                   "agrar/schlaege-kulturhistorie-liste": ['Kulturhistorie', 'schlaege-kulturhistorie-liste'],
                   "agrar/vertrag-kontingente-liste": ['Vertrag-Kontingente', 'vertrag-kontingente-liste'],
                   "charge/wareneingang-liste": ['Wareneingang Chargen', 'wareneingang-liste'],
                   "compliance/bvl-umsatzmeldung-liste": ['BVL Umsatzmeldung', 'bvl-umsatzmeldung-liste'],
                   "compliance/eudr-compliance-liste": ['EUDR Compliance', 'eudr-compliance-liste'],
                   "compliance/export-pruefung-liste": ['Export-Pruefung', 'export-pruefung-liste'],
                   "compliance/gefahrstoff-doku-liste": ['Gefahrstoff-Doku', 'gefahrstoff-doku-liste'],
                   "compliance/qs-checkliste-liste": ['QS-Checkliste', 'qs-checkliste-liste'],
                   "controlling/plan-ist-liste": ['Plan-Ist', 'plan-ist-liste'],
                   "crm/contact-detail-liste": ['Kontakte', 'contact-detail-liste'],
                   "crm/kontakt-management-liste": ['Kontakt-Management', 'kontakt-management-liste'],
                   "crm/leads-liste": ['Leads', 'leads-liste'],
                   "einkauf/anfragen-create-liste": ['Anfragen', 'anfragen-create-liste'],
                   "einkauf/angebote-vergleich-liste": ['Angebotsvergleich', 'angebote-vergleich-liste'],
                   "einkauf/bestellvorschlaege-liste": ['Bestellvorschlaege', 'bestellvorschlaege-liste'],
                   "einkauf/dienstleistungen-haltung-liste": ['Dienstleistungen Haltung', 'dienstleistungen-haltung-liste'],
                   "einkauf/einkauf-vorgang-liste": ['Einkaufsvorgaenge', 'einkauf-vorgang-liste'],
                   "einkauf/kontrakte-service-liste": ['Kontrakte Service', 'kontrakte-service-liste'],
                   "einkauf/rechnung-abgleich-liste": ['Rechnungsabgleich', 'rechnung-abgleich-liste'],
                   "einkauf/retouren-liste": ['Retouren', 'retouren-liste'],
                   "etiketten/druck-liste": ['Etikettendruck', 'druck-liste'],
                   "export/intrastat-meldung-liste": ['Intrastat-Meldung', 'intrastat-meldung-liste'],
                   "export/umsatzsteuer-voranmeldung-liste": ['USt-Voranmeldung', 'umsatzsteuer-voranmeldung-liste'],
                   "fibu/anlagen-liste": ['Anlagen', 'anlagen-liste'],
                   "fibu/buchungsjournal-liste": ['Buchungsjournal', 'buchungsjournal-liste'],
                   "fibu/debitoren-liste": ['Debitoren OP', 'debitoren-liste'],
                   "fibu/hauptbuch-liste": ['Hauptbuch', 'hauptbuch-liste'],
                   "fibu/kassenbuch-liste": ['Kassenbuch', 'kassenbuch-liste'],
                   "fibu/kostenstellen-liste": ['Kostenstellen', 'kostenstellen-liste'],
                   "fibu/kreditoren-liste": ['Kreditoren OP', 'kreditoren-liste'],
                   "fibu/offene-posten-liste": ['Offene Posten', 'offene-posten-liste'],
                   "fibu/schnittstelle-fibu-liste": ['FIBU-Schnittstelle', 'schnittstelle-fibu-liste'],
                   "fibu/verbindlichkeiten-liste": ['Verbindlichkeiten', 'verbindlichkeiten-liste'],
                   "fibu/zahlungslaeufe-liste": ['Zahlungslaeufe', 'zahlungslaeufe-liste']}
