"""Meridian column-navigation inventory across native screen definitions."""

from app.core.screen_definitions import SCREEN_DEFINITION_BUILDERS, get_screen_definition

ALLOWED = {"single", "listDetail", "listDetailDetail"}
FORBIDDEN = {"transaction", "cockpit", "wizard"}
LIST_PLANS = {"worklist", "analyticalList"}


def _has_tables(screen: dict) -> bool:
    if screen.get("tables"):
        return True
    return any(tab.get("tables") for tab in screen.get("tabs") or [])


def test_every_native_screen_declares_column_navigation() -> None:
    # Stamm-Masken registrieren sich beim ersten Bedarf (get_screen_definition): erst vollstaendig laden, dann ueber
    # eine Kopie iterieren - sonst haengt das Ergebnis von der Testreihenfolge ab.
    from app.core.stamm_object_page_parent import ensure_stamm_screen_registry

    ensure_stamm_screen_registry()
    for screen_id in list(SCREEN_DEFINITION_BUILDERS):
        screen = get_screen_definition(screen_id)
        assert screen is not None
        if screen.get("adapter", {}).get("temporary"):
            continue
        layout = screen.get("layout") or {}
        nav = layout.get("columnNavigation")
        floorplan = layout.get("floorplan")
        assert nav in ALLOWED, (screen_id, nav)
        if floorplan in FORBIDDEN:
            assert nav == "single", screen_id
        if floorplan in LIST_PLANS and _has_tables(screen):
            # An explicit single-column capture/broad table overrides the default.
            declared = SCREEN_DEFINITION_BUILDERS[screen_id]().get("layout", {}).get("columnNavigation")
            assert nav == (declared or "listDetail"), (screen_id, nav)


def test_futtermittel_analysen_is_list_detail_worklist() -> None:
    screen = get_screen_definition("futtermittel/analysen")
    assert screen is not None
    assert screen["layout"]["floorplan"] == "worklist"
    assert screen["layout"]["columnNavigation"] == "listDetail"
    assert screen["layout"]["contextRail"] == "none"
