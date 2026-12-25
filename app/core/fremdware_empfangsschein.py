"""Empfangsschein der Fremdeinlagerung (M4 LG-06, 25.12.2026): Pruefung vor dem Anlegen.

Bis hierhin nahm ``POST /einkauf/fremdwaren-einlagerung`` jede Eigentuemer-, Lager- und Artikelkennung ungeprueft an,
eine Nummer konnte doppelt vergeben werden, und die Menge durfte null oder negativ sein. Die Pruefung laeuft im eigenen
Mandanten:

* Lager ueber ID oder Lagerkennung, Pflicht - eine Einlagerung ohne Lager ist nicht nachweisbar.
* Eigentuemer ueber CRM-ID oder Kundennummer; ohne Treffer nur mit ausdruecklichem Namen (Fremdpartner ohne Stamm).
* Artikel optional ueber ID oder Artikelnummer; ein genannter, aber unbekannter Artikel ist ein Fehler.
* Empfangsschein-Nr. je Mandant eindeutig (409); ohne Nummer vergibt der Server ``ES-<Datum>-<laufend>``.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today


def _eine(db: Session, sql: str, werte: dict[str, Any]) -> Any:
    return db.execute(text(sql), werte).mappings().first()


def naechste_nummer(db: Session, tenant_id: str, datum: date) -> str:
    praefix = f"ES-{datum:%Y%m%d}-"
    anzahl = db.execute(text(
        "SELECT count(*) FROM domain_einkauf.fremdwaren_einlagerung WHERE tenant_id = :t AND einlagerungs_nr LIKE :p"),
        {"t": tenant_id, "p": praefix + "%"}).scalar() or 0
    return f"{praefix}{anzahl + 1:03d}"


def pruefe_empfangsschein(db: Session, tenant_id: str, daten: dict[str, Any]) -> dict[str, Any]:
    """Geprueft und aufgeloest: Lager-, Eigentuemer- und Artikel-ID, Namen und Nummer. Wirft 409/422."""
    ergebnis = dict(daten)
    ergebnis["einlagerungsdatum"] = daten.get("einlagerungsdatum") or business_today()

    lager_ref = str(daten.get("warehouse_id") or "").strip()
    if not lager_ref:
        raise HTTPException(422, "Lager fehlt")
    lager = _eine(db, "SELECT id::text AS id FROM domain_inventory.warehouses WHERE tenant_id::text = :t "
                      "AND (id::text = :r OR warehouse_code = :r) ORDER BY (id::text = :r) DESC LIMIT 1",
                  {"t": tenant_id, "r": lager_ref})
    if lager is None:
        raise HTTPException(422, f"Lager {lager_ref} ist in diesem Mandanten nicht bekannt")
    ergebnis["warehouse_id"] = lager["id"]

    eigentuemer_ref = str(daten.get("eigentuemer_id") or "").strip()
    kunde = _eine(db, "SELECT id::text AS id, company_name FROM domain_crm.customers WHERE tenant_id::text = :t "
                      "AND (id::text = :r OR customer_number = :r) ORDER BY (id::text = :r) DESC LIMIT 1",
                  {"t": tenant_id, "r": eigentuemer_ref})
    if kunde is not None:
        ergebnis["eigentuemer_id"] = kunde["id"]
        ergebnis["eigentuemer_name"] = daten.get("eigentuemer_name") or kunde["company_name"]
    elif not str(daten.get("eigentuemer_name") or "").strip():
        raise HTTPException(422, f"Eigentuemer {eigentuemer_ref} ist nicht im Kundenstamm; dann den Namen angeben")

    artikel_ref = str(daten.get("article_id") or daten.get("artikel_nr") or "").strip()
    if artikel_ref:
        artikel = _eine(db, "SELECT id::text AS id, article_number, name, unit FROM domain_inventory.articles "
                            "WHERE tenant_id::text = :t AND (id::text = :r OR article_number = :r) "
                            "ORDER BY (id::text = :r) DESC LIMIT 1", {"t": tenant_id, "r": artikel_ref})
        if artikel is None:
            raise HTTPException(422, f"Artikel {artikel_ref} ist in diesem Mandanten nicht bekannt")
        ergebnis["article_id"] = artikel["id"]
        ergebnis["artikel_nr"] = artikel["article_number"]
        ergebnis["artikel_bezeichnung"] = daten.get("artikel_bezeichnung") or artikel["name"]
        ergebnis["einheit"] = daten.get("einheit") or artikel["unit"]

    nummer = str(daten.get("einlagerungs_nr") or "").strip()
    if not nummer:
        nummer = naechste_nummer(db, tenant_id, ergebnis["einlagerungsdatum"])
    elif _eine(db, "SELECT 1 AS x FROM domain_einkauf.fremdwaren_einlagerung WHERE tenant_id = :t "
                   "AND einlagerungs_nr = :n", {"t": tenant_id, "n": nummer}):
        raise HTTPException(409, f"Empfangsschein {nummer} gibt es in diesem Mandanten schon")
    ergebnis["einlagerungs_nr"] = nummer
    return ergebnis
