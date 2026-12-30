#!/usr/bin/env python3
"""Ein gescheiterter Sonar-Scan: Infrastrukturfehler oder echte Verletzung? (CI-Haertung 04.12.2026, PR #281)

PR #281 scheiterte zweimal mit "CE Task finished abnormally with status: FAILED" - die serverseitige Verarbeitung bei
SonarCloud brach ab (dazu HTTP 500/Timeouts der SonarCloud-API). Das ist etwas anderes als ein verletztes Quality Gate.

Dieses Skript liest ``.scannerwork/report-task.txt`` (vom Scanner geschrieben), fragt den Compute-Engine-Auftrag ab und
schreibt ``wiederholen=true`` nach ``$GITHUB_OUTPUT`` **nur** fuer:

- ``ce_failed``  - Auftrag mit Status FAILED/CANCELED (serverseitiger Abbruch),
- ``unerreichbar`` - kein Bericht hochgeladen oder SonarCloud-API nicht erreichbar.

SUCCESS belegt nur die Verarbeitung. Bei positivem Gate trotz Scannerfehler
wird der Scan einmal wiederholt. Ein rotes oder unbestimmtes Gate bleibt gesperrt.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional

Abruf = Callable[[str, str], dict]


def _http_abruf(url: str, token: str) -> dict:
    anfrage = urllib.request.Request(url, headers={
        "Authorization": "Basic " + base64.b64encode(f"{token}:".encode()).decode()})
    with urllib.request.urlopen(anfrage, timeout=30) as antwort:  # nosec B310 - feste SonarCloud-URL aus dem Bericht
        return json.loads(antwort.read().decode("utf-8"))


def bericht(pfad: Path) -> dict[str, str]:
    if not pfad.is_file():
        return {}
    return dict(z.split("=", 1) for z in pfad.read_text(encoding="utf-8").splitlines() if "=" in z)


def einordnen(berichtsdaten: dict[str, str], token: str,
              abruf: Optional[Abruf] = None) -> tuple[str, Optional[str]]:
    """(Einordnung, Fehlermeldung des CE-Auftrags)."""
    url = berichtsdaten.get("ceTaskUrl")
    if not url or not url.startswith("https://sonarcloud.io/") and not url.startswith("https://api.sonarcloud.io/"):
        return "unerreichbar", "Kein Analysebericht hochgeladen (report-task.txt fehlt oder ohne ceTaskUrl)."
    try:
        auftrag = (abruf or _http_abruf)(url, token).get("task", {})
    except (urllib.error.URLError, TimeoutError, ValueError) as fehler:
        return "unerreichbar", f"CE-Auftrag nicht abrufbar: {fehler}"
    status = auftrag.get("status")
    if status in ("FAILED", "CANCELED"):
        return "ce_failed", auftrag.get("errorMessage") or f"CE-Auftrag {status}"
    if status == "SUCCESS":
        analyse = auftrag.get("analysisId")
        if not isinstance(analyse, str) or not analyse.strip():
            return "unbestimmt", "Analyse-ID fehlt."
        query = urllib.parse.urlencode({"analysisId": analyse})
        gate_url = "https://sonarcloud.io/api/qualitygates/project_status?" + query
        try:
            antwort = (abruf or _http_abruf)(gate_url, token)
        except urllib.error.HTTPError as exc:
            if exc.code in (502, 503, 504):
                return "unerreichbar", f"Gate-Abruf HTTP {exc.code}"
            return "unbestimmt", f"Gate-Abruf HTTP {exc.code}"
        except (urllib.error.URLError, TimeoutError, ValueError):
            return "unbestimmt", "Gate-Antwort nicht auswertbar."
        gate = antwort.get("projectStatus") if isinstance(antwort, dict) else None
        ergebnis = gate.get("status") if isinstance(gate, dict) else None
        if ergebnis == "ERROR":
            return "quality_gate", None
        if ergebnis == "OK":
            return "scanner_fehler", "Gate positiv, Scanner abgebrochen."
        return "unbestimmt", "Gate-Status nicht eindeutig."
    return "unerreichbar", f"CE-Auftrag im Status {status}"


def main() -> int:
    einordnung, meldung = einordnen(bericht(Path(".scannerwork/report-task.txt")), os.environ.get("SONAR_TOKEN", ""))
    wiederholen = einordnung in ("ce_failed", "unerreichbar", "scanner_fehler")
    print(f"Sonar-Scan gescheitert: {einordnung}" + (f" - {meldung}" if meldung else ""))
    if einordnung == "unbestimmt":
        print("::error::Quality Gate nicht bestätigt - keine Wiederholung.")
    elif not wiederholen:
        print("::error::Quality Gate verletzt - keine Wiederholung.")
    ausgabe = os.environ.get("GITHUB_OUTPUT")
    if ausgabe:
        with open(ausgabe, "a", encoding="utf-8") as datei:
            datei.write(f"wiederholen={'true' if wiederholen else 'false'}\neinordnung={einordnung}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
