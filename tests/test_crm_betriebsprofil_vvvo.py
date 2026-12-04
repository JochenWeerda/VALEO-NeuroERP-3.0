"""VVVO-Nr. am Betriebsprofil: Format nach ViehVerkV, normalisiert; Maske fuehrt sie in Kopf, Anlage und Bearbeiten."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.crm import models
from app.crm.router import update_betriebsprofil
from app.crm.schemas import BetriebsProfilCreate, BetriebsProfilFachUpdate, BetriebsProfilUpdate
from app.core.screen_definitions_stamm import build_crm_betriebsprofil_stamm
from app.services.mcp_execution_service import ToolExecutionRequest, execute_mcp_tool
from valeo_cli import resource


@pytest.mark.parametrize(("eingabe", "gespeichert"), [
    ("033520120001", "033520120001"),
    ("03 352 012 0001", "033520120001"),
    ("276.03.352.012.0001", "276033520120001"),
    ("", None),
    (None, None),
])
def test_vvvo_wird_normalisiert(eingabe, gespeichert):
    assert BetriebsProfilCreate(name="Hof", vvvo_nr=eingabe).vvvo_nr == gespeichert
    assert BetriebsProfilUpdate(vvvo_nr=eingabe).vvvo_nr == gespeichert


@pytest.mark.parametrize("falsch", ["12345", "0335201200012", "DE033520120001", "27603352012000"])
def test_falsches_vvvo_format_wird_abgelehnt(falsch):
    with pytest.raises(ValidationError, match="VVVO-Nr"):
        BetriebsProfilUpdate(vvvo_nr=falsch)


def test_maske_fuehrt_die_vvvo_in_kopf_anlage_und_bearbeiten():
    d = build_crm_betriebsprofil_stamm()
    kopf = [f["key"] for t in d["tabs"] for f in t.get("fields", [])]
    (bearbeiten,) = d["actions"]
    assert "vvvo_nr" in kopf
    assert "vvvo_nr" in [f["key"] for f in d["creation"]["fields"]]
    assert "vvvo_nr" in [f["key"] for f in bearbeiten["inputFields"]]


@pytest.mark.asyncio
async def test_maske_cli_und_mcp_pflegen_dasselbe_profil_mandantengebunden():
    engine = create_engine("sqlite://")
    models.BetriebsProfil.metadata.create_all(engine, tables=[
        models.Contact.__table__, models.BetriebsProfil.__table__,
    ])
    with Session(engine) as db:
        db.add_all([
            models.BetriebsProfil(id="hof-a", tenant_id="mandant-a", name="Hof A", notes="Alt"),
            models.BetriebsProfil(id="hof-b", tenant_id="mandant-b", name="Hof B"),
        ])
        db.commit()
        (action,) = build_crm_betriebsprofil_stamm()["actions"]
        assert {field["key"] for field in action["inputFields"]} == set(BetriebsProfilFachUpdate.model_fields)
        method, path, body = resource.prepare(
            action, "crm/betriebsprofil", "hof-a", {"flaeche_ha": 1.25, "notes": None}, "execute", False,
        )
        assert (method, path) == ("PUT", "/api/v1/crm/betriebsprofile/hof-a")
        rest = await update_betriebsprofil("hof-a", BetriebsProfilUpdate(**body), db, "mandant-a")
        assert resource.result(action, "hof-a", rest.model_dump(), 200)["resourceId"] == "hof-a"
        assert (rest.name, rest.flaeche_ha, rest.notes) == ("Hof A", 1.25, None)

        user = {"sub": "mitarbeiter", "roles": ["CRM_BEARBEITEN"], "scopes": ["crm:write"],
                "raw": {"tenant_id": "mandant-a", "identity_type": "human"}}
        request = ToolExecutionRequest(tool_name="crm.betriebsprofil.update", mode="dryRun", parameters={
            "profil_id": "hof-a", "aenderungen": {"vvvo_nr": "03 352 012 0001", "tierbestand": 20},
        })
        assert execute_mcp_tool(db, request, user, None)["proposedChanges"]["vvvo_nr"] == "033520120001"
        assert db.get(models.BetriebsProfil, "hof-a").vvvo_nr is None

        execute = request.model_copy(update={"mode": "execute"})
        response = execute_mcp_tool(db, execute, user, None)["profil"]
        assert (response["id"], response["tierbestand"], response["vvvo_nr"]) == ("hof-a", 20, "033520120001")
        assert db.get(models.BetriebsProfil, "hof-a").tierbestand == 20
        foreign = execute.model_copy(update={"parameters": {**execute.parameters, "profil_id": "hof-b"}})
        with pytest.raises(HTTPException) as denied:
            execute_mcp_tool(db, foreign, user, None)
        assert denied.value.status_code == 404
        assert db.get(models.BetriebsProfil, "hof-b").tierbestand is None

        agent = {**user, "raw": {**user["raw"], "identity_type": "agent"}}
        with pytest.raises(HTTPException) as denied:
            execute_mcp_tool(db, execute, agent, None)
        assert denied.value.status_code == 403


def test_datenbankregel_entspricht_dem_api_format():
    migration = (Path(__file__).resolve().parents[1] / "alembic/versions/crm_betriebsprofil_vvvo_20261202.py").read_text(
        encoding="utf-8")
    assert "'^(276)?[0-9]{12}$'" in migration
    from app.crm import schemas
    assert schemas._VVVO.pattern == r"^(276)?[0-9]{12}$"
    assert re.fullmatch(schemas._VVVO, "276033520120001")
