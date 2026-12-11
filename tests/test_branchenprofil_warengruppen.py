"""Warengruppen-Branchenprofil Agrarhandel: Aufbau (ohne DB) und Uebernahme auf dem Pruefstand (10.12.2026).

ADR docs/adr/adr-artikelmodell-20261210.md: versioniert, optional, idempotent, ueberschreibt nie Gepflegtes.
Pruefstand-Tests: eigener Mandant je Lauf, Rollback.
"""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.exceptions import ValidationFailedError
from app.services import branchenprofil_warengruppen as profil

HAUPTGRUPPEN = {
    "Landwirtschaftliche Erzeugnisse", "Futtermittel", "Duengemittel", "Pflanzenschutz", "Saatgut", "Agrarbedarf",
    "Tiergesundheit und Hygiene", "Energie und Brennstoffe", "Dienstleistungen", "Verpackung und Leergut",
    "Haus und Garten",
}


def _alle():
    for h in profil.HIERARCHIE:
        yield "haupt", h
        for o in h.unter:
            yield "ober", o
            for w in o.unter:
                yield "ware", w


@pytest.mark.unit
def test_profil_hat_die_elf_hauptgruppen_des_auftrags():
    assert {h.bezeichnung for h in profil.HIERARCHIE} == HAUPTGRUPPEN


@pytest.mark.unit
def test_jede_hauptgruppe_ist_dreistufig_und_nummern_sind_eindeutig():
    nummern = [g.nr for _, g in _alle()]
    assert len(nummern) == len(set(nummern))
    for h in profil.HIERARCHIE:
        assert h.unter, h.bezeichnung
        assert all(o.unter for o in h.unter), h.bezeichnung
        assert all(not w.unter for o in h.unter for w in o.unter)


@pytest.mark.unit
def test_kein_warenartikel_im_profil():
    # Rahmen statt Sortiment: das Profil kennt nur Gruppen, keine Artikelnummern
    assert not hasattr(profil, "ARTIKEL")
    assert all(set(vars(g)) == {"nr", "bezeichnung", "unter"} for _, g in _alle())


# ---------------------------------------------------------------- Pruefstand

@pytest.fixture
def mandant():
    from app.core.database import SessionLocal
    from scripts.sichtpruefung_mandant_einrichten import richte_ein

    db = SessionLocal()
    tenant = str(uuid4())
    try:
        richte_ein(db, tenant, f"Branchenprofil {tenant[:8]}")
        yield db, tenant
    finally:
        db.rollback()
        db.close()


def _anzahl(db, tenant, tabelle):
    return db.execute(text(f"SELECT count(*) FROM domain_shared.{tabelle} WHERE tenant_id = :t"),  # nosec B608 - Testkonstante
                      {"t": tenant}).scalar()


@pytest.mark.integration
def test_ganzes_profil_legt_die_hierarchie_an_und_ist_wiederholbar(mandant):
    db, tenant = mandant
    gesamt = sum(1 for _ in _alle())
    bericht = profil.installiere(db, tenant)
    assert bericht["angelegt"] == gesamt and bericht["vorhanden"] == 0
    assert _anzahl(db, tenant, "hauptwarengruppen") == 11
    kette = db.execute(text(
        "SELECT h.bezeichnung FROM domain_shared.warengruppen w "
        "JOIN domain_shared.oberwarengruppen o ON o.id = w.ober_id "
        "JOIN domain_shared.hauptwarengruppen h ON h.id = o.haupt_id "
        "WHERE w.tenant_id = :t AND w.gruppe_nr = '121'"), {"t": tenant}).scalar()
    assert kette == "Landwirtschaftliche Erzeugnisse"
    assert profil.installierte_fassung(db, tenant) == f"{profil.PROFIL} {profil.VERSION}"
    assert all(z["stand"] == "vorhanden" for z in profil.vorschau(db, tenant))

    wieder = profil.installiere(db, tenant)
    assert wieder["angelegt"] == 0 and wieder["vorhanden"] == gesamt


@pytest.mark.integration
def test_auswahl_legt_nur_die_gewaehlten_hauptgruppen_an(mandant):
    db, tenant = mandant
    bericht = profil.installiere(db, tenant, ["200", "500"])
    assert bericht["hauptgruppen"] == ["200", "500"]
    assert _anzahl(db, tenant, "hauptwarengruppen") == 2
    stand = {z["gruppe_nr"]: z["stand"] for z in profil.vorschau(db, tenant)}
    assert stand["200"] == "vorhanden" and stand["500"] == "vorhanden" and stand["300"] == "fehlend"


