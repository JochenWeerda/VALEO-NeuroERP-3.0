"""Spaltenleser fuer PDF-Tabellen mit gedrehten Spaltenkoepfen (Sortenlisten, Versuchsberichte; Schritt K4c).

Amtliche Sortenlisten und Versuchsberichte setzen ihre Spaltenkoepfe senkrecht: jeder Kopf steht in einer eigenen
x-Position, die Werte darunter liegen auf derselben x-Position. Der Leser nutzt genau das und keine Tabellenrahmen:

* **Spalten**: gedrehte Woerter (``upright`` falsch), nach x gruppiert; der Text wird je Zeichen umgedreht, damit
  Ligaturen (``fl``) heil bleiben.
* **Zeilen**: aufrechte Woerter gleicher Hoehe. Alles links der ersten Spalte ist der Zeilenschluessel (z. B. die
  Sorte), jedes andere Wort gehoert zur naechstgelegenen Spalte, wenn es hoechstens ``toleranz`` Punkte entfernt ist.
  Mehrere Woerter einer Spalte werden verbunden (``+ +``).
* **Abschnitte**: Zeilen, auf die ``abschnitt`` passt (z. B. ``Wintergerste - mehrzeilig - (Hordeum vulgare L.)``),
  gelten fuer alle folgenden Zeilen, auch ueber die Seite hinaus.

Gelesen wird nur, was eindeutig zuzuordnen ist; eine Zeile mit zu wenigen Werten zaehlt nicht als Datenzeile.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any, Optional

ZUSAMMEN = 2.5  # gedrehte Woerter naeher als das bilden immer einen Kopf
ZEILENUMBRUCH = 0.6  # Abstand unter diesem Anteil des ueblichen Spaltenabstands = zweite Zeile desselben Kopfs


@dataclass(frozen=True)
class Spalte:
    x: float
    name: str


@dataclass
class Zeile:
    seite: int
    abschnitt: Optional[str]
    schluessel: str
    werte: dict[str, str] = field(default_factory=dict)
    #: Woerter links der ersten Spalte mit x-Position (fuer aufrecht gesetzte Vorspalten des Providers)
    vorspann: list[tuple[float, str]] = field(default_factory=list)


def _gedreht(wort: dict[str, Any]) -> str:
    zeichen = wort.get("chars") or []
    if zeichen:
        return "".join(c["text"] for c in reversed(zeichen))
    return str(wort["text"])[::-1]


def spalten(woerter: list[dict[str, Any]], oben_bis: Optional[float] = None) -> list[Spalte]:
    """Spaltenkoepfe einer Seite aus den gedrehten Woertern, links nach rechts."""
    gedreht = [w for w in woerter if not w.get("upright", True) and (oben_bis is None or w["top"] < oben_bis)]
    gruppen: list[list[dict[str, Any]]] = []
    for w in sorted(gedreht, key=lambda w: w["x0"]):
        if gruppen and w["x0"] - gruppen[-1][-1]["x0"] <= ZUSAMMEN:
            gruppen[-1].append(w)
        else:
            gruppen.append([w])
    # Mehrzeilige Koepfe ("Lehmstandorte" / "Nordwest") stehen enger als zwei Spalten: zusammenfassen.
    abstaende = sorted(b[0]["x0"] - a[0]["x0"] for a, b in zip(gruppen, gruppen[1:]))
    ueblich = abstaende[len(abstaende) // 2] if abstaende else 0.0
    zusammen: list[list[list[dict[str, Any]]]] = []
    for g in gruppen:
        if zusammen and g[0]["x0"] - zusammen[-1][-1][0]["x0"] < ZEILENUMBRUCH * ueblich:
            zusammen[-1].append(g)
        else:
            zusammen.append([g])
    out = []
    for teile in zusammen:
        name = ""
        for g in teile:  # klein beginnende Folgezeile setzt das Wort fort ("Rhynchosporiu" + "m")
            teil = " ".join(_gedreht(w) for w in sorted(g, key=lambda w: -w["top"]))
            name = name + teil if name and teil[:1].islower() else f"{name} {teil}".strip()
        xs = [min(w["x0"] for w in g) for g in teile]
        out.append(Spalte(x=sum(xs) / len(xs), name=re.sub(r"\s+", " ", name).strip()))
    return out


def _reihen(woerter: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    aufrecht = sorted((w for w in woerter if w.get("upright", True)), key=lambda w: (w["top"], w["x0"]))
    reihen: list[list[dict[str, Any]]] = []
    for w in aufrecht:
        if reihen and abs(reihen[-1][0]["top"] - w["top"]) < 2.0:
            reihen[-1].append(w)
        else:
            reihen.append([w])
    return [sorted(r, key=lambda w: w["x0"]) for r in reihen]


def _toleranz(koepfe: list[Spalte]) -> float:
    """Hoechstens knapp die halbe engste Spaltenbreite, mindestens 4 Punkte."""
    abstaende = [b.x - a.x for a, b in zip(koepfe, koepfe[1:])]
    return max(4.0, 0.45 * min(abstaende)) if abstaende else 4.0


def lesen(inhalt: bytes, *, abschnitt: Optional[re.Pattern[str]] = None, mindestwerte: int = 3,
          toleranz: Optional[float] = None, max_seiten: int = 2000) -> list[Zeile]:
    """Liest alle Datenzeilen eines PDF. ``mindestwerte``: so viele Spalten muss eine Zeile fuellen;
    ``toleranz`` ohne Angabe je Seite aus dem Spaltenabstand."""
    import pdfplumber  # noqa: PLC0415 - nur fuer PDF-Quellen noetig

    zeilen: list[Zeile] = []
    aktueller: Optional[str] = None
    with pdfplumber.open(io.BytesIO(inhalt)) as pdf:
        if len(pdf.pages) > max_seiten:
            raise ValueError(f"PDF hat {len(pdf.pages)} Seiten, erlaubt sind {max_seiten}.")
        for nr, seite in enumerate(pdf.pages, 1):
            woerter = seite.extract_words(extra_attrs=["upright"], return_chars=True)
            koepfe = spalten(woerter)
            spiel = toleranz if toleranz is not None else _toleranz(koepfe)
            for reihe in _reihen(woerter):
                text = " ".join(w["text"] for w in reihe)
                treffer = abschnitt.search(text) if abschnitt else None
                if treffer:
                    aktueller = treffer.group(0).strip()
                    continue
                if not koepfe:
                    continue
                erste = koepfe[0].x - spiel
                schluessel = " ".join(w["text"] for w in reihe if w["x0"] < erste)
                werte: dict[str, list[str]] = {}
                for w in reihe:
                    if w["x0"] < erste:
                        continue
                    naechste = min(koepfe, key=lambda s: abs(s.x - w["x0"]))
                    if abs(naechste.x - w["x0"]) <= spiel:
                        werte.setdefault(naechste.name, []).append(w["text"])
                if schluessel and len(werte) >= mindestwerte:
                    zeilen.append(Zeile(seite=nr, abschnitt=aktueller, schluessel=schluessel,
                                        werte={k: " ".join(v) for k, v in werte.items()},
                                        vorspann=[(w["x0"], w["text"]) for w in reihe if w["x0"] < erste]))
    return zeilen


__all__ = ["Spalte", "Zeile", "lesen", "spalten"]
