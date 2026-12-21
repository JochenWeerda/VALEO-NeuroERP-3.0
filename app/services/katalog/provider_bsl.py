"""Provider Beschreibende Sortenliste des Bundessortenamts (Quelle ``bsa_sorten``; ADR Punkte 24, 27; Schritt K4c).

Die Beschreibende Sortenliste erscheint jaehrlich als PDF je Fruchtartgruppe (``bsl_getreide_2026.pdf``). Ihre
Sortenuebersichten bewerten jede Sorte bundesweit mit Ausprägungsstufen 1 bis 9 (Reife, Lager, Krankheiten, Ertrag,
Qualitaet). Gelesen wird mit dem Spaltenleser (``pdf_spalten``): gedrehte Spaltenkoepfe, Werte auf derselben x-Position,
Abschnitte je Art und Nutzungsrichtung.

* je Sorte und Abschnitt ein Eintrag ``sorteneigenschaft``; die erste Uebersicht gewinnt, spaetere Seiten derselben
  Sorte ergaenzen nur fehlende Merkmale (Jahresspalten wie ``2024`` und Hinweisspalten zaehlen nicht);
* ``neu`` vor der Sorte markiert eine neu aufgenommene Sorte, ``*`` am Namen ist eine Fussnote;
* ``-`` heisst "nicht eingestuft" und wird nicht gespeichert.

Freischalten darf ein Administrator die Quelle erst nach dokumentierter Rechteklaerung (Register ``bsa_sorten``).
"""
from __future__ import annotations

import os
import re
from datetime import date
from typing import Any, Callable, Optional

import httpx

from app.services.katalog import pdf_spalten
from app.services.katalog.provider import KatalogSatz, Rohstand

QUELLE = "bsa_sorten"
MAX_BYTES = 64 * 1024 * 1024
#: Abschnittszeile: "Wintergerste - mehrzeilig - (Hordeum vulgare L. sensu lato)", "Silonutzung (Zea mays L.)"
ABSCHNITT = re.compile(r"^[A-ZÄÖÜ][\wäöüß]+( - [\w äöüß-]+ -)? ?\([A-Z][a-z]+ [a-z]+[^)]*\)")
_WERT = re.compile(r"^(?:\d{1,2}\*?|[1-9]-[1-9]|[A-Za-z]{1,3}\d?\*?|[+o–-]{1,3}(?: [+o–-]){0,2})$")
_OHNE_WERT = {"-", "–", ""}
_KEIN_MERKMAL = re.compile(r"^(\d{4}|gemeldet|Eigenschaft|Kenn-Nummer|Züchter-Nummer|des Teiges)$")

# (Gruppe, Jahr, PDF-Inhalt, Stand)
Datei = tuple[str, int, bytes, Optional[str]]
Holen = Callable[[], list[Datei]]


def _basis() -> str:
    return os.getenv("BSA_BSL_BASE_URL", "https://www.bundessortenamt.de").rstrip("/")


def _gruppen() -> list[str]:
    return [g.strip() for g in os.getenv("BSA_BSL_GRUPPEN", "getreide").split(",") if g.strip()]


