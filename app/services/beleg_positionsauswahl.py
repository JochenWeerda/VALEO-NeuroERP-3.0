"""Felder der Belegposition als Auswahl (Nutzervorgabe 03.12.2026).

Charge, Einheit, Steuerschluessel, Kontrakt und Lagerplatz einer Position waren Freitext. Jetzt schlaegt die Zeile vor,
was zum Artikel bzw. zum Partner des Belegs gehoert:

- Charge: Chargen des Artikels mit Bestand, nicht gesperrt, FEFO (fruehestes MHD zuerst).
- Einheit: die Einheit des Artikels zuerst, dann die aktiven Mengeneinheiten des Mandanten.
- Steuerschluessel: aktive Steuerschluessel des Mandanten (Satz kommt beim Speichern vom Server).
- Kontrakt: offene Kontrakte des Geschaeftspartners.
- Lagerplatz: aktive Lager; beim Speichern geprueft (``lagerplatz_pruefen``) und an der Position gespeichert.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

FELDER = ("charge", "einheit", "steuerschluessel", "kontrakt", "lagerplatz")


def _muster(eingabe: str) -> dict[str, str]:
    m = eingabe.strip()
    return {"m": m, "praefix": f"{m}%", "teil": f"%{m}%"}


def _chargen(db: Session, tenant_id: str, artikel: Optional[str], eingabe: str, limit: int) -> list[dict[str, Any]]:
    if not artikel:
        return []
    from app.services.inventory_lot_trace_service import list_lots_fefo

    artikel_id = db.execute(text("SELECT id::text FROM domain_inventory.articles WHERE tenant_id = :t "
                                 "AND article_number = :nr AND deleted_at IS NULL"), {"t": tenant_id, "nr": artikel}).scalar()
    if not artikel_id:
        return []
    ergebnis = []
    for lot in list_lots_fefo(db, tenant_id, article_id=artikel_id):
        if float(lot.get("current_qty") or 0) <= 0 or lot.get("sperrgrund"):
            continue
        if eingabe.strip() and eingabe.strip().lower() not in str(lot["lot_number"]).lower():
            continue
        mhd = f"MHD {lot['mhd']:%d.%m.%Y}" if lot.get("mhd") else None
        bestand = f"{float(lot['current_qty']):g} {lot.get('unit') or ''}".strip()
        ergebnis.append({"value": lot["lot_number"], "label": " · ".join(t for t in (lot["lot_number"], mhd, bestand) if t)})
        if len(ergebnis) >= limit:
            break
    return ergebnis


def _einheiten(db: Session, tenant_id: str, artikel: Optional[str], eingabe: str, limit: int) -> list[dict[str, Any]]:
    zeilen = db.execute(text(
        """SELECT e.einheit_kuerzel AS wert, e.bezeichnung AS name
           FROM domain_shared.artikel_mengeneinheiten e
           WHERE e.tenant_id = :t AND coalesce(e.aktiv, TRUE)
             AND (:m = '' OR e.einheit_kuerzel ILIKE :praefix OR e.bezeichnung ILIKE :teil)
           ORDER BY e.einheit_kuerzel = (SELECT a.unit FROM domain_inventory.articles a WHERE a.tenant_id = :t
                                         AND a.article_number = :artikel AND a.deleted_at IS NULL) DESC NULLS LAST,
                    e.einheit_kuerzel
           LIMIT :limit"""),
        {"t": tenant_id, "artikel": artikel or "", "limit": limit, **_muster(eingabe)}).mappings().all()
    return [{"value": z["wert"], "label": " · ".join(t for t in (z["wert"], z["name"]) if t)} for z in zeilen]


def _steuerschluessel(db: Session, tenant_id: str, eingabe: str, limit: int) -> list[dict[str, Any]]:
    zeilen = db.execute(text(
        """SELECT code, bezeichnung, steuersatz FROM domain_erp.tax_keys
           WHERE tenant_id = :t AND coalesce(active, TRUE) AND (gueltig_bis IS NULL OR gueltig_bis >= current_date)
             AND (:m = '' OR code ILIKE :praefix OR bezeichnung ILIKE :teil)
           ORDER BY code LIMIT :limit"""),
        {"t": tenant_id, "limit": limit, **_muster(eingabe)}).mappings().all()
    return [{"value": z["code"], "label": " · ".join(t for t in (
        z["code"], z["bezeichnung"], f"{float(z['steuersatz']):g} %" if z["steuersatz"] is not None else None) if t)}
        for z in zeilen]


def _kontrakte(db: Session, tenant_id: str, belegart: str, partner: Optional[str], eingabe: str,
               limit: int) -> list[dict[str, Any]]:
    from app.services.beleg_abladestellen import geschaeftspartner

    bp = geschaeftspartner(db, tenant_id, belegart, partner)
    if not bp:
        return []
    zeilen = db.execute(text(
        """SELECT contract_no, contract_type, total_quantity, unit, valid_to FROM domain_ops.kon_contract
           WHERE tenant_id = :t AND party_id::text = :bp AND status = 'OFFEN'
             AND (:m = '' OR contract_no ILIKE :praefix)
           ORDER BY valid_to NULLS LAST, contract_no LIMIT :limit"""),
        {"t": tenant_id, "bp": bp, "limit": limit, **_muster(eingabe)}).mappings().all()
    return [{"value": z["contract_no"], "label": " · ".join(t for t in (
        z["contract_no"], z["contract_type"],
        f"{float(z['total_quantity']):g} {z['unit'] or ''}".strip() if z["total_quantity"] is not None else None,
        f"bis {z['valid_to']:%d.%m.%Y}" if z["valid_to"] else None) if t)} for z in zeilen]


def positionsauswahl(db: Session, tenant_id: str, belegart: str, feld: str, eingabe: str = "",
                     artikel: Optional[str] = None, partner: Optional[str] = None,
                     limit: int = 25) -> list[dict[str, Any]]:
    if feld == "charge":
        return _chargen(db, tenant_id, artikel, eingabe, limit)
    if feld == "einheit":
        return _einheiten(db, tenant_id, artikel, eingabe, limit)
    if feld == "steuerschluessel":
        return _steuerschluessel(db, tenant_id, eingabe, limit)
    if feld == "kontrakt":
        return _kontrakte(db, tenant_id, belegart, partner, eingabe, limit)
    if feld == "lagerplatz":
        from app.services.beleg_kopfauswahl import kopfauswahl

        return kopfauswahl(db, tenant_id, "lager", "lager", eingabe, limit)
    return []


def lagerplatz_pruefen(db: Session, tenant_id: str, pos_nr: int, lagerplatz: Optional[str]) -> Optional[str]:
    """Lagerplatz einer Position: ein aktives Lager des Mandanten (Lagercode) oder leer."""
    wert = (lagerplatz or "").strip()
    if not wert:
        return None
    if not db.execute(text("SELECT 1 FROM domain_inventory.warehouses WHERE tenant_id = :t AND warehouse_code = :w "
                           "AND coalesce(is_active, TRUE) AND deleted_at IS NULL"), {"t": tenant_id, "w": wert}).first():
        raise ValidationFailedError(f"Position {pos_nr}: Lager {wert} ist nicht (aktiv) angelegt - bitte aus der "
                                    "Auswahl waehlen.")
    return wert
