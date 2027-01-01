"""Keine Datumsvorgabe, die beim Import ausgewertet wird.

``Query(default=datetime.now().year)`` rechnet einmal beim Serverstart: Ein Backend, das 2026 startete, nahm am
1.1.2027 fuer Duengebilanz, Cross-Compliance, QS-/LEA-Export und AfA weiter 2026 an, und die erzeugte OpenAPI wechselte
mit dem Kalenderjahr (jeder PR rot). Die Vorgabe rechnet je Anfrage:
``Query(default_factory=business_calendar_year)``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
EINGEFROREN = re.compile(
    r"\b(Query|Field|Body|Form|Header)\(\s*(default\s*=\s*)?"
    r"(date|datetime|_?dt)\.(today|now|utcnow)\(|"
    r"\b(Query|Field|Body|Form|Header)\(\s*(default\s*=\s*)?business_today\("
)


def _fundstellen(text: str) -> list[int]:
    return [text.count("\n", 0, m.start()) + 1 for m in EINGEFROREN.finditer(text)]


def test_keine_vorgabe_aus_der_uhr_beim_import():
    funde = []
    for datei in sorted((ROOT / "app").rglob("*.py")):
        for zeile in _fundstellen(datei.read_text(encoding="utf-8")):
            funde.append(f"{datei.relative_to(ROOT).as_posix()}:{zeile}")
    assert not funde, f"Vorgabe zur Anfragezeit berechnen: {funde}"


def test_muster_trifft():
    assert _fundstellen("jahr: int = Query(default=datetime.now().year),") == [1]
    assert _fundstellen("year: int = Query(date.today().year),") == [1]
    assert _fundstellen("x: date = Field(business_today())") == [1]
    assert not _fundstellen('jahr: Optional[int] = Query(None, description="Vorgabe: laufendes Jahr"),')
    assert not _fundstellen("datum: date = Field(default_factory=date.today)")
    assert not _fundstellen("jahr: int = Query(default_factory=business_calendar_year),")