@pytest.mark.integration
def test_gepflegte_gruppen_werden_nie_ueberschrieben(mandant):
    db, tenant = mandant
    # Mandant hat Hauptgruppe 200 schon selbst angelegt - anders benannt, mit eigener Obergruppe 210
    db.execute(text("INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv, "
                    "created_at) VALUES ('h-eigen', :t, '200', 'Futter', true, now())"), {"t": tenant})
    db.execute(text("INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id, "
                    "aktiv, created_at) VALUES ('o-eigen', :t, '210', 'Einzelfutter', 'h-eigen', true, now())"),
               {"t": tenant})
    assert {z["gruppe_nr"]: z["stand"] for z in profil.vorschau(db, tenant)}["200"] == "abweichend"

    bericht = profil.installiere(db, tenant, ["200"])
    assert "200 (Futter)" in bericht["abweichend"] and "210 (Einzelfutter)" in bericht["abweichend"]
    assert db.execute(text("SELECT bezeichnung FROM domain_shared.hauptwarengruppen WHERE id = 'h-eigen'")
                      ).scalar() == "Futter"
    # Warengruppen des Profils haengen an der vorhandenen Obergruppe
    assert db.execute(text("SELECT count(*) FROM domain_shared.warengruppen WHERE tenant_id = :t "
                           "AND ober_id = 'o-eigen'"), {"t": tenant}).scalar() == 5


@pytest.mark.integration
def test_unbekannte_hauptgruppe_wird_abgelehnt(mandant):
    db, tenant = mandant
    with pytest.raises(ValidationFailedError, match="Unbekannte Hauptwarengruppe"):
        profil.installiere(db, tenant, ["999"])
    assert _anzahl(db, tenant, "hauptwarengruppen") == 0


@pytest.mark.integration
def test_maskenwege_auswahl_und_einzeln(mandant, monkeypatch):
    from pydantic import ValidationError

    from app.api.v1.endpoints import branchenprofil as wege

    db, tenant = mandant
    monkeypatch.setattr(db, "commit", db.flush)  # nichts festschreiben - Rollback der Fixture
    auswahl = wege.installiere_auswahl(wege.WarengruppenProfilAuswahl(ids=["300"]), tenant_id=tenant, db=db)
    assert auswahl.angelegt > 0 and auswahl.success and "angelegt" in auswahl.summary
    einzeln = wege.installiere_eine("400", tenant_id=tenant, db=db)
    assert einzeln.hauptgruppen == ["400"]
    with pytest.raises(ValidationError):
        wege.WarengruppenProfilAuswahl(ids=[])
    zeilen = wege.lies_profil(tenant_id=tenant, db=db)
    assert {z["gruppe_nr"] for z in zeilen if z["stand"] == "vorhanden"} == {"300", "400"}
    assert wege.lies_stand(tenant_id=tenant, db=db).installiert == f"{profil.PROFIL} {profil.VERSION}"


@pytest.mark.unit
def test_jede_standardrolle_hat_eine_dienstleistungsgruppe_des_profils():
    from app.services.standardartikel import KATALOG

    dienst = next(h for h in profil.HIERARCHIE if h.bezeichnung == "Dienstleistungen")
    nummern = {w.nr for o in dienst.unter for w in o.unter}
    assert set(profil.ROLLEN_WARENGRUPPE) == {v.rolle for v in KATALOG}
    assert set(profil.ROLLEN_WARENGRUPPE.values()) <= nummern


@pytest.mark.integration
def test_profil_ordnet_standardartikel_ein_ohne_gepflegtes_zu_ueberschreiben(mandant):
    from app.services import standardartikel

    db, tenant = mandant
    # richte_ein hat die Vorauswahl der Standardrollen angelegt - noch ohne Warengruppe (kein Profil)
    def wg(rolle):
        return db.execute(text("SELECT w.gruppe_nr FROM domain_inventory.articles a LEFT JOIN domain_shared.warengruppen w "
                               "ON w.id = a.warengruppe_id WHERE a.tenant_id = :t AND a.standardrolle = :r"),
                          {"t": tenant, "r": rolle}).scalar()
    assert wg("fracht") is None
    # Lagergeld hat der Mandant schon selbst eingeordnet
    db.execute(text("INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv, "
                    "created_at) VALUES ('h-x', :t, 'X', 'Eigene', true, now())"), {"t": tenant})
    db.execute(text("INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id, aktiv, "
                    "created_at) VALUES ('o-x', :t, 'X1', 'Eigene', 'h-x', true, now())"), {"t": tenant})
    db.execute(text("INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, aktiv, "
                    "created_at) VALUES ('w-x', :t, 'X11', 'Lagerleistungen', 'o-x', true, now())"), {"t": tenant})
    db.execute(text("UPDATE domain_inventory.articles SET warengruppe_id = 'w-x' WHERE tenant_id = :t "
                    "AND standardrolle = 'lagergeld'"), {"t": tenant})

    bericht = profil.installiere(db, tenant, ["900"])
    assert wg("fracht") == "911" and wg("trocknung") == "921"
    assert wg("lagergeld") == "X11"  # gepflegt: unveraendert
    assert "LEISTUNG-LAGERGELD" not in bericht["standardartikel_zugeordnet"]
    assert "Standardartikel eingeordnet" in profil.zusammenfassung(bericht)

    # spaeter uebernommene Standardrolle landet direkt in ihrer Gruppe
    assert standardartikel.uebernehme(db, tenant, [{"rolle": "mahlen"}])["angelegt"] == ["mahlen"]
    assert wg("mahlen") == "931"
