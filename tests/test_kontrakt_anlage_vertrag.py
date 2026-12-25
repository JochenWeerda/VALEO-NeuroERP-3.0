"""KS-01: Die Anlage der Kontraktmaske sendet nur, was POST /kontrakte versteht, und fragt jedes Pflichtfeld ab."""
from __future__ import annotations

from typing import get_args

from app.api.v1.schemas.kontrakte_schemas import ContractType, KonContractIn, KonContractLineIn, QuantityType
from app.core.screen_definitions import get_screen_definition


def _anlage() -> dict:
    return get_screen_definition("agrar/kontrakte")["creation"]


def _feld(key: str) -> dict:
    return next(f for f in _anlage()["fields"] if f["key"] == key)


def _pflicht(modell) -> set[str]:
    return {k for k, f in modell.model_fields.items() if f.is_required()}


def test_kopf_passt_zum_anlageweg():
    anlage = _anlage()
    assert anlage["endpoint"] == "/api/v1/kontrakte" and anlage["responseIdKey"] == "contract_id"
    felder = {f["key"] for f in anlage["fields"]} | set(anlage["defaults"])
    assert felder <= set(KonContractIn.model_fields)
    assert _pflicht(KonContractIn) <= {f["key"] for f in anlage["fields"] if f.get("required")}


def test_positionen_passen_zum_zeilenvertrag():
    zeilen = _feld("lines")["rowFields"]
    assert {f["key"] for f in zeilen} <= set(KonContractLineIn.model_fields)
    assert _pflicht(KonContractLineIn) <= {f["key"] for f in zeilen if f.get("required")}


def test_auswahlwerte_sind_erlaubte_werte():
    assert {o["value"] for o in _feld("contract_type")["options"]} <= set(get_args(ContractType))
    assert {o["value"] for o in _feld("quantity_type")["options"]} <= set(get_args(QuantityType))
    assert _anlage()["defaults"]["unit"] == "dt"


def test_auswahlwege_liegen_unter_kontrakte_auswahl():
    anlage = _anlage()
    assert anlage["dataSources"][0]["endpoint"] == "/api/v1/kontrakte/auswahl/partner"
    artikel = next(f for f in _feld("lines")["rowFields"] if f["key"] == "article_id")
    assert artikel["lookupEndpoint"] == "/api/v1/kontrakte/auswahl/artikel"
    layout = {k for k in anlage["layout"]["fields"]} | {k for t in anlage["layout"]["tabs"] for k in t["fields"]}
    assert layout == {f["key"] for f in anlage["fields"]}
