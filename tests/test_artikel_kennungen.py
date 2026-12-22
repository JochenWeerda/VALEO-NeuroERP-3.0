"""Artikelkennungen (ADR artikelvarianten-katalogquellen-20261215, Punkt 8; Schritt A1, 15.12.2026).

Mehrere GTIN je Artikel und je Verpackung, Herstellernummer, BVL-Kennnummer, STV-Zahlencode; eine GTIN gehoert im
Mandanten genau einem Artikel, die Pruefziffer prueft Dienst und Datenbank. Kennungen werden beendet, nicht geloescht.
"""
from __future__ import annotations

from datetime import date

import pytest

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Fixture und Bestand wiederverwenden

HAUPT, SACK, BIGBAG = "4006381333931", "96385074", "10012345678902"


def test_gtin_pruefziffer():
    from app.services.artikel_kennungen import gtin_gueltig

    assert all(gtin_gueltig(c) for c in (HAUPT, SACK, BIGBAG, "036000291452"))
    assert not any(gtin_gueltig(c) for c in ("4006381333932", "400638133393", "ABC1234567890", "", "1234567"))


def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def test_kennungen_anlegen_haupt_gtin_und_eindeutigkeit(verbindung):  # noqa: F811
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.infrastructure.models import Article
    from app.services import artikel_kennungen as k

    _bestand(verbindung)
    db = _sitzung(verbindung)
    erste = k.anlegen(db, TID, "art-t1", "gtin", " 4006381 333931 ", "pruefer")
    assert (erste["code"], erste["hauptkennung"]) == (HAUPT, True)  # die erste GTIN ist die Haupt-GTIN
    sack = k.anlegen(db, TID, "art-t1", "gtin", SACK, "pruefer", mengeneinheit="Sack")
    assert not sack["hauptkennung"]
    k.anlegen(db, TID, "art-t1", "bvl_kennnummer", "SYN001-00", "pruefer")
    k.anlegen(db, TID, "art-t1", "herstellernummer", "H-77", "pruefer", aussteller_nr="70001")
    k.anlegen(db, TID, "art-t2", "herstellernummer", "H-77", "pruefer")  # andere Kennungsarten duerfen sich teilen

    with pytest.raises(ValidationFailedError, match="BA-4711"):
        k.anlegen(db, TID, "art-t2", "gtin", SACK, "pruefer")
    with pytest.raises(ValidationFailedError, match="keine gueltige GTIN"):
        k.anlegen(db, TID, "art-t2", "gtin", "4006381333932", "pruefer")
    with pytest.raises(ValidationFailedError, match="nur eine GTIN"):
        k.anlegen(db, TID, "art-t2", "sonstige", "X", "pruefer", hauptkennung=True)
    with pytest.raises(ValidationFailedError, match="gibt es am Artikel schon"):
        k.anlegen(db, TID, "art-t1", "herstellernummer", "H-77", "pruefer", aussteller_nr="70001")
    with pytest.raises(ValidationFailedError, match="Kennungsart"):
        k.anlegen(db, TID, "art-t1", "ean", "1", "pruefer")
    with pytest.raises(EntityNotFoundError):
        k.anlegen(db, TID, "art-fehlt", "sonstige", "1", "pruefer")

    neu_haupt = k.anlegen(db, TID, "art-t1", "gtin", BIGBAG, "pruefer", mengeneinheit="BigBag", hauptkennung=True)
    assert neu_haupt["hauptkennung"]
    assert [z["code"] for z in k.liste(db, TID, "art-t1") if z["hauptkennung"]] == [BIGBAG]
    db.flush()
    db.expire_all()
    assert db.get(Article, "art-t1").ean_code == BIGBAG  # Artikel liest die Haupt-GTIN aus den Kennungen
    assert db.get(Article, "art-t2").ean_code is None
    with pytest.raises(EntityNotFoundError):
        k.liste(db, "fremder-testmandant", "art-t1")


def test_gtin_mit_dem_handscanner_erfassen(verbindung):  # noqa: F811
    """Strichcode, GS1-Datenmatrix und QR-Code ins Feld gescannt: gespeichert wird die GTIN darin."""
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_kennungen as k

    _bestand(verbindung)
    db = _sitzung(verbindung)
    qr = k.anlegen(db, TID, "art-t1", "gtin", f"https://id.gs1.org/01/0{HAUPT}/10/P-42", "pruefer")
    assert qr["code"] == HAUPT  # GTIN-14 mit fuehrender Null wird zum EAN-13 auf der Ware
    sack = k.anlegen(db, TID, "art-t1", "gtin", f"]d201000000{SACK}10L1\x1d17271231", "pruefer", mengeneinheit="Sack")
    assert sack["code"] == SACK
    assert k.anlegen(db, TID, "art-t1", "gtin", f"]E0{BIGBAG}\r\n", "pruefer")["code"] == BIGBAG
    # Dieselbe GTIN in anderer Laenge ist dieselbe GTIN: sie gehoert weiter genau einem Artikel.
    with pytest.raises(ValidationFailedError, match="BA-4711"):
        k.anlegen(db, TID, "art-t2", "gtin", f"0{HAUPT}", "pruefer")
    with pytest.raises(ValidationFailedError, match="keine gueltige GTIN"):
        k.anlegen(db, TID, "art-t2", "gtin", "https://example.test/artikel/42", "pruefer")
    assert k.artikel_zu_code(db, TID, f"(01)0{SACK.zfill(13)}(10)L2")["charge"] == "L2"


