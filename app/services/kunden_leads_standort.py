"""Register "Leads und Standort" der Kundenakte (M4 CRM-Paritaet, 24.12.2026).

Leads: ein Lead gehoert zum Kunden, wenn er als Opportunity dieses Kunden qualifiziert wurde
(``crm_leads.qualified_opportunity_id`` -> ``crm_opportunities.customer_id``, ``crm_lead_service.qualify``). Lead und
Opportunity muessen beide dem Mandanten gehoeren.

Standort: Anschrift aus dem Kundenprofil, Koordinaten aus ``public.kunden_geo`` (einmal geokodiert, autoritativ fuer
die Kundenkarte, ``crm_kunden_map_service``). Die Tabelle traegt keinen Mandanten; verknuepft wird ueber die
Kundennummer aus der mandantengeprueften Kundensuche (wie ``kunden_ansprechpartner``). Ohne Koordinaten bleibt der
Standort "nicht geokodiert" - kein Geokodieren im Leseweg.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

STATUS = {"NEW": "Neu", "QUALIFIED": "Qualifiziert", "CONVERTED": "Umgewandelt", "LOST": "Verloren"}
GENAUIGKEIT = {"address": "Adresse", "place": "Ort/PLZ", "none": "keine"}

_SQL_LEADS = """
    SELECT l.id::text AS id, l.company, l.contact_person, l.source, l.potential, l.status,
           o.stage, o.title AS opportunity, l.created_at
    FROM domain_crm.crm_leads l
    JOIN domain_crm.crm_opportunities o
      ON o.id = l.qualified_opportunity_id AND o.tenant_id = l.tenant_id
    WHERE l.tenant_id = :tid AND o.customer_id = :kunde
    ORDER BY l.created_at DESC, l.id
    LIMIT 200
"""

_SQL_GEO = """
    SELECT lat, lon, precision, source, geocoded_at
    FROM public.kunden_geo
    WHERE kunden_nr = :nr
"""


def _datum(wert: Any) -> str:
    return wert.date().isoformat() if isinstance(wert, datetime) else (str(wert) if wert else "")


def _betrag(wert: Any) -> str:
    if wert in (None, ""):
        return ""
    return f"{Decimal(str(wert)):,.2f} EUR".replace(",", "X").replace(".", ",").replace("X", ".")


def lead_zeile(r: dict[str, Any]) -> dict[str, str]:
    return {"id": str(r["id"]), "firma": str(r.get("company") or ""),
            "ansprechpartner": str(r.get("contact_person") or ""), "quelle": str(r.get("source") or ""),
            "potenzial": _betrag(r.get("potential")),
            "status": STATUS.get(str(r.get("status") or "").upper(), str(r.get("status") or "")),
            "opportunity": str(r.get("opportunity") or ""), "phase": str(r.get("stage") or ""),
            "angelegt": _datum(r.get("created_at"))}


def leads(db: Session, tenant_id: str, kunden_id: str) -> list[dict[str, str]]:
    zeilen = db.execute(text(_SQL_LEADS), {"tid": tenant_id, "kunde": kunden_id}).mappings().all()
    return [lead_zeile(dict(z)) for z in zeilen]


def anschrift(profil: dict[str, Any]) -> str:
    ort = " ".join(t for t in (str(profil.get("postal_code") or "").strip(), str(profil.get("city") or "").strip()) if t)
    return ", ".join(t for t in (str(profil.get("address") or "").strip(), ort) if t)


def karten_link(lat: float, lon: float) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=15/{lat:.6f}/{lon:.6f}"


def standort_zeile(profil: dict[str, Any], geo: Optional[dict[str, Any]]) -> dict[str, str]:
    zeile = {"id": "standort", "anschrift": anschrift(profil), "breite": "", "laenge": "",
             "genauigkeit": "nicht geokodiert", "quelle": "", "stand": "", "karte": ""}
    if geo and geo.get("lat") is not None and geo.get("lon") is not None:
        lat, lon = float(geo["lat"]), float(geo["lon"])
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            zeile.update(breite=f"{lat:.6f}", laenge=f"{lon:.6f}",
                         genauigkeit=GENAUIGKEIT.get(str(geo.get("precision") or "none"), str(geo.get("precision"))),
                         quelle=str(geo.get("source") or ""), stand=_datum(geo.get("geocoded_at")),
                         karte=karten_link(lat, lon))
    return zeile


def standort(db: Session, profil: dict[str, Any], kunden_nr: Optional[str]) -> list[dict[str, str]]:
    geo = None
    if kunden_nr:
        treffer = db.execute(text(_SQL_GEO), {"nr": kunden_nr}).mappings().first()
        geo = dict(treffer) if treffer else None
    return [standort_zeile(profil, geo)]
