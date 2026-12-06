"""Quell-JSON ist gueltiges UTF-8 ohne Ersatzzeichen (CI-Haertung 04.12.2026).

Sonar meldete "Invalid character ... mask-builder-customer.json at line 183": dort stand U+FFFD statt "ss"/Umlaut -
ein alter Kodierungsverlust ("Au\ufffdendienst"). Diese Pruefung haelt alle JSON-Dateien im Sonar-Quellbereich sauber.
"""
from __future__ import annotations

from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
BEREICHE = ("app", "modules", "packages/frontend-web/src", "services")


def test_json_quellen_sind_sauberes_utf8():
    befunde = []
    for bereich in BEREICHE:
        for datei in (WURZEL / bereich).rglob("*.json"):
            if "node_modules" in datei.parts:
                continue
            roh = datei.read_bytes()
            try:
                text = roh.decode("utf-8")
            except UnicodeDecodeError as fehler:
                befunde.append(f"{datei.relative_to(WURZEL)}: kein UTF-8 ({fehler})")
                continue
            if "\ufffd" in text:
                zeile = text[: text.index("\ufffd")].count("\n") + 1
                befunde.append(f"{datei.relative_to(WURZEL)}:{zeile}: Ersatzzeichen U+FFFD (Kodierungsverlust)")
    assert befunde == []