def _laden(client: httpx.Client, url: str) -> tuple[bytes, Optional[str]]:
    with client.stream("GET", url) as antwort:
        antwort.raise_for_status()
        teile, groesse = [], 0
        for teil in antwort.iter_bytes():
            groesse += len(teil)
            if groesse > MAX_BYTES:
                raise ValueError(f"{url} ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
            teile.append(teil)
        return b"".join(teile), antwort.headers.get("last-modified")


def _http_holen() -> list[Datei]:
    """Neueste Liste je Gruppe von der Downloadseite des BSA (Dateiname ``bsl_<gruppe>_<jahr>.pdf``)."""
    seite = _basis() + "/bsa/sorten/beschreibende-sortenlisten/download-bsl-im-pdf-format"
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        html = client.get(seite).text
        dateien: list[Datei] = []
        for gruppe in _gruppen():
            jahre = sorted({int(j) for j in re.findall(rf"bsl_{re.escape(gruppe)}_(\d{{4}})\.pdf", html, re.I)})
            if not jahre:
                raise ValueError(f"Keine Beschreibende Sortenliste fuer {gruppe!r} auf {seite}")
            inhalt, stand = _laden(client, f"{_basis()}/bsa/media/Files/BSL/bsl_{gruppe}_{jahre[-1]}.pdf")
            dateien.append((gruppe, jahre[-1], inhalt, stand))
        return dateien


def abschnitt_teile(abschnitt: Optional[str]) -> dict[str, Optional[str]]:
    """``Wintergerste - mehrzeilig - (Hordeum vulgare L. sensu lato)`` -> Art, Nutzungsrichtung, botanisch."""
    if not abschnitt:
        return {"art": None, "nutzung": None, "art_botanisch": None}
    vorne, _, botanisch = abschnitt.partition("(")
    teile = [t.strip() for t in vorne.split(" - ") if t.strip()]
    return {"art": teile[0] if teile else None, "nutzung": teile[1] if len(teile) > 1 else None,
            "art_botanisch": botanisch.rstrip(") ").strip() or None}


def zeilen(inhalt: bytes, gruppe: str, jahr: int) -> list[dict[str, Any]]:
    """Rohsaetze einer Liste: je Abschnitt und Sorte die Merkmale (erste Fundstelle gewinnt)."""
    saetze: dict[tuple[str, str], dict[str, Any]] = {}
    for z in pdf_spalten.lesen(inhalt, abschnitt=ABSCHNITT):
        werte = {k: v for k, v in z.werte.items() if not _KEIN_MERKMAL.match(k) and _WERT.match(v)}
        if len(werte) < 3 or not z.abschnitt:
            continue
        name = z.schluessel.strip()
        neu = name.lower().startswith("neu ")
        name = re.sub(r"^neu\s+", "", name, flags=re.I).rstrip("*").strip()
        if not name or not name[0].isalnum():
            continue
        satz = saetze.setdefault((z.abschnitt, name), {"gruppe": gruppe, "jahr": jahr, "abschnitt": z.abschnitt,
                                                      "sorte": name, "neu": neu, "seite": z.seite, "merkmale": {}})
        for merkmal, wert in werte.items():
            if wert not in _OHNE_WERT:
                satz["merkmale"].setdefault(merkmal, wert)
    return [s for s in saetze.values() if s["merkmale"]]


class BslProvider:
    """Beschreibende Sortenliste als Abrufquelle; ``holen`` ist im Test injizierbar."""

    def __init__(self, holen: Optional[Holen] = None) -> None:
        self.quelle = QUELLE
        self._holen = holen or _http_holen

    def abrufen(self) -> Rohstand:
        saetze: list[dict[str, Any]] = []
        staende = []
        for gruppe, jahr, inhalt, stand in self._holen():
            if len(inhalt) > MAX_BYTES:
                raise ValueError(f"Sortenliste {gruppe} groesser als {MAX_BYTES // (1024 * 1024)} MB")
            gelesen = zeilen(inhalt, gruppe, jahr)
            if not gelesen:
                raise ValueError(f"Sortenliste {gruppe} {jahr}: keine Sortenuebersicht erkannt")
            saetze.extend(gelesen)
            staende.append(f"{gruppe} {jahr}" + (f" ({stand})" if stand else ""))
        return Rohstand(stand="; ".join(staende) or None, saetze=saetze)

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        teile = abschnitt_teile(roh.get("abschnitt"))
        art = " ".join(t for t in (teile["art"], teile["nutzung"]) if t)
        daten = {**teile, "jahr": roh["jahr"], "gruppe": roh["gruppe"], "neu": bool(roh.get("neu")),
                 "skala": "1-9", "merkmale": roh["merkmale"], "seite": roh.get("seite")}
        return KatalogSatz(eintragstyp="sorteneigenschaft",
                           externe_id=f"BSL {art} | {roh['sorte']}"[:120], bezeichnung=roh["sorte"][:255],
                           daten=daten, status="aktiv")


__all__ = ["ABSCHNITT", "BslProvider", "QUELLE", "abschnitt_teile", "zeilen"]
