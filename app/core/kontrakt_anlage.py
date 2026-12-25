"""Kontrakt anlegen in der nativen Kontraktmaske (KS-01): Anlagevertrag und Auswahlwege.

Die Maske ``agrar/kontrakte`` legt ueber ``POST /api/v1/kontrakte`` an (Nummernkreis je Art, Rolle
KONTRAKT_BEARBEITEN/ADMIN, Auditspur). Partner und Artikel kommen aus mandantengebundenen Auswahlwegen
(``/api/v1/kontrakte/auswahl/...``), die die Kennungen liefern, die der Anlageweg erwartet: ``party_id`` ist die
``partner_id`` des Geschaeftspartners, ``article_id`` die ``id`` des Artikels.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.suchbegriff import suchmuster

#: Mengen im Landhandel in dt (Doppelzentner), t und kg als Ausnahme.
EINHEITEN = (("dt", "dt (100 kg)"), ("t", "t"), ("kg", "kg"))
PREISEINHEITEN = (("EUR/dt", "EUR je dt"), ("EUR/t", "EUR je t"), ("EUR/kg", "EUR je kg"))


def _optionen(paare: tuple[tuple[str, str], ...]) -> list[dict[str, str]]:
    return [{"value": wert, "label": text_} for wert, text_ in paare]


KONTRAKT_ANLAGE: dict[str, Any] = {
    "endpoint": "/api/v1/kontrakte",
    "permission": "kontrakt.create",
    "detailRoute": "/kontrakte/{entity_id}",
    "cancelRoute": "/kontrakte",
    "responseIdKey": "contract_id",
    "dataSources": [
        {"key": "partner", "endpoint": "/api/v1/kontrakte/auswahl/partner",
         "createRoute": "/crm/kunden/neu", "createLabel": "Partner anlegen"},
    ],
    "defaults": {"contract_type": "EINKAUF", "quantity_type": "GESAMTKONTRAKT", "unit": "dt", "status": "OFFEN"},
    "fields": [
        {"key": "contract_type", "label": "Kontraktart", "type": "select", "required": True,
         "options": _optionen((("EINKAUF", "Einkauf"), ("ZUKAUF", "Zukauf"), ("VERKAUF", "Verkauf")))},
        {"key": "party_id", "label": "Partner", "type": "lookup", "dataSourceKey": "partner", "required": True,
         "helpText": "Suchbegriff, Nummer, Name oder Ort"},
        {"key": "contract_date", "label": "Kontraktdatum", "type": "date"},
        {"key": "valid_from", "label": "Gueltig ab", "type": "date"},
        {"key": "valid_to", "label": "Gueltig bis", "type": "date"},
        {"key": "quantity_type", "label": "Mengenart", "type": "select", "required": True,
         "options": _optionen((("GESAMTKONTRAKT", "Gesamtkontrakt"), ("EINZELMENGEN", "Einzelmengen")))},
        {"key": "total_quantity", "label": "Gesamtmenge", "type": "number"},
        {"key": "unit", "label": "Einheit", "type": "select", "required": True, "options": _optionen(EINHEITEN)},
        {"key": "allow_overdelivery", "label": "Ueberlieferung erlaubt", "type": "boolean"},
        {"key": "pricing_model", "label": "Preisbildung", "type": "select",
         "options": _optionen((("FIX", "Festpreis"), ("BASIS", "Basis + Praemie"), ("MINDEST", "Mindestpreis")))},
        {"key": "min_price", "label": "Mindestpreis", "type": "currency"},
        {"key": "premium_value", "label": "Praemie", "type": "currency"},
        {"key": "basis_reference", "label": "Basisbezug (z. B. MATIF)", "type": "text"},
        {"key": "pricing_window_from", "label": "Fixierung ab", "type": "date"},
        {"key": "pricing_window_to", "label": "Fixierung bis", "type": "date"},
        {"key": "payment_terms", "label": "Zahlungsbedingung", "type": "text"},
        {"key": "notes", "label": "Notizen", "type": "textarea"},
        {
            "key": "lines", "label": "Positionen", "type": "table",
            "tableEditing": {"allowAdd": True, "allowDelete": True, "maxRows": 50},
            "rowFields": [
                {"key": "position_no", "label": "Pos.", "type": "number", "required": True},
                {"key": "article_id", "label": "Artikel", "type": "lookup", "required": True, "minSearchChars": 2,
                 "lookupEndpoint": "/api/v1/kontrakte/auswahl/artikel"},
                {"key": "description1", "label": "Bezeichnung", "type": "text"},
                {"key": "qty_contract", "label": "Menge", "type": "number", "required": True},
                {"key": "unit_price", "label": "Preis", "type": "currency"},
                {"key": "price_unit", "label": "Preiseinheit", "type": "select", "options": _optionen(PREISEINHEITEN)},
                {"key": "is_bio", "label": "Bio", "type": "boolean"},
            ],
        },
    ],
    "layout": {
        "fields": ["contract_type", "party_id", "contract_date", "valid_from", "valid_to"],
        "tabs": [
            {"key": "menge", "label": "Menge", "fields": ["quantity_type", "total_quantity", "unit", "allow_overdelivery"]},
            {"key": "positionen", "label": "Positionen", "fields": ["lines"]},
            {"key": "preis", "label": "Preisbildung", "fields": ["pricing_model", "min_price", "premium_value",
                                                                 "basis_reference", "pricing_window_from",
                                                                 "pricing_window_to", "payment_terms"]},
            {"key": "notizen", "label": "Notizen", "fields": ["notes"], "collapsed": True},
        ],
    },
}


def partner_auswahl(db: Session, tenant_id: str, eingabe: str, limit: int) -> list[dict[str, str]]:
    """Kunden und Lieferanten des Mandanten nach Suchbegriff, Nummer, Name oder Ort; Wert = ``partner_id``."""
    eingabe = (eingabe or "").strip()
    muster = suchmuster(eingabe)
    zeilen = db.execute(
        text(
            """
            SELECT bp.partner_id::text AS value, bp.partner_number, bp.name_1, bp.city, bp.is_customer, bp.is_supplier
            FROM domain_crm.business_partners bp
            WHERE bp.tenant_id = :tid AND (bp.is_customer OR bp.is_supplier)
              AND COALESCE(bp.status, 'active') <> 'inactive'
              AND (:leer OR bp.suchschluessel LIKE :muster OR bp.partner_number ILIKE :praefix
                   OR bp.name_1 ILIKE :teil OR bp.city ILIKE :praefix)
            ORDER BY bp.suchschluessel NULLS LAST, bp.name_1
            LIMIT :limit
            """
        ),
        {"tid": tenant_id, "leer": not eingabe, "muster": muster or "", "praefix": f"{eingabe}%",
         "teil": f"%{eingabe}%", "limit": limit},
    ).mappings().all()
    treffer = []
    for z in zeilen:
        rollen = "/".join(r for r, ja in (("Kunde", z["is_customer"]), ("Lieferant", z["is_supplier"])) if ja)
        ort = f", {z['city']}" if z["city"] else ""
        treffer.append({"value": z["value"], "label": f"{z['partner_number'] or '—'} · {z['name_1']}{ort} ({rollen})"})
    return treffer


def artikel_auswahl(db: Session, tenant_id: str, eingabe: str, limit: int) -> list[dict[str, str]]:
    """Aktive Artikel des Mandanten nach Nummer, Suchbegriff oder Name; Wert = Artikel-``id``."""
    eingabe = (eingabe or "").strip()
    zeilen = db.execute(
        text(
            """
            SELECT a.id::text AS value, a.article_number, a.name
            FROM domain_inventory.articles a
            WHERE a.tenant_id = :tid AND a.deleted_at IS NULL AND COALESCE(a.is_active, TRUE)
              AND (:leer OR a.article_number ILIKE :praefix OR a.suchbegriff ILIKE :praefix OR a.name ILIKE :teil)
            ORDER BY a.article_number
            LIMIT :limit
            """
        ),
        {"tid": tenant_id, "leer": not eingabe, "praefix": f"{eingabe}%", "teil": f"%{eingabe}%", "limit": limit},
    ).mappings().all()
    return [{"value": z["value"], "label": f"{z['article_number']} · {z['name']}"} for z in zeilen]
