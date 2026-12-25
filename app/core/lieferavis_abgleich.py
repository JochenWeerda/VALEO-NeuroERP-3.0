"""Lieferavis an Lieferschein und Tour binden und nach der Zustellung abgleichen (M4 LO-08, 25.12.2026).

* Beim Anlegen wird ``lieferschein_nr`` gegen den Verkaufslieferschein (DocFlow ``sales_delivery``, ID oder Nummer) im
  eigenen Mandanten aufgeloest - ein genannter, aber unbekannter Lieferschein ist 422 - und die Tour gesucht, deren
  Stopp ihn ausliefert (``tour_stops.delivery_note_ref`` = ID oder Nummer).
* Der Abgleich sucht die Tour erneut (sie kann nach dem Avis geplant worden sein) und schliesst das Avis ab, wenn der
  Stopp zugestellt ist (ABGELIEFERT/GELIEFERT); sonst 409 mit dem Stand. Ohne Lieferschein gibt es nichts abzugleichen.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

ZUGESTELLT = ("ABGELIEFERT", "GELIEFERT")


def lieferschein(db: Session, tenant_id: str, referenz: str) -> Optional[dict[str, Any]]:
    zeile = db.execute(text(
        "SELECT h.id::text AS id, h.doc_number FROM domain_docflow.document_headers h "
        "WHERE h.tenant_id = :t AND h.doc_type = 'sales_delivery' AND h.deleted_at IS NULL "
        "AND (h.id::text = :r OR h.doc_number = :r) ORDER BY (h.id::text = :r) DESC LIMIT 1"),
        {"t": tenant_id, "r": referenz.strip()}).mappings().first()
    return dict(zeile) if zeile else None


def tourstopp(db: Session, tenant_id: str, beleg: dict[str, Any]) -> Optional[dict[str, Any]]:
    zeile = db.execute(text(
        "SELECT s.tour_id::text AS tour_id, s.status, s.actual_arrival FROM domain_logistics.tour_stops s "
        "JOIN domain_logistics.tours t ON t.id = s.tour_id AND t.tenant_id = s.tenant_id "
        "WHERE s.tenant_id = :t AND s.delivery_note_ref IN (:id, :nr) AND upper(coalesce(t.status, '')) <> 'STORNIERT' "
        "ORDER BY s.created_at DESC LIMIT 1"),
        {"t": tenant_id, "id": beleg["id"], "nr": beleg.get("doc_number") or beleg["id"]}).mappings().first()
    return dict(zeile) if zeile else None


def verknuepfung(db: Session, tenant_id: str, lieferschein_nr: Optional[str]) -> dict[str, Any]:
    """Werte fuer lieferschein_nr/lieferschein_id/tour_id eines neuen Avis."""
    ref = (lieferschein_nr or "").strip()
    if not ref:
        return {"lieferschein_nr": None, "lieferschein_id": None, "tour_id": None}
    beleg = lieferschein(db, tenant_id, ref)
    if beleg is None:
        raise HTTPException(422, f"Lieferschein {ref} ist in diesem Mandanten nicht bekannt")
    stopp = tourstopp(db, tenant_id, beleg)
    return {"lieferschein_nr": beleg.get("doc_number") or ref, "lieferschein_id": beleg["id"],
            "tour_id": stopp["tour_id"] if stopp else None}


def abgleichen(db: Session, tenant_id: str, avis: dict[str, Any]) -> dict[str, Any]:
    """Avis abschliessen, wenn sein Lieferschein zugestellt ist; gibt die zu schreibenden Werte zurueck."""
    if avis.get("status") in ("abgeschlossen", "storniert"):
        raise HTTPException(409, f"Avis ist {avis['status']}")
    if not avis.get("lieferschein_id"):
        raise HTTPException(409, "Avis ohne Lieferschein - nichts abzugleichen")
    beleg = {"id": avis["lieferschein_id"], "doc_number": avis.get("lieferschein_nr")}
    stopp = tourstopp(db, tenant_id, beleg)
    if stopp is None:
        raise HTTPException(409, "Lieferschein ist noch keiner Tour zugeordnet")
    if str(stopp.get("status") or "").upper() not in ZUGESTELLT:
        raise HTTPException(409, f"Lieferschein noch nicht zugestellt (Stopp {stopp.get('status') or 'offen'})")
    return {"tour_id": stopp["tour_id"], "zugestellt_am": stopp.get("actual_arrival"), "status": "abgeschlossen"}
