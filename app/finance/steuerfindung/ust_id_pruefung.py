"""Pruefung auslaendischer EU-USt-IdNrn. ueber VIES mit Protokoll (Vorgabe 03.12.2026, Abschnitt 6; Wave B).

- Geprueft werden auslaendische EU-Nummern bei Erfassung oder Aenderung; deutsche Nummern nicht (VIES bestaetigt die
  eigene Nummer nicht fuer innerdeutsche Umsaetze).
- Das Ergebnis wird in ``domain_crm.ust_id_pruefungen`` festgehalten: gepruefte und anfragende Nummer, Zeitpunkt,
  Provider, Status, Transaktionsreferenz (VIES ``requestIdentifier``, nur mit anfragender Nummer), Fehler,
  Belegreferenz, naechste Pruefung.
- Ungueltig (``INVALID``) und technischer Ausfall (``SERVICE_UNAVAILABLE``) sind verschiedene Status. Ein Ausfall
  wird nie positiv gewertet und fuehrt auch nicht automatisch zu deutscher Steuer (die Steuerfindung meldet dann
  Pruefbedarf); die Stammdaten werden trotzdem gespeichert, die Wiederholung ist fuer den naechsten Tag geplant.
- Risikobasierte Wiederholung: gueltig nach 90 Tagen erneut, Ausfall am naechsten Tag, ungueltig nach Aenderung.
- Das qualifizierte Bestaetigungsverfahren des BZSt (Name/Ort-Abgleich) ist als Provider ``BZST`` und Status
  ``QUALIFIED_MATCH``/``QUALIFIED_MISMATCH`` vorgesehen; angebunden wird es, sobald der Zugang des Mandanten steht.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Awaitable, Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today

VIES_URL = "https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number"
EU_LAENDER = frozenset({"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT",
                        "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "XI"})
# VIES meldet Griechenland als "EL".
_VIES_LAND = {"GR": "EL"}
_AUSFALL = {"MS_UNAVAILABLE", "SERVICE_UNAVAILABLE", "TIMEOUT", "MS_MAX_CONCURRENT_REQ",
            "GLOBAL_MAX_CONCURRENT_REQ", "SERVER_BUSY", "IP_BLOCKED"}

#: Abruf: (URL, JSON-Koerper) -> (HTTP-Status, Antwort-JSON oder None); wirft bei Netzfehlern.
Abruf = Callable[[str, dict[str, Any]], Awaitable[tuple[int, Optional[dict[str, Any]]]]]


@dataclass(frozen=True)
class Pruefung:
    status: str
    ust_id: str
    transaktionsreferenz: Optional[str] = None
    fehler: Optional[str] = None
    name: Optional[str] = None


def normalisieren(ust_id: str) -> str:
    return "".join(z for z in (ust_id or "").upper() if z.isalnum())


def auslaendisch_eu(ust_id: str) -> bool:
    nummer = normalisieren(ust_id)
    land = "GR" if nummer[:2] == "EL" else nummer[:2]
    return land in EU_LAENDER


async def _httpx_abruf(url: str, koerper: dict[str, Any]) -> tuple[int, Optional[dict[str, Any]]]:
    import httpx

    async with httpx.AsyncClient(timeout=15.0) as client:
        antwort = await client.post(url, json=koerper)
        try:
            return antwort.status_code, antwort.json()
        except ValueError:
            return antwort.status_code, None


def einordnen(http_status: int, daten: Optional[dict[str, Any]]) -> tuple[str, Optional[str]]:
    """(Status, Fehler) aus einer VIES-Antwort."""
    if http_status != 200 or daten is None:
        return "SERVICE_UNAVAILABLE", f"VIES antwortet mit HTTP {http_status}"
    fehler = [str(w.get("error")) for w in (daten.get("errorWrappers") or []) if isinstance(w, dict)]
    fehler += [str(daten["userError"])] if daten.get("userError") and daten.get("userError") != "VALID" else []
    if any(f in _AUSFALL for f in fehler):
        return "SERVICE_UNAVAILABLE", ", ".join(fehler)
    if fehler and not daten.get("valid"):
        return "INVALID", ", ".join(fehler)
    return ("VALID", None) if daten.get("valid") else ("INVALID", "Nummer laut VIES nicht gueltig")


async def pruefen(db: Session, tenant_id: str, ust_id: str, *, partner_id: Optional[str] = None,
                  beleg_referenz: Optional[str] = None, abruf: Optional[Abruf] = None) -> Optional[Pruefung]:
    """Prueft eine auslaendische EU-USt-IdNr. und protokolliert das Ergebnis; ``None`` fuer andere Nummern."""
    nummer = normalisieren(ust_id)
    if not auslaendisch_eu(nummer):
        return None
    eigene = db.execute(text("SELECT settings ->> 'ust_id' FROM domain_shared.tenants WHERE id = :t"),
                        {"t": tenant_id}).scalar()
    eigene = normalisieren(eigene or "") or None
    koerper: dict[str, Any] = {"countryCode": _VIES_LAND.get(nummer[:2], nummer[:2]), "vatNumber": nummer[2:]}
    if eigene and eigene[:2] == "DE":
        koerper.update(requesterMemberStateCode="DE", requesterNumber=eigene[2:])
    try:
        http_status, daten = await (abruf or _httpx_abruf)(VIES_URL, koerper)
        status, fehler = einordnen(http_status, daten)
    except Exception as ausnahme:  # noqa: BLE001 - jeder Netz-/Protokollfehler ist ein Ausfall, kein "ungueltig"
        status, fehler, daten = "SERVICE_UNAVAILABLE", f"VIES nicht erreichbar: {ausnahme}", None
    heute = business_today()
    naechste = {"VALID": heute + timedelta(days=90), "SERVICE_UNAVAILABLE": heute + timedelta(days=1)}.get(status)
    referenz = (daten or {}).get("requestIdentifier") or None
    db.execute(text(
        "INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, partner_id, geprueft_ust_id, anfragende_ust_id, "
        "provider, status, transaktionsreferenz, fehler, beleg_referenz, naechste_pruefung) "
        "VALUES (:t, :p, :nr, :eigene, 'VIES', :status, :ref, :fehler, :beleg, :naechste)"),
        {"t": tenant_id, "p": partner_id, "nr": nummer, "eigene": eigene, "status": status, "ref": referenz,
         "fehler": fehler, "beleg": beleg_referenz, "naechste": naechste})
    return Pruefung(status, nummer, referenz, fehler, (daten or {}).get("name"))


def letzter_status(db: Session, tenant_id: str, ust_id: str) -> str:
    """Status der juengsten Pruefung (fuer die Steuerfindung); ohne Pruefung ``NOT_CHECKED``."""
    wert = db.execute(text(
        "SELECT status FROM domain_crm.ust_id_pruefungen WHERE tenant_id = :t AND geprueft_ust_id = :nr "
        "ORDER BY geprueft_am DESC LIMIT 1"), {"t": tenant_id, "nr": normalisieren(ust_id)}).scalar()
    return wert or "NOT_CHECKED"


def nachweis_am(db: Session, tenant_id: str, ust_id: str, stichtag: date) -> dict[str, Any]:
    """Pruefnachweis, auf den sich eine Steuerentscheidung stuetzt (Review 07.12.2026: nie nur "der neueste").

    Massgeblich ist die juengste Pruefung bis zum Entscheidungszeitpunkt. War deren Wiederholung zum Stichtag des
    Umsatzes bereits faellig (``naechste_pruefung`` < Stichtag), traegt sie den Umsatz nicht: Status ``ABGELAUFEN``.
    Ergebnis wird mit der Entscheidung festgehalten (Pruef-ID, Zeitpunkt, Status, Transaktionsreferenz).
    """
    zeile = db.execute(text(
        "SELECT id, status, geprueft_am, naechste_pruefung, transaktionsreferenz FROM domain_crm.ust_id_pruefungen "
        "WHERE tenant_id = :t AND geprueft_ust_id = :nr ORDER BY geprueft_am DESC LIMIT 1"),
        {"t": tenant_id, "nr": normalisieren(ust_id)}).mappings().first()
    if not zeile:
        return {"ust_id": normalisieren(ust_id), "status": "NOT_CHECKED"}
    status = zeile["status"]
    if status == "VALID" and zeile["naechste_pruefung"] and zeile["naechste_pruefung"] < stichtag:
        status = "ABGELAUFEN"
    return {"ust_id": normalisieren(ust_id), "status": status, "pruefung_id": zeile["id"],
            "geprueft_am": zeile["geprueft_am"].isoformat(), "transaktionsreferenz": zeile["transaktionsreferenz"]}


def faellige_wiederholungen(db: Session, tenant_id: str) -> list[tuple[str, Optional[str]]]:
    """(USt-IdNr., Partner) deren juengste Pruefung eine faellige Wiederholung hat."""
    zeilen = db.execute(text(
        """SELECT DISTINCT ON (geprueft_ust_id) geprueft_ust_id, partner_id, naechste_pruefung
           FROM domain_crm.ust_id_pruefungen WHERE tenant_id = :t
           ORDER BY geprueft_ust_id, geprueft_am DESC"""), {"t": tenant_id}).all()
    return [(z[0], z[1]) for z in zeilen if z[2] is not None and z[2] <= business_today()]
