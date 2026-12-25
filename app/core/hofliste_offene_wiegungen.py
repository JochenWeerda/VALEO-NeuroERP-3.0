"""Hofliste als Arbeitsliste der Waage (M4 EW-01, 25.12.2026): offene Wiegungen und Zweitwiegung.

L3 fuehrt in der Hofliste die Fahrzeuge, deren Erstwiegung gebucht ist und deren Zweitwiegung fehlt - mit Uhrzeit,
Wiegeschein-Nr., Kennzeichen, Erstgewicht und Name; von dort startet die Zweitwiegung. Bis hierhin war die Maske
waage/hofliste ein Platzhalter.

* Offen ist ein Wiegeschein (``domain_inventory.weighing_tickets``) mit Erstwiegung und ohne Zweitwiegung, der nicht
  geschlossen ist. Erstgewicht: bei Anlieferung (``in``) das Brutto (voll auf die Waage), bei Auslieferung das Tara.
* Fahrer, Lieferant und Bemerkung kommen aus dem Hoflisteneintrag, der den Wiegeschein nennt.
* Die Zweitwiegung setzt das fehlende Gewicht (Anlieferung: Tara, Auslieferung: Brutto), berechnet das Netto, setzt
  die Zeit und schliesst den Wiegeschein; der Hoflisteneintrag geht auf ``gewogen``. Tara muss unter Brutto liegen.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

_OFFEN = (
    "t.tenant_id = :t AND t.first_weighing_at IS NOT NULL AND t.second_weighing_at IS NULL "
    "AND coalesce(t.status, 'open') NOT IN ('closed', 'cancelled', 'storniert')"
)


def offene_wiegungen(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    zeilen = db.execute(text(f"""
        SELECT t.id::text AS id, t.ticket_number AS wiegeschein_nr, t.vehicle_plate AS kennzeichen,
               t.first_weighing_at AS erstwiegung_am, t.direction AS richtung,
               CASE WHEN coalesce(t.direction, 'in') = 'in' THEN t.gross_weight ELSE t.tare_weight END AS erstgewicht_kg,
               t.article_group AS artikelgruppe, t.reference_doc AS beleg,
               h.fahrer_name, h.lieferant_name, h.kontrakt_nr, h.bemerkung, h.id::text AS hofliste_id
        FROM domain_inventory.weighing_tickets t
        LEFT JOIN LATERAL (
            SELECT * FROM domain_shared.waage_hofliste h
            WHERE h.tenant_id = t.tenant_id AND h.wiegeschein_id = t.id::text
            ORDER BY h.created_at DESC LIMIT 1) h ON true
        WHERE {_OFFEN}
        ORDER BY t.first_weighing_at
    """), {"t": tenant_id}).mappings().all()  # nosec B608  # _OFFEN ist fester Text, Werte gebunden
    return [{**dict(z), "erstgewicht_kg": float(z["erstgewicht_kg"]) if z["erstgewicht_kg"] is not None else None}
            for z in zeilen]


def zweitwiegung(db: Session, tenant_id: str, ticket_id: str, gewicht_kg: Decimal) -> dict[str, Any]:
    ticket = db.execute(text(
        "SELECT * FROM domain_inventory.weighing_tickets t WHERE t.id::text = :id AND t.tenant_id = :t FOR UPDATE"),
        {"id": ticket_id, "t": tenant_id}).mappings().first()
    if ticket is None:
        raise HTTPException(404, "Wiegeschein nicht gefunden")
    if ticket["first_weighing_at"] is None:
        raise HTTPException(409, "Wiegeschein ohne Erstwiegung")
    if ticket["second_weighing_at"] is not None or (ticket["status"] or "open") in ("closed", "cancelled", "storniert"):
        raise HTTPException(409, "Zweitwiegung ist bereits gebucht")
    anlieferung = (ticket["direction"] or "in") == "in"
    brutto = ticket["gross_weight"] if anlieferung else gewicht_kg
    tara = gewicht_kg if anlieferung else ticket["tare_weight"]
    if brutto is None or tara is None:
        raise HTTPException(409, "Erstgewicht fehlt am Wiegeschein")
    if Decimal(str(tara)) >= Decimal(str(brutto)):
        raise HTTPException(422, f"Tara ({tara} kg) muss unter Brutto ({brutto} kg) liegen")
    netto = Decimal(str(brutto)) - Decimal(str(tara))
    jetzt = db.execute(text(
        "UPDATE domain_inventory.weighing_tickets SET gross_weight = :b, tare_weight = :ta, net_weight = :n, "
        "second_weighing_at = now(), status = 'closed', updated_at = now() WHERE id = :id AND tenant_id = :t "
        "RETURNING second_weighing_at"),
        {"b": brutto, "ta": tara, "n": netto, "id": ticket["id"], "t": tenant_id}).scalar_one()
    db.execute(text(
        "UPDATE domain_shared.waage_hofliste SET status = 'gewogen', updated_at = now() "
        "WHERE tenant_id = :t AND wiegeschein_id = :id AND status <> 'abgefahren'"),
        {"t": tenant_id, "id": str(ticket["id"])})
    db.commit()
    return {"id": str(ticket["id"]), "wiegeschein_nr": ticket["ticket_number"], "brutto_kg": float(brutto),
            "tara_kg": float(tara), "netto_kg": float(netto), "zweitwiegung_am": jetzt}
