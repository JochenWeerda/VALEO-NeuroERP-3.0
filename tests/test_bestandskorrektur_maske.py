"""LG-04: die Maske lager/bestandskorrektur erfasst und storniert Korrekturen (vorher Platzhalter auf /lager/bestaende)."""
from __future__ import annotations

from app.api.v1.endpoints.inventory_operations import REASON_CODES, BestandskorrekturIn, StornoIn
from app.core.screen_definitions import get_screen_definition


def _maske() -> dict:
    return get_screen_definition("lager/bestandskorrektur")


def test_liest_die_korrekturbuchungen():
    assert _maske()["dataSources"][0]["endpoint"] == "/api/v1/lager/korrekturen"
    spalten = {c["key"] for c in _maske()["tables"][0]["columns"]}
    assert {"article_number", "article_name", "warehouse_name", "menge", "charge", "bemerkung"} <= spalten


def test_erfassung_trifft_den_schreibweg_mit_allen_pflichtfeldern():
    anlegen = next(a for a in _maske()["actions"] if a["key"] == "anlegen")
    assert (anlegen["commandEndpoint"], anlegen["method"]) == ("/api/v1/lager/bestandskorrektur", "POST")
    felder = {f["key"]: f for f in anlegen["inputFields"]}
    assert set(felder) <= set(BestandskorrekturIn.model_fields)
    pflicht = {k for k, f in BestandskorrekturIn.model_fields.items() if f.is_required()}
    assert pflicht == {k for k, f in felder.items() if f.get("required")}
    assert [o["value"] for o in felder["grund"]["options"]] == list(REASON_CODES)


def test_storno_je_zeile():
    storno = _maske()["tables"][0]["rowActions"][0]
    assert storno["commandEndpoint"] == "/api/v1/lager/korrekturen/{entity_id}/storno"
    assert {f["key"] for f in storno["inputFields"]} <= set(StornoIn.model_fields)
