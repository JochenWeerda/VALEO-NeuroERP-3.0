"""Version 1 des neutralen, mandantenuebergreifenden AGRAR-Rollenkatalogs."""
from __future__ import annotations

from dataclasses import dataclass

from app.core.exceptions import ValidationFailedError


@dataclass(frozen=True)
class Sparte:
    code: str
    name: str
    lagerfaehig: bool


SPARTEN_V1 = (
    Sparte("getreide", "Getreide", True),
    Sparte("oelsaaten", "Ölsaaten", True),
    Sparte("futtermittel", "Futtermittel", True),
    Sparte("duenger", "Dünger", True),
    Sparte("psm", "Pflanzenschutzmittel", True),
    Sparte("saatgut", "Saatgut", True),
    Sparte("betriebsmittel", "Betriebsmittel", True),
    Sparte("dienstleistungen", "Dienstleistungen", False),
    Sparte("logistik", "Logistik", False),
)
GRUNDROLLEN = ("umsatz", "erloesschmaelerung", "direkte_kosten")
WARENROLLEN = ("wareneinsatz", "bestand", "we_re")  # we_re: Strecke ohne Rechnung (Z2d, 08.12.2026)
GENOSSENSCHAFT = ("geschaeftsguthaben", "ruecklagen", "rueckverguetung", "ergebnisverwendung")


def rollen(sparte: Sparte) -> tuple[str, ...]:
    return GRUNDROLLEN + WARENROLLEN if sparte.lagerfaehig else GRUNDROLLEN


def pruefe_kontierung(version: int, sparte: str, rolle: str) -> None:
    if version != 1:
        raise ValidationFailedError("Unbekannte AGRAR-Katalogversion.")
    for eintrag in SPARTEN_V1:
        if eintrag.code == sparte and rolle in rollen(eintrag):
            return
    raise ValidationFailedError("Unzulässige Kombination aus Sparte und Kontierungsrolle.")


def katalog_v1() -> dict:
    return {
        "schluessel": "valeo-agrar",
        "version": 1,
        "sparten": [
            {"code": sparte.code, "name": sparte.name, "rollen": list(rollen(sparte))}
            for sparte in SPARTEN_V1
        ],
        "genossenschaft": {"rollen": list(GENOSSENSCHAFT), "fachpruefung_erforderlich": True},
    }
