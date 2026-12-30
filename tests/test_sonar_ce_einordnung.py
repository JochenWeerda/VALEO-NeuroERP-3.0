"""Gescheiterter Sonar-Scan: nur Infrastrukturfehler werden wiederholt (CI-Haertung 04.12.2026)."""
from __future__ import annotations

import re
import sys
import urllib.error
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "scripts"))

import sonar_ce_einordnung as ce  # noqa: E402

URL = "https://sonarcloud.io/api/ce/task?id=AaJAJMTE7xt0IIf4VOyl"


@pytest.mark.parametrize("antwort, erwartet", [
    ({"task": {"status": "FAILED", "errorMessage": "Too many duplication references"}}, "ce_failed"),
    ({"task": {"status": "CANCELED"}}, "ce_failed"),
    ({"task": {"status": "SUCCESS"}}, "unbestimmt"),
    ({"task": {"status": "IN_PROGRESS"}}, "unerreichbar"),
])
def test_einordnung(antwort, erwartet):
    einordnung, _ = ce.einordnen({"ceTaskUrl": URL}, "t", lambda url, token: antwort)
    assert einordnung == erwartet


@pytest.mark.parametrize("wert, erwartet", [
    ("ERROR", "quality_gate"), ("OK", "scanner_fehler"), ("NONE", "unbestimmt"),
    (502, "unerreichbar"), (403, "unbestimmt"), (None, "unbestimmt"),
])
def test_gate_der_genauen_analyse(wert, erwartet):
    def abruf(url, token):
        if url == URL:
            return {"task": {"status": "SUCCESS", "analysisId": "A&B"}}
        assert url == "https://sonarcloud.io/api/qualitygates/project_status?analysisId=A%26B"
        if isinstance(wert, int):
            raise urllib.error.HTTPError(url, wert, "Test", {}, None)
        return {"projectStatus": {"status": wert}} if wert else []

    assert ce.einordnen({"ceTaskUrl": URL}, "t", abruf)[0] == erwartet


def test_ohne_bericht_oder_api_unerreichbar():
    assert ce.einordnen({}, "t")[0] == "unerreichbar"
    assert ce.einordnen({"ceTaskUrl": "https://boese.example/ce"}, "t")[0] == "unerreichbar"  # nur SonarCloud-URLs

    def kaputt(url, token):
        raise urllib.error.URLError("timeout")

    assert ce.einordnen({"ceTaskUrl": URL}, "t", kaputt)[0] == "unerreichbar"


def test_ausgabe_fuer_den_workflow(tmp_path, monkeypatch, capsys):
    (tmp_path / ".scannerwork").mkdir()
    (tmp_path / ".scannerwork/report-task.txt").write_text(f"projectKey=x\nceTaskUrl={URL}\n", encoding="utf-8")
    ausgabe = tmp_path / "out.txt"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_OUTPUT", str(ausgabe))
    monkeypatch.setattr(ce, "_http_abruf", lambda url, token: {"task": {"status": "SUCCESS"}})
    assert ce.main() == 0
    assert "wiederholen=false" in ausgabe.read_text(encoding="utf-8") and "keine Wiederholung" in capsys.readouterr().out


def test_quality_gate_bleibt_im_workflow_verbindlich():
    text = (WURZEL / ".github/workflows/sonarcloud.yml").read_text(encoding="utf-8")
    assert text.count("continue-on-error: true") == 1  # nur der erste Scan, der eingeordnet wird
    # Zwei Scans (eingeordnet + verbindlich), beide auf derselben Action-Version; die Version selbst
    # pflegt Dependabot und ist nicht Gegenstand dieses Vertrags.
    scans = re.findall(r"sonarqube-scan-action@(v\d+)", text)
    assert "-Dsonar.qualitygate.wait=true" in text and len(scans) == 2 and len(set(scans)) == 1
    assert "Quality Gate verbindlich" in text and "exit 1" in text
    assert "steps.einordnung.outputs.wiederholen == 'true'" in text
    assert "python scripts/sonar_coverage_preflight.py" in text


def test_testbericht_bleibt_ausserhalb_des_versiegelten_artefakts():
    """consume_backend_evidence.py prueft die Mitglieder von backend-coverage-xml exakt (Vertrauensgrenze)."""
    quality = (WURZEL / ".github/workflows/quality-gate.yml").read_text(encoding="utf-8")
    versiegelt = quality.split("name: backend-coverage-xml", 1)[1].split("if-no-files-found", 1)[0]
    assert "test-results.xml" not in versiegelt
    assert "name: backend-test-results" in quality and "--junitxml=test-results.xml" in quality
    sonar = (WURZEL / ".github/workflows/sonarcloud.yml").read_text(encoding="utf-8")
    assert "name: backend-test-results" in sonar
