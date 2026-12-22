"""Fixed bindings for domain surfaces rendered inside the universal runtime."""

FLOW_PROCESSES = frozenset({
    "order-to-cash", "procure-to-pay", "inventory-to-settlement", "harvest-to-settlement",
    "contract-to-settlement", "complaint-to-resolution", "service-to-customer",
    "finance-to-close", "compliance-to-report",
})
SPECIALIZED_SCREENS = {
    "finance_workbench": frozenset({"finance/bank-abgleich", "mahnwesen/mahnlauf"}),
    "admin_workbench": frozenset({
        "admin/webhooks-liste",
        "admin/control-center",
        "admin/control-center/agent-ops",
        "admin/control-center/superglue",
        "admin/GapPipelineConsole",
        "admin/agenten-integration",
        "admin/postfaecher-anmeldung-rueckruf",
        "admin/screen-studio",
        "admin/setup",
        "admin/setup/dms-integration",
        "admin/voice-channel",
        "admin/vordruck-editor",
        "studio/workspace-composition-preview",
    }),
    "intake": frozenset({"annahme/lkw-registrierung", "annahme/qualitaets-check", "annahme/warteschlange", "annahme/rohware"}),
    "weighing": frozenset({"waage/liste", "waage/neu", "waage/waagen-liste", "waage/wiegungen", "waage/wiegungen-liste"}),
    "feed_workbench": frozenset({"futtermittel/rationseditor", "futtermittel/rationsoptimierung", "portal/rationsoptimierung", "futtermittel/fuetterungsdokumentation-mobil"}),
    "agrar_workbench": frozenset({
        "agrar/kunden-schlagkartei",
        "agrar/milchvieh-karte",
        "agrar/ernte-annahme-erfassung",
        "annahme/abrechnung",
    }),
    "lager_workbench": frozenset({"lager/materialfluss"}),
    "pricing_workbench": frozenset({"konditionen/konditionssystem"}),
    "fleet_workbench": frozenset({"fuhrpark/fahrzeug-vertiefung"}),
    "pos_workbench": frozenset({"pos/terminal", "pos/customer-display"}),
}


def validate_runtime_surface(definition: dict) -> list[str]:
    errors = []
    screen_id = definition.get("id")
    specialized = definition.get("specialized")
    specialized_type = specialized.get("type") if isinstance(specialized, dict) else None
    if not isinstance(specialized_type, str):
        specialized_type = None
    has_surface = "flowSpineWorkspace" in definition or specialized_type in SPECIALIZED_SCREENS
    if has_surface and isinstance(screen_id, str) and screen_id.startswith("tenant/"):
        from app.core.screen_definitions import get_screen_definition
        from app.core.studio_release import definition_hash
        base_id = definition.get("baseScreenId")
        canonical = get_screen_definition(base_id) if isinstance(base_id, str) else None
        baseline = definition.get("nativeBaseline")
        if (not canonical or not isinstance(baseline, dict)
                or baseline.get("sourceHash") != definition_hash(canonical)
                or any(definition.get(key) != canonical.get(key) for key in ("flowSpineWorkspace", "specialized", "mode"))):
            errors.append("fachoberflaechen_basis_ungueltig")
        else:
            screen_id = base_id
    if "flowSpineWorkspace" in definition:
        contract = definition["flowSpineWorkspace"]
        if (not isinstance(contract, dict) or set(contract) != {"processKey"}
                or not isinstance(contract.get("processKey"), str)
                or contract.get("processKey") not in FLOW_PROCESSES
                or screen_id != "workflow/flow-spine-" + str(contract.get("processKey"))
                or definition.get("mode") != "cockpit"):
            errors.append("prozessraum_bindung_ungueltig")
    if specialized_type in SPECIALIZED_SCREENS:
        if (not isinstance(screen_id, str) or screen_id not in SPECIALIZED_SCREENS[specialized_type]
                or specialized.get("id") != screen_id):
            errors.append("fachoberflaechen_bindung_ungueltig")
    for action in definition.get("actions") or []:
        if not isinstance(action, dict):
            continue
        if "surfaceOnly" not in action:
            continue
        if (not isinstance(action["surfaceOnly"], bool)
                or (action["surfaceOnly"] and (
                    not isinstance(specialized, dict)
                    or specialized_type not in SPECIALIZED_SCREENS
                    or not isinstance(screen_id, str)
                    or screen_id not in SPECIALIZED_SCREENS.get(specialized_type, ())
                    or specialized.get("id") != screen_id
                    or action.get("zone", "header") != "header"))):
            errors.append("fachaktion_bindung_ungueltig")
    return errors
