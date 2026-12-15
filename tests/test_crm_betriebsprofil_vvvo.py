"""VVVO-Nr. am Betriebsprofil: Format nach ViehVerkV, normalisiert; Maske fuehrt sie in Kopf, Anlage und Bearbeiten."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.crm.schemas import BetriebsProfilCreate, BetriebsProfilUpdate
from app.core.screen_definitions_stamm import build_crm_betriebsprofil_stamm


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


def test_datenbankregel_entspricht_dem_api_format():
    migration = (Path(__file__).resolve().parents[1] / "alembic/versions/crm_betriebsprofil_vvvo_20261202.py").read_text(
        encoding="utf-8")
    assert "'^(276)?[0-9]{12}$'" in migration
    from app.crm import schemas
    assert schemas._VVVO.pattern == r"^(276)?[0-9]{12}$"
    assert re.fullmatch(schemas._VVVO, "276033520120001")
