"""Lieferantenpreislisten in die Einkaufskonditionen (ADR Punkte 22, 28, 30; Schritt K3c).

Eine Preisdatei (Dateiquelle mit Eintragstyp ``preis``) gehoert einem Lieferanten (``partner_id``). Je Eintrag sucht
die Vorschau die Einkaufskondition des Artikels bei diesem Lieferanten (``domain_inventory.article_suppliers``):

1. ueber die Lieferanten-Artikelnummer (``supplier_article_number`` = Nummer der Quelle),
2. sonst ueber die GTIN des Artikels (``artikel_kennungen``) - dann ist es eine neue Kondition, wenn der Artikel bei
   diesem Lieferanten noch keine hat.

Aktionen: ``aendern`` (Preis weicht ab), ``neu`` (Kondition wird angelegt), ``gleich``, ``hinweis`` (kein Artikel,
Fremdwaehrung, Staffelpreis, Preis erst kuenftig gueltig, doppelte Zuordnung). Uebernommen wird nur mit der
bestaetigten Zahl der Aenderungen; der alte Preis steht im Aenderungsprotokoll des Artikels, die Kondition traegt die
Herkunft (Quelle, Stand, Eintrag, Bearbeiter). Ein Preis mit kuenftigem Gueltigkeitsbeginn wird erst ab diesem Tag
uebernommen - sonst stimmte der heutige Einkaufspreis nicht.
"""
from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ValidationFailedError
from app.services.artikel_protokoll import protokollieren
from app.services.katalog import dateiquellen, register

AENDERND = ("aendern", "neu")

_SQL_PREISQUELLEN = (
    "SELECT d.id, d.bezeichnung, d.partner_id, d.quelle, p.name_1 AS lieferant FROM domain_shared.katalog_dateiquellen d "
    "JOIN domain_crm.business_partners p ON p.partner_id = d.partner_id AND p.tenant_id = d.tenant_id "
    "WHERE d.tenant_id = :t AND d.eintragstyp = 'preis' AND d.aktiv "
    "AND (CAST(:d AS text) IS NULL OR d.id = :d) ORDER BY d.bezeichnung, d.id")
_SQL_EINTRAEGE = (
    "SELECT e.id, e.externe_id, e.bezeichnung, e.daten, e.synthetisch, l.quelle_stand "
    "FROM domain_shared.katalog_eintraege e LEFT JOIN domain_shared.katalog_importlaeufe l "
    "ON l.id = e.letzter_lauf_id AND l.tenant_id = e.tenant_id WHERE e.tenant_id = :t AND e.dateiquelle_id = :d "
    "AND e.eintragstyp = 'preis' AND e.status <> 'entfallen' ORDER BY e.externe_id, e.id")
_KONDITION = ("s.id AS kondition_id, s.article_id, a.article_number, a.name, s.purchase_price, s.preis_einheit, "
              "s.supplier_article_number")
_SQL_NACH_NUMMER = (
    "SELECT " + _KONDITION + " FROM domain_inventory.article_suppliers s JOIN domain_inventory.articles a "
    "ON a.id = s.article_id AND a.tenant_id = s.tenant_id WHERE s.tenant_id = :t AND s.partner_id = :p "
    "AND s.supplier_article_number = :nr ORDER BY s.created_at, s.id LIMIT 1")
_SQL_NACH_GTIN = (
    "SELECT a.id AS article_id, a.article_number, a.name FROM domain_inventory.artikel_kennungen k "
    "JOIN domain_inventory.articles a ON a.id = k.artikel_id AND a.tenant_id = k.tenant_id "
    "WHERE k.tenant_id = :t AND k.typ = 'gtin' AND k.code = :c "
    "AND (k.gueltig_bis IS NULL OR k.gueltig_bis >= CURRENT_DATE) LIMIT 1")
_SQL_KONDITION_ARTIKEL = (
    "SELECT " + _KONDITION + " FROM domain_inventory.article_suppliers s JOIN domain_inventory.articles a "
    "ON a.id = s.article_id AND a.tenant_id = s.tenant_id WHERE s.tenant_id = :t AND s.partner_id = :p "
    "AND s.article_id = :a ORDER BY s.created_at, s.id LIMIT 1")
_SQL_KONDITION_AENDERN = (
    "UPDATE domain_inventory.article_suppliers SET purchase_price = :preis, price_valid_from = :ab, "
    "preis_einheit = COALESCE(:pe, preis_einheit), supplier_article_number = COALESCE(supplier_article_number, :nr), "
    "preis_quelle = :q, preis_quelle_stand = :st, preis_katalog_eintrag_id = :e, preis_uebernommen_von = :von, "
    "preis_uebernommen_am = now(), updated_at = now() WHERE tenant_id = :t AND id = :id")
