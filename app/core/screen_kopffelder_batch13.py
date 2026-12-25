"""Kopffelder der Stamm-Batch-13-Masken aus der deklarierten Antwort (Fahrplan M2, Feldvertrag).

Die Daten stehen in ``config/screen_kopffelder_batch13.json``: Masken-IDs und Beschriftungen wiederholen sich
sonst je Python-Datei (Sonar S1192). Nicht aufgefuehrte Masken haben eine fachlich unpassende Quelle und stehen
in der Feldvertrags-Altlast (``config/mask_field_contract_altlast.json``).
"""
from __future__ import annotations

import json
from pathlib import Path

_QUELLE = Path(__file__).resolve().parents[2] / "config" / "screen_kopffelder_batch13.json"

#: screen_id -> ((Feld, Beschriftung), ...)
KOPFFELDER: dict[str, tuple[tuple[str, str], ...]] = {
    screen_id: tuple((feld, beschriftung) for feld, beschriftung in felder)
    for screen_id, felder in json.loads(_QUELLE.read_text(encoding="utf-8"))["masken"].items()
}
