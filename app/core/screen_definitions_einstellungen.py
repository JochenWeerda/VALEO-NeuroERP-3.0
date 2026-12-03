"""Systemeinstellungen des Mandanten (Nutzervorgabe 03.12.2026: Standardwaehrung waehlen).

Die Seite ``einstellungen/system`` hatte keine registrierte Definition (nur ein ungenutzter Finisher-Entwurf mit einer
Datenquelle, die es nicht gibt). Jetzt: Standardwaehrung und Stand der amtlichen Kurse, mit den Aktionen
"Standardwaehrung festlegen" und "Amtliche Kurse abrufen" (``app/api/v1/endpoints/waehrung.py``).
"""
from __future__ import annotations

from typing import Any

from app.core.cockpit_overview_parent import (
    build_cockpit_overview_screen,
    cockpit_entity_source,
    cockpit_list_source,
    cockpit_refresh_action,
    cockpit_summary_table,
)


def build_einstellungen_system() -> dict[str, Any]:
    from app.core.belegvertrag import WAEHRUNGEN

    return build_cockpit_overview_screen(
        screen_id="einstellungen/system",
        domain="admin",
        title="Systemeinstellungen",
        subtitle="Standardwährung und amtliche Kurse",
        business_purpose="Standardwaehrung des Mandanten festlegen und die amtlichen Umrechnungskurse aktuell halten.",
        example_prompts=["Welche Standardwährung gilt?", "Sind die Kurse für diesen Monat abgerufen?"],
        test_id="einstellungen-system",
        data_sources=[cockpit_entity_source("/api/v1/finance/waehrung/standard"),
                      cockpit_list_source("kurse", "/api/v1/finance/exchange-rates")],
        tables=[{**cockpit_summary_table(table_key="kurse", label="Amtliche Kurse (1 EUR =)", columns=[
            {"key": "to_currency", "label": "Währung", "sortable": True, "filterable": True, "width": 100},
            {"key": "rate", "label": "Kurs", "numeric": True, "width": 120},
            {"key": "rate_date", "label": "Stichtag", "renderKind": "date", "sortable": True, "width": 120},
            {"key": "rate_type", "label": "Kursart", "filterable": True, "width": 140},
            {"key": "source", "label": "Quelle", "width": 320},
        ]), "serverPagination": False}],
        summary=[
            {"key": "waehrung", "label": "Standardwährung", "tone": "info"},
            {"key": "letzter_monatskurs", "label": "BMF-Monatskurse bis", "tone": "neutral"},
            {"key": "letzter_tageskurs", "label": "EZB-Tageskurse bis", "tone": "neutral"},
        ],
        actions=[
            cockpit_refresh_action(permission="finance.read"),
            {"key": "standardwaehrung", "label": "Standardwährung festlegen", "command": "admin.standardwaehrungSetzen",
             "kind": "primary", "dangerLevel": "moderate", "zone": "header", "requiresConfirmation": True,
             "forbiddenForAgents": True, "permission": "finance.waehrung.write",
             "commandEndpoint": "/api/v1/finance/waehrung/standard", "method": "PUT",
             "inputFields": [{"key": "waehrung", "label": "Standardwährung", "type": "select", "required": True,
                              "helpText": "Neue Belege ohne Partnerwährung erhalten diese Währung.",
                              "options": [{"value": c, "label": f"{c} - {n}"} for c, n in WAEHRUNGEN]}]},
            {"key": "kurse_abrufen", "label": "Amtliche Kurse abrufen", "command": "admin.kurseAbrufen",
             "kind": "secondary", "dangerLevel": "moderate", "zone": "header", "permission": "finance.waehrung.write",
             "commandEndpoint": "/api/v1/finance/waehrung/kurse/abrufen", "method": "POST"},
        ],
        no_workflow_reason="Einstellungen ohne Prozesslebenszyklus.",
        context_rail="combined",
    )


EINSTELLUNGEN_SCREEN_BUILDERS: dict[str, Any] = {"einstellungen/system": build_einstellungen_system}
