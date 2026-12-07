#!/usr/bin/env python3
"""E-Rechnungen mit Referenzvalidatoren pruefen: KoSIT (XRechnung UBL/CII, EN 16931 CII), Mustang (ZUGFeRD-PDF).

Versionen und Pruefsummen sind festgeschrieben; Download nur von den GitHub-Releases der KoSIT (itplr-kosit), Ablage
im Cache (Standard: ``~/.cache/valeo-einvoice-validator``, nie im Repository). Java 11+ erforderlich.

Aufrufe:
    python scripts/einvoice_validator.py --bereitstellen            # laden und pruefen (Pruefsumme)
    python scripts/einvoice_validator.py datei1.xml datei2.xml      # validieren, Exit 1 bei Ablehnung
    python scripts/einvoice_validator.py --beispiele                # synthetische Referenzrechnungen erzeugen+pruefen
                                                                    # (XML mit KoSIT, ZUGFeRD-PDF mit Mustang/veraPDF)

Aktualisieren: neue Versionen aus den Releases eintragen und die SHA-256 neu setzen (beides bewusst, nie automatisch).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]

VALIDATOR = ("https://github.com/itplr-kosit/validator/releases/download/v1.6.3/validator-1.6.3-standalone.jar",
             "799e64befca97d4080e03608c80b85dd5a5ecc5f4ae4f35d1116ec2855b9a7c9")
#: Mustangproject (ZUGFeRD/Factur-X, PDF/A-3 ueber das eingebaute veraPDF).
MUSTANG = ("https://github.com/ZUGFeRD/mustangproject/releases/download/core-2.26.0/Mustang-CLI-2.26.0.jar",
           "42d7868cb68264874a7b8cab4c3587b03b23ccc7cd72373da917f66758bb9736")
KONFIGURATION = ("https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/download/v2026-08-31/"
                 "xrechnung-3.0.2-validator-configuration-2026-08-31.zip",
                 "2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8")


def cache() -> Path:
    return Path(os.environ.get("EINVOICE_VALIDATOR_DIR") or Path.home() / ".cache" / "valeo-einvoice-validator")


def _laden(url: str, sha: str, ziel: Path) -> Path:
    datei = ziel / url.rsplit("/", 1)[-1]
    if not datei.exists():
        ziel.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as antwort:  # nosec B310 - feste https-URL der KoSIT-Releases
            datei.write_bytes(antwort.read())
    ist = hashlib.sha256(datei.read_bytes()).hexdigest()
    if ist != sha:
        datei.unlink()
        raise SystemExit(f"Pruefsumme falsch fuer {datei.name}: {ist} (erwartet {sha})")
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


def mustang_pruefen(dateien: list[Path]) -> dict[str, tuple[bool, list[str]]]:
    """ZUGFeRD-PDF -> (gueltig, Meldungen): PDF/A-3, eingebettetes XML und Gesamtergebnis muessen 'valid' sein."""
    jar = _laden(*MUSTANG, cache())
    ergebnis = {}
    for datei in dateien:
        lauf = subprocess.run(["java", "-jar", str(jar), "--action", "validate", "--source", str(datei), "--no-notices"],
                              capture_output=True, text=True, check=False, input="")
        bericht = lauf.stdout
        stati = re.findall(r'<summary status="(\w+)"', bericht)
        meldungen = [re.sub(r"\s+", " ", m).strip()[:300] for m in re.findall(r"<error[^>]*>([^<]*)", bericht)]
        meldungen += sorted({m for m in re.findall(r"status=failed, message=([^,]*)", bericht)})[:10]
        ergebnis[datei.name] = (bool(stati) and all(s == "valid" for s in stati), meldungen or (
            [] if stati else ["kein Mustang-Bericht: " + (lauf.stderr or "")[:300]]))
    return ergebnis


def validieren(dateien: list[Path]) -> dict[str, tuple[bool, list[str]]]:
    """Datei -> (angenommen, Meldungen der Stufen error/warning)."""
    pdfs = [d for d in dateien if d.suffix.lower() == ".pdf"]
    dateien = [d for d in dateien if d.suffix.lower() != ".pdf"]
    ergebnis_pdf = mustang_pruefen(pdfs) if pdfs else {}
    if not dateien:
        return ergebnis_pdf
    jar, konf = bereitstellen()
    with tempfile.TemporaryDirectory() as aus:
        lauf = subprocess.run(["java", "-jar", str(jar), "-s", str(konf / "scenarios.xml"), "-r", str(konf), "-o", aus,
                               *map(str, dateien)], capture_output=True, text=True, check=False,
                              input="")  # leere Pipe: der Validator prueft stdin, NUL scheitert unter Windows
        ergebnis = {}
        for datei in dateien:
            bericht = Path(aus) / f"{datei.stem}-report.xml"
            inhalt = bericht.read_text(encoding="utf-8") if bericht.exists() else ""
            angenommen = 'valid="true"' in inhalt[:2000] and "<rep:accept" in inhalt
            meldungen = [re.sub(r"\s+", " ", m.group(2)).strip()[:300]
                         for m in re.finditer(r'<rep:message[^>]*level="(error|warning)"[^>]*>(.*?)</rep:message>',
                                              inhalt, re.S)]
            if not inhalt:
                meldungen = ["kein Pruefbericht: " + (lauf.stderr or lauf.stdout)[:400]]
            elif "noScenarioMatched" in inhalt:
                meldungen.insert(0, "kein Szenario passt (CustomizationID/Guideline)")
            ergebnis[datei.name] = (angenommen, meldungen)
        return {**ergebnis, **ergebnis_pdf}


def beispiele(ziel: Path) -> list[Path]:
    """Synthetische Referenzrechnungen je Steuerfall (S, K, G, AE-Dreieck) in UBL und CII."""
    import importlib.util

    sys.path.insert(0, str(WURZEL))
    from app.services.einvoice_generator import build_xrechnung_xml, build_zugferd_cii_xml, build_zugferd_pdf

    spec = importlib.util.spec_from_file_location("einvoice_beispiele", WURZEL / "tests" / "einvoice_beispiele.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    BEISPIELE = modul.BEISPIELE

    dateien = []
    for name, daten in BEISPIELE.items():
        for art, bauen in (("ubl", build_xrechnung_xml), ("cii", build_zugferd_cii_xml)):
            datei = ziel / f"{name}-{art}.xml"
            datei.write_text(bauen(daten), encoding="utf-8")
            dateien.append(datei)
        pdf = ziel / f"{name}-zugferd.pdf"
        pdf.write_bytes(build_zugferd_pdf(daten))
        dateien.append(pdf)
    return dateien


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dateien", nargs="*", type=Path)
    parser.add_argument("--bereitstellen", action="store_true")
    parser.add_argument("--beispiele", action="store_true")
    args = parser.parse_args(argv)
    if args.bereitstellen and not args.dateien and not args.beispiele:
        jar, konf = bereitstellen()
        _laden(*MUSTANG, cache())
        print(f"Validator bereit: {jar.name}, {konf}")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        dateien = list(args.dateien) + (beispiele(Path(tmp)) if args.beispiele else [])
        if not dateien:
            parser.error("Dateien oder --beispiele angeben")
        ergebnis = validieren(dateien)
    rot = 0
    for name, (ok, meldungen) in ergebnis.items():
        print(f"{'ANGENOMMEN' if ok else 'ABGELEHNT '} {name}")
        for m in meldungen:
            print(f"    {m}")
        rot += not ok
    return 1 if rot else 0


if __name__ == "__main__":
    sys.exit(main())
