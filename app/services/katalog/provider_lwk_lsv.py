"""Provider Landessortenversuche der Landwirtschaftskammer Niedersachsen (Quelle ``lwk_sortenempfehlung``; K4d).

Die Kammer veroeffentlicht je Kultur und Jahr einen Bericht mit PDF-Anlagen. Die Tabelle "Eigenschaften der Sorten
und Empfehlungen fuer den Anbau" bewertet jede Sorte regional:

* **Empfehlung je Standortgruppe** (Marsch, Lehm- und Sandstandorte Nordwest, Nordhannover, Suedhannover,
  Hoehenlagen): ``x`` allgemeine Empfehlung, ``P`` Empfehlung fuer den Probeanbau; ``( )`` hoehere Saatgutkosten bzw.
  Schwaechen in einzelnen Eigenschaften beachten, ``[ ]`` regional durchschnittlicher Ertrag mit besonderen
  Eigenschaften;
* **Eigenschaften** (Qualitaet, Stroh, Krankheiten): ``+`` ueberdurchschnittlich, ``o`` durchschnittlich, ``-``
  unterdurchschnittlich, mehrfach gesetzt verstaerkt; ``*`` am Namen = vorlaeufige Beurteilung;
* **Vorspalten** (aufrecht gesetzt): Resistenzen, Reife, eingetragen seit, Zuechter/Vertrieb, Vermehrungsflaeche
  Niedersachsen und Deutschland.

Gelesen wird mit dem Spaltenleser (``pdf_spalten``); die Vorspalten ordnet der Provider ueber die Lage ihrer Koepfe zu.
Freischalten darf ein Administrator die Quelle erst nach dokumentierter Rechteklaerung.
"""
from __future__ import annotations

import io
import os
import re
from datetime import date
from typing import Any, Callable, Optional

import httpx

from app.services.katalog import pdf_spalten
from app.services.katalog.provider import KatalogSatz, Rohstand

QUELLE = "lwk_sortenempfehlung"
REGION = "Niedersachsen"
MAX_BYTES = 32 * 1024 * 1024
MAX_ANLAGEN = 6
TITEL = re.compile(r"^LSV (?P<kultur>[A-ZÄÖÜ][\wäöüß]+(?: [\wäöüß]+)?) (?P<jahr>\d{4}) . Eigenschaften der Sorten")
_ALLE_TITEL = re.compile(r"^LSV [A-ZÄÖÜ].*\d{4}.* . [A-ZÄÖÜ].*$")
_EMPFEHLUNG = re.compile(r"^[(\[]?[xP][)\]]?$")
_NOTE = re.compile(r"^(?:[+o–-](?: [+o–-]){0,2})$")
#: Kultur des Berichts -> botanische Art, damit gleichnamige Sorten anderer Arten nicht zugeordnet werden
BOTANISCH = {"Wintergerste": "Hordeum vulgare L.", "Sommergerste": "Hordeum vulgare L.",
             "Winterbraugerste": "Hordeum vulgare L.", "Winterweizen": "Triticum aestivum L.",
             "Winterroggen": "Secale cereale L.", "Wintertriticale": "Triticosecale Wittm.",
             "Winterraps": "Brassica napus L.", "Raps": "Brassica napus L.", "Mais": "Zea mays L.",
             "Kartoffeln": "Solanum tuberosum L.", "Zuckerrüben": "Beta vulgaris L."}
LEGENDE = {"x": "allgemeine Empfehlung", "P": "Empfehlung fuer den Probeanbau",
           "()": "hoehere Saatgutkosten bzw. Schwaechen in einzelnen Eigenschaften beachten",
           "[]": "regional durchschnittlicher Ertrag, besondere Eigenschaften",
           "+": "ueberdurchschnittlich", "o": "durchschnittlich", "-": "unterdurchschnittlich",
           "*": "vorlaeufige Beurteilung"}
_VORKOEPFE = {"resistenz": "Resistenz-", "reife": "Reife", "eingetragen_seit": "einge-", "vertrieb": "Züchter/",
              "vermehrung": "Vermehrungs-"}

# (Kultur-Thema, Dateiname, PDF-Inhalt, Stand)
Anlage = tuple[str, str, bytes, Optional[str]]
Holen = Callable[[], list[Anlage]]


def _basis() -> str:
    return os.getenv("LWK_NDS_BASE_URL", "https://www.lwk-niedersachsen.de").rstrip("/")


def _themen() -> list[str]:
    standard = "1054_Winterweizen,1057_Wintergerste,1056_Winterroggen,1055_Wintertriticale,1058_Raps"
    return [t.strip() for t in os.getenv("LWK_LSV_THEMEN", standard).split(",") if t.strip()]


def _laden(client: httpx.Client, url: str) -> tuple[bytes, Optional[str], str]:
    with client.stream("GET", url) as antwort:
        antwort.raise_for_status()
        teile, groesse = [], 0
        for teil in antwort.iter_bytes():
            groesse += len(teil)
            if groesse > MAX_BYTES:
                raise ValueError(f"{url} ist groesser als {MAX_BYTES // (1024 * 1024)} MB")
            teile.append(teil)
        name = re.search(r'filename="?([^";]+)', antwort.headers.get("content-disposition", ""))
        return b"".join(teile), antwort.headers.get("last-modified"), (name.group(1) if name else url)


