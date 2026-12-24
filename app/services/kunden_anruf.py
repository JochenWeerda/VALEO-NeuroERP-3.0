"""Waehlen aus der Kundenakte mit Kontaktprotokoll (M4 CRM-Paritaet, 24.12.2026).

Gewaehlt wird nur eine Nummer, die beim Kunden hinterlegt ist (Stamm oder Ansprechpartner): so entsteht aus der Maske
keine beliebige ``tel:``-Adresse, und das Protokoll nennt, wen der Anruf erreichen sollte. Das Waehlen selbst uebernimmt
die am Arbeitsplatz registrierte Telefonie (TAPI/Softphone) ueber ``tel:``; der Server protokolliert den Anruf als
Aktivitaet "Anruf". Was im Gespraech besprochen wurde, meldet die Telefonie nach Anrufende ueber den
Transkript-Weg (``crm_call_transcript``) oder der Nutzer als Notiz.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional

_ERLAUBT = re.compile(r"^\+?[0-9 ()/.\-]{3,40}$")


@dataclass(frozen=True)
class Nummer:
    nummer: str        # wie hinterlegt
    ziffern: str       # gewaehlt (+ und Ziffern)
    bezeichnung: str   # z. B. "Zentrale" oder "Erika Muster (Mobil)"
    kontakt: str = ""  # Ansprechpartner fuer das Protokoll


def ziffern(nummer: Optional[str]) -> str:
    """``+49 (491) 12-34`` -> ``+4949112 34`` ohne Trenner; leer, wenn die Angabe keine Telefonnummer ist."""
    text = (nummer or "").strip()
    if not text or not _ERLAUBT.match(text):
        return ""
    kern = re.sub(r"[^0-9]", "", text)
    if len(kern) < 3 or len(kern) > 20:
        return ""
    return ("+" if text.startswith("+") else "") + kern


def tel_uri(nummer: Nummer) -> str:
    return f"tel:{nummer.ziffern}"


def _name(kontakt: dict[str, Any]) -> str:
    return " ".join(str(t).strip() for t in (kontakt.get("firstName"), kontakt.get("name")) if t and str(t).strip())


def nummern(profil: dict[str, Any], kontakte: Iterable[dict[str, Any]]) -> list[Nummer]:
    """Waehlbare Nummern in fester Reihenfolge: Stamm (Telefon, Mobil), dann je Ansprechpartner Telefon 1/2, Mobil.

    Doppelte Nummern erscheinen einmal, mit der ersten Bezeichnung.
    """
    gesehen: set[str] = set()
    liste: list[Nummer] = []

    def nimm(roh: Any, bezeichnung: str, kontakt: str = "") -> None:
        z = ziffern(None if roh is None else str(roh))
        if z and z not in gesehen:
            gesehen.add(z)
            liste.append(Nummer(str(roh).strip(), z, bezeichnung, kontakt))

    nimm(profil.get("phone"), "Zentrale")
    nimm(profil.get("mobile"), "Mobil")
    for kontakt in kontakte:
        name = _name(kontakt) or "Ansprechpartner"
        nimm(kontakt.get("phone1"), name, name)
        nimm(kontakt.get("phone2"), f"{name} (Telefon 2)", name)
        nimm(kontakt.get("mobile"), f"{name} (Mobil)", name)
    return liste


def waehle(verfuegbar: list[Nummer], gewuenscht: Optional[str]) -> Optional[Nummer]:
    """Die gewuenschte Nummer, wenn sie hinterlegt ist; ohne Wunsch die erste. ``None`` = nichts waehlbar."""
    if not (gewuenscht or "").strip():
        return verfuegbar[0] if verfuegbar else None
    z = ziffern(gewuenscht)
    return next((n for n in verfuegbar if n.ziffern == z), None) if z else None


def betreff(nummer: Nummer) -> str:
    return f"Anruf an {nummer.bezeichnung} ({nummer.nummer})"[:200]
