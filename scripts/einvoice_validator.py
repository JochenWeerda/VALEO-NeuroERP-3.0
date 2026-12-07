#!/usr/bin/env python3
"""E-Rechnungen mit Referenzvalidatoren pruefen: KoSIT (XRechnung UBL/CII, EN 16931 CII), Mustang (ZUGFeRD-PDF).

Kern: ``app/services/einvoice_validierung.py`` (Versionen, Pruefsummen, Cache). Java 11+ erforderlich.

Aufrufe:
    python scripts/einvoice_validator.py --bereitstellen            # laden und Pruefsummen pruefen
    python scripts/einvoice_validator.py datei1.xml datei2.pdf      # validieren, Exit 1 bei Ablehnung
    python scripts/einvoice_validator.py --beispiele                # synthetische Referenzrechnungen erzeugen+pruefen
                                                                    # (XML mit KoSIT, ZUGFeRD-PDF mit Mustang/veraPDF)

Aktualisieren: neue Versionen aus den Releases im Kernmodul eintragen und die SHA-256 neu setzen (bewusst, nie
automatisch).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL))

from app.services import einvoice_validierung as kern  # noqa: E402

cache = kern.cache
bereitstellen = kern.bereitstellen


def validieren(dateien: list[Path]) -> dict[str, tuple[bool, list[str]]]:
    """Datei -> (angenommen, Meldungen): XML mit KoSIT, PDF mit Mustang."""
    pdfs = [d for d in dateien if d.suffix.lower() == ".pdf"]
    xml = [d for d in dateien if d.suffix.lower() != ".pdf"]
    ergebnis = {**(kern.kosit_pruefen(xml) if xml else {}), **(kern.mustang_pruefen(pdfs) if pdfs else {})}
    return {name: (p.angenommen, p.meldungen) for name, p in ergebnis.items()}


def beispiele(ziel: Path) -> list[Path]:
    """Synthetische Referenzrechnungen je Steuerfall (S, K, G, AE-Dreieck): UBL, CII und ZUGFeRD-PDF."""
    from app.services.einvoice_generator import build_xrechnung_xml, build_zugferd_cii_xml, build_zugferd_pdf

    spec = importlib.util.spec_from_file_location("einvoice_beispiele", WURZEL / "tests" / "einvoice_beispiele.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    dateien = []
    for name, daten in modul.BEISPIELE.items():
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
        kern._laden(*kern.MUSTANG, cache())
        print(f"Validatoren bereit: {jar.name}, {konf}, {kern.MUSTANG[0].rsplit('/', 1)[-1]}")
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