def _http_holen() -> list[Anlage]:
    """Je Kultur der neueste Bericht "Landessortenversuche <Jahr> <Kultur>" und dessen PDF-Anlagen."""
    anlagen: list[Anlage] = []
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        for thema in _themen():
            html = client.get(f"{_basis()}/lwk/thema/{thema}").text
            berichte = sorted({(int(j), pfad) for pfad, j in re.findall(
                r'href="(/lwk/news/\d+_Landessortenversuche_(\d{4})_[^"]+)"', html)}, reverse=True)
            if not berichte:
                continue
            bericht = client.get(_basis() + berichte[0][1]).text
            for nr in list(dict.fromkeys(re.findall(r"download\.cfm\?file=(\d+)", bericht)))[:MAX_ANLAGEN]:
                inhalt, stand, name = _laden(client, f"{_basis()}/services/download.cfm?file={nr}")
                if inhalt[:4] == b"%PDF":
                    anlagen.append((thema, name, inhalt, stand))
    return anlagen


def _vorspalten(inhalt: bytes) -> dict[int, dict[str, float]]:
    """Je Seite die Grenzen der aufrecht gesetzten Vorspalten (x der Kopfwoerter)."""
    import pdfplumber  # noqa: PLC0415

    grenzen: dict[int, dict[str, float]] = {}
    with pdfplumber.open(io.BytesIO(inhalt)) as pdf:
        for nr, seite in enumerate(pdf.pages, 1):
            koepfe = {w["text"]: w["x0"] for w in seite.extract_words() if w["top"] < 160}
            x = {k: koepfe[v] for k, v in _VORKOEPFE.items() if v in koepfe}
            if len(x) == len(_VORKOEPFE):
                grenzen[nr] = {
                    "resistenz": x["resistenz"] - 6, "reife": x["reife"] - 4,
                    "eingetragen_seit": x["eingetragen_seit"] - 4,
                    "vertrieb": (x["eingetragen_seit"] + x["vertrieb"]) / 2,
                    "vermehrung": (x["vertrieb"] + x["vermehrung"]) / 2,
                }
    return grenzen


def _vorspann(woerter: list[tuple[float, str]], grenze: dict[str, float]) -> dict[str, Any]:
    reihenfolge = sorted(grenze.items(), key=lambda kv: kv[1])
    teile: dict[str, list[str]] = {"sorte": []}
    for x, wort in woerter:
        feld = "sorte"
        for name, ab in reihenfolge:
            if x >= ab:
                feld = name
        teile.setdefault(feld, []).append(wort)
    werte = {k: " ".join(v) for k, v in teile.items()}
    flaechen = (werte.pop("vermehrung", "") or "").split()
    for i, ort in enumerate(("vermehrung_nds_ha", "vermehrung_d_ha")):
        zahl = flaechen[i].replace(".", "") if i < len(flaechen) else ""
        werte[ort] = int(zahl) if zahl.isdigit() else None
    return werte


def zeilen(inhalt: bytes, datei: str) -> list[dict[str, Any]]:
    """Rohsaetze einer Anlage: je Sorte Empfehlungen je Standortgruppe und Eigenschaften."""
    grenzen = _vorspalten(inhalt)
    saetze = []
    for z in pdf_spalten.lesen(inhalt, abschnitt=_ALLE_TITEL):
        titel = TITEL.search(z.abschnitt or "")
        if not titel or z.seite not in grenzen:
            continue
        vorn = _vorspann(z.vorspann, grenzen[z.seite])
        name = vorn.pop("sorte", "").strip()
        if not name or not name[0].isalnum():
            continue
        vorlaeufig = "*" in name
        name = re.sub(r"\*", "", name).strip()
        hybrid = name.endswith(" Hy")
        name = name[:-3].strip() if hybrid else name
        empfehlungen, merkmale, im_vorn = {}, {}, True
        for spalte, wert in z.werte.items():  # Empfehlungsspalten stehen vor der ersten Notenspalte
            if im_vorn and _EMPFEHLUNG.match(wert):
                empfehlungen[spalte] = wert
            elif _NOTE.match(wert) or _EMPFEHLUNG.match(wert):
                im_vorn = im_vorn and not _NOTE.match(wert)
                merkmale[spalte] = wert.replace("–", "-")
        saetze.append({"datei": datei, "kultur": titel.group("kultur"), "jahr": int(titel.group("jahr")),
                       "sorte": name, "hybrid": hybrid, "vorlaeufig": vorlaeufig, "seite": z.seite,
                       "empfehlungen": empfehlungen, "merkmale": merkmale, **vorn})
    return saetze


class LwkLsvProvider:
    """Landessortenversuche Niedersachsen als Abrufquelle; ``holen`` ist im Test injizierbar."""

    def __init__(self, holen: Optional[Holen] = None) -> None:
        self.quelle = QUELLE
        self._holen = holen or _http_holen

    def abrufen(self) -> Rohstand:
        saetze: list[dict[str, Any]] = []
        staende = []
        for thema, datei, inhalt, stand in self._holen():
            gelesen = zeilen(inhalt, datei)
            saetze.extend(gelesen)
            if gelesen:
                staende.append(f"{thema}: {datei}" + (f" ({stand})" if stand else ""))
        if not saetze:
            raise ValueError("Keine Tabelle 'Eigenschaften der Sorten' in den Anlagen erkannt")
        return Rohstand(stand="; ".join(staende), saetze=saetze)

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        daten = {k: v for k, v in roh.items() if k not in ("sorte",)}
        daten.update(region=REGION, art=roh["kultur"], art_botanisch=BOTANISCH.get(roh["kultur"]),
                     skala="- bis + + +", legende=LEGENDE)
        return KatalogSatz(eintragstyp="sorteneigenschaft",
                           externe_id=f"LSV {REGION} {roh['kultur']} {roh['jahr']} | {roh['sorte']}"[:120],
                           bezeichnung=roh["sorte"][:255], daten=daten, status="aktiv")


__all__ = ["BOTANISCH", "LEGENDE", "LwkLsvProvider", "QUELLE", "zeilen"]
