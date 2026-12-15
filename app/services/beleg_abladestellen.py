"""Lieferadresse und Abladestelle im Beleg (Nutzervorgabe 02.12.2026).

Die Lieferadresse kann von der Rechnungsadresse abweichen, und ein Kunde hat oft mehrere Abladestellen. Deshalb waehlt
der Beleg eine Anschrift des Geschaeftspartners (``domain_crm.business_partner_addresses``) statt sie frei zu tippen:

- Vorschlag oben ist die zuletzt benutzte Abladestelle dieses Partners - fuer den Artikel, wenn er bekannt ist, sonst
  ueberhaupt -, danach die Standardanschrift, Lieferanschriften vor anderen.
- Beim Speichern prueft der Server, dass die gewaehlte Anschrift zum Partner des Belegs gehoert, und schreibt den
  Adresstext selbst (``lieferung.lieferadresse``) - der Beleg druckt, was gewaehlt wurde.
- Eine neue Abladestelle legt die Anschrift am Geschaeftspartner an (Stammdaten), nicht nur im Beleg.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.belegvertrag import BELEGARTEN
from app.core.exceptions import ValidationFailedError

#: Kunde bzw. Lieferant des Belegs -> Geschaeftspartner.
_PARTNER_SQL = {
    "kunde": "SELECT business_partner_id::text FROM domain_crm.customers WHERE tenant_id = :t AND id::text = :p",
    "lieferant": "SELECT partner_id::text FROM domain_einkauf.lieferanten WHERE tenant_id = :t AND id::text = :p",
}


def geschaeftspartner(db: Session, tenant_id: str, belegart: str, partner: Optional[str]) -> Optional[str]:
    if not partner or belegart not in BELEGARTEN:
        return None
    return db.execute(text(_PARTNER_SQL[BELEGARTEN[belegart].partnerrolle]), {"t": tenant_id, "p": partner}).scalar()


def anschrift_text(zeile: Any) -> str:
    """Mehrzeilige Anschrift wie auf dem Beleg: Name, Strasse Nr., PLZ Ort, Land (nur wenn nicht DE)."""
    def wert(key: str) -> str:
        return str(zeile.get(key) or "").strip()

    land = wert("country")
    zeilen = [wert("name_1"), wert("name_2"), " ".join(t for t in (wert("street"), wert("house_number")) if t),
              " ".join(t for t in (wert("postal_code"), wert("city")) if t),
              land if land and land.upper() not in ("DE", "DEUTSCHLAND") else ""]
    return "\n".join(z for z in zeilen if z)


def abladestellen(db: Session, tenant_id: str, belegart: str, partner: Optional[str], eingabe: str = "",
                  artikel: Optional[str] = None, limit: int = 25) -> list[dict[str, Any]]:
    """Anschriften des Partners, zuletzt benutzte zuerst; ``eingabe`` filtert nach Name, Strasse oder Ort."""
    bp = geschaeftspartner(db, tenant_id, belegart, partner)
    if not bp:
        return []
    spalte = "supplier_id" if BELEGARTEN[belegart].partnerrolle == "lieferant" else "customer_id"
    zeilen = db.execute(text(  # nosec B608 - spalte aus fester Auswahl, Werte gebunden
        f"""WITH benutzt AS (
                SELECT h.bausteine #>> '{{lieferung,abladestelle}}' AS id, max(h.document_date) AS zuletzt,
                       bool_or(:artikel IS NOT NULL AND EXISTS (
                           SELECT 1 FROM domain_docflow.document_items i WHERE i.header_id = h.id
                           AND i.tenant_id = h.tenant_id AND i.article_number = :artikel)) AS mit_artikel
                FROM domain_docflow.document_headers h
                WHERE h.tenant_id = :t AND h.{spalte} = :p AND h.deleted_at IS NULL
                  AND h.bausteine #>> '{{lieferung,abladestelle}}' IS NOT NULL
                GROUP BY 1)
            SELECT a.id::text AS id, a.address_type, a.name_1, a.name_2, a.street, a.house_number, a.postal_code,
                   a.city, a.country, a.is_default, b.zuletzt, coalesce(b.mit_artikel, FALSE) AS mit_artikel
            FROM domain_crm.business_partner_addresses a
            LEFT JOIN benutzt b ON b.id = a.id::text
            WHERE a.tenant_id = :t AND a.partner_id::text = :bp
              AND (:muster = '' OR concat_ws(' ', a.name_1, a.name_2, a.street, a.postal_code, a.city) ILIKE :muster)
            ORDER BY coalesce(b.mit_artikel, FALSE) DESC, b.zuletzt DESC NULLS LAST, a.is_default DESC NULLS LAST,
                     (a.address_type = 'shipping') DESC, a.created_at
            LIMIT :limit"""),
        {"t": tenant_id, "p": partner, "bp": bp, "artikel": artikel or None, "limit": limit,
         "muster": f"%{eingabe.strip()}%" if eingabe.strip() else ""}).mappings().all()
    ergebnis = []
    for zeile in zeilen:
        adresse = anschrift_text(zeile)
        hinweis = "zuletzt fuer diesen Artikel" if zeile["mit_artikel"] else (
            f"zuletzt {zeile['zuletzt']:%d.%m.%Y}" if zeile["zuletzt"] else None)
        ergebnis.append({"value": zeile["id"], "text": adresse, "typ": zeile["address_type"],
                         "label": " · ".join(t for t in (adresse.replace("\n", ", "), hinweis) if t)})
    return ergebnis


def abladestelle_aufloesen(db: Session, tenant_id: str, belegart: str, partner: Optional[str],
                           bausteine: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Beim Speichern: gewaehlte Abladestelle pruefen und den Adresstext aus der Anschrift schreiben."""
    lieferung = bausteine.get("lieferung") or {}
    kennung = lieferung.get("abladestelle")
    if not kennung:
        return bausteine
    bp = geschaeftspartner(db, tenant_id, belegart, partner)
    zeile = db.execute(text(
        "SELECT name_1, name_2, street, house_number, postal_code, city, country "
        "FROM domain_crm.business_partner_addresses WHERE tenant_id = :t AND id::text = :id AND partner_id::text = :bp"),
        {"t": tenant_id, "id": str(kennung), "bp": bp or ""}).mappings().first()
    if not zeile:
        raise ValidationFailedError("Die Abladestelle gehoert nicht zum Partner dieses Belegs.")
    return {**bausteine, "lieferung": {**lieferung, "lieferadresse": anschrift_text(zeile)}}


def abladestelle_anlegen(db: Session, tenant_id: str, belegart: str, partner: Optional[str],
                         daten: dict[str, Any]) -> dict[str, Any]:
    """Neue Abladestelle als Lieferanschrift am Geschaeftspartner (Stammdaten); liefert sie wie die Auswahl."""
    from app.services.business_partner_service import BusinessPartnerService

    bp = geschaeftspartner(db, tenant_id, belegart, partner)
    if not bp:
        raise ValidationFailedError("Partner ohne Geschaeftspartner - zuerst den Partner zuordnen.")
    anschrift = BusinessPartnerService(db, tenant_id).create_address(bp, {"address_type": "shipping", **daten})
    adresse = anschrift_text({k: getattr(anschrift, k, None) for k in
                              ("name_1", "name_2", "street", "house_number", "postal_code", "city", "country")})
    return {"id": str(anschrift.id), "value": str(anschrift.id), "text": adresse, "label": adresse.replace("\n", ", ")}
