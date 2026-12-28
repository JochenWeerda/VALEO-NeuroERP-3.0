"""Anruf-Protokoll und Besuchsberichte zeigen nur ihre Aktivitaetsart.

Bis 28.12.2026 lasen beide Cockpits ``/api/v1/crm/activities`` ohne Filter: Das Anruf-Protokoll zaehlte Besuche,
E-Mails und Notizen mit, die Besuchsberichte ebenso Anrufe. Die Arten stammen aus der Aktivitaetsmaske
(``call`` = Anruf, ``visit`` = Besuch).
"""
from __future__ import annotations

import pytest

from app.core.screen_definitions_cockpit_batch14 import (
    build_crm_anruf_protokoll_screen_definition,
    build_crm_besuchsberichte_screen_definition,
)
from app.core.screen_definitions_stamm import build_crm_aktivitaet_stamm


def _arten_der_maske() -> set[str]:
    def felder(knoten):
        if isinstance(knoten, dict):
            if knoten.get("key") == "type" and knoten.get("options"):
                yield knoten
            for wert in knoten.values():
                yield from felder(wert)
        elif isinstance(knoten, list):
            for wert in knoten:
                yield from felder(wert)

    typ = next(felder(build_crm_aktivitaet_stamm()))
    return {o["value"] for o in typ["options"]}


@pytest.mark.parametrize("bauer,art", [
    (build_crm_anruf_protokoll_screen_definition, "call"),
    (build_crm_besuchsberichte_screen_definition, "visit"),
])
def test_cockpit_liest_nur_seine_art(bauer, art):
    quellen = [q["endpoint"] for q in bauer()["dataSources"]]
    assert quellen == [f"/api/v1/crm/activities?type={art}"]
    assert art in _arten_der_maske()
