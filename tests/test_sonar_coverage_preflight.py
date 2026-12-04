"""Vorabpruefung der Coverage-Berichte fuer Sonar (CI-Haertung 04.12.2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "scripts"))

import sonar_coverage_preflight as pf  # noqa: E402


def _baum(tmp_path: Path) -> Path:
    for datei in ("app/agrar/__init__.py", "modules/agrar/__init__.py", "app/core/x.py",
                  "packages/frontend-web/src/a.ts", "packages/frontend-web/src/components/ui/b.tsx"):
        (tmp_path / datei).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / datei).write_text("", encoding="utf-8")
    (tmp_path / "sonar-project.properties").write_text(
        "sonar.exclusions=\\\n  **/node_modules/**,\\\n  packages/frontend-web/src/components/ui/*.tsx\n", encoding="utf-8")
    return tmp_path


def _berichte(tmp_path: Path, klassen: list[str], sf: list[str]) -> tuple[Path, Path]:
    xml = tmp_path / "coverage.xml"
    xml.write_text("<coverage><sources><source>/runner/repo/app</source><source>/runner/repo/modules</source>"
                   "</sources><packages><package><classes>"
                   + "".join(f'<class filename="{k}"/>' for k in klassen)
                   + "</classes></package></packages></coverage>", encoding="utf-8")
    lcov = tmp_path / "lcov.info"
    lcov.write_text("".join(f"SF:{p}\nend_of_record\n" for p in sf), encoding="utf-8")
    return xml, lcov


def test_mehrdeutig_fehlend_und_ausgeschlossen(tmp_path, monkeypatch):
    wurzel = _baum(tmp_path)
    erlaubt = tmp_path / "erlaubt.json"
    erlaubt.write_text(json.dumps({"pfade": {"agrar/__init__.py": "Paket-Init"}}), encoding="utf-8")
    monkeypatch.setattr(pf, "ERLAUBT", erlaubt)
    xml, lcov = _berichte(tmp_path, ["agrar/__init__.py", "core/x.py"],
                          ["src/a.ts", "/runner/repo/packages/frontend-web/src/components/ui/b.tsx"])
    fehler, zahlen = pf.pruefe(xml, lcov, wurzel)
    assert fehler == [] and zahlen == {"python_mehrdeutig": 1, "frontend_ausgeschlossen": 1}
    # Neuer mehrdeutiger Pfad und fehlende Dateien sind Fehler.
    erlaubt.write_text(json.dumps({"pfade": {}}), encoding="utf-8")
    xml, lcov = _berichte(tmp_path, ["agrar/__init__.py", "core/weg.py"], ["src/geloescht.ts"])
    fehler, _ = pf.pruefe(xml, lcov, wurzel)
    assert any("mehrdeutig" in f and "agrar/__init__.py" in f for f in fehler)
    assert any("coverage.xml nennt fehlende Datei: core/weg.py" in f for f in fehler)
    assert any("lcov.info nennt fehlende Datei: packages/frontend-web/src/geloescht.ts" in f for f in fehler)


def test_erlaubte_mehrdeutigkeiten_entsprechen_dem_repository():
    """Die Liste ist vollstaendig und nicht veraltet: genau die Pfade, die unter mehreren Quellen liegen."""
    quellen = ["app", "modules", "services"]
    rel = {q: {p.relative_to(WURZEL / q).as_posix() for p in (WURZEL / q).rglob("*.py")} for q in quellen}
    mehrfach = {f for f in set().union(*rel.values()) if sum(f in rel[q] for q in quellen) > 1}
    erlaubt = set(json.loads(pf.ERLAUBT.read_text(encoding="utf-8"))["pfade"])
    assert mehrfach == erlaubt


def test_ausschluesse_werden_gelesen():
    muster = pf._sonar_ausschluesse(WURZEL)
    assert "packages/frontend-web/src/components/ui/*.tsx" in muster and "**/*.png" in muster
