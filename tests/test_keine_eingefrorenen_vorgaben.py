"""Keine Datumsvorgabe, die beim Import ausgewertet wird.

``Query(default=datetime.now().year)`` rechnet einmal beim Serverstart: Ein Backend, das 2026 startete, nahm am
1.1.2027 fuer Duengebilanz, Cross-Compliance, QS-/LEA-Export und AfA weiter 2026 an, und die erzeugte OpenAPI wechselte
mit dem Kalenderjahr (jeder PR rot). Die Vorgabe rechnet je Anfrage:
``Query(default_factory=business_calendar_year)``.

Dasselbe gilt fuer eine als Zahl geschriebene Jahresvorgabe (``jahr: int = 2026``): Nachhaltigkeit, ESG-Bericht und
Lohnvorschau rechneten am 1.1.2027 weiter fuer 2026. Ausgenommen sind Datenjahre einer Fremdquelle, die nachlaeuft.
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


FESTES_JAHR = re.compile(
    r"\b\w*(jahr|year)\w*\s*:\s*(Optional\[int\]|int \| None|int)\s*=\s*"
    r"((Query|Field)\(\s*(default\s*=\s*)?)?20\d\d\b"
)
# Datenjahr der Quelle, nicht das laufende Jahr: (Datei, Ausschnitt der Zeile) -> Grund.
DATENJAHRE = {
    ("app/api/v1/endpoints/gap.py", "Referenzjahr (EU-GAP-Liste"): "EU-Agrarzahlungen erscheinen fuer das Vorjahr",
    ("app/api/v1/endpoints/gap.py", "Jahr für Daten-Reset"): "loescht die Snapshots eines Datenjahrs",
    ("app/services/lkv_pipeline.py", "def match_dairy_to_kunden"): "LKV-Jahresabschluss des Vorjahrs",
}


def _feste_jahre(datei: str, text: str) -> list[str]:
    funde = []
    for nummer, zeile in enumerate(text.splitlines(), start=1):
        if FESTES_JAHR.search(zeile) and not any(
                d == datei and ausschnitt in zeile for d, ausschnitt in DATENJAHRE):
            funde.append(f"{datei}:{nummer}")
    return funde


def test_keine_feste_jahreszahl_als_vorgabe():
    funde = []
    for datei in sorted((ROOT / "app").rglob("*.py")):
        rel = datei.relative_to(ROOT).as_posix()
        funde += _feste_jahre(rel, datei.read_text(encoding="utf-8-sig"))
    assert not funde, f"Jahr zur Anfragezeit oder aus der Quelle bestimmen: {funde}"


def test_festes_jahr_muster_trifft():
    assert _feste_jahre("x.py", "    jahr: int = 2026,")
    assert _feste_jahre("x.py", '    jahr: int = Query(2026, ge=2020, le=2100),')
    assert _feste_jahre("x.py", "    jahr: int = Field(2026, ge=2025, le=2100)")
    assert _feste_jahre("x.py", "def f(db=None, year: int = 2025) -> dict:")
    assert not _feste_jahre("x.py", "    jahr: int = Query(default_factory=business_calendar_year, ge=2020),")
    assert not _feste_jahre("x.py", "    jahr: int = Field(NEUESTES_PARAMETERJAHR, ge=2025, le=2100)")
    assert not _feste_jahre("x.py", "    jahr: int = Query(..., ge=2020, le=2100),")
    assert not _feste_jahre("app/services/lkv_pipeline.py", "def match_dairy_to_kunden(db=None, year: int = 2025) -> dict:")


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
