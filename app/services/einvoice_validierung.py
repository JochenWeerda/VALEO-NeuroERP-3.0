"""Referenzvalidatoren fuer E-Rechnungen (Qualitaetsprinzip 07.12.2026): KoSIT fuer XRechnung/EN 16931, Mustang
(mit veraPDF) fuer ZUGFeRD-PDF/A-3.

Versionen und SHA-256 sind festgeschrieben; Download nur von den GitHub-Releases der Herausgeber in einen Cache
(``EINVOICE_VALIDATOR_DIR``, sonst ``~/.cache/valeo-einvoice-validator``), nie ins Repository. Java 11+ noetig.

Im Betrieb (``beleg_erechnung.erzeuge_und_archiviere``) wird jede XRechnung vor dem Archivieren geprueft; der
Pruefbericht (mit Validator- und Konfigurationsversion und Dokument-Hash) wird neben dem Original archiviert.
Abgelehnt = keine E-Rechnung. Ist kein Validator verfuegbar (kein Java, kein Netz), wird das als "nicht geprueft"
festgehalten - mit ``EINVOICE_VALIDIERUNG_PFLICHT=1`` (Produktion) ist es dann ebenfalls keine E-Rechnung.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

VALIDATOR = ("https://github.com/itplr-kosit/validator/releases/download/v1.6.3/validator-1.6.3-standalone.jar",
             "799e64befca97d4080e03608c80b85dd5a5ecc5f4ae4f35d1116ec2855b9a7c9")
KONFIGURATION = ("https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/download/v2026-08-31/"
                 "xrechnung-3.0.2-validator-configuration-2026-08-31.zip",
                 "2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8")
#: Mustangproject (ZUGFeRD/Factur-X, PDF/A-3 ueber das eingebaute veraPDF).
MUSTANG = ("https://github.com/ZUGFeRD/mustangproject/releases/download/core-2.26.0/Mustang-CLI-2.26.0.jar",
           "42d7868cb68264874a7b8cab4c3587b03b23ccc7cd72373da917f66758bb9736")

#: Kurzbezeichnung der Regelversion fuer Protokoll und Archiv.
REGELVERSION = "KoSIT-Validator 1.6.3 / XRechnung 3.0.2 (Konfiguration 2026-08-31)"


@dataclass
class Pruefung:
    angenommen: bool
    meldungen: list[str] = field(default_factory=list)
    bericht: str = ""
    dokument_sha256: str = ""
    regelversion: str = REGELVERSION


def cache() -> Path:
    return Path(os.environ.get("EINVOICE_VALIDATOR_DIR") or Path.home() / ".cache" / "valeo-einvoice-validator")


def _laden(url: str, sha: str, ziel: Path) -> Path:
    datei = ziel / url.rsplit("/", 1)[-1]
    if not datei.exists():
        ziel.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as antwort:  # nosec B310 - feste https-URL der Herausgeber
            datei.write_bytes(antwort.read())
    ist = hashlib.sha256(datei.read_bytes()).hexdigest()
    if ist != sha:
        datei.unlink()
        raise RuntimeError(f"Pruefsumme falsch fuer {datei.name}: {ist} (erwartet {sha})")
    return datei


def bereitstellen() -> tuple[Path, Path]:
    ziel = cache()
    jar = _laden(*VALIDATOR, ziel)
    archiv = _laden(*KONFIGURATION, ziel)
    konf = ziel / "konfiguration"
    if not (konf / "scenarios.xml").exists():
        with zipfile.ZipFile(archiv) as z:
            z.extractall(konf)
    return jar, konf


def verfuegbar() -> bool:
    return os.environ.get("EINVOICE_VALIDIERUNG", "").lower() != "aus" and shutil.which("java") is not None


def pflicht() -> bool:
    return os.environ.get("EINVOICE_VALIDIERUNG_PFLICHT") == "1"


def _java(args: list[str]) -> subprocess.CompletedProcess:
    # Leere Pipe statt geerbtem stdin: der KoSIT-Validator prueft stdin, das NUL-Geraet scheitert unter Windows.
    return subprocess.run(["java", "-jar", *args], capture_output=True, text=True, check=False, input="")


def _auswerten(inhalt: str) -> tuple[bool, list[str]]:
    angenommen = 'valid="true"' in inhalt[:2000] and "<rep:accept" in inhalt
    meldungen = [re.sub(r"\s+", " ", m.group(2)).strip()[:300]
                 for m in re.finditer(r'<rep:message[^>]*level="(error|warning)"[^>]*>(.*?)</rep:message>', inhalt, re.S)]
    if "noScenarioMatched" in inhalt:
        meldungen.insert(0, "kein Szenario passt (CustomizationID/Guideline)")
    return angenommen, meldungen


def kosit_pruefen(dateien: list[Path]) -> dict[str, Pruefung]:
    """Datei -> Pruefung (KoSIT; XRechnung UBL/CII und EN 16931 CII)."""
    jar, konf = bereitstellen()
    with tempfile.TemporaryDirectory() as aus:
        lauf = _java([str(jar), "-s", str(konf / "scenarios.xml"), "-r", str(konf), "-o", aus, *map(str, dateien)])
        ergebnis = {}
        for datei in dateien:
            bericht = Path(aus) / f"{datei.stem}-report.xml"
            inhalt = bericht.read_text(encoding="utf-8") if bericht.exists() else ""
            ok, meldungen = _auswerten(inhalt) if inhalt else (
                False, ["kein Pruefbericht: " + (lauf.stderr or lauf.stdout)[:400]])
            ergebnis[datei.name] = Pruefung(ok, meldungen, inhalt, hashlib.sha256(datei.read_bytes()).hexdigest())
        return ergebnis


def mustang_pruefen(dateien: list[Path]) -> dict[str, Pruefung]:
    """ZUGFeRD-PDF -> Pruefung: PDF/A-3, eingebettetes XML und Gesamtergebnis muessen 'valid' sein."""
    jar = _laden(*MUSTANG, cache())
    ergebnis = {}
    for datei in dateien:
        lauf = _java([str(jar), "--action", "validate", "--source", str(datei), "--no-notices"])
        bericht = lauf.stdout
        stati = re.findall(r'<summary status="(\w+)"', bericht)
        meldungen = [re.sub(r"\s+", " ", m).strip()[:300] for m in re.findall(r"<error[^>]*>([^<]*)", bericht)]
        meldungen += sorted({m for m in re.findall(r"status=failed, message=([^,]*)", bericht)})[:10]
        if not stati:
            meldungen.append("kein Mustang-Bericht: " + (lauf.stderr or "")[:300])
        ergebnis[datei.name] = Pruefung(bool(stati) and all(s == "valid" for s in stati), meldungen, bericht,
                                        hashlib.sha256(datei.read_bytes()).hexdigest(), "Mustangproject 2.26.0")
    return ergebnis


def pruefe_xrechnung(xml: bytes, name: str = "xrechnung.xml") -> Pruefung | None:
    """Eine XRechnung pruefen; None, wenn kein Validator verfuegbar ist (kein Java, kein Download moeglich)."""
    if not verfuegbar():
        return None
    try:
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner) / name
            datei.write_bytes(xml)
            return kosit_pruefen([datei])[name]
    except (OSError, RuntimeError, subprocess.SubprocessError):
        # Validator nicht bereitstellbar (offline, Pruefsumme) - der Aufrufer haelt "nicht geprueft" fest.
        return None
