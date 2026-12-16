"""Studio-Objektmaske fuer das bestehende mandantengebundene Sortenregister."""
from app.core.stamm_object_page_parent import (
    build_stamm_object_page,
    stamm_entity_source,
    stamm_kopf_tab,
    stamm_lazy_table_tab,
    stamm_tab_source,
)


def build_agrar_sorte_stamm() -> dict:
    fields = [
        {"key": "variety_number", "label": "Sortennummer", "type": "text", "required": True},
        {"key": "name", "label": "Sorte", "type": "text", "required": True},
        {"key": "description", "label": "Beschreibung", "type": "text"},
        {"key": "crop_type", "label": "Kultur", "type": "text"},
        {"key": "zuechter", "label": "Züchter", "type": "text"},
        {"key": "zulassungsjahr", "label": "Zulassungsjahr", "type": "number"},
        {"key": "reifezahl", "label": "Reifezahl", "type": "text"},
        {"key": "qualitaetsgruppe", "label": "Qualitätsgruppe", "type": "text"},
    ]
    endpoint = "/api/v1/agrar/varieties/{entity_id}"
    return build_stamm_object_page(
        screen_id="agrar/saatgut/sorte", domain="agrar", title="Sorte", subtitle="Sortenregister",
        table_profile="standard",
        identity_field="name",
        data_sources=[
            stamm_entity_source(endpoint),
            # Sorteneigenschaften (ADR artikelvarianten-katalogquellen-20261215, K4c): Noten aus den Sortenlisten.
            stamm_tab_source("eigenschaften", "/api/v1/stammdaten/sorten/{entity_id}/eigenschaften", page_size=200),
        ],
        tabs=[
            stamm_kopf_tab([*fields, {"key": "aktiv", "label": "Aktiv", "type": "boolean", "readOnly": True}]),
            stamm_lazy_table_tab(key="eigenschaften", label="Sorteneigenschaften", data_source_key="eigenschaften",
                                 server_pagination=False, columns=[
                {"key": "merkmal", "label": "Merkmal", "width": 240, "sortable": True, "filterable": True},
                {"key": "wert", "label": "Note", "width": 80},
                {"key": "skala", "label": "Skala", "width": 70},
                {"key": "art", "label": "Art / Nutzung", "width": 200, "filterable": True},
                {"key": "region", "label": "Region", "width": 120, "filterable": True},
                {"key": "jahr", "label": "Liste", "width": 70, "sortable": True},
                {"key": "quelle", "label": "Quelle", "width": 140, "filterable": True},
                {"key": "neu", "label": "Neu/vorlaeufig", "renderKind": "boolean", "width": 110},
                {"key": "synthetisch", "label": "Testdaten", "renderKind": "boolean", "width": 90},
            ]),
        ],
        edit_permission="agrar.sorte.update", no_workflow_reason="Sortenstamm ohne eigenen Ablauf.",
        business_purpose="Sortenstammdaten anzeigen und bearbeiten.", example_prompts=["Welche Kultur hat Sorte {entity_id}?"],
        test_id="agrar-sorte-stamm", bundle_group="agrar",
        edit_action_overrides={"commandEndpoint": endpoint, "method": "PUT", "forbiddenForAgents": True,
                               "responseAdapter": "resource.v1", "inputPrefill": "entity", "inputFields": fields},
    )
