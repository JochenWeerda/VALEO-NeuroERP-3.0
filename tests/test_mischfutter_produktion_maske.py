"""PM-04: die Produktionsauftragsliste legt an, gibt frei, startet, meldet fertig und storniert.

Vorher war ``produktion/mischfutter-produktion`` eine nur lesende Liste; die Hooks in lib/api/produktion.ts hatten
keinen Aufrufer.
"""
from __future__ import annotations

from app.api.v1.endpoints.produktion_mischfutter import ProduktionsauftragIn, ProduktionsauftragOut, ProduktionsauftragStatusIn
from app.core.screen_definitions import get_screen_definition


def _maske() -> dict:
    return get_screen_definition("produktion/mischfutter-produktion")


def test_anlegen_trifft_den_auftragsweg_mit_seinen_pflichtfeldern():
    anlegen = next(a for a in _maske()["actions"] if a["key"] == "anlegen")
    assert (anlegen["commandEndpoint"], anlegen["method"]) == ("/api/v1/produktion/mischfutter/auftrag", "POST")
    felder = {f["key"] for f in anlegen["inputFields"]}
    assert felder <= set(ProduktionsauftragIn.model_fields)
    pflicht = {f["key"] for f in anlegen["inputFields"] if f.get("required")}
    assert pflicht == {k for k, f in ProduktionsauftragIn.model_fields.items() if f.is_required()}


def test_statuswechsel_folgen_dem_auftragsfluss():
    zeile = {a["key"]: a for a in _maske()["tables"][0]["rowActions"]}
    fluss = {key: (a["inputFields"][0]["defaultValue"], tuple(a["visibleWhen"]["values"])) for key, a in zeile.items()}
    assert fluss == {
        "freigeben": ("freigegeben", ("erstellt",)),
        "starten": ("in_produktion", ("freigegeben",)),
        "fertig": ("fertig", ("in_produktion",)),
        "stornieren": ("storniert", ("erstellt", "freigegeben")),
    }
    for a in zeile.values():
        ProduktionsauftragStatusIn(status=a["inputFields"][0]["defaultValue"])
        assert a["commandEndpoint"].endswith("/auftrag/{entity_id}/status") and a["method"] == "PATCH"
    assert zeile["fertig"]["requiresConfirmation"] and zeile["freigeben"]["requiresConfirmation"]


def test_spalten_stehen_in_der_antwort():
    spalten = {c["key"] for c in _maske()["tables"][0]["columns"]}
    assert "chargen_id" in spalten and "charge_id" not in spalten
    assert spalten <= set(ProduktionsauftragOut.model_fields)
