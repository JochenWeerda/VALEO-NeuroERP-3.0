"""Vertrag: Das ungenutzte, verwundbare LightGBM bleibt aus crm-ai entfernt."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SERVICE = REPO / "services" / "crm-ai"
LIGHTGBM_PIN = re.compile(
    r"(?mi)^\s*lightgbm\s*(?:\[[^\]]+\])?\s*(?:[<>=!~;].*)?$"
)


def _lightgbm_imports() -> list[str]:
    hits: list[str] = []
    for path in sorted(SERVICE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module.split(".", 1)[0]] if node.module else []
            else:
                continue
            if "lightgbm" in modules:
                hits.append(f"{path.relative_to(REPO)}:{node.lineno}")
    return hits


@pytest.mark.unit
def test_crm_ai_does_not_import_lightgbm() -> None:
    assert _lightgbm_imports() == [], (
        "crm-ai importiert LightGBM wieder. Vor einem erneuten Pin ist "
        "CVE-2026-92786 fachlich und technisch neu zu bewerten."
    )


@pytest.mark.unit
def test_crm_ai_manifest_does_not_pin_lightgbm() -> None:
    manifest = (SERVICE / "requirements.txt").read_text(encoding="utf-8")
    assert not LIGHTGBM_PIN.search(manifest), (
        "crm-ai pinnt LightGBM wieder, obwohl kein freigegebener Ladepfad "
        "existiert und CVE-2026-92786 keine Fixversion nennt."
    )
