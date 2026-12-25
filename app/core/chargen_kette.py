"""LG-10: Kette einer Charge rueckwaerts und vorwaerts - Lieferant, Lager, Lieferschein, Kunde.

Eine Charge ist im Mandanten ueber ``domain_ops.ops_chargen`` (Kennung oder Chargen-Nr.) bekannt oder nur ueber ihre
Nummer in Bewegungen und Belegpositionen. Die Kette ist eine flache Zeilenliste, damit die Studio-Liste sie je Zeile als
Leseansicht zeigen kann:

* rueckwaerts: Vorgaengercharge (Chargenverknuepfung), Wareneingang mit Lieferant
* Lager: jede Lagerbewegung der Charge mit Lager, Art und Menge
* vorwaerts: Lieferschein, Rechnung und Kassenbeleg mit Kunde, Folgecharge

Jede Abfrage bindet den Mandanten; eine Charge eines anderen Mandanten ist 404.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

#: Belegarten je Richtung (DocFlow).
_RUECKWAERTS = {"goods_receipt": "Wareneingang", "purchase_invoice": "Eingangsrechnung"}
_VORWAERTS = {"sales_delivery": "Lieferschein", "sales_invoice": "Rechnung", "pos_receipt": "Kassenbeleg"}


def chargen_nr(db: Session, tenant_id: str, ref: str) -> str:
    """Chargen-Nr. zu Kennung oder Nummer im Mandanten; 404, wenn der Mandant die Charge nirgends fuehrt."""
    ref = (ref or "").strip()
    nr = db.execute(text(
        "SELECT chargen_id FROM domain_ops.ops_chargen WHERE tenant_id = :t AND (id::text = :r OR chargen_id = :r) "
        "ORDER BY (id::text = :r) DESC LIMIT 1"), {"t": tenant_id, "r": ref}).scalar()
    if nr:
        return str(nr)
    bekannt = db.execute(text(
        "SELECT 1 FROM domain_inventory.inventory_stock_movements WHERE tenant_id::text = :t AND charge = :r "
        "UNION ALL SELECT 1 FROM domain_docflow.document_items WHERE tenant_id = :t AND charge = :r LIMIT 1"),
        {"t": tenant_id, "r": ref}).first()
    if not ref or bekannt is None:
        raise HTTPException(404, f"Charge {ref} ist in diesem Mandanten nicht bekannt")
    return ref


def _zeile(richtung: str, stufe: str, **werte: Any) -> dict[str, Any]:
    zeile = {"richtung": richtung, "stufe": stufe, "datum": None, "beleg": None, "partner": None, "lager": None,
             "menge": None, "einheit": None, "charge": None}
    zeile.update(werte)
    if zeile["menge"] is not None:
        zeile["menge"] = float(zeile["menge"])
    if zeile["datum"] is not None and hasattr(zeile["datum"], "isoformat"):
        zeile["datum"] = zeile["datum"].isoformat()
    return zeile


def _belege(db: Session, tenant_id: str, nr: str, arten: dict[str, str], richtung: str, *,
            lieferant: bool) -> list[dict]:
    zeilen = db.execute(text("""
        SELECT h.doc_type, h.doc_number, h.document_date,
               CASE WHEN :lieferant THEN h.supplier_id ELSE h.customer_id END AS partner, i.quantity, i.unit
          FROM domain_docflow.document_items i
          JOIN domain_docflow.document_headers h ON h.id = i.header_id AND h.tenant_id = i.tenant_id
         WHERE i.tenant_id = :t AND i.charge = :nr AND h.deleted_at IS NULL AND h.doc_type = ANY(:arten)
           AND h.status NOT IN ('cancelled', 'reversed')
         ORDER BY h.document_date, h.doc_number
    """), {"t": tenant_id, "nr": nr, "arten": list(arten), "lieferant": lieferant}).mappings().all()
    return [_zeile(richtung, arten[z["doc_type"]], datum=z["document_date"], beleg=z["doc_number"],
                   partner=z["partner"], menge=z["quantity"], einheit=z["unit"], charge=nr) for z in zeilen]


def kette(db: Session, tenant_id: str, ref: str) -> list[dict[str, Any]]:
    nr = chargen_nr(db, tenant_id, ref)
    zeilen: list[dict[str, Any]] = []
    for z in db.execute(text(
            "SELECT from_charge, process_type, quantity_share, created_at FROM domain_inventory.charge_lineage_links "
            "WHERE tenant_id::text = :t AND to_charge = :nr ORDER BY created_at"),
            {"t": tenant_id, "nr": nr}).mappings():
        zeilen.append(_zeile("rueckwaerts", "Vorgaengercharge", datum=z["created_at"], beleg=z["process_type"],
                             menge=z["quantity_share"], charge=z["from_charge"]))
    zeilen += _belege(db, tenant_id, nr, _RUECKWAERTS, "rueckwaerts", lieferant=True)
    for z in db.execute(text("""
            SELECT m.movement_date, m.created_at, m.movement_type, m.reference_number, m.quantity, m.unit,
                   coalesce(w.name, m.warehouse_id::text) AS lager
              FROM domain_inventory.inventory_stock_movements m
              LEFT JOIN domain_inventory.warehouses w ON w.id = m.warehouse_id AND w.tenant_id = m.tenant_id
             WHERE m.tenant_id::text = :t AND m.charge = :nr
             ORDER BY coalesce(m.movement_date::timestamptz, m.created_at), m.created_at
        """), {"t": tenant_id, "nr": nr}).mappings():
        zeilen.append(_zeile("lager", f"Lagerbewegung {z['movement_type']}", datum=z["movement_date"] or z["created_at"],
                             beleg=z["reference_number"], lager=z["lager"], menge=z["quantity"], einheit=z["unit"],
                             charge=nr))
    zeilen += _belege(db, tenant_id, nr, _VORWAERTS, "vorwaerts", lieferant=False)
    for z in db.execute(text(
            "SELECT to_charge, process_type, quantity_share, created_at FROM domain_inventory.charge_lineage_links "
            "WHERE tenant_id::text = :t AND from_charge = :nr ORDER BY created_at"),
            {"t": tenant_id, "nr": nr}).mappings():
        zeilen.append(_zeile("vorwaerts", "Folgecharge", datum=z["created_at"], beleg=z["process_type"],
                             menge=z["quantity_share"], charge=z["to_charge"]))
    for i, zeile in enumerate(zeilen, start=1):
        zeile["id"] = f"{nr}-{i}"
    return zeilen
