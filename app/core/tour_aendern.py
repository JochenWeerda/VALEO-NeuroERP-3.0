"""Tour nach dem Anlegen aendern (Abnahme LO-03, 25.12.2026).

Bis hierhin liessen sich Fahrzeug, Fahrer, Datum und Reihenfolge der Stopps nur durch Storno und Neuanlage aendern.
Geaendert wird nur eine Tour des eigenen Mandanten, die weder storniert noch abgeschlossen ist; Fahrzeug und Fahrer
muessen im Fuhrpark desselben Mandanten stehen, und eine neue Reihenfolge nennt jeden offenen Stopp der Tour genau
einmal. Gelieferte und stornierte Stopps behalten ihren Platz vor den offenen.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import tour_status

#: Tourstatus, in denen nichts mehr geaendert wird.
UNVERAENDERBAR = frozenset({tour_status.STORNIERT, tour_status.ABGESCHLOSSEN})
#: Stoppstatus, deren Platz in der Reihenfolge feststeht.
_FESTE_STOPPS = frozenset({*tour_status.GELIEFERT_WERTE, tour_status.STORNIERT})

_FUHRPARK = {
    "vehicle_id": ("domain_ops.ops_fahrzeuge", "Fahrzeug"),
    "driver_id": ("domain_ops.ops_fahrer", "Fahrer"),
}


def _im_fuhrpark(db: Session, feld: str, wert: str, tenant_id: str) -> None:
    tabelle, name = _FUHRPARK[feld]
    treffer = db.execute(
        text(f"SELECT 1 FROM {tabelle} WHERE id = :id AND tenant_id = :tid"),  # nosec B608  # reviewed-safe: Tabellenname aus _FUHRPARK
        {"id": wert, "tid": tenant_id},
    ).first()
    if not treffer:
        raise HTTPException(status_code=422, detail=f"{name} {wert} steht nicht im Fuhrpark des Mandanten")


def _reihenfolge(db: Session, tour_id: str, tenant_id: str, neu: list[str]) -> list[tuple[str, int]]:
    stopps = db.execute(
        text("SELECT id, status FROM domain_logistics.tour_stops WHERE tour_id = :tour AND tenant_id = :tid "
             "ORDER BY stop_order, created_at FOR UPDATE"),
        {"tour": tour_id, "tid": tenant_id},
    ).all()
    fest = [s.id for s in stopps if (s.status or "").upper() in _FESTE_STOPPS]
    offen = {s.id for s in stopps} - set(fest)
    if len(neu) != len(set(neu)) or set(neu) != offen:
        raise HTTPException(
            status_code=422,
            detail="Die Reihenfolge nennt jeden offenen Stopp der Tour genau einmal; gelieferte und stornierte "
                   "Stopps bleiben, wo sie sind",
        )
    return [(stopp_id, platz) for platz, stopp_id in enumerate([*fest, *neu], start=1)]


def aendere_tour(db: Session, tour_id: str, tenant_id: str, aenderung: dict[str, Any]) -> dict[str, Any]:
    """Kopf und Stoppreihenfolge einer offenen Tour aendern; gibt die Tour nach der Aenderung zurueck."""
    tour = db.execute(
        text("SELECT id, status FROM domain_logistics.tours WHERE id = :id AND tenant_id = :tid FOR UPDATE"),
        {"id": tour_id, "tid": tenant_id},
    ).first()
    if not tour:
        raise HTTPException(status_code=404, detail=f"Tour {tour_id} nicht gefunden")
    if (tour.status or "").upper() in UNVERAENDERBAR:
        raise HTTPException(status_code=409, detail=f"Tour ist {tour.status} und wird nicht mehr geaendert")
    kopf: dict[str, Any] = {}
    for feld in ("date", "vehicle_id", "driver_id", "notes"):
        if feld in aenderung:
            kopf[feld] = aenderung[feld]
    for feld in ("vehicle_id", "driver_id"):
        if kopf.get(feld):
            _im_fuhrpark(db, feld, kopf[feld], tenant_id)
    plaetze = _reihenfolge(db, tour_id, tenant_id, aenderung["stopp_reihenfolge"]) \
        if aenderung.get("stopp_reihenfolge") is not None else []
    if not kopf and not plaetze:
        raise HTTPException(status_code=422, detail="Keine Felder zum Aendern")
    if kopf:
        if "date" in kopf and kopf["date"] is None:
            raise HTTPException(status_code=422, detail="Das Tourdatum darf nicht leer sein")
        zuweisung = ", ".join(f"{feld} = :{feld}" for feld in kopf)
        db.execute(
            text(f"UPDATE domain_logistics.tours SET {zuweisung} WHERE id = :id AND tenant_id = :tid"),  # nosec B608  # reviewed-safe: Spalten aus fester Liste, Werte parametrisiert
            {**kopf, "id": tour_id, "tid": tenant_id},
        )
    for stopp_id, platz in plaetze:
        db.execute(
            text("UPDATE domain_logistics.tour_stops SET stop_order = :platz "
                 "WHERE id = :id AND tour_id = :tour AND tenant_id = :tid"),
            {"platz": platz, "id": stopp_id, "tour": tour_id, "tid": tenant_id},
        )
    db.commit()
    zeile = db.execute(
        text("SELECT * FROM domain_logistics.tours WHERE id = :id AND tenant_id = :tid"),
        {"id": tour_id, "tid": tenant_id},
    ).mappings().first()
    ergebnis = dict(zeile)
    ergebnis["stops"] = [dict(s) for s in db.execute(
        text("SELECT * FROM domain_logistics.tour_stops WHERE tour_id = :tour AND tenant_id = :tid ORDER BY stop_order"),
        {"tour": tour_id, "tid": tenant_id},
    ).mappings()]
    return ergebnis
