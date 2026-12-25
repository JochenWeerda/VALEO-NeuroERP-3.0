"""LO-08: die Maske versand/versand-avis legt Avise an und gleicht sie mit der Zustellung ab."""
from __future__ import annotations

from app.api.v1.endpoints.versandprofile import LieferavisCreate, LieferavisOut
from app.core.screen_definitions import get_screen_definition


def _maske() -> dict:
    return get_screen_definition("versand/versand-avis")


def test_anlegen_trifft_den_avisweg():
    anlegen = next(a for a in _maske()["actions"] if a["key"] == "anlegen")
    assert (anlegen["commandEndpoint"], anlegen["method"]) == ("/api/v1/logistik/versand/avise", "POST")
    felder = {f["key"] for f in anlegen["inputFields"]}
    assert felder <= set(LieferavisCreate.model_fields)
    assert {f["key"] for f in anlegen["inputFields"] if f.get("required")} == {
        k for k, f in LieferavisCreate.model_fields.items() if f.is_required()}


def test_abgleich_je_offener_zeile_und_spalten_aus_der_antwort():
    tabelle = _maske()["tables"][0]
    abgleich = tabelle["rowActions"][0]
    assert abgleich["commandEndpoint"] == "/api/v1/logistik/versand/avise/{entity_id}/abgleichen"
    assert abgleich["visibleWhen"]["values"] == ["offen", "bestaetigt"]
    assert {c["key"] for c in tabelle["columns"]} <= set(LieferavisOut.model_fields)
