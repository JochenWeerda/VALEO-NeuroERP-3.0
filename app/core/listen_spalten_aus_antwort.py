"""Spalten frueherer Platzhalter-Listen aus der deklarierten Zeile ihres Endpunkts (Fahrplan M4).

Eine Platzhalter-Liste zeigt nur Kennung/Name/Status/Datum (``scripts/domaenen_abnahme.py``); die Felder gibt es in der
Antwort meist gar nicht, die Tabelle bleibt leer. ``config/listen_spalten_aus_antwort.json`` nennt nur Listen, deren
Quelle fachlich zur Maske passt - Listen mit fachfremder Quelle (z. B. HACCP-Plaene unter Futtermittel-Bestellung)
bleiben bewusst Platzhalter, damit die Abnahme sie weiter als Luecke zaehlt. Die Daten stehen als Konfiguration, weil
Masken-IDs und Beschriftungen sich sonst je Python-Datei wiederholen (Sonar S1192).
Geprueft durch ``tests/test_listen_spalten_aus_antwort.py``.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_QUELLE = Path(__file__).resolve().parents[2] / "config" / "listen_spalten_aus_antwort.json"

#: screen_id -> ((Feld, Beschriftung, Art), ...)
SPALTEN_AUS_ANTWORT: dict[str, tuple[tuple[str, str, str], ...]] = {
    screen_id: tuple((feld, label, art) for feld, label, art in spalten)
    for screen_id, spalten in json.loads(_QUELLE.read_text(encoding="utf-8"))["masken"].items()
}

_RENDER = {"date": "date", "datetime": "datetime", "status": "status", "currency": "currency", "boolean": "boolean"}
_FILTERBAR = {"text", "status"}
_ZAHL = {"number", "currency"}


def spalten_aus_antwort(screen_id: str, vorgabe: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Spalten der Maske: aus der Antwort, falls hinterlegt, sonst die Vorgabe des Bausteins."""
    felder = SPALTEN_AUS_ANTWORT.get(screen_id)
    if felder is None:
        return list(vorgabe)
    spalten: list[dict[str, Any]] = []
    for index, (key, label, art) in enumerate(felder):
        spalte: dict[str, Any] = {"key": key, "label": label, "sortable": True,
                                  "priority": "primary" if index < 3 else "secondary"}
        if art in _FILTERBAR:
            spalte["filterable"] = True
        if art in _ZAHL:
            spalte["numeric"] = True
        if art in _RENDER:
            spalte["renderKind"] = _RENDER[art]
        spalten.append(spalte)
    return spalten
