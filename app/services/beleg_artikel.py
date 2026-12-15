"""Artikel in der Belegposition: schnelle Auswahl und Vorbelegung (Nutzervorgabe 02.12.2026).

Wer einen Artikel waehlt, bekommt, was der Stamm schon weiss: Bezeichnung, Einheit, Steuerschluessel, Lagerplatz, bei
chargenpflichtigen Artikeln die Chargen in FEFO-Folge (fruehestes MHD zuerst) und den letzten Preis, zu dem *dieser*
Partner den Artikel erhalten bzw. angeboten bekommen hat. Den aktuellen Verkaufspreis rechnet die Preiskaskade
(``app/api/v1/endpoints/pricing.calculate_price``) - hier wird kein zweiter Preis erfunden.

Alles ist Vorschlag: Der Bearbeiter darf ueberschreiben, der Server prueft beim Speichern wie bisher. Gesperrte
Artikel (``app/services/compliance_artikel_sperre.py``) bietet die Auswahl nicht an, die Vorbelegung lehnt sie mit Grund ab.
Geschwindigkeit zuerst: Praefixsuche ueber ``ix_articles_tenant_suchschluessel`` bzw. die Artikelnummer, Namensteil
per Trigramm erst ab 3 Zeichen; die letzten Preise ueber ``ix_docflow_headers_tenant_type_customer``.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.belegvertrag import BELEGARTEN
from app.core.exceptions import ValidationFailedError
from app.core.suchbegriff import suchmuster
from app.services.compliance_artikel_sperre import NICHT_GESPERRT, aktive_sperre

#: Belegarten, deren Preise als "erhalten" bzw. "angeboten" gelten - je Richtung.
_ERHALTEN = {"verkauf": ("sales_invoice", "sales_order", "sales_delivery"),
             "einkauf": ("purchase_invoice", "purchase_order", "goods_receipt")}
_ANGEBOTEN = {"verkauf": ("sales_offer",), "einkauf": ()}
_NICHT_GUELTIG = ("cancelled", "reversed", "rejected")


def suche_artikel(db: Session, tenant_id: str, eingabe: str, limit: int = 25, *,
                  partner_spalte: Optional[str] = None, partner: Optional[str] = None) -> list[dict[str, Any]]:
    """Artikelauswahl nach Suchbegriff, Nummer oder Namensteil; Rang: Suchbegriff vor Nummer vor Name.

    Mit Partner (Vorgabe 14.12.2026, wie L3 "Artikel suchen - nur Kunden-Artikel"): die Artikel aus frueheren Belegen
    dieses Partners zuerst, zuletzt belegte vorn; ohne Eingabe nur diese.
    """
    eingabe = (eingabe or "").strip()
    muster = suchmuster(eingabe)
    mit_partner = bool(partner) and partner_spalte in ("customer_id", "supplier_id")
    teile = []
    if mit_partner:
        teile.append(f"""(SELECT a.id, 0 AS rang, to_char(9999999999 - extract(epoch FROM max(h.document_date)), 'FM0000000000')
                              AS ordnung FROM domain_docflow.document_headers h
                          JOIN domain_docflow.document_items i ON i.header_id = h.id AND i.tenant_id = h.tenant_id
                          JOIN domain_inventory.articles a ON a.tenant_id = h.tenant_id AND a.article_number = i.article_number
                          WHERE h.tenant_id = :tenant AND h.{partner_spalte} = :partner AND h.deleted_at IS NULL
                            AND coalesce(a.is_active, TRUE) AND a.deleted_at IS NULL AND {NICHT_GESPERRT}
                            AND (:eingabe = '' OR a.article_number LIKE :nummer OR a.name ILIKE :namensteil
                                 {"OR a.suchschluessel LIKE :muster" if muster else ""})
                          GROUP BY a.id ORDER BY max(h.document_date) DESC LIMIT :limit)""")
    if eingabe or not mit_partner:
        teile.append(f"""(SELECT a.id, 1 AS rang, a.suchschluessel AS ordnung FROM domain_inventory.articles a
                      WHERE a.tenant_id = :tenant AND coalesce(a.is_active, TRUE) AND a.deleted_at IS NULL AND {NICHT_GESPERRT}
                      {"AND a.suchschluessel LIKE :muster" if muster else ""}
                      ORDER BY a.suchschluessel LIMIT :limit)""")
    if eingabe:
        teile.append(f"""(SELECT a.id, 2, a.article_number FROM domain_inventory.articles a
                          WHERE a.tenant_id = :tenant AND coalesce(a.is_active, TRUE) AND a.deleted_at IS NULL AND {NICHT_GESPERRT}
                          AND a.article_number LIKE :nummer ORDER BY a.article_number LIMIT :limit)""")
        if len(eingabe) >= 3:
            teile.append(f"""(SELECT a.id, 3, lower(a.name) FROM domain_inventory.articles a
                              WHERE a.tenant_id = :tenant AND coalesce(a.is_active, TRUE) AND a.deleted_at IS NULL AND {NICHT_GESPERRT}
                              AND a.name ILIKE :namensteil LIMIT :limit)""")
    sql = (  # nosec B608 - feste Teilabfragen, partner_spalte aus fester Auswahl, Werte gebunden
        "WITH treffer AS (" + " UNION ALL ".join(teile) + "), "
        "beste AS (SELECT DISTINCT ON (id) id, rang, ordnung FROM treffer ORDER BY id, rang) "
        "SELECT a.article_number, a.name, a.suchbegriff, a.unit, b.rang = 0 AS kundenartikel FROM beste b "
        "JOIN domain_inventory.articles a ON a.id = b.id ORDER BY b.rang, b.ordnung NULLS LAST LIMIT :limit"
    )
    zeilen = db.execute(text(sql), {"tenant": tenant_id, "limit": limit, "muster": muster, "eingabe": eingabe,
                                    "partner": partner or "", "nummer": f"{eingabe}%",
                                    "namensteil": f"%{eingabe}%"}).mappings()
    return [{"value": z["article_number"], "suchbegriff": z["suchbegriff"], "nummer": z["article_number"],
             "name": z["name"], "einheit": z["unit"], "kundenartikel": bool(z["kundenartikel"]),
             "label": " · ".join(dict.fromkeys(str(t) for t in (z["suchbegriff"], z["article_number"], z["name"]) if t))
             + (" · bereits belegt" if z["kundenartikel"] else "")}
            for z in zeilen]


def _letzter_preis(db: Session, tenant_id: str, partner_spalte: str, partner_id: str, artikel_nr: str,
                   arten: tuple[str, ...]) -> Optional[dict[str, Any]]:
    if not arten or not partner_id:
        return None
    zeile = db.execute(text(  # nosec B608 - partner_spalte aus fester Auswahl (customer_id/supplier_id)
        f"""SELECT i.unit_price, i.discount_percent, i.price_unit_quantity, i.unit, h.doc_type, h.doc_number,
                   h.document_date, h.currency
            FROM domain_docflow.document_headers h
            JOIN domain_docflow.document_items i ON i.header_id = h.id AND i.tenant_id = h.tenant_id
            WHERE h.tenant_id = :tenant AND h.{partner_spalte} = :partner AND h.doc_type = ANY(:arten)
              AND h.deleted_at IS NULL AND h.status <> ALL(:ungueltig) AND i.article_number = :artikel
              AND coalesce(i.unit_price, 0) > 0
            ORDER BY h.document_date DESC NULLS LAST, h.created_at DESC LIMIT 1"""),
        {"tenant": tenant_id, "partner": partner_id, "arten": list(arten), "ungueltig": list(_NICHT_GUELTIG),
         "artikel": artikel_nr}).mappings().first()
    if not zeile:
        return None
    return {"preis": float(zeile["unit_price"]), "rabatt_prozent": float(zeile["discount_percent"] or 0),
            "preisbezug": float(zeile["price_unit_quantity"] or 1), "einheit": zeile["unit"],
            "belegart": zeile["doc_type"], "beleg_nr": zeile["doc_number"], "waehrung": zeile["currency"] or "EUR",
            "datum": zeile["document_date"].isoformat() if zeile["document_date"] else None}


def vorbelegung(db: Session, tenant_id: str, belegart: str, artikel_nr: str,
                partner_id: Optional[str]) -> Optional[dict[str, Any]]:
    """Vorschlaege fuer eine Belegposition; ``None``, wenn es den Artikel im Mandanten nicht gibt."""
    from app.services.inventory_lot_trace_service import list_lots_fefo

    variante = BELEGARTEN[belegart]
    artikel = db.execute(text(
        """SELECT id, article_number, name, unit, sales_price, purchase_price, steuerschluessel_verkauf,
                  steuerschluessel_einkauf, coalesce(chargenpflicht, FALSE)
                  AS chargenpflicht, lagerorte
           FROM domain_inventory.articles
           WHERE tenant_id = :tenant AND article_number = :nr AND deleted_at IS NULL"""),
        {"tenant": tenant_id, "nr": artikel_nr}).mappings().first()
    if not artikel:
        return None
    sperre = aktive_sperre(db, tenant_id, str(artikel["id"]))
    if sperre:
        # Die Auswahl bietet gesperrte Artikel nicht an; wer die Nummer direkt eingibt, erfaehrt hier den Grund.
        bis = f" bis {sperre['gesperrt_bis']:%d.%m.%Y}" if sperre.get("gesperrt_bis") else ""
        raise ValidationFailedError(f"Artikel {artikel_nr} ist gesperrt ({sperre['sperrgrund']}{bis}).")
    einkauf = variante.richtung == "einkauf"
    chargen: list[dict[str, Any]] = []
    if artikel["chargenpflicht"]:
        for lot in list_lots_fefo(db, tenant_id, article_id=str(artikel["id"])):
            if float(lot.get("current_qty") or 0) <= 0 or lot.get("sperrgrund"):
                continue
            chargen.append({"charge": lot["lot_number"], "mhd": lot["mhd"].isoformat() if lot.get("mhd") else None,
                            "menge": float(lot["current_qty"]), "einheit": lot.get("unit"),
                            "lager_id": str(lot["warehouse_id"]) if lot.get("warehouse_id") else None})
            if len(chargen) == 5:
                break
    lagerplatz = _lagerplatz(db, tenant_id, chargen[0]["lager_id"] if chargen else None, artikel["lagerorte"])
    partner_spalte = "supplier_id" if einkauf else "customer_id"
    richtung = "einkauf" if einkauf else "verkauf"
    return {
        "artikel_id": str(artikel["id"]),
        "article_number": artikel["article_number"],
        "description": artikel["name"],
        "unit": artikel["unit"],
        "tax_code": (artikel["steuerschluessel_einkauf"] if einkauf else artikel["steuerschluessel_verkauf"]) or None,
        "stammpreis": float((artikel["purchase_price"] if einkauf else artikel["sales_price"]) or 0),
        "chargenpflicht": bool(artikel["chargenpflicht"]),
        "chargen": chargen,
        "charge": chargen[0]["charge"] if chargen else None,
        "lagerplatz": lagerplatz,
        "letzter_preis_erhalten": _letzter_preis(db, tenant_id, partner_spalte, partner_id or "", artikel_nr,
                                                 _ERHALTEN[richtung]),
        "letzter_preis_angeboten": _letzter_preis(db, tenant_id, partner_spalte, partner_id or "", artikel_nr,
                                                  _ANGEBOTEN[richtung]),
        "mit_preisen": bool(variante.mit_preisen),
    }


def _lagerplatz(db: Session, tenant_id: str, lager_id: Optional[str], lagerorte: Any) -> Optional[str]:
    """Lager der vorgeschlagenen Charge, sonst das erste Stammlager des Artikels (Lagercode)."""
    if lager_id:
        zeile = db.execute(text("SELECT warehouse_code, name FROM domain_inventory.warehouses "
                                "WHERE tenant_id = :tenant AND id::text = :id"),
                           {"tenant": tenant_id, "id": lager_id}).mappings().first()
        if zeile:
            return zeile["warehouse_code"] or None  # Lagercode = Wert der Positionsauswahl "Lager"
    if isinstance(lagerorte, list) and lagerorte:
        return str(lagerorte[0])
    return None
