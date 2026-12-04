"""Bearbeiten-Vertraege der Stamm-ObjectPages: kein toter Knopf, gleiche Freigabe in Maske, CLI und Frontend."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.core.screen_definitions import get_screen_definition
from app.core.stamm_bearbeiten_vertraege import BEARBEITEN_WEGE, NUR_LESEN, bearbeiten_vertrag
from app.core.stamm_object_page_parent import build_stamm_object_page, stamm_entity_source, stamm_kopf_tab
from app.core.stamm_object_page_parent import ensure_stamm_screen_registry
from valeo_cli import resource

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "packages/frontend-web/src/components/mask-builder/runtime/resource-response-adapter.ts"
BEARBEITEN = {"edit", "bearbeiten"}

ensure_stamm_screen_registry()


def _bearbeiten(screen_id: str) -> list[dict]:
    definition = get_screen_definition(screen_id) or {}
    return [a for a in definition.get("actions", []) if a.get("key") in BEARBEITEN]


def test_tabellen_ueberschneiden_sich_nicht():
    assert not set(BEARBEITEN_WEGE) & set(NUR_LESEN)


@pytest.mark.parametrize("screen_id", sorted(NUR_LESEN))
def test_nur_lesen_hat_keinen_bearbeiten_knopf(screen_id):
    assert get_screen_definition(screen_id), screen_id
    assert _bearbeiten(screen_id) == []


@pytest.mark.parametrize("screen_id", sorted(BEARBEITEN_WEGE))
def test_bearbeiten_weg_ist_vollstaendig_deklariert(screen_id):
    methode, endpunkt, felder = BEARBEITEN_WEGE[screen_id]
    (aktion,) = _bearbeiten(screen_id)
    assert (aktion["method"], aktion["commandEndpoint"]) == (methode, endpunkt)
    assert aktion["responseAdapter"] == "resource.v1" and aktion["forbiddenForAgents"] is True
    assert aktion["inputPrefill"] == "entity"
    assert [f["key"] for f in aktion["inputFields"]] == list(felder)
    assert not any(f.get("readOnly") for f in aktion["inputFields"])


@pytest.mark.parametrize("screen_id", sorted(BEARBEITEN_WEGE))
def test_cli_gibt_denselben_weg_frei(screen_id):
    methode, endpunkt, _ = BEARBEITEN_WEGE[screen_id]
    (aktion,) = _bearbeiten(screen_id)
    assert resource.ROUTES[screen_id] == {f"{methode} {endpunkt}"}
    assert resource.supported(aktion, screen_id)


def test_kontakt_bearbeiten_verwendet_teilupdate_und_bestaetigt_die_kennung():
    from app.api.v1.schemas.contacts_schemas import ContactDetail
    from app.api.v1.schemas.crm import ContactUpdate

    (action,) = _bearbeiten("crm/kontakt")
    fields = {field["key"] for field in action["inputFields"]}
    assert fields == set(ContactUpdate.model_fields)
    assert fields <= set(ContactDetail.model_fields)
    assert resource.supported(action, "crm/kontakt")
    valid_id = "kontakt-1"
    assert resource.result(action, valid_id, {"data": {"id": valid_id}}, 200)["resourceId"] == valid_id
    for data in ({"id": valid_id}, {"data": {"id": "kontakt-2"}}, {"data": None}):
        with pytest.raises(ValueError, match="Ressource"):
            resource.result(action, valid_id, data, 200)


def test_frontend_gibt_dieselben_wege_frei():
    text = ADAPTER.read_text(encoding="utf-8")
    for screen_id, (methode, endpunkt, _) in BEARBEITEN_WEGE.items():
        assert re.search(rf"'{re.escape(screen_id)}': \['{re.escape(methode)} {re.escape(endpunkt)}'\]", text), screen_id


def _shell(screen_id: str, **kwargs) -> dict:
    return build_stamm_object_page(
        screen_id=screen_id, domain="test", title="T", subtitle="t", identity_field="name",
        data_sources=[stamm_entity_source("/api/v1/test/{entity_id}")],
        tabs=[stamm_kopf_tab([{"key": "name", "label": "Name", "type": "text"}])],
        edit_permission="test.update", no_workflow_reason="Test.", business_purpose="Test.",
        example_prompts=["Test"], test_id="t", **kwargs)


def test_unbekannte_maske_behaelt_ihre_bearbeiten_aktion():
    (aktion,) = _shell("test/unbekannt")["actions"]
    assert aktion["key"] == "edit" and "commandEndpoint" not in aktion


def test_ausdrueckliche_overrides_gehen_vor_der_tabelle():
    (aktion,) = _shell("lager/charge", edit_action_overrides={"commandEndpoint": "/api/v1/x/{entity_id}"})["actions"]
    assert aktion["commandEndpoint"] == "/api/v1/x/{entity_id}"


def test_fehlendes_feld_bricht_den_bau_ab():
    with pytest.raises(ValueError, match="fehlt"):
        bearbeiten_vertrag("fibu/anlage", [stamm_kopf_tab([{"key": "name", "label": "Name"}])])


def test_zusatzfeld_ergaenzt_die_maske():
    overrides, grund = bearbeiten_vertrag("personal/mitarbeiter", [stamm_kopf_tab([
        {"key": k, "label": k, "type": "text", "readOnly": k == "status"} for k in ("name", "email", "abteilung", "status")
    ])])
    assert grund is None
    assert [f["key"] for f in overrides["inputFields"]] == ["name", "email", "abteilung", "position", "status"]
    assert "readOnly" not in overrides["inputFields"][-1]
