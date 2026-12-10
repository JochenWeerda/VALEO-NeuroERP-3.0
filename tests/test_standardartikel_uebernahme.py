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
    trocknung = _artikel(db, tenant, "trocknung")
    assert trocknung["article_number"] == "LEISTUNG-TROCKNUNG" and trocknung["steuerschluessel_verkauf"] == "3"
    assert trocknung["mehrwertsteuer_prozent"] == Decimal("19") and trocknung["lagerartikel"] is False
    stand = {v["rolle"]: v for v in standardartikel.vorschlaege(db, tenant)}
    assert stand["trocknung"]["vorhanden"] and not stand["mahlen"]["vorhanden"]
    # Wiederholung: nichts doppelt
    wieder = standardartikel.uebernehme(db, tenant, standardartikel.vorauswahl())
    assert wieder["angelegt"] == [] and sorted(wieder["vorhanden"]) == sorted(vor)


def test_geaenderter_vorschlag_wird_so_uebernommen(mandant):
    db, tenant, _ = mandant
    bericht = standardartikel.uebernehme(db, tenant, [{"rolle": "mahlen", "artikel_nr": "LOHN-01",
                                                       "bezeichnung": "Lohnmahlen", "einheit": "dt",
                                                       "steuerschluessel_verkauf": "2"}])
    assert bericht["angelegt"] == ["mahlen"]
    a = _artikel(db, tenant, "mahlen")
    assert (a["article_number"], a["name"], a["mehrwertsteuer_prozent"]) == ("LOHN-01", "Lohnmahlen", Decimal("7"))
    # Danach frei bearbeitbar: Nummer und Name aendern, die Rolle bleibt der Bezug
    db.execute(text("UPDATE domain_inventory.articles SET article_number = 'LOHN-99', name = 'Mahlen' "
                    "WHERE tenant_id = :t AND standardrolle = 'mahlen'"), {"t": tenant})
    assert next(v for v in standardartikel.vorschlaege(db, tenant)
                if v["rolle"] == "mahlen")["artikel_nr_vorhanden"] == "LOHN-99"


def test_belegte_nummer_und_falscher_steuerschluessel(mandant):
    db, tenant, _ = mandant
    bericht = standardartikel.uebernehme(db, tenant, [{"rolle": "mischen", "artikel_nr": "LEISTUNG-TROCKNUNG"}])
    assert bericht["nummer_belegt"] == ["mischen: LEISTUNG-TROCKNUNG"] and _artikel(db, tenant, "mischen") is None
    with pytest.raises(ValidationFailedError, match="Steuerschluessel 8"):
        standardartikel.uebernehme(db, tenant, [{"rolle": "labor", "steuerschluessel_verkauf": "8"}])


def test_geloeschter_standardartikel_kann_neu_uebernommen_werden(mandant):
    db, tenant, _ = mandant
    db.execute(text("UPDATE domain_inventory.articles SET deleted_at = now(), article_number = 'ALT-REINIGUNG' "
                    "WHERE tenant_id = :t AND standardrolle = 'reinigung'"), {"t": tenant})
    assert standardartikel.uebernehme(db, tenant, [{"rolle": "reinigung"}])["angelegt"] == ["reinigung"]


def test_maskenwege_auswahl_empfohlene_und_angepasst(mandant, monkeypatch):
    from app.api.v1.endpoints import standardartikel as wege

    db, tenant, _ = mandant
    monkeypatch.setattr(db, "commit", db.flush)  # nichts festschreiben - Rollback der Fixture
    zeilen = wege.lies_vorschlaege(tenant_id=tenant, db=db)
    assert {z["id"] for z in zeilen} == {v.rolle for v in standardartikel.KATALOG}
    assert next(z for z in zeilen if z["id"] == "trocknung")["stand"] == "zugeordnet"
    auswahl = wege.uebernimm_auswahl(wege.StandardartikelIds(ids=["mischen", "trocknung"]),
                                     tenant_id=tenant, db=db)
    assert auswahl["angelegt"] == ["mischen"] and auswahl["summary"] == "1 angelegt, 1 schon vorhanden"
    angepasst = wege.uebernimm_angepasst("labor",
                                         wege.StandardartikelAenderung(artikel_nr="KALK-1", einheit="t"),
                                         tenant_id=tenant, db=db)
    assert angepasst["angelegt"] == ["labor"] and _artikel(db, tenant, "labor")["unit"] == "t"
    empfohlen = wege.uebernimm_empfohlene(tenant_id=tenant, db=db)
    assert empfohlen["angelegt"] == [] and "schon vorhanden" in empfohlen["summary"]
    belegt = wege.uebernimm(wege.StandardartikelUebernahme(auswahl=[{"rolle": "mahlen", "artikel_nr": "KALK-1"}]),
                            tenant_id=tenant, db=db)
    assert "Nummer belegt: mahlen: KALK-1" in belegt["summary"]


