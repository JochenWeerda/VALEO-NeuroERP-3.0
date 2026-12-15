"""Funktionale Gruppen und Kontenfindungsgruppe (Plan 15.12.2026, Paket 2.2; ADR artikelmodell-20261210 Punkt 3).

Die Kontierung liest den Schluessel der Kontenfindungsgruppe, nicht mehr den Freitext ``articles.warengruppe``.
Je Gruppenart hoechstens eine Gruppe am Artikel; die Datenbank haelt die Gruppenart der Zuordnung fest.
"""
from __future__ import annotations

import uuid

import pytest

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Fixture und Bestand wiederverwenden


_X = uuid.uuid4().hex[:6]  # der Systemmandant traegt Gruppen aus der Werteuebernahme der Migration
FUTTER, MINERAL, ALT, GETREIDE = (f"{n}-{_X}" for n in ("Futtermittel", "Mineralfutter", "Alt", "Getreide"))


def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def test_gruppe_anlegen_zuordnen_und_aufheben(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import funktionale_gruppen as fg

    _bestand(verbindung)
    db = _sitzung(verbindung)
    gruppe = fg.anlegen(db, TID, fg.KONTENFINDUNG, f"  {FUTTER} ", "Futter")
    assert (gruppe["schluessel"], gruppe["bezeichnung"], gruppe["aktiv"]) == (FUTTER, "Futter", True)
    with pytest.raises(ValidationFailedError, match="schon"):
        fg.anlegen(db, TID, fg.KONTENFINDUNG, FUTTER)
    fg.anlegen(db, TID, "rabatt", FUTTER)  # gleicher Schluessel, andere Gruppenart: erlaubt
    with pytest.raises(ValidationFailedError, match="Gruppenart"):
        fg.anlegen(db, TID, "erfunden", "X")

    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, FUTTER)
    fg.zuordnen(db, TID, "art-t1", "rabatt", FUTTER)
    assert fg.gruppen_des_artikels(db, TID, "art-t1") == {"kontenfindung": FUTTER, "rabatt": FUTTER}
    fg.anlegen(db, TID, fg.KONTENFINDUNG, MINERAL)
    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, MINERAL)  # je Gruppenart eine: ersetzt
    assert fg.kontenfindungsgruppe(db, TID, "art-t1") == MINERAL
    with pytest.raises(ValidationFailedError, match="nicht angelegt"):
        fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, "Unbekannt")
    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, None)
    assert fg.kontenfindungsgruppe(db, TID, "art-t1") is None
    assert {FUTTER, MINERAL} <= {g["schluessel"] for g in fg.liste(db, TID, fg.KONTENFINDUNG)}
    assert FUTTER not in {g["schluessel"] for g in fg.liste(db, "fremder-testmandant", fg.KONTENFINDUNG)}


def test_artikel_liest_die_kontenfindungsgruppe(verbindung):  # noqa: F811
    from app.infrastructure.models import Article
    from app.services import funktionale_gruppen as fg

    _bestand(verbindung)
    db = _sitzung(verbindung)
    fg.anlegen(db, TID, fg.KONTENFINDUNG, FUTTER)
    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, FUTTER)
    db.flush()
    artikel = {a.id: a.kontenfindungsgruppe for a in db.query(Article).filter(Article.id.in_(["art-t1", "art-t2"]))}
    assert artikel == {"art-t1": FUTTER, "art-t2": None}


def test_inaktive_gruppe_nimmt_keine_neue_zuordnung(verbindung):  # noqa: F811
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.services import funktionale_gruppen as fg

    _bestand(verbindung)
    db = _sitzung(verbindung)
    fg.anlegen(db, TID, fg.KONTENFINDUNG, ALT)
    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, ALT)
    db.execute(text("UPDATE domain_shared.funktionale_gruppen SET aktiv = false WHERE tenant_id = :t "
                    "AND schluessel = :s"), {"t": TID, "s": ALT})
    assert fg.kontenfindungsgruppe(db, TID, "art-t1") == ALT  # bestehende Zuordnung bleibt
    with pytest.raises(ValidationFailedError, match="inaktiv"):
        fg.zuordnen(db, TID, "art-t2", fg.KONTENFINDUNG, ALT)
    with pytest.raises(ValidationFailedError):
        fg.gruppe_pruefen(db, TID, fg.KONTENFINDUNG, ALT)


