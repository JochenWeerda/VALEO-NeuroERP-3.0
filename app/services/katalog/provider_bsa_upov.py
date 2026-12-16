"""Provider Bundessortenamt im UPOV-Format: Sortenzulassung (``NLI.sgml``) und Sortenschutz (``PBR.sgml``) (ADR
artikelvarianten-katalogquellen-20261215, Punkte 24, 27, 32; Schritt K4a).

Beide Dateien sind Open Data (amtliches Werk, ``dcat-ap.de/def/licenses/officialWork``); die Quellenangabe fuehrt das
Register. Format: Latin-1, eine Zeile je Feld ``<nnn>Wert``, ein Satz beginnt mit ``<000>``. Felder nach UPOV:

====  =====================================  ====  ==========================================
010   Register und Nummer (``NLI AHO 00062``)  600   Zuechterbezeichnung (Zuchtstamm, z. B. ``LP 6-758``)
500   Art botanisch                            610   Eintragung/Erteilung (JJJJMMTT)
510   Art deutsch                              620   Verlaengerung
511   UPOV-Code                                665   geplantes Ende
210   Antragsnummer                            666   Ende: Grund und Tag (``WDR 20240101``)
220   Antragstag                               900   Sortentyp (z. B. Single cross hybrid)
111   Eintragungsnummer                        730   Antragsteller, 732 Erhalter, 733 Inhaber
540   Sortenbezeichnung vorgeschlagen (Tag Name), 541 bekanntgemacht, 542 genehmigt
====  =====================================  ====  ==========================================

**Datenminimierung (Punkt 32):** ``<731>`` (Zuechter, oft eine natuerliche Person) und ``<740>`` (Vertreter mit
Anschrift) werden schon beim Lesen verworfen und nie gespeichert; ebenso Anmeldungen in anderen Laendern (``<300>``,
``<310>``), die der Handel nicht braucht. Antragsteller, Erhalter und Inhaber bleiben ohne Anschrift.

**Bezeichnung:** die genehmigte Sortenbezeichnung (``<542>``), sonst die bekanntgemachte (``<541>``) oder die
vorgeschlagene (``<540>``); erst ohne jede Bezeichnung die Zuechterbezeichnung (``<600>``), die getrennt erhalten bleibt.
"""
from __future__ import annotations

import os
import re
from datetime import date
from typing import Any, Callable, Optional

import httpx

from app.services.katalog.provider import KatalogSatz, Rohstand

Holen = Callable[[], tuple[bytes, Optional[str]]]

MAX_BYTES = 64 * 1024 * 1024
VERWORFEN = frozenset({"731", "740", "300", "310", "000", "190"})
FELDER = {
    "010": "register", "500": "art_botanisch", "510": "art", "511": "upov_code", "210": "antrag_nr",
    "220": "antrag_am", "111": "eintrag_nr", "600": "zuechter_referenz", "610": "eingetragen_am", "620": "verlaengert_am",
    "665": "ende_geplant", "666": "ende", "900": "sortentyp", "730": "antragsteller", "732": "erhalter",
    "733": "inhaber", "540": "bezeichnung_vorgeschlagen", "541": "bezeichnung_bekanntgemacht",
    "542": "bezeichnung_genehmigt",
}
BEZEICHNUNG = ("bezeichnung_genehmigt", "bezeichnung_bekanntgemacht", "bezeichnung_vorgeschlagen")
DATUM = ("antrag_am", "eingetragen_am", "verlaengert_am", "ende_geplant")
ENDE = {"WDR": "zurueckgezogen", "SUR": "verzichtet", "EXP": "abgelaufen", "REJ": "abgelehnt", "DEL": "geloescht"}
DATEIEN = {"bsa_sortenzulassung": "NLI.sgml", "bsa_sortenschutz": "PBR.sgml"}
_ZEILE = re.compile(r"^<(\d{3})>(.*)$")


def _basis() -> str:
    return os.getenv("BSA_OPENDATA_BASE_URL", "https://www.bundessortenamt.de/Downloads/Opendata").rstrip("/")


