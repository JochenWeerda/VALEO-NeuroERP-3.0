"""Provider BVL PSM-API: Pflanzenschutzmittel-Zulassungen (ADR artikelvarianten-katalogquellen-20261215, K1).

Nutzungsbedingungen PSM-API v1.0 (21.03.2024): kommerzielle Nutzung unentgeltlich, Datenvorhaltung empfohlen,
Quellenangabe bei Veroeffentlichung fuer Dritte (Register ``katalog_quellen.bvl_psm``).

Abruf ueber die ORDS-Schnittstelle: ``/stand/`` fuer den Datenstand, ``/mittel/`` seitenweise (``limit``/``offset``,
``hasMore``); ``/mittel_abgelaufen/`` liefert die Aufbrauchfrist abgelaufener Mittel. Abverkaufsfrist und Widerruf
liefert die API nicht - sie stehen in ``domain_shared.psm_fristen`` (K2).
"""
from __future__ import annotations

import os
from datetime import date, datetime
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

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


def bvl_datum(wert: object) -> Optional[date]:
    """Kalendertag einer BVL-Zeitangabe. Das BVL liefert UTC (PSM-API-Erlaeuterungen 2.3, Stand Maerz 2024):
    ``2012-03-20T23:00:00Z`` ist der 21.03.2012 - der Tag gilt in deutscher Zeit, nicht in UTC."""
    if not isinstance(wert, str) or not wert.strip():
        return None
    try:
        zeitpunkt = datetime.fromisoformat(wert.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if zeitpunkt.tzinfo is None:
        return zeitpunkt.date()
    return zeitpunkt.astimezone(ZoneInfo("Europe/Berlin")).date()


_datum = bvl_datum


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

    def _alle(self, pfad: str) -> list[dict[str, Any]]:
        saetze: list[dict[str, Any]] = []
        for seite in range(HOECHSTENS_SEITEN):
            antwort = self._holen(pfad, {"limit": SEITE, "offset": seite * SEITE})
            saetze.extend(s for s in antwort.get("items") or [] if isinstance(s, dict))
            if not antwort.get("hasMore"):
                return saetze
        raise RuntimeError(f"BVL-Liste {pfad} endet nicht nach {HOECHSTENS_SEITEN} Seiten zu {SEITE}")

    def abrufen(self) -> Rohstand:
        """Zugelassene Mittel (``/mittel/``) und abgelaufene mit Aufbrauchfrist (``/mittel_abgelaufen/``, K2).

        Ein abgelaufenes Mittel, das die Mittelliste noch fuehrt, bekommt dort die Aufbrauchfrist dazu; eines, das
        nur noch in der Abgelaufen-Liste steht, kommt als eigener Satz mit ``abgelaufen: true``.
        """
        saetze = self._alle("/mittel/")
        nach_kennr = {str(s.get("kennr") or "").strip(): s for s in saetze if s.get("kennr")}
        for alt in self._alle("/mittel_abgelaufen/"):
            kennr = str(alt.get("kennr") or "").strip()
            if not kennr:
                continue
            if kennr in nach_kennr:
                if alt.get("aufbrauchfrist"):
                    nach_kennr[kennr]["aufbrauchfrist"] = alt["aufbrauchfrist"]
            else:
                satz = {**alt, "abgelaufen": True}
                nach_kennr[kennr] = satz
                saetze.append(satz)
        return Rohstand(stand=self._stand(), saetze=saetze)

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
            status="abgelaufen" if roh.get("abgelaufen") or (zul_ende is not None and zul_ende < heute) else "aktiv",
        )