_SQL_KONDITION_NEU = (
    "INSERT INTO domain_inventory.article_suppliers (id, tenant_id, article_id, partner_id, supplier_article_number, "
    "purchase_price, price_valid_from, preis_einheit, is_preferred, created_at, preis_quelle, preis_quelle_stand, "
    "preis_katalog_eintrag_id, preis_uebernommen_von, preis_uebernommen_am) VALUES (:id, :t, :a, :p, :nr, :preis, :ab, "
    ":pe, false, now(), :q, :st, :e, :von, now())")


def _zahl(wert: Any) -> Optional[Decimal]:
    if wert in (None, ""):
        return None
    try:
        zahl = Decimal(str(wert).replace(",", "."))
    except InvalidOperation:
        return None
    return zahl if zahl.is_finite() else None


def _text(zahl: Optional[Decimal]) -> Optional[str]:
    """Preis fuers Protokoll ohne Spaltenstellen: 20.0000 -> 20, 21.50 -> 21.5."""
    return None if zahl is None else format(zahl.normalize(), "f")


def _preiseinheit(wert: Any) -> Optional[Decimal]:
    """Preiseinheit als Menge (``100`` oder ``100 kg`` -> 100); eine reine Einheit (``kg``) bleibt unberuecksichtigt."""
    treffer = re.match(r"\s*([0-9]+(?:[.,][0-9]+)?)", str(wert or ""))
    return _zahl(treffer.group(1)) if treffer else None


def _tag(wert: Any) -> Optional[date]:
    if not wert:
        return None
    try:
        return date.fromisoformat(str(wert)[:10])
    except ValueError:
        return None


def _kondition(db: Session, tenant_id: str, partner_id: str, e: dict[str, Any]) -> tuple[Optional[dict], bool]:
    """(Kondition oder Artikel, ist neu)."""
    k = db.execute(text(_SQL_NACH_NUMMER), {"t": tenant_id, "p": partner_id, "nr": e["externe_id"]}).mappings().first()
    if k is not None:
        return dict(k), False
    gtin = (e["daten"] or {}).get("gtin")
    if not gtin:
        return None, False
    art = db.execute(text(_SQL_NACH_GTIN), {"t": tenant_id, "c": gtin}).mappings().first()
    if art is None:
        return None, False
    k = db.execute(text(_SQL_KONDITION_ARTIKEL), {"t": tenant_id, "p": partner_id, "a": art["article_id"]}
                   ).mappings().first()
    if k is not None:
        return dict(k), False
    return {"kondition_id": None, "article_id": art["article_id"], "article_number": art["article_number"],
            "name": art["name"], "purchase_price": None, "preis_einheit": None, "supplier_article_number": None}, True


def _zeile(db: Session, tenant_id: str, quelle: dict[str, Any], e: dict[str, Any], heute: date,
           belegt: set[str]) -> dict[str, Any]:
    daten = e["daten"] or {}
    neu_preis, ab = _zahl(daten.get("preis")), _tag(daten.get("gueltig_ab"))
    k, ist_neu = _kondition(db, tenant_id, quelle["partner_id"], e)
    alt = _zahl(k["purchase_price"]) if k else None
    pe_neu = _preiseinheit(daten.get("preiseinheit"))
    zeile = {
        "id": e["id"], "dateiquelle_id": quelle["id"], "dateiquelle": quelle["bezeichnung"],
        "partner_id": quelle["partner_id"], "lieferant": quelle["lieferant"], "externe_id": e["externe_id"],
        "bezeichnung": e["bezeichnung"], "artikel_id": k["article_id"] if k else None,
        "artikelnummer": k["article_number"] if k else None, "artikel": k["name"] if k else None,
        "ek_alt": alt, "ek_neu": neu_preis, "preiseinheit": pe_neu, "gueltig_ab": ab,
        "aenderung_prozent": (round(float((neu_preis - alt) / alt * 100), 1) if alt and neu_preis is not None
                              else None),
        "synthetisch": e["synthetisch"], "quelle_stand": e["quelle_stand"],
        "_kondition": k, "_neu": ist_neu, "_quelle": quelle["quelle"], "_eintrag": e,
    }
    waehrung = (daten.get("waehrung") or "EUR").strip().upper()
    staffel = _zahl(daten.get("staffel_ab"))
    if k is None:
        grund = "Kein Artikel mit dieser Lieferantennummer oder GTIN"
    elif neu_preis is None or neu_preis < 0:
        grund = "Kein gueltiger Preis"
    elif waehrung != "EUR":
        grund = f"Fremdwaehrung {waehrung}: Umrechnung nicht im Katalog"
    elif staffel is not None and staffel > 1:
        grund = f"Staffelpreis ab {staffel}: nicht Teil der Einkaufskondition"
    elif ab is not None and ab > heute:
        grund = f"Gilt erst ab {ab:%d.%m.%Y}"
    elif k["article_id"] in belegt:
        grund = "Artikel ist in dieser Liste schon einem anderen Eintrag zugeordnet"
    else:
        belegt.add(k["article_id"])
        if alt == neu_preis and (pe_neu is None or _zahl(k["preis_einheit"]) == pe_neu):
            return {**zeile, "aktion": "gleich", "grund": None}
        return {**zeile, "aktion": "neu" if ist_neu else "aendern", "grund": None}
    return {**zeile, "aktion": "hinweis", "grund": grund}


