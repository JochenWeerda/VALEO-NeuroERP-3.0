"""LO-02: Fahrerstamm legt an und aendert ueber die echten Wege /transporte/fahrer (POST/PATCH).

Die Maske darf nur Felder senden, die das jeweilige Pydantic-Modell kennt, und muss jedes Pflichtfeld
des Anlagewegs abfragen - sonst antwortet der Weg 422 und die Maske ist ein Platzhalter mit Knopf.
"""
from __future__ import annotations

from app.api.v1.endpoints.transporte import FahrerPatch, FahrerPayload
from app.core.screen_definitions import get_screen_definition

DETAIL = "transporte/fahrer-detail"


def _aktion(screen: dict, key: str) -> dict:
    return next(a for a in screen["actions"] if a["key"] == key)


def test_anlage_sendet_nur_felder_des_anlagewegs_und_alle_pflichtfelder():
    creation = get_screen_definition(DETAIL)["creation"]
    assert creation["endpoint"] == "/api/v1/transporte/fahrer"
    felder = {f["key"] for f in creation["fields"]} | set(creation.get("defaults", {}))
    assert felder <= set(FahrerPayload.model_fields)
    pflicht = {k for k, f in FahrerPayload.model_fields.items() if f.is_required()}
    abgefragt = {f["key"] for f in creation["fields"] if f.get("required")}
    assert pflicht <= abgefragt


def test_bearbeiten_patcht_nur_aenderbare_felder():
    edit = _aktion(get_screen_definition(DETAIL), "edit")
    assert edit["method"] == "PATCH"
    assert edit["commandEndpoint"] == "/api/v1/transporte/fahrer/{entity_id}"
    assert {f["key"] for f in edit["inputFields"]} <= set(FahrerPatch.model_fields)


def test_liste_oeffnet_die_anlage():
    neu = _aktion(get_screen_definition("transporte/fahrer"), "neu")
    assert neu["navigationRoute"] == "/transporte/fahrer/neu"
    assert neu["command"] == "driver.create"
    assert "stubReason" not in neu