def test_vorhandenen_artikel_zuordnen_und_loesen(mandant):
    from app.core.exceptions import ConflictError, EntityNotFoundError

    db, tenant, _ = mandant
    db.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, is_active, "
        "lagerartikel) VALUES (:id, :t, 'FR-ALT', 'Fracht (Altartikel)', 'Stk', 'service', true, false)"), {"id": str(uuid4()), "t": tenant})
    with pytest.raises(ConflictError, match="gehoert schon Artikel LEISTUNG-FRACHT"):
        standardartikel.ordne_zu(db, tenant, "fracht", "FR-ALT")
    assert standardartikel.loese(db, tenant, "fracht") == {"rolle": "fracht", "artikel_nr": "LEISTUNG-FRACHT",
                                                           "stand": "geloest"}
    assert standardartikel.ordne_zu(db, tenant, "fracht", "FR-ALT")["stand"] == "zugeordnet"
    assert standardartikel.ordne_zu(db, tenant, "fracht", "FR-ALT")["stand"] == "schon zugeordnet"
    assert _artikel(db, tenant, "fracht")["name"] == "Fracht (Altartikel)"  # sonst nichts geaendert
    with pytest.raises(ConflictError, match="traegt schon die Rolle fracht"):
        standardartikel.ordne_zu(db, tenant, "maut", "FR-ALT")
    with pytest.raises(EntityNotFoundError):
        standardartikel.ordne_zu(db, tenant, "maut", "GIBT-ES-NICHT")
    assert standardartikel.loese(db, tenant, "maut")["stand"] == "war nicht zugeordnet"


def test_maskenwege_zuordnen_und_loesen(mandant, monkeypatch):
    from app.api.v1.endpoints import standardartikel as wege

    db, tenant, _ = mandant
    monkeypatch.setattr(db, "commit", db.flush)
    assert wege.loese("fracht", tenant_id=tenant, db=db)["summary"] == "fracht: geloest"
    db.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, is_active, "
        "lagerartikel) VALUES (:id, :t, 'FR-9', 'Spedition', 'Stk', 'service', true, false)"), {"id": str(uuid4()), "t": tenant})
    stand = wege.ordne_zu("fracht", wege.StandardrolleZuordnung(artikel_nr="FR-9"), tenant_id=tenant, db=db)
    assert stand["summary"] == "FR-9: zugeordnet"


def test_warenartikel_und_inaktive_artikel_tragen_keine_rolle(mandant):
    db, tenant, _ = mandant
    standardartikel.loese(db, tenant, "fracht")
    db.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, is_active, "
        "lagerartikel) VALUES (:a, :t, 'MF-1', 'Milchleistungsfutter', 'dt', 'futtermittel', true, true), "
        "(:b, :t, 'FR-INAKTIV', 'Fracht alt', 'Stk', 'service', false, false)"),
        {"a": str(uuid4()), "b": str(uuid4()), "t": tenant})
    with pytest.raises(ValidationFailedError, match="MF-1 ist lagergefuehrt"):
        standardartikel.ordne_zu(db, tenant, "fracht", "MF-1")
    with pytest.raises(ValidationFailedError, match="FR-INAKTIV ist inaktiv"):
        standardartikel.ordne_zu(db, tenant, "fracht", "FR-INAKTIV")
    assert _artikel(db, tenant, "fracht") is None


def test_doppelte_rolle_in_einer_auswahl_wird_abgelehnt(mandant):
    db, tenant, _ = mandant
    with pytest.raises(ValidationFailedError, match="mehrfach in der Auswahl: mahlen"):
        standardartikel.uebernehme(db, tenant, [{"rolle": "mahlen"}, {"rolle": "mahlen", "artikel_nr": "M-2"}])
    assert _artikel(db, tenant, "mahlen") is None


def test_steuerschluessel_kommt_aus_dem_regelsatz_des_mandanten(mandant):
    db, tenant, _ = mandant
    # Mandant fuehrt den 19-%-Verkaufsschluessel unter eigenem Code: der Vorschlag folgt ihm, kein fester Code
    db.execute(text("UPDATE domain_erp.tax_keys SET code = '33' WHERE tenant_id = :t AND code = '3'"), {"t": tenant})
    assert standardartikel.regelschluessel(db, tenant) == "33"
    stand = {v["rolle"]: v for v in standardartikel.vorschlaege(db, tenant)}
    assert stand["mahlen"]["steuerschluessel_verkauf"] == "33"
    assert standardartikel.uebernehme(db, tenant, [{"rolle": "mahlen"}])["angelegt"] == ["mahlen"]
    assert _artikel(db, tenant, "mahlen")["steuerschluessel_verkauf"] == "33"
    # ohne passenden Schluessel: klare Meldung statt Annahme
    db.execute(text("UPDATE domain_erp.tax_keys SET active = false WHERE tenant_id = :t AND code = '33'"),
               {"t": tenant})
    with pytest.raises(ValidationFailedError, match="Kein eindeutiger Verkaufs-Steuerschluessel"):
        standardartikel.uebernehme(db, tenant, [{"rolle": "mischen"}])
