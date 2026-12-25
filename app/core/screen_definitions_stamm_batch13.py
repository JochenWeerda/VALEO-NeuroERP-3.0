"""Batch 13 Stamm-ObjectPage ScreenDefinitions (MASK-STUDIO-ROLLOUT)."""
from __future__ import annotations

from typing import Any

from app.core.screen_definitions_intake_weighing import (
    build_intake_quality,
    build_intake_registration,
    build_intake_rohware,
)

from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_export_action
from app.core.stamm_object_page_parent import (
    build_stamm_object_page,
    stamm_entity_source,
    stamm_kopf_tab,
)


#: Kopffelder aus der deklarierten Antwort des Endpunkts (Feldvertrag tests/test_mask_field_contracts.py).
#: Nicht aufgefuehrte Masken haben eine fachlich unpassende Quelle und stehen in der Feldvertrags-Altlast.
_KOPFFELDER: dict[str, tuple[tuple[str, str], ...]] = {
    "admin/berechtigungen-matrix": (("report_key", "Bericht"), ("can_view", "Ansehen"), ("can_export", "Export"), ("active", "Aktiv"),),
    "admin/zeitachsen-editor": (("process_key", "Prozess"), ("current_step", "Aktueller Schritt"), ("status", "Status"), ("active_blocker_count", "Offene Blocker"), ("updated_at", "Geaendert am"),),
    "agrar/ernte-annahme-abrechnung": (("acceptance_number", "Annahmenummer"), ("delivery_date", "Lieferdatum"), ("release_status", "Freigabe"), ("total_net_amount_eur", "Netto EUR"), ("total_gross_amount_eur", "Brutto EUR"), ("invoice_number", "Rechnung"),),
    "agrar/lieferschein-erstellen": (("lieferschein_nr", "Lieferschein"), ("lieferschein_datum", "Datum"), ("lieferant_name", "Lieferant"), ("netto_betrag", "Netto"), ("brutto_betrag", "Brutto"), ("erledigt", "Erledigt"),),
    "agrar/partie-historie": (("partie_nr", "Partie"), ("sorte_bezeichnung", "Sorte"), ("anerkennungsnr", "Anerkennung"), ("saatgutmenge_kg", "Menge kg"), ("keimfaehigkeit_prozent", "Keimfaehigkeit %"), ("status", "Status"),),
    "agrar/saatgut/abrechnung": (("artikelnummer", "Artikelnummer"), ("name", "Bezeichnung"), ("sorte", "Sorte"), ("zuechter", "Zuechter"), ("is_active", "Aktiv"),),
    "agrar/saatgut/formular": (("artikelnummer", "Artikelnummer"), ("name", "Bezeichnung"), ("art", "Art"), ("sorte", "Sorte"), ("zulassungsnummer", "Zulassung"), ("tkm", "TKM"), ("keimfaehigkeit", "Keimfaehigkeit"),),
    "agrar/saatgut/royalties": (("artikelnummer", "Artikelnummer"), ("name", "Bezeichnung"), ("sorte", "Sorte"), ("zuechter", "Zuechter"), ("bsa_zulassung", "BSA-Zulassung"),),
    "agrar/schlaege/saat": (("artikelnummer", "Artikelnummer"), ("name", "Saatgut"), ("sorte", "Sorte"), ("aussaatstaerke", "Aussaatstaerke"), ("tkm", "TKM"),),
    "agrar/sorten-vermehrung": (("vertrag_nr", "Vertrag"), ("sorte_bezeichnung", "Sorte"), ("kategorie", "Kategorie"), ("erntejahr", "Erntejahr"), ("anbauflaeche_ha", "Flaeche ha"), ("status", "Status"),),
    "agrar/wiegeschein-detail": (("ticket_number", "Wiegeschein"), ("weighing_date", "Datum"), ("vehicle_plate", "Kennzeichen"), ("gross_weight", "Brutto"), ("tare_weight", "Tara"), ("net_weight", "Netto"), ("status", "Status"),),
    "aktien/dividenden": (("mitglieds_nr", "Mitgliedsnummer"), ("name", "Name"), ("genossenschaftsanteile", "Anteile"), ("geschaeftsguthaben_eur", "Geschaeftsguthaben EUR"), ("status", "Status"),),
    "aktien/hauptversammlung": (("mitglieds_nr", "Mitgliedsnummer"), ("name", "Name"), ("genossenschaftsanteile", "Anteile"), ("status", "Status"),),
    "aktien/mitglieder": (("mitglieds_nr", "Mitgliedsnummer"), ("name", "Name"), ("eintrittsdatum", "Eintritt"), ("austrittsdatum", "Austritt"), ("genossenschaftsanteile", "Anteile"), ("status", "Status"),),
    "aktien/stimmrechte": (("mitglieds_nr", "Mitgliedsnummer"), ("name", "Name"), ("genossenschaftsanteile", "Anteile"), ("status", "Status"),),
    "aktien/zeichnungen": (("mitglieds_nr", "Mitgliedsnummer"), ("name", "Name"), ("genossenschaftsanteile", "Anteile"), ("anteilswert_eur", "Anteilswert EUR"), ("geschaeftsguthaben_eur", "Geschaeftsguthaben EUR"),),
    "analysis/what-if-simulator": (("report_type", "Berichtsart"), ("profile", "Profil"), ("source_ref", "Quelle"), ("created_at", "Erstellt am"),),
    "annahme/wiegeschein": (("ticket_number", "Wiegeschein"), ("weighing_date", "Datum"), ("vehicle_plate", "Kennzeichen"), ("gross_weight", "Brutto"), ("tare_weight", "Tara"), ("net_weight", "Netto"), ("status", "Status"),),
    "artikel/bestandsuebersicht": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("current_stock", "Bestand"), ("reserved_stock", "Reserviert"), ("available_stock", "Verfuegbar"), ("min_stock", "Mindestbestand"), ("unit", "Einheit"),),
    "artikel/chargen-pflicht": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("chargenpflicht", "Chargenpflicht"), ("mhd_erforderlich", "MHD erforderlich"), ("qs_pruefung_erforderlich", "QS-Pruefung"),),
    "artikel/ersatzteile": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("hersteller", "Hersteller"), ("category", "Kategorie"), ("unit", "Einheit"),),
    "artikel/gebinde": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("unit", "Einheit"), ("mengeneinheitengruppe_bezeichnung", "Mengeneinheitengruppe"), ("weight", "Gewicht"),),
    "artikel/gefahrgut": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("gefahrgutklasse", "Gefahrgutklasse"), ("gefahrgut_un_nummer", "UN-Nummer"), ("gefahrgut_verpackungsgruppe", "Verpackungsgruppe"),),
    "artikel/herkunft": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("herkunftsland", "Herkunftsland"), ("kennzeichnung_herkunft", "Herkunftskennzeichnung"), ("zolltarifnummer", "Zolltarifnummer"),),
    "artikel/kategorien": (("gruppe_nr", "Warengruppe"), ("bezeichnung", "Bezeichnung"), ("aktiv", "Aktiv"),),
    "artikel/konditionen": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("rabattfaehig", "Rabattfaehig"), ("skontofaehig", "Skontofaehig"), ("bonus_faehig", "Bonusfaehig"), ("sales_price", "VK-Preis"),),
    "artikel/lieferanten-artikel": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("hersteller", "Hersteller"), ("purchase_price", "EK-Preis"), ("currency", "Waehrung"),),
    "artikel/preisstaffeln": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("sales_price", "VK-Preis"), ("purchase_price", "EK-Preis"), ("kalkulation_preiseinheit", "Preiseinheit"), ("currency", "Waehrung"),),
    "artikel/qualitaetsmerkmale": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("qs_pruefung_erforderlich", "QS-Pruefung"), ("gmp_plus_relevanz", "GMP+"), ("bio_kennzeichnung", "Bio"),),
    "artikel/rabattgruppen": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("rabattfaehig", "Rabattfaehig"), ("zu_abschlag_1_code", "Zu-/Abschlag 1"), ("zu_abschlag_1_prozent", "Zu-/Abschlag 1 %"),),
    "artikel/stuecklisten": (("stueckliste_nr", "Stueckliste"), ("bezeichnung", "Bezeichnung"), ("artikel_nr", "Artikel"), ("menge_basis", "Basismenge"), ("einheit", "Einheit"), ("aktiv", "Aktiv"),),
    "artikel/texte-medien": (("article_number", "Artikelnummer"), ("name", "Bezeichnung"), ("description", "Beschreibung"), ("description2", "Beschreibung 2"), ("short_description", "Kurztext"),),
    "artikel/umrechnungen": (("gruppe_nr", "Gruppe"), ("bezeichnung", "Bezeichnung"), ("bestand_einheit", "Bestandseinheit"), ("vk_einheit", "VK-Einheit"), ("ek_einheit", "EK-Einheit"), ("aktiv", "Aktiv"),),
    "auswertungen/abfrage-generator": (("title", "Bericht"), ("total", "Zeilen"),),
    "auswertungen/agrarmarkt-bericht": (("periode", "Periode"), ("artikel_nr", "Artikel"), ("lager_nr", "Lager"), ("zugaenge_kg", "Zugaenge kg"), ("abgaenge_kg", "Abgaenge kg"), ("endbestand_kg", "Endbestand kg"), ("status", "Status"),),
    "auswertungen/erntebilanz": (("title", "Bericht"), ("total", "Zeilen"),),
    "auswertungen/kundenumsatz": (("source_number", "Beleg"), ("occurred_on", "Datum"), ("source_type", "Belegart"), ("net_amount", "Netto"), ("gross_amount", "Brutto"), ("currency", "Waehrung"),),
    "auswertungen/lagerumschlag": (("title", "Bericht"), ("total", "Zeilen"),),
    "auswertungen/lieferantenbewertung": (("title", "Bericht"), ("total", "Zeilen"),),
    "auswertungen/rohertrag": (("title", "Bericht"), ("total", "Zeilen"),),
}


