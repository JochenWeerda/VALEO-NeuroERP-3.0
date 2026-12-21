"""The routed PSM list must request a real definition and read the regulatory PSM register (BVL data snapshot).

Since A4b (17.12.2026) the list no longer calls the BVL live (``?source=bvl``); it reads
``/stammdaten/psm-stamm/mittel``, filled by the BVL import (ADR artikelvarianten-katalogquellen-20261215, Punkt 33).
"""
import json
import re
from pathlib import Path
from app.core.screen_definitions import get_screen_definition

def test_routed_psm_list_uses_registered_bvl_definition():
    page = Path(__file__).resolve().parents[1] / "packages/frontend-web/src/pages/agrar/psm/liste.tsx"
    source = page.read_text(encoding="utf-8")
    match = re.search(r'<NativeListPage\s+screenId="([^"]+)"', source)
    assert match is not None
    definition = get_screen_definition(match.group(1))
    assert definition is not None, "Routed PSM list requests a missing ScreenDefinition"
    assert definition["id"] == "agrar/psm-liste"
    quellen = json.dumps(definition.get("dataSources"), ensure_ascii=False)
    assert "/api/v1/stammdaten/psm-stamm/mittel" in quellen and "source=bvl" not in quellen
