"""EW-07: Die Ernte-Abrechnung fuehrt in die Abrechnungssteuerung (Regel, Messnachweis, Freigabe) - mit Fachroute."""
from __future__ import annotations

import json
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def test_ernte_abrechnung_fuehrt_zur_abrechnungssteuerung():
    from app.core.screen_definitions import get_screen_definition

    aktion = next(a for a in get_screen_definition("agrar/ernte-annahme-abrechnung")["actions"]
                  if a["key"] == "abrechnungssteuerung")
    assert aktion["navigationRoute"] == "/agrar/abrechnungssteuerung?acceptance_id={entity_id}"
    assert get_screen_definition("agrar/harvest-controls")["id"] == "agrar/harvest-controls"


def test_abrechnungssteuerung_hat_eine_fachroute():
    aliase = json.loads((WURZEL / "packages/frontend-web/src/app/route-aliases.json").read_text(encoding="utf-8"))
    eintraege = aliase if isinstance(aliase, list) else next(v for v in aliase.values() if isinstance(v, list))
    assert {"module": "@/pages/agrar/abrechnungssteuerung", "path": "agrar/abrechnungssteuerung"} in eintraege
    assert (WURZEL / "packages/frontend-web/src/pages/agrar/abrechnungssteuerung.tsx").exists()