def _bearbeitbare_felder(endpoint: str, kopf: list[dict[str, Any]], identity_field: str) -> list[dict[str, Any]]:
    """Eingabefelder der Bearbeiten-Aktion: nur Kopffelder, die der Aenderungsweg annimmt."""
    if endpoint.startswith("/api/v1/articles/"):
        from app.core.screen_definitions_stamm import ARTIKEL_BEARBEITEN_FELDER

        erlaubt = set(ARTIKEL_BEARBEITEN_FELDER) - {identity_field}
        return [f for f in kopf if f["key"] in erlaubt]
    return [f for f in kopf if f["key"] == "bezeichnung"]


def _batch13_stamm(
    screen_id: str,
    *,
    domain: str,
    title: str,
    entity_endpoint: str,
    identity_field: str,
    edit_permission: str,
    bearbeiten_endpoint: str | None = None,
) -> dict[str, Any]:
    felder = _KOPFFELDER.get(screen_id)
    if felder is None:
        # Altlast (config/mask_field_contract_altlast.json): Quelle fachlich unpassend, Kopf bleibt Platzhalter.
        kopf = [
            {"key": identity_field, "label": "Kennung", "type": "text"},
            {"key": "bezeichnung", "label": "Bezeichnung", "type": "text"},
            {"key": "status", "label": "Status", "type": "text", "readOnly": True},
        ]
    else:
        kopf = [{"key": key, "label": label, "type": "text"} for key, label in felder]
    overrides: dict[str, Any] | None = None
    if bearbeiten_endpoint:
        eingaben = _bearbeitbare_felder(bearbeiten_endpoint, kopf, identity_field)
        overrides = {
            "commandEndpoint": bearbeiten_endpoint,
            "method": "POST",
            "inputFields": [{"key": f["key"], "label": f["label"], "type": "text"} for f in eingaben],
        }
    return build_stamm_object_page(
        screen_id=screen_id,
        domain=domain,
        title=title,
        subtitle=screen_id,
        identity_field=identity_field,
        data_sources=[stamm_entity_source(entity_endpoint)],
        tabs=[stamm_kopf_tab(kopf)],
        edit_permission=edit_permission,
        edit_action_key="bearbeiten",
        edit_action_overrides=overrides,
        no_workflow_reason="Verwaltungsobjekt ohne separaten Prozess-Lebenszyklus in der Maske.",
        business_purpose=f"Stamm- und Fachmaske fuer {title} ({screen_id}).",
        example_prompts=[f"Zeige Stammdaten fuer {title} {{entity_id}}."],
        test_id=screen_id.replace("/", "-"),
        density="compact",
        context_rail="combined",
        table_profile="standard",
    )


def build_admin_agenten_integration() -> dict[str, Any]:
    return _batch13_stamm("admin/agenten-integration", domain="admin", title="Agenten integration",
        entity_endpoint="/api/v1/agent/integrations/providers/superglue/tenants/{entity_id}/admin-state", identity_field="bezeichnung",
        edit_permission="admin.agenten-integration.update", bearbeiten_endpoint=None)

def build_admin_ai_approvals() -> dict[str, Any]:
    """AI-Freigaben: offene Eingangsrechnungen — Paritaet zur Legacy-Worklist."""
    return build_stamm_list_screen(
        screen_id="admin/ai-approvals",
        domain="admin",
        title="AI-Aktionen zur Freigabe",
        subtitle="Human-in-the-loop: Eingangsrechnungen zur manuellen Freigabe",
        endpoint="/api/v1/belege/purchase_invoice?status=open&limit=50",
        row_route=None,
        bundle="admin",
        columns=[
            {"key": "beleg_nr", "label": "Beleg-Nr.", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "partner_name", "label": "Lieferant", "filterable": True, "priority": "primary"},
            {"key": "partner_nummer", "label": "Partner-Nr.", "filterable": True, "priority": "secondary"},
            {"key": "brutto", "label": "Brutto", "numeric": True, "renderKind": "currency", "sortable": True,
             "priority": "secondary"},
            {"key": "waehrung", "label": "Währung", "priority": "tertiary"},
            {"key": "status", "label": "Status", "renderKind": "status", "filterable": True, "priority": "primary"},
        ],
        actions=[stamm_list_export_action()],
        row_actions=[
            {
                "key": "freigeben",
                "label": "Freigeben",
                "dangerLevel": "moderate",
                "permission": "admin.ai_approvals.approve",
                "commandEndpoint": "/api/v1/finance/ap/approval-workflow/approve",
                "method": "POST",
                "requiresConfirmation": True,
                "inputFields": [
                    {"key": "invoice_id", "label": "Rechnungs-ID", "type": "text", "required": True},
                    {"key": "comment", "label": "Kommentar", "type": "textarea"},
                ],
            },
        ],
        purpose="Eingangsrechnungen im Freigabe-Workflow finden und manuell freigeben.",
        prompts=["Welche Eingangsrechnungen warten auf Freigabe?", "Gib Rechnung {entity_id} frei."],
        no_workflow="Worklist; Freigabe erfolgt ueber den Approval-Workflow-Endpunkt.",
    )

