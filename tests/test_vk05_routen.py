"""VK-05 – dieselben Einstiege für Abnahme, Maskeninventar und Router."""

import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "packages/frontend-web/src/app"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("route", "module"),
    [
        ("sales/rechnungen", "@/pages/verkauf/rechnungen-worklist"),
        ("verkauf/rechnungen", "@/pages/verkauf/rechnungen-worklist"),
        ("sales/rechnungen-liste", "@/pages/sales/rechnungen-liste"),
    ],
)
def test_vk05_einstieg(route: str, module: str) -> None:
    sheet = yaml.safe_load((ROOT / "docs/abnahme/domaenen/verkauf.yaml").read_text(encoding="utf-8"))
    process = next(p for p in sheet["prozesse"] if p["id"] == "VK-05")
    assert route in process["routen"]

    for path, key in [
        (APP / "route-aliases.json", "aliases"),
        (APP / "routing/route-inventory.gen.json", "routes"),
    ]:
        entries = json.loads(path.read_text(encoding="utf-8"))[key]
        assert [e["module"] for e in entries if e.get("path") == route] == [module], path
