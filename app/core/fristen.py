"""Fristende nach § 108 Abs. 3 AO: faellt das Ende auf Samstag, Sonntag oder einen gesetzlichen Feiertag, endet die
Frist mit dem Ablauf des naechsten Werktags.

Entscheidung 07.12.2026 nach Wettbewerbsvergleich (Lexware, DATEV, ADDISON): **konservativer Standard** -
Wochenenden und bundeseinheitliche Feiertage. Landesrechtliche Feiertage verlaengern eine Frist nur, wenn die
Behoerdenzuordnung fachlich bestaetigt und als Kalenderfreigabe historisiert ist (``domain_erp.fristen_kalender``).
Keine fest codierte Annahme zum Behoerdensitz. Interne Wiedervorlage standardmaessig sieben Tage vor Fristende.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Optional

#: Version der Fristregel; wird mit jeder berechneten Frist festgehalten.
REGELVERSION = "108AO-2026.12"
WIEDERVORLAGE_TAGE = 7


def ostersonntag(jahr: int) -> date:
    """Gauss/Meeus-Algorithmus (gregorianischer Kalender)."""
    a, b, c = jahr % 19, jahr // 100, jahr % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    monat = (h + l_ - 7 * m + 114) // 31
    tag = (h + l_ - 7 * m + 114) % 31 + 1
    return date(jahr, monat, tag)


def _buss_und_bettag(jahr: int) -> date:
    """Mittwoch vor dem 23. November."""
    tag = date(jahr, 11, 22)
    while tag.weekday() != 2:
        tag -= timedelta(days=1)
    return tag


@lru_cache(maxsize=256)
def feiertage(jahr: int, land: str | None = None) -> frozenset[date]:
    """Gesetzliche Feiertage eines Jahres: bundeseinheitlich, mit ``land`` zusaetzlich die landesrechtlichen."""
    ostern = ostersonntag(jahr)
    tage = {date(jahr, 1, 1), ostern - timedelta(days=2), ostern + timedelta(days=1), date(jahr, 5, 1),
            ostern + timedelta(days=39), ostern + timedelta(days=50), date(jahr, 10, 3), date(jahr, 12, 25),
            date(jahr, 12, 26)}
    land = (land or "").upper()
    regional = {
        date(jahr, 1, 6): {"BW", "BY", "ST"},                                   # Heilige Drei Koenige
        date(jahr, 3, 8): {"BE", "MV"} if jahr >= 2023 else ({"BE"} if jahr >= 2019 else set()),  # Frauentag
        ostern + timedelta(days=60): {"BW", "BY", "HE", "NW", "RP", "SL"},      # Fronleichnam
        date(jahr, 8, 15): {"SL"},                                              # Mariae Himmelfahrt
        date(jahr, 9, 20): {"TH"} if jahr >= 2019 else set(),                   # Weltkindertag
        date(jahr, 10, 31): ({"BB", "MV", "SN", "ST", "TH"} | ({"HB", "HH", "NI", "SH"} if jahr >= 2018 else set())),
        date(jahr, 11, 1): {"BW", "BY", "NW", "RP", "SL"},                      # Allerheiligen
        _buss_und_bettag(jahr): {"SN"},
    }
    tage |= {tag for tag, laender in regional.items() if land in laender}
    return frozenset(tage)


def werktag_oder_naechster(tag: date, land: str | None = None) -> date:
    while tag.weekday() >= 5 or tag in feiertage(tag.year, land):
        tag += timedelta(days=1)
    return tag


def monat_spaeter(tag: date) -> date:
    """Monatsfrist (§ 108 Abs. 1 AO i. V. m. § 188 Abs. 2, 3 BGB): gleicher Tag im Folgemonat, sonst Monatsletzter."""
    jahr, monat = tag.year + (tag.month == 12), tag.month % 12 + 1
    letzter = (date(jahr + (monat == 12), monat % 12 + 1, 1) - timedelta(days=1)).day
    return date(jahr, monat, min(tag.day, letzter))


def monatsfrist_ende(beginn: date, land: str | None = None) -> date:
    """Ende einer Monatsfrist ab ``beginn`` nach § 108 Abs. 1 und 3 AO."""
    return werktag_oder_naechster(monat_spaeter(beginn), land)


@dataclass(frozen=True)
class Frist:
    frist_bis: date
    wiedervorlage_am: date
    land: Optional[str]
    regelversion: str
    kalender_id: Optional[str]

    def regel(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if k in ("land", "regelversion", "kalender_id")}


def kalenderfreigabe(db: Any, tenant_id: str, frist_art: str, stichtag: date) -> Optional[dict[str, Any]]:
    """Juengste fachlich freigegebene Kalenderzuordnung, die zum Stichtag gilt (oder None = Standard)."""
    from sqlalchemy import text

    zeile = db.execute(text(
        "SELECT id, land, wiedervorlage_tage FROM domain_erp.fristen_kalender WHERE tenant_id = :t "
        "AND frist_art = :art AND gueltig_ab <= :tag ORDER BY gueltig_ab DESC, freigegeben_am DESC LIMIT 1"),
        {"t": tenant_id, "art": frist_art, "tag": stichtag}).mappings().first()
    return dict(zeile) if zeile else None


def monatsfrist(db: Any, tenant_id: str, frist_art: str, beginn: date) -> Frist:
    """Monatsfrist mit Kalenderregel des Mandanten: Standard bundesweit, regional nur mit Freigabe."""
    freigabe = kalenderfreigabe(db, tenant_id, frist_art, beginn)
    land = (freigabe or {}).get("land") or None
    tage = (freigabe or {}).get("wiedervorlage_tage")
    ende = monatsfrist_ende(beginn, land)
    return Frist(ende, ende - timedelta(days=WIEDERVORLAGE_TAGE if tage is None else tage), land, REGELVERSION,
                 (freigabe or {}).get("id"))
