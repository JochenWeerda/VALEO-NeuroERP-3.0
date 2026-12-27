"""Wache: ``localEffect: "refresh"`` heisst "nur neu laden, keine Serverwirkung" und schliesst einen Kommandoweg aus.

``UniversalNativeCockpitPage`` faengt Aktionen mit ``refresh`` ab und laedt nur neu - eine Kopfaktion mit
``commandEndpoint`` und ``refresh`` erreicht ihre Seite nie. So taten "Erklaerungsart anlegen" und "Unterlage
einstellen" bei der Browserabnahme am 27.12.2026 nichts. Nach einem Kommando laedt die Seite ohnehin neu.
"""
from __future__ import annotations

from app.core.screen_definitions import SCREEN_DEFINITION_BUILDERS


def _aktionen(definition: dict) -> list[dict]:
    aktionen = list(definition.get("actions") or [])
    for register in definition.get("tabs") or []:
        for tabelle in register.get("tables") or []:
            aktionen += tabelle.get("rowActions") or []
    for tabelle in definition.get("tables") or []:
        aktionen += tabelle.get("rowActions") or []
    return aktionen


def test_keine_aktion_ist_zugleich_kommando_und_nur_neu_laden():
    funde = []
    for screen_id, builder in list(SCREEN_DEFINITION_BUILDERS.items()):
        definition = builder()
        funde += [f"{screen_id}:{a.get('key')}" for a in _aktionen(definition)
                  if a.get("localEffect") == "refresh" and a.get("commandEndpoint")]
    assert funde == []


def test_wache_erkennt_das_muster():
    assert _aktionen({"actions": [{"key": "x", "localEffect": "refresh", "commandEndpoint": "/api/v1/x"}],
                      "tabs": [{"tables": [{"rowActions": [{"key": "y"}]}]}]})[0]["key"] == "x"
