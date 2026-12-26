"""KS-20: Streckendokumente aus der Streckenakte drucken - Lieferung, Rechnung, Frachtauftrag.

Lieferung und Rechnung sind die Belege der Kette (Kundenlieferschein ``sales_delivery``, Ausgangsrechnung
``sales_invoice``) und gehen durch den gemeinsamen Belegdruck mit den Rechten des Belegvertrags - kein zweites Layout.
Der Frachtauftrag an die Spedition entsteht aus der Akte (Be-/Entladestelle, Spedition, Fracht Soll) und dem Auftrag.
Nichts wird geschrieben.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services import streckengeschaeft

#: Druckbare Belege der Kette je Dokument
BELEG_DER_KETTE = {"lieferung": "sales_delivery", "rechnung": "sales_invoice"}
DOKUMENTE = (*BELEG_DER_KETTE, "frachtauftrag")
_UNGUELTIG = ("cancelled", "reversed", "storniert")


def beleg_zum_druck(db: Session, tenant_id: str, akte_id: str, dokument: str,
                    beleg_id: Optional[str] = None) -> tuple[str, str]:
    """``(belegart, beleg_id)`` des zu druckenden Kettenbelegs. Ohne ``beleg_id`` der juengste gueltige; gibt es
    keinen, 409 mit Hinweis, was fehlt."""
    if dokument not in BELEG_DER_KETTE:
        raise ValidationFailedError(f"Dokument muss eines von {', '.join(DOKUMENTE)} sein.")
    akte = streckengeschaeft.akte(db, tenant_id, akte_id)
    art = BELEG_DER_KETTE[dokument]
    kandidaten = [b for b in akte["belege"] if b["doc_type"] == art and str(b["status"]) not in _UNGUELTIG]
    if beleg_id:
        if not any(str(b["id"]) == beleg_id for b in kandidaten):
            raise EntityNotFoundError("Beleg der Strecke", beleg_id)
        return art, beleg_id
    if not kandidaten:
        fehlt = "Kundenlieferschein" if dokument == "lieferung" else "Ausgangsrechnung"
        raise ConflictError(f"Strecke {akte['nummer']} hat noch keinen {fehlt}.")
    return art, str(kandidaten[-1]["id"])


def _partnername(db: Session, tenant_id: str, *, lieferant: Optional[str] = None,
                 kunde: Optional[str] = None) -> Optional[str]:
    if lieferant:
        return db.execute(text("SELECT firmenname FROM domain_einkauf.lieferanten WHERE tenant_id = :t "
                               "AND (id::text = :k OR lieferantennummer = :k) LIMIT 1"),
                          {"t": tenant_id, "k": lieferant}).scalar() or lieferant
    if kunde:
        zeile = db.execute(text("SELECT company_name, postal_code, city FROM domain_crm.customers "
                                "WHERE tenant_id = :t AND id::text = :k"), {"t": tenant_id, "k": kunde}).first()
        if zeile:
            return ", ".join(x for x in (zeile[0], " ".join(y for y in (zeile[1], zeile[2]) if y)) if x)
        return kunde
    return None


def frachtauftrag(db: Session, tenant_id: str, akte_id: str) -> dict[str, Any]:
    """Druckdaten des Frachtauftrags. Ohne Spedition kein Frachtauftrag (422)."""
    from app.services.futtermittel_etikett import firmenangaben

    akte = streckengeschaeft.akte(db, tenant_id, akte_id)
    if not akte.get("spedition"):
        raise ValidationFailedError("Frachtauftrag braucht eine Spedition - zuerst die Strecke festlegen.")
    positionen = db.execute(text(
        "SELECT coalesce(description, article_number) AS artikel, quantity AS menge, unit AS einheit "
        "FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :a ORDER BY line_number"),
        {"t": tenant_id, "a": akte["auftrag_id"]}).mappings().all()
    bestellung = next((b for b in akte["belege"] if b["doc_type"] == "purchase_order"
                       and str(b["status"]) not in _UNGUELTIG), None)
    lieferant = next((p["lieferant"] for p in akte["positionen"] if p.get("lieferant")), None)
    firma = firmenangaben(db, tenant_id)
    tour = None
    if akte.get("tour_id"):
        tour = db.execute(text("SELECT id || ' vom ' || to_char(date, 'DD.MM.YYYY') FROM domain_logistics.tours "
                               "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": akte["tour_id"]}).scalar()
    return {
        "nummer": akte["nummer"], "datum": akte["auftrag_datum"],
        "auftraggeber": ", ".join(x for x in (firma["name"], firma["strasse"],
                                             " ".join(y for y in (firma["plz"], firma["ort"]) if y)) if x) or None,
        "spedition": _partnername(db, tenant_id, lieferant=akte["spedition"]),
        "beladestelle": akte.get("beladestelle") or _partnername(db, tenant_id, lieferant=lieferant),
        "entladestelle": akte.get("entladestelle") or _partnername(db, tenant_id, kunde=akte.get("kunde")),
        "positionen": [dict(p) for p in positionen],
        "auftrag_nr": akte["auftrag_nr"], "bestellung_nr": bestellung["doc_number"] if bestellung else None,
        "tour": tour, "fracht_soll_eur": akte.get("fracht_soll_eur"), "bemerkung": akte.get("bemerkung"),
    }
