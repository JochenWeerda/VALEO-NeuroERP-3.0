"""Standardartikel uebernehmen auf dem Pruefstand: Auswahl, Aenderung vor Uebernahme, Wiederholung (10.12.2026).

Eigener Mandant je Lauf, nichts wird festgeschrieben (Rollback).
"""
from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.exceptions import ValidationFailedError
from app.services import standardartikel
from scripts.sichtpruefung_mandant_einrichten import richte_ein

pytestmark = pytest.mark.integration


@pytest.fixture
def mandant():
    db = SessionLocal()
    tenant = str(uuid4())
    try:
        bericht = richte_ein(db, tenant, f"Standardartikel {tenant[:8]}")
        yield db, tenant, bericht
    finally:
        db.rollback()
        db.close()


def _artikel(db, tenant, rolle):
    return db.execute(text(
        "SELECT article_number, name, unit, steuerschluessel_verkauf, mehrwertsteuer_prozent, lagerartikel "
        "FROM domain_inventory.articles WHERE tenant_id = :t AND standardrolle = :r"),
        {"t": tenant, "r": rolle}).mappings().first()


def test_ersteinrichtung_legt_die_vorauswahl_als_normale_artikel_an(mandant):
    db, tenant, bericht = mandant
    vor = [e["rolle"] for e in standardartikel.vorauswahl()]
    assert sorted(bericht["standardartikel"]) == sorted(vor)
    trocknung = _artikel(db, tenant, "ernte.trocknung")
    assert trocknung["article_number"] == "LEISTUNG-TROCKNUNG" and trocknung["steuerschluessel_verkauf"] == "3"
    assert trocknung["mehrwertsteuer_prozent"] == Decimal("19") and trocknung["lagerartikel"] is False
    stand = {v["rolle"]: v for v in standardartikel.vorschlaege(db, tenant)}
    assert stand["ernte.trocknung"]["vorhanden"] and not stand["lohn.maehdrusch"]["vorhanden"]
    # Wiederholung: nichts doppelt
    wieder = standardartikel.uebernehme(db, tenant, standardartikel.vorauswahl())
    assert wieder["angelegt"] == [] and sorted(wieder["vorhanden"]) == sorted(vor)


def test_geaenderter_vorschlag_wird_so_uebernommen(mandant):
    db, tenant, _ = mandant
    bericht = standardartikel.uebernehme(db, tenant, [{"rolle": "lohn.maehdrusch", "artikel_nr": "LOHN-01",
                                                       "bezeichnung": "Maehdrusch Getreide", "einheit": "ha",
                                                       "steuerschluessel_verkauf": "2"}])
    assert bericht["angelegt"] == ["lohn.maehdrusch"]
    a = _artikel(db, tenant, "lohn.maehdrusch")
    assert (a["article_number"], a["name"], a["mehrwertsteuer_prozent"]) == ("LOHN-01", "Maehdrusch Getreide", Decimal("7"))
    # Danach frei bearbeitbar: Nummer und Name aendern, die Rolle bleibt der Bezug
    db.execute(text("UPDATE domain_inventory.articles SET article_number = 'LOHN-99', name = 'Drusch' "
                    "WHERE tenant_id = :t AND standardrolle = 'lohn.maehdrusch'"), {"t": tenant})
    assert next(v for v in standardartikel.vorschlaege(db, tenant)
                if v["rolle"] == "lohn.maehdrusch")["artikel_nr_vorhanden"] == "LOHN-99"


def test_belegte_nummer_und_falscher_steuerschluessel(mandant):
    db, tenant, _ = mandant
    bericht = standardartikel.uebernehme(db, tenant, [{"rolle": "lohn.guelle", "artikel_nr": "DIV-19"}])
    assert bericht["nummer_belegt"] == ["lohn.guelle: DIV-19"] and _artikel(db, tenant, "lohn.guelle") is None
    with pytest.raises(ValidationFailedError, match="Steuerschluessel 8"):
        standardartikel.uebernehme(db, tenant, [{"rolle": "lohn.kalkausbringung", "steuerschluessel_verkauf": "8"}])


def test_geloeschter_standardartikel_kann_neu_uebernommen_werden(mandant):
    db, tenant, _ = mandant
    db.execute(text("UPDATE domain_inventory.articles SET deleted_at = now(), article_number = 'ALT-DIV-7' "
                    "WHERE tenant_id = :t AND standardrolle = 'frei.7'"), {"t": tenant})
    assert standardartikel.uebernehme(db, tenant, [{"rolle": "frei.7"}])["angelegt"] == ["frei.7"]