def test_datenbank_haelt_gruppenart_und_mandant_der_zuordnung(verbindung):  # noqa: F811
    """Eine Rabattgruppe laesst sich nicht als Kontenfindungsgruppe eintragen, auch nicht an der Dienstschicht vorbei."""
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from app.services import funktionale_gruppen as fg

    _bestand(verbindung)
    db = _sitzung(verbindung)
    rabatt = fg.anlegen(db, TID, "rabatt", f"R1-{_X}")
    db.flush()
    for art in ("kontenfindung", "unbekannt"):
        punkt = verbindung.begin_nested()
        with pytest.raises(IntegrityError):
            verbindung.execute(text(
                "INSERT INTO domain_inventory.artikel_funktionale_gruppen (tenant_id, artikel_id, gruppenart, gruppe_id) "
                "VALUES (:t, 'art-t1', :art, :g)"), {"t": TID, "art": art, "g": rabatt["id"]})
        punkt.rollback()
    punkt = verbindung.begin_nested()
    with pytest.raises(IntegrityError):  # leerer Schluessel
        verbindung.execute(text("INSERT INTO domain_shared.funktionale_gruppen (tenant_id, gruppenart, schluessel, "
                                "bezeichnung) VALUES (:t, 'statistik', '  ', 'leer')"), {"t": TID})
    punkt.rollback()


def test_mandant_sieht_nur_eigene_gruppen(verbindung):  # noqa: F811
    from sqlalchemy import text

    from app.services import funktionale_gruppen as fg

    _bestand(verbindung)
    db = _sitzung(verbindung)
    fg.anlegen(db, TID, fg.KONTENFINDUNG, FUTTER)
    fg.zuordnen(db, TID, "art-t1", fg.KONTENFINDUNG, FUTTER)
    db.flush()
    verbindung.execute(text("SET LOCAL ROLE valeo_app"))
    for mandant, erwartet in ((TID, 1), ("fremder-testmandant", 0)):
        verbindung.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": mandant})
        gruppen = verbindung.execute(text("SELECT count(*) FROM domain_shared.funktionale_gruppen "
                                          "WHERE schluessel = :s"), {"s": FUTTER}).scalar()
        zuordnungen = verbindung.execute(text("SELECT count(*) FROM domain_inventory.artikel_funktionale_gruppen "
                                              "WHERE artikel_id = 'art-t1'"), {}).scalar()
        assert (gruppen, zuordnungen) == (erwartet, erwartet), mandant


def test_kontierungsregel_nennt_nur_angelegte_kontenfindungsgruppen(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import funktionale_gruppen as fg
    from app.services.procurement_service import ProcurementService

    db = _sitzung(verbindung)
    dienst = ProcurementService(db, TID)
    with pytest.raises(ValidationFailedError, match="nicht angelegt"):
        dienst.create_lager_konto({"artikelgruppe": "Freitext", "bestandskonto": "3980"})
    fg.anlegen(db, TID, fg.KONTENFINDUNG, GETREIDE)
    db.commit = db.flush  # Savepoint-Sitzung: die Testtransaktion rollt ohnehin zurueck
    assert dienst.create_lager_konto({"artikelgruppe": GETREIDE, "bestandskonto": "3980"})["artikelgruppe"] == \
        GETREIDE


def test_pflegemaske_und_artikelfeld():
    from app.core.screen_definitions import get_screen_definition
    from app.core.screen_definitions_stamm import ARTIKEL_BEARBEITEN_FELDER

    assert "kontenfindungsgruppe" in ARTIKEL_BEARBEITEN_FELDER and "warengruppe" not in ARTIKEL_BEARBEITEN_FELDER
    maske = get_screen_definition("einkauf/funktionale-gruppen")
    assert maske is not None
    assert "/api/v1/stammdaten/funktionale-gruppen" in str(maske)
