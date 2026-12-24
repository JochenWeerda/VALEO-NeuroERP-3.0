"""Contract: mcp_mask_action_map stays aligned with generator rules."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_mcp_mask_action_map_check_passes():
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/generate_mcp_mask_action_map.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_mcp_mask_action_map_covers_top_writes_and_blocks_fin_close():
    data = yaml.safe_load((ROOT / "config/mcp_mask_action_map.yaml").read_text(encoding="utf-8"))
    assert "crm.activity.create" in data["mcp_write_tools"]
    assert "crm.contact.log" in data["mcp_write_tools"]
    assert data["fin_close"]["status"] == "blocked_adr_076"
    assert data["fin_close"]["mcp_tool_id"] is None

    by_id = {m["mask_action_id"]: m for m in data["mappings"]}
    assert by_id["mask:crm/customer-360:create_activity"]["mcp_tool_id"] == "crm.activity.create"
    assert by_id["mask:crm/opportunity:create_activity"]["mcp_tool_id"] == "crm.activity.create"
    assert by_id["mask:finance/payment-run:freigeben"]["coverage"] == "open_high"
    assert "mask:finance/ap-invoice:freigeben" not in by_id  # Maske entfernt (BELEG-052 Phase 3b)

    native = {n["mcp_tool_id"] for n in data["mcp_native_writes"]}
    assert native >= {
        "crm.contact.log",
        "sales.invoice.propose",
        "sales.invoice.post",
        "finance.ap_invoice.propose",
    }

    assert by_id["mask:produktion/produktionsleitstand:sync"]["mcp_tool_id"] == "produktion.control.sync"
    assert by_id["mask:planung/kalender:reproject"]["mcp_tool_id"] == "planung.calendar.reproject"
    assert by_id["mask:schnittstelle/mde-inbox:process_pending"]["mcp_tool_id"] == (
        "mobile.sync.process_pending"
    )
    assert by_id["mask:lager/inventur-nebenlaeufe:create_opening"]["coverage"] == (
        "mapped_propose_only"
    )
    assert by_id["mask:lager/inventur-nebenlaeufe:create_opening"]["mcp_tool_id"] == (
        "lager.inventur.propose_opening"
    )
    assert by_id["mask:auswertungen/sanktionspruefung-kunden:check"]["mcp_tool_id"] == (
        "compliance.sanctions.check"
    )
    assert by_id["mask:auswertungen/sanktionspruefung-personal:check"]["mcp_tool_id"] == (
        "compliance.sanctions.check"
    )
    assert by_id["mask:logistik/frachttabellen:anlegen"]["mcp_tool_id"] == (
        "logistik.frachttabelle.anlegen"
    )
    assert by_id["mask:personal/bewerbungen:neu"]["coverage"] == "local_ui"
    assert data.get("classification_complete") is True
    assert data["stats"]["by_coverage"].get("open_medium", 0) == 0
    assert data["stats"]["by_coverage"].get("open_high", 0) == 4
    assert data["stats"]["by_coverage"].get("mapped_propose_only", 0) == 1
    assert by_id["mask:auswertungen/bonus-berechnung:calculate"]["mcp_tool_id"] == (
        "reporting.bonus.calculate"
    )
    assert by_id["mask:auswertungen/abfrage-center:import"]["mcp_tool_id"] == (
        "reporting.query.import_signed"
    )
    assert by_id["mask:einkauf/supplier:neue_bestellung"]["coverage"] == "local_ui"
    assert by_id["mask:admin/postfaecher:neu"]["coverage"] == "local_ui"
    assert by_id["mask:logistik/tourenplanung:anlegen"]["mcp_tool_id"] == "logistik.tour.anlegen"
    assert "mask:einkauf/purchase-order:speichern" not in by_id
    assert data["stats"]["by_coverage"].get("blocked_no_endpoint", 0) == 0
    assert data["stats"]["by_coverage"].get("blocked_missing_tenant", 0) == 0
    from app.core.screen_definitions_listen import LISTEN_SCREEN_BUILDERS

    # Nur Anlage-*Navigationen* sind lokal; eine Anlage als Kommandoweg (Wechselkurse, Warengruppen) wird abgebildet.
    from app.core.screen_definitions_clusters import CLUSTER_SCREEN_BUILDERS

    listen_anlagen = sum(any(a["key"] == "neu" and a.get("navigationRoute") for a in bau()["actions"])
                         for bau in {**LISTEN_SCREEN_BUILDERS, **CLUSTER_SCREEN_BUILDERS}.values())
    # 14 lokale Formular-Resets (sales/credit-notes und sales/gutschrift entfielen 09.11.2026 - Belegmaske, BELEG-052)
    # + Anlage-Navigation je Studio-Liste
    # + 2 Spruenge "Offene Posten" (crm/customer-360 und das Kunden-Cockpit auf derselben Definition, 23.12.2026)
    assert data["stats"]["by_coverage"].get("local_ui", 0) == 14 + 2 + 2 + 2 + listen_anlagen


def test_row_commands_reflect_explicit_capability_release():
    """Each row write carries its versioned domain command; release follows the registry phase."""
    from app.core.screen_definitions import get_screen_definition
    from app.services.mcp_mask_actions import agent_block, iter_actions
    from scripts.generate_mcp_mask_action_map import _generic_coverage

    actions = {
        "logistik/versandprofile": ("versand.deleteProfile", "/api/v1/logistik/versand/profile/{entity_id}/actions/deactivate"),
        "personal/onboarding": ("personal.deleteOnboarding", "/api/v1/training/onboarding/runs/{entity_id}/actions/loeschen"),
        "personal/qualifikationen": ("personal.deleteQualifikation", "/api/v1/training/qualifications/{entity_id}/actions/loeschen"),
        "personal/schulungen": ("personal.deleteSchulung", "/api/v1/training/assignments/{entity_id}/actions/loeschen"),
    }
    for screen, (command, endpoint) in actions.items():
        action = next(a for a in iter_actions(get_screen_definition(screen)) if a["key"] == "loeschen")
        assert action["command"] == command and action["commandEndpoint"] == endpoint
        assert action["domainCommand"].endswith(".v1")
        coverage = _generic_coverage({"mask": screen, "source": {"actionKey": "loeschen"}})
        # Seit 24.11.2026 (M5) Default Deny: frei ist nur, was write_capabilities ausdruecklich freigibt
        # (Versandprofil); die Personal-Aktionen stehen dort mit agent_write_enabled: false.
        if screen == "logistik/versandprofile":
            assert agent_block(action, screen) is None
            assert coverage["coverage"] == "mapped_generic" and coverage["mcp_tool_id"] == "mask.action.execute"
        else:
            assert agent_block(action, screen) == "capability_nicht_freigegeben"
            assert coverage["coverage"] == "blocked_unreleased" and coverage["mcp_tool_id"] is None


def test_invalid_read_view_is_not_misclassified_as_human_policy(monkeypatch):
    from app.core import screen_definitions
    from scripts.generate_mcp_mask_action_map import _generic_coverage
    definition = {"id": "test/mixed", "actions": [{"key": "history", "localEffect": "view",
        "readView": {"endpoint": "/api/v1/test"}, "commandEndpoint": "/api/v1/test"}]}
    monkeypatch.setattr(screen_definitions, "get_screen_definition", lambda *_: definition)
    result = _generic_coverage({"mask": "test/mixed", "source": {"actionKey": "history"}})
    assert result["coverage"] == "blocked_invalid_contract" and result["mcp_tool_id"] is None
