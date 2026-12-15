"""Provider BVL PSM-API: Pflanzenschutzmittel-Zulassungen (ADR artikelvarianten-katalogquellen-20261215, K1).

Nutzungsbedingungen PSM-API v1.0 (21.03.2024): kommerzielle Nutzung unentgeltlich, Datenvorhaltung empfohlen,
Quellenangabe bei Veroeffentlichung fuer Dritte (Register ``katalog_quellen.bvl_psm``).

Abruf ueber die ORDS-Schnittstelle: ``/stand/`` fuer den Datenstand, ``/mittel/`` seitenweise (``limit``/``offset``,
``hasMore``). Fristen (Aufbrauchfrist, Widerruf) folgen in K2; hier zaehlt das Zulassungsende.
"""
from __future__ import annotations

import os
from datetime import date, datetime
from typing import Any, Callable, Optional

import httpx

from app.services.katalog.provider import KatalogSatz, Rohstand

Holen = Callable[[str, dict[str, Any]], dict[str, Any]]

SEITE = 1000
HOECHSTENS_SEITEN = 50


def _basis() -> str:
    return os.getenv("BVL_PSM_API_BASE_URL", "https://psm-api.bvl.bund.de/ords/psm/api-v1").rstrip("/")


def _http_holen(pfad: str, parameter: dict[str, Any]) -> dict[str, Any]:
    antwort = httpx.get(f"{_basis()}{pfad}", params=parameter, timeout=30.0, follow_redirects=True)
    antwort.raise_for_status()
    daten = antwort.json()
    if not isinstance(daten, dict):
        raise ValueError(f"BVL-Antwort auf {pfad} ist kein Objekt")
    return daten


def _datum(wert: object) -> Optional[date]:
    if not isinstance(wert, str) or not wert.strip():
        return None
    try:
        return datetime.fromisoformat(wert.strip().replace("Z", "+00:00")).date()
    except ValueError:
        return None


class BvlPsmProvider:
    quelle = "bvl_psm"

    def __init__(self, holen: Holen | None = None) -> None:
        self._holen = holen or _http_holen

    def _stand(self) -> Optional[str]:
        zeilen = self._holen("/stand/", {}).get("items") or []
        if not zeilen or not isinstance(zeilen[0], dict):
            return None
        werte = [str(v) for v in zeilen[0].values() if v not in (None, "")]
        return werte[0][:80] if werte else None

    def abrufen(self) -> Rohstand:
        saetze: list[dict[str, Any]] = []
        for seite in range(HOECHSTENS_SEITEN):
            antwort = self._holen("/mittel/", {"limit": SEITE, "offset": seite * SEITE})
            saetze.extend(s for s in antwort.get("items") or [] if isinstance(s, dict))
            if not antwort.get("hasMore"):
                return Rohstand(stand=self._stand(), saetze=saetze)
        raise RuntimeError(f"BVL-Mittelliste endet nicht nach {HOECHSTENS_SEITEN} Seiten zu {SEITE}")

    def normalisieren(self, roh: dict[str, Any], heute: date) -> Optional[KatalogSatz]:
        kennr = str(roh.get("kennr") or "").strip()
        if not kennr:
            return None
        zul_ende = _datum(roh.get("zul_ende"))
        daten = {k: v for k, v in roh.items() if k != "links"}
        return KatalogSatz(
            eintragstyp="psm_mittel", externe_id=kennr,
            bezeichnung=str(roh.get("mittelname") or kennr).strip()[:255],
            daten=daten, gueltig_bis=zul_ende,
            status="abgelaufen" if zul_ende is not None and zul_ende < heute else "aktiv",
        )