def build_admin_api_keys() -> dict[str, Any]:
    return build_stamm_list_screen(
        screen_id="admin/api-keys", domain="admin", title="API-Schlüssel",
        subtitle="Schlüsselstatus im aktiven Mandanten",
        endpoint="/api/v1/admin/api-keys", row_route=None, bundle="admin",
        columns=[
            {"key": "name", "label": "Name", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "key_prefix", "label": "Präfix", "priority": "secondary"},
            {"key": "status", "label": "Status", "renderKind": "status", "priority": "primary"},
            {"key": "expires_at", "label": "Gültig bis", "renderKind": "datetime", "priority": "secondary"},
            {"key": "last_used_at", "label": "Zuletzt verwendet", "renderKind": "datetime", "priority": "tertiary"},
        ],
        actions=[], row_actions=[],
        purpose="Status und Gültigkeit von API-Schlüsseln prüfen.",
        prompts=["Welche Schlüssel sind bald abgelaufen?"],
        no_workflow="Die Liste zeigt die vom Verwaltungsdienst gelieferten Schlüsselmetadaten.",
    )


def build_admin_backup_restore() -> dict[str, Any]:
    return _batch13_stamm("admin/backup-restore", domain="admin", title="Backup restore",
        entity_endpoint="/api/v1/admin/benutzer/{entity_id}", identity_field="bezeichnung",
        edit_permission="admin.backup-restore.update", bearbeiten_endpoint=None)

def build_admin_berechtigungen_matrix() -> dict[str, Any]:
    return _batch13_stamm("admin/berechtigungen-matrix", domain="admin", title="Berechtigungen matrix",
        entity_endpoint="/api/v1/admin/report-permissions/{entity_id}", identity_field="report_key",
        edit_permission="admin.berechtigungen-matrix.update", bearbeiten_endpoint=None)

def build_admin_branches() -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "id": "admin/branches",
        "domain": "admin",
        "mode": "list",
        "title": "Niederlassungen",
        "adapter": {"type": "native", "sourceId": "admin/branches", "temporary": False},
        "dataSources": [{"key": "branches", "endpoint": "/api/v1/admin/branches", "staleTimeMs": 15_000}],
        "tables": [{
            "key": "branches",
            "label": "Niederlassungen",
            "dataSourceKey": "branches",
            "serverPagination": False,
            "pageSize": 50,
            "virtualized": True,
            "rowHeight": 44,
            "columns": [
                {"key": "branch_number", "label": "Nummer", "numeric": True, "sortable": True, "width": 100},
                {"key": "art", "label": "Art", "sortable": True, "filterable": True, "width": 200},
                {"key": "name", "label": "Geschäftsstelle", "sortable": True, "filterable": True, "width": 260},
                {"key": "ort", "label": "Ort", "sortable": True, "filterable": True, "width": 180},
                {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "width": 100},
            ],
            "rowActions": [{"key": "open", "label": "Details öffnen", "dangerLevel": "safe",
                            "navigationRoute": "/admin/branches/{entity_id}"}],
        }],
        # Nummer bestimmt die Art (app/core/niederlassungen.py); 0, 10 und 11 legt das System an.
        "actions": [{
            "key": "anlegen", "label": "Niederlassung anlegen", "kind": "primary", "zone": "header",
            "dangerLevel": "moderate", "permission": "admin:all", "command": "admin.branch.create.v1",
            "commandEndpoint": "/api/v1/admin/branches", "method": "POST", "requiresConfirmation": True,
            "forbiddenForAgents": True,
            "inputFields": [
                {"key": "branch_number", "label": "Nummer", "type": "number", "required": True,
                 "helpText": "0 Hauptgeschäftsstelle, 1-9 Geschäftsstellen, 10 Strecke, 11 Vorkäufe, "
                             "12-15 Lieferantenlager, 16-19 Bank/Warenterminbörse"},
                {"key": "name", "label": "Geschäftsstelle", "type": "text", "required": True},
                {"key": "ort", "label": "Ort", "type": "text"},
            ],
        }],
        "layout": {"floorplan": "worklist", "density": "compact", "contextRail": "none", "tableProfile": "standard"},
        "noWorkflowReason": "Die Niederlassungsliste zeigt den aktuellen Stammdatenstand.",
    }

def build_admin_branch_detail() -> dict[str, Any]:
    screen_id = "admin/branches/detail"
    return {
        "schemaVersion": 1,
        "id": screen_id,
        "domain": "admin",
        "mode": "detail",
        "title": "Niederlassung",
        "adapter": {"type": "native", "sourceId": screen_id, "temporary": False},
        "identityField": "name",
        "dataSources": [stamm_entity_source("/api/v1/admin/branches/{entity_id}")],
        "tabs": [stamm_kopf_tab([
            {"key": "branch_number", "label": "Nummer", "type": "number", "readOnly": True},
            {"key": "art", "label": "Art", "type": "text", "readOnly": True},
            {"key": "name", "label": "Geschäftsstelle", "type": "text", "readOnly": True},
            {"key": "ort", "label": "Ort", "type": "text", "readOnly": True},
            {"key": "is_active", "label": "Aktiv", "type": "boolean", "readOnly": True},
            {"key": "created_at", "label": "Angelegt am", "type": "datetime", "readOnly": True},
            {"key": "updated_at", "label": "Geändert am", "type": "datetime", "readOnly": True},
        ])],
        "layout": {"floorplan": "objectPage", "density": "compact", "contextRail": "audit", "tableProfile": "standard"},
        "actions": [{
            "key": "bearbeiten", "label": "Umbenennen", "kind": "primary", "dangerLevel": "moderate",
            "permission": "admin:all", "command": "admin.branch.rename.v1",
            "commandEndpoint": "/api/v1/admin/branches/{entity_id}/actions/bearbeiten", "method": "POST",
            "inputFields": [{"key": "name", "label": "Name", "type": "text", "required": True}],
            "inputPrefill": "entity", "requiresExpectedVersion": True, "requiresIdempotencyKey": True,
            "auditReasonRequired": True, "forbiddenForAgents": True,
        }],
        "noWorkflowReason": "Die Ansicht zeigt den aktuellen Stand der ausgewählten Niederlassung.",
    }


