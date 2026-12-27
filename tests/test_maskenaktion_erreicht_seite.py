"""Jede deklarierte Maskenaktion muss in der Oberflaeche etwas ausloesen koennen.

Abnahme KS-22 (27.12.2026): "Übersicht drucken" auf strecke/nawaro-uebersicht-drucken tat nichts - die Seite
renderte das nackte Cockpit ohne ``onAction``, der Klick verlief im Leeren. Beim Suchen fiel ein zweiter, groesserer
Bruch auf: 133 Cockpit-Knoepfe "Aktualisieren" trugen ``localEffect: "refetch"``, ein Wert, den das Frontend nicht
kennt (es faengt ``refresh``) - also luden sie nie neu. Beide Faelle meldete keine Pruefung, weil Server und
Oberflaeche je fuer sich stimmig waren.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.core import screen_definitions as sd

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_TS = ROOT / "packages/frontend-web/src/components/mask-builder/schema.ts"
PAGES = ROOT / "packages/frontend-web/src/pages"


def _definitionen() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for mask_id in sorted(sd._SCREEN_DEFINITIONS):
        definition = sd.get_screen_definition(mask_id)
        if definition:
            out[mask_id] = definition
    return out


def _aktionen(definition: dict) -> list[dict]:
    aktionen = list(definition.get("actions") or [])
    for table in definition.get("tables") or []:
        aktionen += list(table.get("rowActions") or []) + list(table.get("bulkActions") or [])
    return aktionen


def _frontend_local_effects() -> set[str]:
    text = SCHEMA_TS.read_text(encoding="utf-8")
    match = re.search(r"localEffect\?:\s*((?:'[a-z_]+'\s*\|?\s*)+)", text)
    assert match, "localEffect-Union in schema.ts nicht gefunden"
    werte = set(re.findall(r"'([a-z_]+)'", match.group(1)))
    assert {"download", "refresh"} <= werte, werte  # Muster selbst pruefen: es muss die echte Union treffen
    return werte


def test_local_effect_kennt_das_frontend() -> None:
    erlaubt = _frontend_local_effects()
    fremd = sorted(
        f"{mask_id}:{aktion.get('key')}={aktion['localEffect']}"
        for mask_id, definition in _definitionen().items()
        for aktion in _aktionen(definition)
        if aktion.get("localEffect") and aktion["localEffect"] not in erlaubt
    )
    assert not fremd, f"localEffect, den die Oberflaeche nicht ausfuehrt: {fremd[:20]}"


def _nackte_cockpit_seiten() -> dict[str, list[str]]:
    """screenId -> Seitendateien, die UniversalNativeCockpitPage ohne Aktionsbehandlung rendern."""
    seiten: dict[str, list[str]] = {}
    for datei in PAGES.rglob("*.tsx"):
        text = datei.read_text(encoding="utf-8")
        if "onAction" in text:
            continue
        for match in re.finditer(r"<UniversalNativeCockpitPage\b[^>]*?screenId=\"([^\"]+)\"", text, re.S):
            seiten.setdefault(match.group(1), []).append(datei.relative_to(ROOT).as_posix())
    return seiten


def _ausfuehrbar_ohne_seite(aktion: dict) -> bool:
    """Wirkt die Aktion auch ohne Seitenbehandlung? Neu laden faengt das Cockpit selbst, Exporte die Tabelle."""
    if aktion.get("localEffect") == "refresh" or aktion.get("key") == "export":
        return True
    if aktion.get("navigationRoute") or aktion.get("targetRoute"):
        return True
    return not (aktion.get("commandEndpoint") or aktion.get("download") or aktion.get("inputFields"))


def test_ausfuehrbare_aktionen_haben_eine_seite_die_sie_ausfuehrt() -> None:
    seiten = _nackte_cockpit_seiten()
    assert "dashboard/einkauf" in seiten or seiten, "Muster findet keine Cockpit-Seite"
    definitionen = _definitionen()
    tot: list[str] = []
    for mask_id, dateien in sorted(seiten.items()):
        definition = definitionen.get(mask_id)
        # Spezialisierte Masken fuehren ihre Aktionen ueber den Bildschirmkontext aus.
        if not definition or definition.get("specialized"):
            continue
        for aktion in _aktionen(definition):
            if not _ausfuehrbar_ohne_seite(aktion):
                tot.append(f"{mask_id}:{aktion.get('key')} ({dateien[0]})")
    assert not tot, f"Aktion ohne ausfuehrende Seite (NativeListPage verwenden): {tot}"