def _http_holen(datei: str) -> Holen:
    def holen() -> tuple[bytes, Optional[str]]:
        with httpx.stream("GET", f"{_basis()}/{datei}", timeout=60.0, follow_redirects=True) as antwort:
            antwort.raise_for_status()
            teile, groesse = [], 0
            for teil in antwort.iter_bytes():
                groesse += len(teil)
                if groesse > MAX_BYTES:
                    raise ValueError(f"{datei} ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
                teile.append(teil)
            return b"".join(teile), antwort.headers.get("last-modified")
    return holen


def _tag(wert: Optional[str]) -> Optional[str]:
    """``20220628`` -> ``2022-06-28``; Ungueltiges bleibt leer."""
    if not wert or not re.fullmatch(r"\d{8}", wert):
        return None
    try:
        return date(int(wert[:4]), int(wert[4:6]), int(wert[6:])).isoformat()
    except ValueError:
        return None


def lesen(inhalt: bytes) -> list[dict[str, Any]]:
    """UPOV-Datei -> Rohsaetze. Verworfene Felder (Punkt 32) erreichen nie einen Satz."""
    text = inhalt.decode("latin-1")
    saetze: list[dict[str, Any]] = []
    satz: Optional[dict[str, Any]] = None
    for zeile in text.splitlines():
        treffer = _ZEILE.match(zeile.rstrip("\r"))
        if treffer is None:
            continue
        nummer, wert = treffer.group(1), treffer.group(2).strip()
        if nummer == "000":
            satz = {}
            saetze.append(satz)
            continue
        if satz is None or nummer in VERWORFEN or nummer not in FELDER or not wert:
            continue
        feld = FELDER[nummer]
        if feld in ("antragsteller", "erhalter", "inhaber"):
            satz.setdefault(feld, [])
            if wert not in satz[feld]:
                satz[feld].append(wert)
        else:
            satz[feld] = " ".join(wert.split())
    return [s for s in saetze if s.get("register")]


class BsaUpovProvider:
    """Ein Provider je Datensatz: ``bsa_sortenzulassung`` (NLI) oder ``bsa_sortenschutz`` (PBR)."""

    def __init__(self, quelle: str = "bsa_sortenzulassung", holen: Holen | None = None) -> None:
        if quelle not in DATEIEN:
            raise ValueError(f"Unbekannter BSA-Datensatz {quelle!r}")
        self.quelle = quelle
        self._holen = holen or _http_holen(DATEIEN[quelle])

    def abrufen(self) -> Rohstand:
        inhalt, geaendert = self._holen()
        if len(inhalt) > MAX_BYTES:
            raise ValueError(f"BSA-Datei groesser als {MAX_BYTES // (1024 * 1024)} MB")
        saetze = lesen(inhalt)
        if not saetze:
            raise ValueError("Die BSA-Datei enthaelt keine Saetze im UPOV-Format.")
        return Rohstand(stand=(geaendert or "")[:80] or None, saetze=saetze)

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        register = str(roh.get("register") or "").strip()
        if not register:
            return None
        daten = {k: v for k, v in roh.items() if k not in ("register", "ende", *BEZEICHNUNG)}
        for feld in DATUM:
            if feld in daten:
                daten[feld] = _tag(daten[feld])
        sorte = None
        for feld in BEZEICHNUNG:  # "JJJJMMTT Name"; die genehmigte Bezeichnung hat Vorrang
            tag, _, name = str(roh.get(feld) or "").partition(" ")
            if _tag(tag):
                daten[feld + "_am"] = _tag(tag)
            if name.strip() and sorte is None:
                sorte = name.strip()
        daten["sorte"] = sorte or roh.get("zuechter_referenz")
        if roh.get("antrag_nr"):
            daten["bsa_nr"] = roh["antrag_nr"]
        ende_grund, ende_am = None, None
        if roh.get("ende"):
            teile = str(roh["ende"]).split()
            ende_grund = ENDE.get(teile[0], teile[0].lower())
            ende_am = _tag(teile[1]) if len(teile) > 1 else None
            daten.update(ende_grund=ende_grund, ende_am=ende_am)
        geplant = daten.get("ende_geplant")
        gueltig_bis = date.fromisoformat(ende_am or geplant) if (ende_am or geplant) else None
        if ende_grund:
            status = "abgelaufen" if ende_grund == "abgelaufen" else "widerrufen"
            daten["bsa_status"] = f"beendet ({ende_grund})"
        elif gueltig_bis is not None and gueltig_bis < heute:
            status, daten["bsa_status"] = "abgelaufen", "abgelaufen"
        else:
            status = "aktiv"
            daten["bsa_status"] = "eingetragen" if daten.get("eingetragen_am") else "beantragt"
        return KatalogSatz(eintragstyp="sorte", externe_id=register[:120],
                           bezeichnung=str(daten["sorte"] or roh.get("antrag_nr") or register).strip()[:255],
                           daten=daten, gueltig_bis=gueltig_bis, status=status)


__all__ = ["BsaUpovProvider", "DATEIEN", "VERWORFEN", "lesen"]
