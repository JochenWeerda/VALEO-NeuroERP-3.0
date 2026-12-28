"""Vertrag: StammListenParent-Shell fuer Listen-ScreenDefinitions (UIX-STAMM-LISTEN-PARENT)."""

from __future__ import annotations

import pytest

from app.core.screen_definitions_listen import LISTEN_SCREEN_BUILDERS
from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_neu_action

PILOT_LIST_SCREENS = (
    "agrar/saatgut-liste",
    "agrar/duenger-liste",
    "einkauf/lieferanten",
    "finance/debitoren-liste",
    "finance/kreditoren-liste",
    "futtermittel/mischfuttermittel-liste",
    "crm/opportunities-liste",
)

SHARED_LAYOUT_KEYS = {
    "floorplan": "worklist",
    "preferredMode": "desktopDense",
    "mobileMode": "mobileStack",
    "touchTargetPx": 44,
    "tableProfile": "standard",
}

ROW_ROUTE_BY_SCREEN = {
    "agrar/saatgut-liste": "/agrar/saatgut/{id}",
    "agrar/duenger-liste": "/agrar/duenger/{id}",
    "einkauf/lieferanten": "/einkauf/lieferanten/{id}",
    "finance/debitoren-liste": "/finance/debitor/{id}",
    "finance/kreditoren-liste": "/finance/kreditor/{id}",
    "futtermittel/mischfuttermittel-liste": "/futtermittel/mischfuttermittel/{id}",
    "crm/opportunities-liste": "/crm/opportunity/{id}",
}

TABLE_PROFILE_BY_SCREEN = {
    "finance/debitoren-liste": "financial",
    "finance/kreditoren-liste": "financial",
}


@pytest.mark.parametrize("screen_id", PILOT_LIST_SCREENS)
def test_pilot_listen_children_share_stamm_list_shell(screen_id: str) -> None:
    builder = LISTEN_SCREEN_BUILDERS[screen_id]
    screen = builder()
    assert screen["mode"] == "list"
    assert screen["adapter"]["type"] == "native"
    assert screen["adapter"]["temporary"] is False
    assert len(screen["dataSources"]) == 1
    assert screen["dataSources"][0]["key"] == "list"
    table = screen["tables"][0]
    assert table["key"] == "list"
    assert table["virtualized"] is True
    assert table.get("rowRouteTemplate") == ROW_ROUTE_BY_SCREEN[screen_id]
    layout = screen["layout"]
    for key, value in SHARED_LAYOUT_KEYS.items():
        expected = TABLE_PROFILE_BY_SCREEN.get(screen_id, value) if key == "tableProfile" else value
        assert layout[key] == expected, f"{screen_id}.layout.{key}"
    assert screen["agentContract"]["testSelectors"]["screenRoot"] == f"[data-testid='screen-{screen_id}']"
    assert screen.get("noWorkflowReason")
    assert any(action.get("key") == "export" for action in screen["actions"])


def test_offene_auftragspositionen_binden_docflow_felder_und_auftragsroute() -> None:
    from app.api.v1.endpoints.o2c_chain import OpenOrderPosition, router
    from app.core.screen_definitions_domain_batch15 import (
        build_verkauf_unerledigte_auftrags_positionen_screen_definition,
    )

    screen = build_verkauf_unerledigte_auftrags_positionen_screen_definition()
    endpoint = next(route.path for route in router.routes if route.name == "list_open_positions")
    assert screen["dataSources"][0]["endpoint"] == f"/api/v1{endpoint}"
    table = screen["tables"][0]
    assert {column["key"] for column in table["columns"]} == OpenOrderPosition.model_fields.keys() - {"id", "order_id"}
    assert table["rowRouteTemplate"] == "/sales/order-editor/{order_id}"


def test_build_stamm_list_screen_validates_row_route_template() -> None:
    with pytest.raises(ValueError, match="Platzhalter"):
        build_stamm_list_screen(
            screen_id="demo/liste",
            domain="demo",
            title="Demo",
            subtitle="Demo",
            endpoint="/api/v1/demo",
            row_route="/demo/detail",
            columns=[{"key": "name", "label": "Name"}],
            actions=[stamm_list_neu_action("Neu", "/demo/neu")],
            row_actions=[],
            purpose="Demo",
            prompts=["Demo?"],
            bundle="demo",
            no_workflow="Kein Ablauf.",
        )


#: Seit Runtime46/M2 Cockpits statt Listen (Studio-Umbau; Floorplan cockpit statt worklist).
COCKPIT_STATT_LISTE = frozenset({
    "waage/liste",
    "waage/waagen-liste",
    "waage/wiegungen-liste",
    "agrar/milchvieh-crosssell",
    "agrar/kunden-schlagkartei",
    "agrar/milchvieh-karte",
    "agrar/ernte-annahme-erfassung",
    "annahme/abrechnung",
    "lager/materialfluss",
    "konditionen/konditionssystem",
    "fuhrpark/fahrzeug-vertiefung",
    "admin/externe-gates",
    "admin/control-center/agent-ops",
    "admin/control-center/superglue",
    "admin-suite",
    "admin-suite/migration",
    "admin-suite/security",
    "admin-suite/ki-anbieter",
    "admin-suite/connectoren",
    "admin-suite/pos-fiscalization",
    "admin/GapPipelineConsole",
    "admin/agenten-integration",
    "admin/postfaecher-anmeldung-rueckruf",
    "admin/screen-studio",
    "admin/setup",
    "admin/setup/dms-integration",
    "admin/voice-channel",
    "admin/vordruck-editor",
    "studio/workspace-composition-preview",
})


def test_all_listen_builders_use_parent_factory() -> None:
    for screen_id, builder in LISTEN_SCREEN_BUILDERS.items():
        screen = builder()
        assert screen["id"] == screen_id
        if screen_id in COCKPIT_STATT_LISTE:
            assert screen["layout"]["floorplan"] == "cockpit", screen_id  # schrumpft mit dem Umbau
            continue
        assert screen["layout"]["floorplan"] == "worklist"
        assert screen["tables"][0]["virtualized"] is True


def test_beleg_listen_zeilen_navigation_gate_c() -> None:
    """Gate C: Belegliste je Belegart oeffnet die Belegmaske derselben Belegart (DocFlow, BELEG-052)."""
    from app.core.belegvertrag import BELEGARTEN
    from app.core.screen_definitions import get_screen_definition

    for art in BELEGARTEN:
        liste = get_screen_definition(f"beleg-liste/{art.replace('_', '-')}")
        assert liste["tables"][0]["rowRouteTemplate"] == f"/belege/{art}/{{id}}"
        assert liste["dataSources"][0]["endpoint"] == f"/api/v1/belege/{art}"


def test_lieferabgleich_zeigt_auftragspositionen_statt_rahmenauftraege() -> None:
    from app.api.v1.endpoints.o2c_chain import OpenOrderPosition, router
    from app.core.screen_definitions_domain_batch15 import (
        build_sales_auftrag_lieferschein_abgleich_screen_definition,
    )

    screen = build_sales_auftrag_lieferschein_abgleich_screen_definition()
    route = next(route for route in router.routes if route.name == "delivery_comparison")
    assert screen["dataSources"][0]["endpoint"] == f"/api/v1{route.path}"
    assert len(route.dependencies) >= 2
    table = screen["tables"][0]
    assert {column["key"] for column in table["columns"]} == OpenOrderPosition.model_fields.keys() - {"id", "order_id"}
    assert table["rowRouteTemplate"] == "/sales/order-editor/{order_id}"