def test_datenbank_haelt_pruefziffer_und_eindeutigkeit(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    _bestand(verbindung)
    sql = ("INSERT INTO domain_inventory.artikel_kennungen (tenant_id, artikel_id, typ, code, hauptkennung, "
           "angelegt_von) VALUES (:t, :a, :typ, :c, :h, 'direkt')")
    verbindung.execute(text(sql), {"t": TID, "a": "art-t1", "typ": "gtin", "c": HAUPT, "h": True})
    for werte in ({"a": "art-t1", "typ": "gtin", "c": "4006381333932", "h": False},  # Pruefziffer
                  {"a": "art-t2", "typ": "gtin", "c": HAUPT, "h": False},  # GTIN zweier Artikel
                  {"a": "art-t1", "typ": "gtin", "c": SACK, "h": True},  # zweite Haupt-GTIN
                  {"a": "art-t1", "typ": "sonstige", "c": "X", "h": True}):  # Haupt nur fuer GTIN
        sp = verbindung.begin_nested()
        with pytest.raises(exc.IntegrityError):
            verbindung.execute(text(sql), {"t": TID, **werte})
        sp.rollback()


def test_beenden_und_suche_nach_code(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_kennungen as k

    _bestand(verbindung)
    db = _sitzung(verbindung)
    haupt = k.anlegen(db, TID, "art-t1", "gtin", HAUPT, "pruefer")
    k.anlegen(db, TID, "art-t1", "gtin", SACK, "pruefer", mengeneinheit="Sack")
    k.anlegen(db, TID, "art-t2", "bvl_kennnummer", "SYN002-00", "pruefer", gueltig_ab=date(2026, 1, 1))

    assert k.artikel_zu_code(db, TID, SACK) == {"artikel_id": "art-t1", "typ": "gtin", "mengeneinheit": "Sack", "charge": None}
    assert k.artikel_zu_code(db, TID, "BA-4712")["artikel_id"] == "art-t2"  # Artikelnummer als Rueckfall
    assert k.artikel_zu_code(db, TID, "SYN002-00", date(2025, 12, 31)) is None  # vor Beginn
    assert k.kennung_von(db, TID, "art-t2", "bvl_kennnummer", date(2026, 6, 1)) == "SYN002-00"
    assert k.artikel_zu_code(db, "fremder-testmandant", HAUPT) is None
    assert k.artikel_zu_code(db, TID, "  ") is None

    beendet = k.beenden(db, TID, haupt["id"], date(2026, 12, 31))
    assert (beendet["gueltig_bis"], beendet["hauptkennung"]) == (date(2026, 12, 31), False)
    assert k.artikel_zu_code(db, TID, HAUPT, date(2027, 1, 1)) is None
    assert k.artikel_zu_code(db, TID, HAUPT, date(2026, 12, 31))["artikel_id"] == "art-t1"
    with pytest.raises(ValidationFailedError, match="schon beendet"):
        k.beenden(db, TID, haupt["id"], date(2027, 3, 1))
    with pytest.raises(ValidationFailedError, match="vor dem Beginn"):
        k.beenden(db, TID, k.liste(db, TID, "art-t2")[0]["id"], date(2025, 1, 1))


# ------------------------------------------------------------------------------------------------ HTTP

def _app(verbindung, *rollen):  # noqa: F811
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import artikel_kennungen
    from app.core.database import get_db
    from app.core.security import require_bearer_token
    from testgrenze import ersetze_bearer, ersetze_mandant

    app = FastAPI()
    ersetze_mandant(app, TID)
    ersetze_bearer(app, *rollen)
    app.include_router(artikel_kennungen.router, prefix="/api/v1", dependencies=[Depends(require_bearer_token)])

    def db():
        sitzung = _sitzung(verbindung)
        try:
            yield sitzung
        finally:
            sitzung.close()

    app.dependency_overrides[get_db] = db
    return TestClient(app, raise_server_exceptions=False)


def test_http_anlegen_lesen_beenden_und_rollen(verbindung):  # noqa: F811
    _bestand(verbindung)
    basis = "/api/v1/articles/art-t1/kennungen"
    leser = _app(verbindung, "LAGER_LESEN")
    assert leser.post(basis, json={"typ": "gtin", "code": HAUPT}).status_code == 403

    pflege = _app(verbindung, "EINKAUF_BEARBEITEN")
    antwort = pflege.post(basis, json={"typ": "gtin", "code": HAUPT})
    assert antwort.status_code == 201, antwort.text
    assert antwort.json()["hauptkennung"] and antwort.json()["angelegt_von"] == "5f0c2a9e"
    assert pflege.post(basis, json={"typ": "gtin", "code": "4006381333932"}).status_code == 409
    assert pflege.post(basis, json={"typ": "ean", "code": "1"}).status_code == 422
    assert pflege.post("/api/v1/articles/art-fehlt/kennungen", json={"typ": "sonstige", "code": "1"}).status_code == 404
    pflege.post(basis, json={"typ": "sonstige", "code": "X-1"})
    pflege.post(basis, json={"typ": "herstellernummer", "code": "X-1"})

    assert {z["code"] for z in leser.get(basis).json()} == {HAUPT, "X-1"}
    antwort = pflege.post(basis + "/actions/beenden", json={"code": "X-1"})
    assert antwort.status_code == 409 and "Art angeben" in antwort.json()["detail"]
    antwort = pflege.post(basis + "/actions/beenden", json={"code": "X-1", "typ": "sonstige",
                                                           "gueltig_bis": "2026-12-31"})
    assert antwort.status_code == 200 and antwort.json()["gueltig_bis"] == "2026-12-31"
    assert pflege.post(basis + "/actions/beenden", json={"code": "nicht-da"}).status_code == 409