def _vorschau(db: Session, tenant_id: str, dateiquelle_id: Optional[str], heute: date) -> list[dict[str, Any]]:
    zeilen = []
    for quelle in db.execute(text(_SQL_PREISQUELLEN), {"t": tenant_id, "d": dateiquelle_id}).mappings():
        belegt: set[str] = set()
        for e in db.execute(text(_SQL_EINTRAEGE), {"t": tenant_id, "d": quelle["id"]}).mappings():
            zeilen.append(_zeile(db, tenant_id, dict(quelle), dict(e), heute, belegt))
    return zeilen


def vorschau(db: Session, tenant_id: str, dateiquelle_id: Optional[str] = None,
             heute: Optional[date] = None) -> list[dict[str, Any]]:
    """Preisvorschau je Eintrag der Preisdateien (schreibt nichts)."""
    return [{k: v for k, v in z.items() if not k.startswith("_")}
            for z in _vorschau(db, tenant_id, dateiquelle_id, heute or business_today())]


def anzahl_aenderungen(db: Session, tenant_id: str, dateiquelle_id: str, heute: Optional[date] = None) -> int:
    return sum(1 for z in _vorschau(db, tenant_id, dateiquelle_id, heute or business_today())
               if z["aktion"] in AENDERND)


def uebernehmen(db: Session, tenant_id: str, dateiquelle_id: str, akteur: str, *, erwartet: int,
                heute: Optional[date] = None) -> dict[str, Any]:
    """Schreibt die Preise der Vorschau in die Einkaufskonditionen; ``erwartet`` ist die bestaetigte Zahl der
    Aenderungen (aendern + neu)."""
    d = dateiquellen.eine(db, tenant_id, dateiquelle_id)
    if d["eintragstyp"] != "preis" or not d["partner_id"]:
        raise ValidationFailedError("Nur Preisdateien mit Lieferant uebernehmen Preise in die Einkaufskonditionen.")
    if not d["aktiv"]:
        raise ValidationFailedError("Die Dateiquelle ist stillgelegt.")
    zeilen = [z for z in _vorschau(db, tenant_id, dateiquelle_id, heute or business_today())
              if z["aktion"] in AENDERND]
    if len(zeilen) != erwartet:
        raise ValidationFailedError(f"Die Vorschau hat sich geaendert ({len(zeilen)} statt {erwartet} Preise); "
                                    "bitte erneut pruefen.")
    if any(not z["synthetisch"] for z in zeilen) and not register.ist_freigeschaltet(db, tenant_id, d["quelle"]):
        raise ValidationFailedError(f"Die Quelle {d['quelle']} ist fuer diesen Mandanten nicht freigeschaltet.")
    for z in zeilen:
        k, e = z["_kondition"], z["_eintrag"]
        werte = {"t": tenant_id, "preis": z["ek_neu"], "ab": z["gueltig_ab"] or (heute or business_today()),
                 "pe": z["preiseinheit"], "nr": e["externe_id"], "q": z["_quelle"], "st": e["quelle_stand"],
                 "e": e["id"], "von": akteur}
        if z["_neu"]:
            db.execute(text(_SQL_KONDITION_NEU), {**werte, "id": str(uuid.uuid4()), "a": z["artikel_id"],
                                                  "p": z["partner_id"]})
        else:
            db.execute(text(_SQL_KONDITION_AENDERN), {**werte, "id": k["kondition_id"]})
        protokollieren(db, tenant_id, "artikel", z["artikel_id"], f"einkaufspreis.{z['partner_id']}",
                       _text(z["ek_alt"]), _text(z["ek_neu"]), akteur,
                       quelle="katalog", grund=f"Preisliste {d['bezeichnung']} ({e['externe_id']})")
    return {"dateiquelle_id": dateiquelle_id, "anzahl_geaendert": sum(1 for z in zeilen if z["aktion"] == "aendern"),
            "anzahl_neu": sum(1 for z in zeilen if z["aktion"] == "neu")}


__all__ = ["AENDERND", "anzahl_aenderungen", "uebernehmen", "vorschau"]