def build_admin_command_monitor() -> dict[str, Any]:
    """Command Monitor — Idempotenz-Cockpit (Paritaet zur Legacy-Panel-Maske)."""
    from app.core.cockpit_overview_parent import (
        build_cockpit_overview_screen,
        cockpit_entity_source,
        cockpit_list_source,
        cockpit_refresh_action,
    )

    return build_cockpit_overview_screen(
        screen_id="admin/command-monitor",
        domain="admin",
        title="Command Monitor",
        subtitle="Idempotenz-Nachweis, Replay-Schutz und Command-Abdeckung",
        business_purpose=(
            "Idempotente Process-Kernel-Commands und Replay-Schutz beobachten "
            "(dieselbe Datenquelle wie das Legacy-IdempotencyMonitoringPanel)."
        ),
        example_prompts=[
            "Wie hoch ist die Idempotenz-Abdeckung?",
            "Welche Commands und Aggregate werden beobachtet?",
        ],
        test_id="admin-command-monitor",
        summary=[
            {"key": "confidence_score", "label": "Confidence %", "tone": "info"},
            {"key": "total_commands", "label": "Commands gesamt", "tone": "neutral"},
            {"key": "idempotent_commands", "label": "Idempotent", "tone": "success"},
            {"key": "idempotent_coverage_pct", "label": "Abdeckung %", "tone": "success"},
            {"key": "human_confirmation_commands", "label": "Human Confirm", "tone": "warning"},
            {"key": "agent_ready_commands", "label": "Agent-ready", "tone": "info"},
            {"key": "total_records", "label": "Store Records", "tone": "neutral"},
            {"key": "execution_count", "label": "Execution-IDs", "tone": "neutral"},
            {"key": "tenant_count", "label": "Mandanten", "tone": "neutral"},
            {"key": "aggregate_count", "label": "Aggregate", "tone": "neutral"},
        ],
        data_sources=[
            cockpit_entity_source("/api/v1/process/actions/idempotency/overview"),
            cockpit_list_source("commands", "/api/v1/process/actions/idempotency/commands", page_size=200),
            cockpit_list_source("aggregates", "/api/v1/process/actions/idempotency/aggregates", page_size=200),
            cockpit_list_source("lookup_paths", "/api/v1/process/actions/idempotency/lookup-paths", page_size=20),
        ],
        tables=[
            {
                "key": "commands",
                "label": "Commands",
                "dataSourceKey": "commands",
                "pageSize": 50,
                "columns": [
                    {"key": "name", "label": "Command", "filterable": True, "priority": "primary"},
                    {"key": "idempotent", "label": "Idempotent", "renderKind": "boolean", "priority": "secondary"},
                    {"key": "human_confirmation", "label": "Human Confirm", "renderKind": "boolean", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
            {
                "key": "aggregates",
                "label": "Aggregate",
                "dataSourceKey": "aggregates",
                "pageSize": 50,
                "columns": [
                    {"key": "name", "label": "Aggregate", "filterable": True, "priority": "primary"},
                    {"key": "kind", "label": "Art", "filterable": True, "priority": "secondary"},
                    {"key": "record_count", "label": "Records", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
            {
                "key": "lookup_paths",
                "label": "Lookup-Pfade",
                "dataSourceKey": "lookup_paths",
                "pageSize": 20,
                "columns": [
                    {"key": "path", "label": "Pfad", "filterable": True, "priority": "primary"},
                    {"key": "purpose", "label": "Zweck", "priority": "secondary"},
                    {"key": "method", "label": "Methode", "priority": "tertiary"},
                ],
                "rowActions": [],
            },
        ],
        actions=[cockpit_refresh_action(permission="admin.command_monitor.read")],
        context_rail="combined",
        requires_virtual_tables=True,
        no_workflow_reason="Read-Model-Monitoring ohne eigenen Objekt-Lebenszyklus.",
    )

def build_admin_system_einstellungen() -> dict[str, Any]:
    return _batch13_stamm("admin/system-einstellungen", domain="admin", title="System einstellungen",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="bezeichnung",
        edit_permission="admin.system-einstellungen.update", bearbeiten_endpoint=None)

def build_admin_tankstelle_evb() -> dict[str, Any]:
    return _batch13_stamm("admin/tankstelle-evb", domain="admin", title="Tankstelle evb",
        entity_endpoint="/api/v1/tankstelle/zapfungen/{entity_id}", identity_field="bezeichnung",
        edit_permission="admin.tankstelle-evb.update", bearbeiten_endpoint=None)

def build_admin_tenants() -> dict[str, Any]:
    definition = build_stamm_list_screen(
        screen_id="admin/tenants", domain="admin", title="Mandanten",
        subtitle="Mandanten im berechtigten Verwaltungsbereich",
        endpoint="/api/v1/tenants/", row_route=None, bundle="admin",
        columns=[
            {"key": "name", "label": "Mandant", "sortable": True, "filterable": True, "priority": "primary"},
            {"key": "domain", "label": "Domain", "sortable": True, "filterable": True, "priority": "secondary"},
            {"key": "is_active", "label": "Aktiv", "renderKind": "boolean", "priority": "secondary"},
        ],
        actions=[], row_actions=[],
        purpose="Die vom Mandantendienst erlaubten Mandanten anzeigen.",
        prompts=["Welche Mandanten darf ich administrieren?"],
        no_workflow="Die Liste zeigt den aktuellen Verwaltungsbereich.",
    )
    definition["listExperience"] = {
        "searchFields": ["name", "domain"],
        "aggregates": [],
        "export": {
            "filenamePrefix": "Mandanten_",
            "delimiter": ";",
            "columns": [{"key": column["key"], "label": column["label"]} for column in definition["tables"][0]["columns"]],
        },
    }
    return definition


def build_admin_users() -> dict[str, Any]:
    from app.core.screen_definitions_listen import build_admin_benutzer_liste

    return build_admin_benutzer_liste(screen_id="admin/users")


def build_admin_workflow_editor() -> dict[str, Any]:
    return _batch13_stamm("admin/workflow-editor", domain="admin", title="Workflow editor",
        entity_endpoint="/api/v1/workflow/runtime/instances/{entity_id}", identity_field="bezeichnung",
        edit_permission="admin.workflow-editor.update", bearbeiten_endpoint=None)

def build_admin_zeitachsen_editor() -> dict[str, Any]:
    return _batch13_stamm("admin/zeitachsen-editor", domain="admin", title="Zeitachsen editor",
        entity_endpoint="/api/v1/workflow/cockpit/processes/{entity_id}", identity_field="process_key",
        edit_permission="admin.zeitachsen-editor.update", bearbeiten_endpoint=None)

def build_agrar_ernte_annahme_abrechnung() -> dict[str, Any]:
    return _batch13_stamm("agrar/ernte-annahme-abrechnung", domain="agrar", title="Ernte annahme abrechnung",
        entity_endpoint="/api/v1/agrar/harvest-acceptance/{entity_id}", identity_field="acceptance_number",
        edit_permission="agrar.ernte-annahme-abrechnung.update", bearbeiten_endpoint=None)

def build_agrar_kontrakte_formular() -> dict[str, Any]:
    return _batch13_stamm("agrar/kontrakte/formular", domain="agrar", title="Formular",
        entity_endpoint="/api/v1/kontrakte/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.kontrakte.formular.update", bearbeiten_endpoint='/api/v1/kontrakte/{entity_id}/actions/bearbeiten')

def build_agrar_lieferschein_erstellen() -> dict[str, Any]:
    return _batch13_stamm("agrar/lieferschein-erstellen", domain="agrar", title="Lieferschein erstellen",
        entity_endpoint="/api/v1/einkauf/lieferscheine/{entity_id}", identity_field="lieferschein_nr",
        edit_permission="agrar.lieferschein-erstellen.update", bearbeiten_endpoint=None)

def build_agrar_maschinen_formular() -> dict[str, Any]:
    return _batch13_stamm("agrar/maschinen/formular", domain="agrar", title="Formular",
        entity_endpoint="/api/v1/agrar/maschinen/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.maschinen.formular.update", bearbeiten_endpoint=None)

def build_agrar_partie_historie() -> dict[str, Any]:
    return _batch13_stamm("agrar/partie-historie", domain="agrar", title="Partie historie",
        entity_endpoint="/api/v1/saatzucht/partien/{entity_id}", identity_field="partie_nr",
        edit_permission="agrar.partie-historie.update", bearbeiten_endpoint=None)

def build_agrar_pflanzenschutz_rechner() -> dict[str, Any]:
    return _batch13_stamm("agrar/pflanzenschutz-rechner", domain="agrar", title="Pflanzenschutz rechner",
        entity_endpoint="/api/v1/agrar/schlaege/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.pflanzenschutz-rechner.update", bearbeiten_endpoint=None)

def build_agrar_probenehmer_stamm() -> dict[str, Any]:
    return _batch13_stamm("agrar/probenehmer-stamm", domain="agrar", title="Probenehmer stamm",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.probenehmer-stamm.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_agrar_saatgut_abrechnung() -> dict[str, Any]:
    return _batch13_stamm("agrar/saatgut/abrechnung", domain="agrar", title="Abrechnung",
        entity_endpoint="/api/v1/agrar/saatgut/{entity_id}", identity_field="artikelnummer",
        edit_permission="agrar.saatgut.abrechnung.update", bearbeiten_endpoint=None)

def build_agrar_saatgut_formular() -> dict[str, Any]:
    return _batch13_stamm("agrar/saatgut/formular", domain="agrar", title="Formular",
        entity_endpoint="/api/v1/agrar/saatgut/{entity_id}", identity_field="artikelnummer",
        edit_permission="agrar.saatgut.formular.update", bearbeiten_endpoint=None)

def build_agrar_saatgut_royalties() -> dict[str, Any]:
    return _batch13_stamm("agrar/saatgut/royalties", domain="agrar", title="Royalties",
        entity_endpoint="/api/v1/agrar/saatgut/{entity_id}", identity_field="artikelnummer",
        edit_permission="agrar.saatgut.royalties.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_bodenprobe() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/bodenprobe", domain="agrar", title="Bodenprobe",
        entity_endpoint="/api/v1/agrar/schlaege/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.schlaege.bodenprobe.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_duengung() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/duengung", domain="agrar", title="Duengung",
        entity_endpoint="/api/v1/agrar/schlaege/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.schlaege.duengung.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_ernte() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/ernte", domain="agrar", title="Ernte",
        entity_endpoint="/api/v1/agrar/ernte/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.schlaege.ernte.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_formular() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/formular", domain="agrar", title="Formular",
        entity_endpoint="/api/v1/agrar/schlaege/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.schlaege.formular.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_pflanzenschutz() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/pflanzenschutz", domain="agrar", title="Pflanzenschutz",
        entity_endpoint="/api/v1/agrar/schlaege/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.schlaege.pflanzenschutz.update", bearbeiten_endpoint=None)

def build_agrar_schlaege_saat() -> dict[str, Any]:
    return _batch13_stamm("agrar/schlaege/saat", domain="agrar", title="Saat",
        entity_endpoint="/api/v1/agrar/saatgut/{entity_id}", identity_field="artikelnummer",
        edit_permission="agrar.schlaege.saat.update", bearbeiten_endpoint=None)

def build_agrar_sorten_vermehrung() -> dict[str, Any]:
    return _batch13_stamm("agrar/sorten-vermehrung", domain="agrar", title="Sorten vermehrung",
        entity_endpoint="/api/v1/saatzucht/vermehrungsvertraege/{entity_id}", identity_field="vertrag_nr",
        edit_permission="agrar.sorten-vermehrung.update", bearbeiten_endpoint=None)

def build_agrar_vertraege_formular() -> dict[str, Any]:
    return _batch13_stamm("agrar/vertraege/formular", domain="agrar", title="Formular",
        entity_endpoint="/api/v1/kontrakte/{entity_id}", identity_field="bezeichnung",
        edit_permission="agrar.vertraege.formular.update", bearbeiten_endpoint='/api/v1/kontrakte/{entity_id}/actions/bearbeiten')

def build_agrar_wiegeschein_detail() -> dict[str, Any]:
    return _batch13_stamm("agrar/wiegeschein-detail", domain="agrar", title="Wiegeschein detail",
        entity_endpoint="/api/v1/waage/wiegungen/{entity_id}/extended", identity_field="ticket_number",
        edit_permission="agrar.wiegeschein-detail.update", bearbeiten_endpoint=None)

def build_aktien_dividenden() -> dict[str, Any]:
    return _batch13_stamm("aktien/dividenden", domain="genossenschaft", title="Dividenden",
        entity_endpoint="/api/v1/genossenschaft/mitglieder/{entity_id}", identity_field="mitglieds_nr",
        edit_permission="aktien.dividenden.update", bearbeiten_endpoint=None)

def build_aktien_hauptversammlung() -> dict[str, Any]:
    return _batch13_stamm("aktien/hauptversammlung", domain="genossenschaft", title="Hauptversammlung",
        entity_endpoint="/api/v1/genossenschaft/mitglieder/{entity_id}", identity_field="mitglieds_nr",
        edit_permission="aktien.hauptversammlung.update", bearbeiten_endpoint=None)

def build_aktien_mitglieder() -> dict[str, Any]:
    return _batch13_stamm("aktien/mitglieder", domain="genossenschaft", title="Mitglieder",
        entity_endpoint="/api/v1/genossenschaft/mitglieder/{entity_id}", identity_field="mitglieds_nr",
        edit_permission="aktien.mitglieder.update", bearbeiten_endpoint=None)

def build_aktien_stimmrechte() -> dict[str, Any]:
    return _batch13_stamm("aktien/stimmrechte", domain="genossenschaft", title="Stimmrechte",
        entity_endpoint="/api/v1/genossenschaft/mitglieder/{entity_id}", identity_field="mitglieds_nr",
        edit_permission="aktien.stimmrechte.update", bearbeiten_endpoint=None)

def build_aktien_zeichnungen() -> dict[str, Any]:
    return _batch13_stamm("aktien/zeichnungen", domain="genossenschaft", title="Zeichnungen",
        entity_endpoint="/api/v1/genossenschaft/mitglieder/{entity_id}", identity_field="mitglieds_nr",
        edit_permission="aktien.zeichnungen.update", bearbeiten_endpoint=None)

def build_analysis_what_if_simulator() -> dict[str, Any]:
    return _batch13_stamm("analysis/what-if-simulator", domain="reporting", title="What if simulator",
        entity_endpoint="/api/v1/agrar/rations-optimization/feeding/reports/{entity_id}", identity_field="report_type",
        edit_permission="analysis.what-if-simulator.update", bearbeiten_endpoint=None)

def build_annahme_erfassung() -> dict[str, Any]:
    return _batch13_stamm("annahme/erfassung", domain="agrar", title="Erfassung",
        entity_endpoint="/api/v1/annahme/warteschlange/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.erfassung.update", bearbeiten_endpoint=None)

def build_annahme_labor() -> dict[str, Any]:
    # Laborauftrag aus der Annahme: Felder aus LaborAuftragOut (Batch 8, 03.11.2026); "bezeichnung" lieferte der
    # Weg nie, der Kopf blieb leer. Befunde erfasst die Laborauftragsmaske, hier nur lesen.
    return build_stamm_object_page(
        screen_id="annahme/labor", domain="agrar", title="Laborauftrag", subtitle="Laborauftrag zur Charge der Annahme",
        identity_field="charge",
        data_sources=[stamm_entity_source("/api/v1/labor/labor-auftraege/{entity_id}")],
        tabs=[stamm_kopf_tab([
            {"key": "charge", "label": "Charge", "type": "text", "readOnly": True},
            {"key": "labor", "label": "Labor", "type": "text", "readOnly": True},
            {"key": "auftragsdatum", "label": "Auftragsdatum", "type": "date", "readOnly": True},
            {"key": "status", "label": "Status", "type": "text", "readOnly": True},
            {"key": "qs_entscheidung", "label": "QS-Entscheidung", "type": "text", "readOnly": True},
        ])],
        edit_permission="annahme.labor.update", edit_action_key="bearbeiten", edit_action_overrides=None,
        no_workflow_reason="Lesesicht; Befund und QS-Entscheidung in der Laborauftragsmaske.",
        business_purpose="Laborauftrag und QS-Entscheidung einer Annahmecharge pruefen.",
        example_prompts=["Ist die Charge {entity_id} freigegeben?"],
        test_id="annahme-labor", density="compact", context_rail="combined", table_profile="standard",
    )

def build_annahme_lkw_registrierung() -> dict[str, Any]:
    return build_intake_registration()


def build_annahme_muster() -> dict[str, Any]:
    return _batch13_stamm("annahme/muster", domain="agrar", title="Muster",
        entity_endpoint="/api/v1/annahme/warteschlange/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.muster.update", bearbeiten_endpoint=None)

def build_annahme_qualitaets_check() -> dict[str, Any]:
    return build_intake_quality()


def build_annahme_rohware() -> dict[str, Any]:
    return build_intake_rohware()


def build_annahme_rohwaren_annahme() -> dict[str, Any]:
    return _batch13_stamm("annahme/rohwaren-annahme", domain="agrar", title="Rohwaren annahme",
        entity_endpoint="/api/v1/annahme/warteschlange/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.rohwaren-annahme.update", bearbeiten_endpoint=None)

def build_annahme_silo_zuweisung() -> dict[str, Any]:
    return _batch13_stamm("annahme/silo-zuweisung", domain="agrar", title="Silo zuweisung",
        entity_endpoint="/api/v1/silo/zielzellen-vorschlag/lot/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.silo-zuweisung.update", bearbeiten_endpoint=None)

def build_annahme_trocknung() -> dict[str, Any]:
    return _batch13_stamm("annahme/trocknung", domain="agrar", title="Trocknung",
        entity_endpoint="/api/v1/process/trocknungs-abrechnung/preview/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.trocknung.update", bearbeiten_endpoint=None)

def build_annahme_voranmeldung() -> dict[str, Any]:
    return _batch13_stamm("annahme/voranmeldung", domain="agrar", title="Voranmeldung",
        entity_endpoint="/api/v1/annahme/warteschlange/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.voranmeldung.update", bearbeiten_endpoint=None)

def build_annahme_waage_1() -> dict[str, Any]:
    return _batch13_stamm("annahme/waage-1", domain="agrar", title="Waage 1",
        entity_endpoint="/api/v1/waage/waagen/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.waage-1.update", bearbeiten_endpoint=None)

def build_annahme_waage_2() -> dict[str, Any]:
    return _batch13_stamm("annahme/waage-2", domain="agrar", title="Waage 2",
        entity_endpoint="/api/v1/waage/waagen/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.waage-2.update", bearbeiten_endpoint=None)

def build_annahme_wartezeit() -> dict[str, Any]:
    return _batch13_stamm("annahme/wartezeit", domain="agrar", title="Wartezeit",
        entity_endpoint="/api/v1/annahme/warteschlange/{entity_id}", identity_field="bezeichnung",
        edit_permission="annahme.wartezeit.update", bearbeiten_endpoint=None)

def build_annahme_wiegeschein() -> dict[str, Any]:
    return _batch13_stamm("annahme/wiegeschein", domain="agrar", title="Wiegeschein",
        entity_endpoint="/api/v1/waage/wiegungen/{entity_id}/extended", identity_field="ticket_number",
        edit_permission="annahme.wiegeschein.update", bearbeiten_endpoint=None)

def build_artikel_bestandsuebersicht() -> dict[str, Any]:
    return _batch13_stamm("artikel/bestandsuebersicht", domain="lager", title="Bestandsuebersicht",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.bestandsuebersicht.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_ersatzteile() -> dict[str, Any]:
    return _batch13_stamm("artikel/ersatzteile", domain="lager", title="Ersatzteile",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.ersatzteile.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_gebinde() -> dict[str, Any]:
    return _batch13_stamm("artikel/gebinde", domain="lager", title="Gebinde",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.gebinde.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_chargen_pflicht() -> dict[str, Any]:
    return _batch13_stamm("artikel/chargen-pflicht", domain="lager", title="Chargen pflicht",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.chargen-pflicht.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_gefahrgut() -> dict[str, Any]:
    return _batch13_stamm("artikel/gefahrgut", domain="lager", title="Gefahrgut",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.gefahrgut.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_herkunft() -> dict[str, Any]:
    return _batch13_stamm("artikel/herkunft", domain="lager", title="Herkunft",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.herkunft.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_kategorien() -> dict[str, Any]:
    return _batch13_stamm("artikel/kategorien", domain="lager", title="Kategorien",
        entity_endpoint="/api/v1/stammdaten/warengruppen/{entity_id}", identity_field="gruppe_nr",
        edit_permission="artikel.kategorien.update", bearbeiten_endpoint='/api/v1/stammdaten/warengruppen/{entity_id}/actions/bearbeiten')

def build_artikel_konditionen() -> dict[str, Any]:
    return _batch13_stamm("artikel/konditionen", domain="lager", title="Konditionen",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.konditionen.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_lieferanten_artikel() -> dict[str, Any]:
    return _batch13_stamm("artikel/lieferanten-artikel", domain="lager", title="Lieferanten artikel",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.lieferanten-artikel.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_preisstaffeln() -> dict[str, Any]:
    return _batch13_stamm("artikel/preisstaffeln", domain="lager", title="Preisstaffeln",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.preisstaffeln.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_qualitaetsmerkmale() -> dict[str, Any]:
    return _batch13_stamm("artikel/qualitaetsmerkmale", domain="lager", title="Qualitaetsmerkmale",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.qualitaetsmerkmale.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_rabattgruppen() -> dict[str, Any]:
    return _batch13_stamm("artikel/rabattgruppen", domain="lager", title="Rabattgruppen",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.rabattgruppen.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_stuecklisten() -> dict[str, Any]:
    return _batch13_stamm("artikel/stuecklisten", domain="lager", title="Stuecklisten",
        entity_endpoint="/api/v1/produktion/stuecklisten/{entity_id}", identity_field="stueckliste_nr",
        edit_permission="artikel.stuecklisten.update", bearbeiten_endpoint=None)

def build_artikel_texte_medien() -> dict[str, Any]:
    return _batch13_stamm("artikel/texte-medien", domain="lager", title="Texte medien",
        entity_endpoint="/api/v1/articles/{entity_id}", identity_field="article_number",
        edit_permission="artikel.texte-medien.update", bearbeiten_endpoint='/api/v1/articles/{entity_id}/actions/bearbeiten')

def build_artikel_umrechnungen() -> dict[str, Any]:
    return _batch13_stamm("artikel/umrechnungen", domain="lager", title="Umrechnungen",
        entity_endpoint="/api/v1/artikel/mengeneinheiten/gruppen/{entity_id}", identity_field="gruppe_nr",
        edit_permission="artikel.umrechnungen.update", bearbeiten_endpoint=None)

def build_artikel_zoll_intrastat() -> dict[str, Any]:
    return build_stamm_object_page(
        screen_id="artikel/zoll-intrastat",
        domain="lager",
        title="Zoll Intrastat",
        subtitle="EU-Handelsstatistik-Meldung",
        identity_field="meldenummer",
        data_sources=[stamm_entity_source("/api/v1/intrastat/meldungen/{entity_id}")],
        tabs=[stamm_kopf_tab([
            {"key": "meldenummer", "label": "Meldenummer", "type": "text", "readOnly": True},
            {"key": "meldezeitraum", "label": "Meldezeitraum", "type": "text", "readOnly": True},
            {"key": "meldungsart", "label": "Meldungsart", "type": "text", "readOnly": True},
            {"key": "cn8_warennummer", "label": "CN8-Warennummer", "type": "text"},
            {"key": "ursprungsland", "label": "Ursprungsland", "type": "text"},
            {"key": "bestimmungsland", "label": "Bestimmungsland", "type": "text"},
            {"key": "statistischer_wert_eur", "label": "Statistischer Wert", "type": "currency"},
            {"key": "nettomasse_kg", "label": "Nettomasse", "type": "number"},
            {"key": "menge", "label": "Menge", "type": "number"},
            {"key": "mengeneinheit", "label": "Mengeneinheit", "type": "text"},
            {"key": "geschaeftsvorgang_code", "label": "Geschaeftsvorgang", "type": "number"},
            {"key": "status", "label": "Status", "type": "text", "readOnly": True},
        ])],
        edit_permission="artikel.zoll-intrastat.update",
        no_workflow_reason="Die Meldung wird im autorisierten Intrastat-Fachweg bearbeitet und validiert.",
        business_purpose="Gespeicherte Intrastat-Meldung mit ihren fachlichen Positionswerten lesen.",
        example_prompts=["Zeige Intrastat-Meldung {entity_id}."],
        test_id="artikel-zoll-intrastat",
        density="compact",
        context_rail="combined",
        table_profile="standard",
    )

def build_auswertungen_abfrage_generator() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/abfrage-generator", domain="reporting", title="Abfrage generator",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/run", identity_field="title",
        edit_permission="auswertungen.abfrage-generator.update", bearbeiten_endpoint=None)

def build_auswertungen_agrarmarkt_bericht() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/agrarmarkt-bericht", domain="reporting", title="Agrarmarkt bericht",
        entity_endpoint="/api/v1/massebilanz/{entity_id}/bericht", identity_field="periode",
        edit_permission="auswertungen.agrarmarkt-bericht.update", bearbeiten_endpoint=None)

def build_auswertungen_deckungsbeitraege() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/deckungsbeitraege", domain="reporting", title="Deckungsbeitraege",
        entity_endpoint="/api/v1/crm/bedarfsdeckung/{entity_id}", identity_field="bezeichnung",
        edit_permission="auswertungen.deckungsbeitraege.update", bearbeiten_endpoint=None)

def build_auswertungen_erntebilanz() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/erntebilanz", domain="reporting", title="Erntebilanz",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/run", identity_field="title",
        edit_permission="auswertungen.erntebilanz.update", bearbeiten_endpoint=None)

def build_auswertungen_kundenumsatz() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/kundenumsatz", domain="reporting", title="Kundenumsatz",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/drilldown", identity_field="source_number",
        edit_permission="auswertungen.kundenumsatz.update", bearbeiten_endpoint=None)

def build_auswertungen_lagerumschlag() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/lagerumschlag", domain="reporting", title="Lagerumschlag",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/run", identity_field="title",
        edit_permission="auswertungen.lagerumschlag.update", bearbeiten_endpoint=None)

def build_auswertungen_lieferantenbewertung() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/lieferantenbewertung", domain="reporting", title="Lieferantenbewertung",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/run", identity_field="title",
        edit_permission="auswertungen.lieferantenbewertung.update", bearbeiten_endpoint=None)

def build_auswertungen_rohertrag() -> dict[str, Any]:
    return _batch13_stamm("auswertungen/rohertrag", domain="reporting", title="Rohertrag",
        entity_endpoint="/api/v1/l3-report-catalog/{entity_id}/run", identity_field="title",
        edit_permission="auswertungen.rohertrag.update", bearbeiten_endpoint=None)

BATCH13_SCREEN_BUILDERS: dict[str, Any] = {
    "admin/agenten-integration": build_admin_agenten_integration,
    "admin/ai-approvals": build_admin_ai_approvals,
    "admin/api-keys": build_admin_api_keys,
    "admin/backup-restore": build_admin_backup_restore,
    "admin/berechtigungen-matrix": build_admin_berechtigungen_matrix,
    "admin/branches": build_admin_branches,
    "admin/branches/detail": build_admin_branch_detail,
    "admin/command-monitor": build_admin_command_monitor,
    "admin/system-einstellungen": build_admin_system_einstellungen,
    "admin/tankstelle-evb": build_admin_tankstelle_evb,
    "admin/tenants": build_admin_tenants,
    "admin/users": build_admin_users,
    "admin/workflow-editor": build_admin_workflow_editor,
    "admin/zeitachsen-editor": build_admin_zeitachsen_editor,
    "agrar/ernte-annahme-abrechnung": build_agrar_ernte_annahme_abrechnung,
    "agrar/kontrakte/formular": build_agrar_kontrakte_formular,
    "agrar/lieferschein-erstellen": build_agrar_lieferschein_erstellen,
    "agrar/maschinen/formular": build_agrar_maschinen_formular,
    "agrar/partie-historie": build_agrar_partie_historie,
    "agrar/pflanzenschutz-rechner": build_agrar_pflanzenschutz_rechner,
    "agrar/probenehmer-stamm": build_agrar_probenehmer_stamm,
    "agrar/saatgut/abrechnung": build_agrar_saatgut_abrechnung,
    "agrar/saatgut/formular": build_agrar_saatgut_formular,
    "agrar/saatgut/royalties": build_agrar_saatgut_royalties,
    "agrar/schlaege/bodenprobe": build_agrar_schlaege_bodenprobe,
    "agrar/schlaege/duengung": build_agrar_schlaege_duengung,
    "agrar/schlaege/ernte": build_agrar_schlaege_ernte,
    "agrar/schlaege/formular": build_agrar_schlaege_formular,
    "agrar/schlaege/pflanzenschutz": build_agrar_schlaege_pflanzenschutz,
    "agrar/schlaege/saat": build_agrar_schlaege_saat,
    "agrar/sorten-vermehrung": build_agrar_sorten_vermehrung,
    "agrar/vertraege/formular": build_agrar_vertraege_formular,
    "agrar/wiegeschein-detail": build_agrar_wiegeschein_detail,
    "aktien/dividenden": build_aktien_dividenden,
    "aktien/hauptversammlung": build_aktien_hauptversammlung,
    "aktien/mitglieder": build_aktien_mitglieder,
    "aktien/stimmrechte": build_aktien_stimmrechte,
    "aktien/zeichnungen": build_aktien_zeichnungen,
    "analysis/what-if-simulator": build_analysis_what_if_simulator,
    "annahme/erfassung": build_annahme_erfassung,
    "annahme/labor": build_annahme_labor,
    "annahme/lkw-registrierung": build_annahme_lkw_registrierung,
    "annahme/muster": build_annahme_muster,
    "annahme/qualitaets-check": build_annahme_qualitaets_check,
    "annahme/rohware": build_annahme_rohware,
    "annahme/rohwaren-annahme": build_annahme_rohwaren_annahme,
    "annahme/silo-zuweisung": build_annahme_silo_zuweisung,
    "annahme/trocknung": build_annahme_trocknung,
    "annahme/voranmeldung": build_annahme_voranmeldung,
    "annahme/waage-1": build_annahme_waage_1,
    "annahme/waage-2": build_annahme_waage_2,
    "annahme/wartezeit": build_annahme_wartezeit,
    "annahme/wiegeschein": build_annahme_wiegeschein,
    "artikel/bestandsuebersicht": build_artikel_bestandsuebersicht,
    "artikel/ersatzteile": build_artikel_ersatzteile,
    "artikel/gebinde": build_artikel_gebinde,
    "artikel/chargen-pflicht": build_artikel_chargen_pflicht,
    "artikel/gefahrgut": build_artikel_gefahrgut,
    "artikel/herkunft": build_artikel_herkunft,
    "artikel/kategorien": build_artikel_kategorien,
    "artikel/konditionen": build_artikel_konditionen,
    "artikel/lieferanten-artikel": build_artikel_lieferanten_artikel,
    "artikel/preisstaffeln": build_artikel_preisstaffeln,
    "artikel/qualitaetsmerkmale": build_artikel_qualitaetsmerkmale,
    "artikel/rabattgruppen": build_artikel_rabattgruppen,
    "artikel/stuecklisten": build_artikel_stuecklisten,
    "artikel/texte-medien": build_artikel_texte_medien,
    "artikel/umrechnungen": build_artikel_umrechnungen,
    "artikel/zoll-intrastat": build_artikel_zoll_intrastat,
    "auswertungen/abfrage-generator": build_auswertungen_abfrage_generator,
    "auswertungen/agrarmarkt-bericht": build_auswertungen_agrarmarkt_bericht,
    "auswertungen/deckungsbeitraege": build_auswertungen_deckungsbeitraege,
    "auswertungen/erntebilanz": build_auswertungen_erntebilanz,
    "auswertungen/kundenumsatz": build_auswertungen_kundenumsatz,
    "auswertungen/lagerumschlag": build_auswertungen_lagerumschlag,
    "auswertungen/lieferantenbewertung": build_auswertungen_lieferantenbewertung,
    "auswertungen/rohertrag": build_auswertungen_rohertrag,
}

BATCH13_ROUTEN: dict[str, str] = {
    "admin/agenten-integration": "/admin/agenten-integration",
    "admin/ai-approvals": "/admin/ai-approvals",
    "admin/api-keys": "/admin/api-keys",
    "admin/backup-restore": "/admin/backup-restore",
    "admin/berechtigungen-matrix": "/admin/berechtigungen-matrix",
    "admin/branches": "/admin/branches",
    "admin/branches/detail": "/admin/branches/:id",
    "admin/command-monitor": "/admin/command-monitor",
    "admin/system-einstellungen": "/admin/system-einstellungen",
    "admin/tankstelle-evb": "/admin/tankstelle-evb",
    "admin/tenants": "/admin/tenants",
    "admin/users": "/admin/users",
    "admin/workflow-editor": "/admin/workflow-editor",
    "admin/zeitachsen-editor": "/admin/zeitachsen-editor",
    "agrar/ernte-annahme-abrechnung": "/agrar/ernte-annahme-abrechnung",
    "agrar/kontrakte/formular": "/agrar/kontrakte/formular",
    "agrar/lieferschein-erstellen": "/agrar/lieferschein-erstellen",
    "agrar/maschinen/formular": "/agrar/maschinen/formular",
    "agrar/partie-historie": "/agrar/partie-historie",
    "agrar/pflanzenschutz-rechner": "/agrar/pflanzenschutz-rechner",
    "agrar/probenehmer-stamm": "/agrar/probenehmer-stamm",
    "agrar/saatgut/abrechnung": "/agrar/saatgut/abrechnung",
    "agrar/saatgut/formular": "/agrar/saatgut/formular",
    "agrar/saatgut/royalties": "/agrar/saatgut/royalties",
    "agrar/schlaege/bodenprobe": "/agrar/schlaege/bodenprobe",
    "agrar/schlaege/duengung": "/agrar/schlaege/duengung",
    "agrar/schlaege/ernte": "/agrar/schlaege/ernte",
    "agrar/schlaege/formular": "/agrar/schlaege/formular",
    "agrar/schlaege/pflanzenschutz": "/agrar/schlaege/pflanzenschutz",
    "agrar/schlaege/saat": "/agrar/schlaege/saat",
    "agrar/sorten-vermehrung": "/agrar/sorten-vermehrung",
    "agrar/vertraege/formular": "/agrar/vertraege/formular",
    "agrar/wiegeschein-detail": "/agrar/wiegeschein-detail",
    "aktien/dividenden": "/aktien/dividenden",
    "aktien/hauptversammlung": "/aktien/hauptversammlung",
    "aktien/mitglieder": "/aktien/mitglieder",
    "aktien/stimmrechte": "/aktien/stimmrechte",
    "aktien/zeichnungen": "/aktien/zeichnungen",
    "analysis/what-if-simulator": "/analysis/what-if-simulator",
    "annahme/erfassung": "/annahme/erfassung",
    "annahme/labor": "/annahme/labor",
    "annahme/lkw-registrierung": "/annahme/lkw-registrierung",
    "annahme/muster": "/annahme/muster",
    "annahme/qualitaets-check": "/annahme/qualitaets-check",
    "annahme/rohware": "/annahme/rohware",
    "annahme/rohwaren-annahme": "/annahme/rohwaren-annahme",
    "annahme/silo-zuweisung": "/annahme/silo-zuweisung",
    "annahme/trocknung": "/annahme/trocknung",
    "annahme/voranmeldung": "/annahme/voranmeldung",
    "annahme/waage-1": "/annahme/waage-1",
    "annahme/waage-2": "/annahme/waage-2",
    "annahme/wartezeit": "/annahme/wartezeit",
    "annahme/wiegeschein": "/annahme/wiegeschein",
    "artikel/bestandsuebersicht": "/artikel/bestandsuebersicht",
    "artikel/ersatzteile": "/artikel/ersatzteile",
    "artikel/gebinde": "/artikel/gebinde",
    "artikel/chargen-pflicht": "/artikel/chargen-pflicht",
    "artikel/gefahrgut": "/artikel/gefahrgut",
    "artikel/herkunft": "/artikel/herkunft",
    "artikel/kategorien": "/artikel/kategorien",
    "artikel/konditionen": "/artikel/konditionen",
    "artikel/lieferanten-artikel": "/artikel/lieferanten-artikel",
    "artikel/preisstaffeln": "/artikel/preisstaffeln",
    "artikel/qualitaetsmerkmale": "/artikel/qualitaetsmerkmale",
    "artikel/rabattgruppen": "/artikel/rabattgruppen",
    "artikel/stuecklisten": "/artikel/stuecklisten",
    "artikel/texte-medien": "/artikel/texte-medien",
    "artikel/umrechnungen": "/artikel/umrechnungen",
    "artikel/verpackungen": "/artikel/verpackungen",
    "artikel/zoll-intrastat": "/artikel/zoll-intrastat",
    "auswertungen/abfrage-generator": "/auswertungen/abfrage-generator",
    "auswertungen/agrarmarkt-bericht": "/auswertungen/agrarmarkt-bericht",
    "auswertungen/deckungsbeitraege": "/auswertungen/deckungsbeitraege",
    "auswertungen/erntebilanz": "/auswertungen/erntebilanz",
    "auswertungen/kundenumsatz": "/auswertungen/kundenumsatz",
    "auswertungen/lagerumschlag": "/auswertungen/lagerumschlag",
    "auswertungen/lieferantenbewertung": "/auswertungen/lieferantenbewertung",
    "auswertungen/rohertrag": "/auswertungen/rohertrag",
}

BATCH13_SYNONYME: dict[str, list[str]] = {}

