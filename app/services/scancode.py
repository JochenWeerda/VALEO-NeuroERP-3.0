"""Gescannte Codes lesen: Strichcode, GS1-Datenmatrix und QR-Code (GS1 Digital Link) aus dem Handscanner.

Handscanner tippen wie eine Tastatur. Was ankommt, ist je nach Code und Geraet verschieden:

- ein Strichcode: EAN-8, UPC-A, EAN-13 oder GTIN-14, manchmal mit Symbologie-Kennung davor (``]E0``, ``]C1``);
- ein GS1-Code (GS1-128, Datenmatrix, QR): Datenbezeichner mit Werten, mit Klammern ``(01)…(10)…`` oder ohne,
  variable Felder durch das Gruppentrennzeichen (FNC1, ``\\x1d``) beendet;
- ein QR-Code als GS1 Digital Link: ``https://…/01/<GTIN>/10/<Charge>?17=<Verfall>``;
- sonst eine Artikelnummer oder ein Lieferantencode, so wie er ist.

``lesen`` macht daraus die Codes, nach denen gesucht wird (GTIN in allen gaengigen Laengen), und die Charge, wenn der
Code eine traegt. Eine GTIN wird nur mit gueltiger Pruefziffer als GTIN gelesen; alles andere bleibt Text.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Optional
from urllib.parse import parse_qs, unquote, urlsplit

from app.services.artikel_kennungen import gtin_gueltig

GS = "\x1d"
#: Feste Laengen der Datenbezeichner, die an der Kasse und im Lager vorkommen (GS1 General Specifications, Abschnitt 3).
FESTE_LAENGE = {"00": 18, "01": 14, "02": 14, "11": 6, "12": 6, "13": 6, "15": 6, "16": 6, "17": 6, "20": 2}
#: Variable Felder, je hoechstens so lang; sie enden am Gruppentrennzeichen oder am Ende.
VARIABEL = {"10": 20, "21": 20, "22": 20, "30": 8, "37": 8, "240": 30, "241": 30, "250": 30, "400": 30}
_GEWICHT = re.compile(r"^3[1-6]\d\d$")  # 310n kg netto usw.: feste 6 Stellen
_KLAMMERN = re.compile(r"\((\d{2,4})\)([^(]*)")
_SYMBOLOGIE = re.compile(r"^\][A-Za-z][0-9A-Za-z]")


@dataclass(frozen=True)
class Scan:
    roh: str
    #: Codes fuer die Suche, in dieser Reihenfolge: GTIN in den gaengigen Laengen, dann der Code selbst.
    kandidaten: list[str] = field(default_factory=list)
    gtin: Optional[str] = None
    charge: Optional[str] = None
    werte: dict[str, str] = field(default_factory=dict)


def gtin_formen(gtin: str) -> list[str]:
    """GTIN-14 mit fuehrenden Nullen und die kuerzeren Formen, unter denen der Stamm sie fuehren kann (13, 12, 8)."""
    lang = gtin.zfill(14)
    formen = [lang]
    for laenge in (13, 12, 8):
        if lang[: 14 - laenge].strip("0") == "":
            formen.append(lang[14 - laenge:])
    return formen


def _bezeichner(daten: str, pos: int) -> Optional[str]:
    for laenge in (4, 3, 2):
        ai = daten[pos:pos + laenge]
        if len(ai) == laenge and (ai in FESTE_LAENGE or ai in VARIABEL or _GEWICHT.match(ai)):
            return ai
    return None


def _element_kette(daten: str) -> Optional[dict[str, str]]:
    """Datenbezeichner ohne Klammern; ``None``, sobald etwas nicht passt (dann ist es kein GS1-Code)."""
    werte: dict[str, str] = {}
    pos = 0
    while pos < len(daten):
        if daten[pos] == GS:
            pos += 1
            continue
        ai = _bezeichner(daten, pos)
        if ai is None:
            return None
        pos += len(ai)
        if ai in FESTE_LAENGE or _GEWICHT.match(ai):
            laenge = FESTE_LAENGE.get(ai, 6)
            wert = daten[pos:pos + laenge]
            if len(wert) != laenge or not wert.isdigit():
                return None
            pos += laenge
        else:
            ende = daten.find(GS, pos)
            ende = len(daten) if ende == -1 else ende
            wert = daten[pos:ende]
            if not wert or len(wert) > VARIABEL[ai]:
                return None
            pos = ende
        werte[ai] = wert
    return werte


def _digital_link(text: str) -> Optional[dict[str, str]]:
    if not re.match(r"^https?://", text, re.I):
        return None
    teile = urlsplit(text)
    stuecke = [s for s in teile.path.split("/") if s]
    # Der Pfad endet mit Paaren Bezeichner/Wert, beginnend mit 01/<GTIN>; davor darf ein beliebiger Praefix stehen.
    start = next((i for i in range(len(stuecke) - 1) if stuecke[i] == "01" and re.fullmatch(r"\d{8,14}", stuecke[i + 1])), None)
    if start is None:
        return None
    rest = stuecke[start:]
    werte = {ai: unquote(wert) for ai, wert in zip(rest[::2], rest[1::2]) if ai.isdigit()}
    for ai, liste in parse_qs(teile.query).items():
        if ai.isdigit() and liste:
            werte.setdefault(ai, liste[0])
    return werte


def gs1_werte(text: str) -> Optional[dict[str, str]]:
    """Datenbezeichner eines GS1-Codes (Klammern, Gruppentrenner, Digital Link); ``None`` fuer jeden anderen Code."""
    link = _digital_link(text)
    if link is not None:
        return link
    if text.startswith("("):
        paare = _KLAMMERN.findall(text)
        if paare and "".join(f"({a}){w}" for a, w in paare) == text:
            return {a: w for a, w in paare}
        return None
    # Ohne Klammern nur, wenn es eindeutig GS1 ist: Gruppentrenner im Code oder GTIN-Bezeichner mit weiteren Feldern.
    if GS in text or (text.startswith(("01", "02")) and len(text) > 16):
        return _element_kette(text)
    return None


def lesen(roh: str) -> Scan:
    """Gescannten oder eingetippten Code lesen; nie eine Ausnahme, ein unlesbarer Code bleibt als Text stehen."""
    text = (roh or "").strip().replace("\r", "").replace("\n", "")
    text = _SYMBOLOGIE.sub("", text, count=1) if text.startswith("]") else text
    werte = gs1_werte(text) or {}
    gtin = werte.get("01") or werte.get("02")
    if gtin is not None and not gtin_gueltig(gtin.zfill(14)):
        gtin, werte = None, {}
    if gtin is None and gtin_gueltig(text):
        gtin = text
    kandidaten = [*(gtin_formen(gtin) if gtin else []), text]
    eindeutig = list(dict.fromkeys(k for k in kandidaten if k))
    charge = (werte.get("10") or "").strip() or None
    return Scan(roh=roh, kandidaten=eindeutig, gtin=gtin.zfill(14) if gtin else None, charge=charge, werte=werte)
