"""Pflichtdokumente des Artikels und ihre Beilage zu Belegen (ADR artikelvarianten-katalogquellen-20261215, Punkt 31;
Schritt D1, 17.12.2026).

Sicherheitsdatenblatt, Gebrauchsanleitung & Co. liegen je Artikel unveraendert als PDF vor; eine neue Fassung beendet
die laufende, beigelegt wird die am Belegdatum geltende Fassung je Datei einmal. Die Datenbank haelt Pruefsumme und
Unveraenderlichkeit. Alle Dateien sind synthetisch.
"""
from __future__ import annotations

import hashlib
from datetime import date

import pytest

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Fixture und Bestand wiederverwenden


def _pdf(text_: str) -> bytes:
    return b"%PDF-1.4\n% synthetisches Pflichtdokument\n" + text_.encode() + b"\n%%EOF\n"


SDB_ALT, SDB_NEU, ANLEITUNG = _pdf("SDB 3.0"), _pdf("SDB 4.0"), _pdf("Gebrauchsanleitung")


def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def test_neue_fassung_beendet_die_laufende(verbindung):  # noqa: F811
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services import artikel_pflichtdokumente as p

    _bestand(verbindung)
    db = _sitzung(verbindung)
    alt = p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_ALT, "C:\\Downloads\\sdb_mlf.pdf", "pruefer",
                        fassung="3.0", gueltig_ab=date(2026, 1, 1))
    assert (alt["dateiname"], alt["bezeichnung"], alt["beilage_belegarten"]) == (
        "sdb_mlf.pdf", "Sicherheitsdatenblatt", ["sales_delivery"])
    assert alt["sha256"] == hashlib.sha256(SDB_ALT).hexdigest() and alt["groesse"] == len(SDB_ALT)

    with pytest.raises(ValidationFailedError, match="spaeter beginnen"):
        p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_NEU, "sdb.pdf", "pruefer",
                      gueltig_ab=date(2026, 1, 1))
    neu = p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_NEU, "sdb_v4.pdf", "pruefer",
                        gueltig_ab=date(2026, 7, 1), beilage_belegarten=["sales_delivery", "sales_invoice"])
    zeilen = {z["id"]: z for z in p.liste(db, TID, "art-t1")}
    assert zeilen[alt["id"]]["gueltig_bis"] == date(2026, 6, 30)  # endet am Vortag der neuen Fassung
    assert zeilen[neu["id"]]["gueltig_bis"] is None

    with pytest.raises(ValidationFailedError, match="schon hinterlegt"):
        p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_ALT, "nochmal.pdf", "pruefer",
                      gueltig_ab=date(2026, 9, 1))
    with pytest.raises(ValidationFailedError, match="als PDF"):
        p.hinterlegen(db, TID, "art-t1", "gebrauchsanleitung", b"PK\x03\x04xlsx", "a.pdf", "pruefer")
    with pytest.raises(ValidationFailedError, match=".pdf"):
        p.hinterlegen(db, TID, "art-t1", "gebrauchsanleitung", ANLEITUNG, "anleitung.docx", "pruefer")
    with pytest.raises(ValidationFailedError, match="Verkaufsbelegen"):
        p.hinterlegen(db, TID, "art-t1", "gebrauchsanleitung", ANLEITUNG, "a.pdf", "pruefer",
                      beilage_belegarten=["purchase_order"])
    with pytest.raises(ValidationFailedError, match="Dokumentart"):
        p.hinterlegen(db, TID, "art-t1", "werbung", ANLEITUNG, "a.pdf", "pruefer")
    with pytest.raises(EntityNotFoundError):
        p.hinterlegen(db, TID, "art-fehlt", "gebrauchsanleitung", ANLEITUNG, "a.pdf", "pruefer")
    with pytest.raises(EntityNotFoundError):
        p.liste(db, "fremder-testmandant", "art-t1")

    beendet = p.beenden(db, TID, "art-t1", "sicherheitsdatenblatt", date(2026, 12, 31))
    assert beendet["id"] == neu["id"] and beendet["gueltig_bis"] == date(2026, 12, 31)
    with pytest.raises(ValidationFailedError, match="Keine laufende"):
        p.beenden(db, TID, "art-t1", "sicherheitsdatenblatt")
    assert p.inhalt(db, TID, "art-t1", alt["id"]) == ("sdb_mlf.pdf", SDB_ALT)


def test_beilage_gilt_am_belegdatum_und_je_datei_einmal(verbindung):  # noqa: F811
    from app.services import artikel_pflichtdokumente as p

    _bestand(verbindung)
    db = _sitzung(verbindung)
    p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_ALT, "sdb3.pdf", "pruefer",
                  gueltig_ab=date(2026, 1, 1), beilage_belegarten=["sales_delivery", "sales_invoice"])
    p.hinterlegen(db, TID, "art-t1", "sicherheitsdatenblatt", SDB_NEU, "sdb4.pdf", "pruefer",
                  gueltig_ab=date(2026, 7, 1), beilage_belegarten=["sales_delivery", "sales_invoice"])
    p.hinterlegen(db, TID, "art-t1", "gebrauchsanleitung", ANLEITUNG, "anleitung.pdf", "pruefer",
                  gueltig_ab=date(2026, 1, 1))  # nur Lieferschein
    p.hinterlegen(db, TID, "art-t2", "gebrauchsanleitung", ANLEITUNG, "anleitung.pdf", "pruefer",
                  gueltig_ab=date(2026, 1, 1))  # dieselbe Datei an einem zweiten Artikel

    def namen(belegart: str, tag: date, nummern=("BA-4711", "BA-4712", "BA-4711")) -> list[str]:
        return [b.anhangname for b in p.beilagen(db, TID, belegart, tag, nummern)]

    assert namen("sales_delivery", date(2026, 3, 1)) == ["BA-4711_anleitung.pdf", "BA-4711_sdb3.pdf"]
    assert namen("sales_delivery", date(2026, 8, 1)) == ["BA-4711_anleitung.pdf", "BA-4711_sdb4.pdf"]
    assert namen("sales_invoice", date(2026, 8, 1)) == ["BA-4711_sdb4.pdf"]
    assert namen("sales_offer", date(2026, 8, 1)) == []
    assert namen("purchase_order", date(2026, 8, 1)) == []
    assert namen("sales_delivery", date(2025, 12, 31)) == []
    assert namen("sales_delivery", date(2026, 8, 1), ("BA-4712",)) == ["BA-4712_anleitung.pdf"]

    beilagen = p.beilagen(db, TID, "sales_delivery", date(2026, 8, 1), ["BA-4711"])
    anhaenge = p.anhaenge(db, TID, beilagen)
    assert [(n, d, m) for n, d, m in anhaenge] == [("BA-4711_anleitung.pdf", ANLEITUNG, "application/pdf"),
                                                   ("BA-4711_sdb4.pdf", SDB_NEU, "application/pdf")]
    assert p.beilagen_pruefen(beilagen) is None
    gross = [p.Beilage("x", "BA-1", "kennzeichnung", "k.pdf", 15 * 1048576, "a" * 64)] * 2
    assert "hoechstens 20 MB" in p.beilagen_pruefen(gross)


def test_datenbank_haelt_pruefsumme_und_unveraenderlichkeit(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    from app.services import artikel_pflichtdokumente as p

    _bestand(verbindung)
    db = _sitzung(verbindung)
    dok = p.hinterlegen(db, TID, "art-t1", "kennzeichnung", ANLEITUNG, "etikett.pdf", "pruefer")
    db.flush()

    def scheitert(sql: str, **werte) -> None:
        with verbindung.begin_nested() as sp:
            with pytest.raises(exc.DBAPIError):
                verbindung.execute(text(sql), {"t": TID, "id": dok["id"], **werte})
            sp.rollback()

    scheitert("UPDATE domain_inventory.artikel_pflichtdokumente SET inhalt = :x WHERE id = :id", x=SDB_NEU)
    scheitert("UPDATE domain_inventory.artikel_pflichtdokumente SET dateiname = 'anders.pdf' WHERE id = :id")
    scheitert("UPDATE domain_inventory.artikel_pflichtdokumente SET gueltig_ab = '2020-01-01' WHERE id = :id")
    scheitert("INSERT INTO domain_inventory.artikel_pflichtdokumente (tenant_id, artikel_id, dokumentart, bezeichnung, "
              "dateiname, inhalt, groesse, sha256, gueltig_ab, angelegt_von) VALUES (:t, 'art-t2', 'kennzeichnung', "
              "'x', 'x.pdf', :x, :n, :s, current_date, 't')", x=SDB_NEU, n=len(SDB_NEU), s="0" * 64)
    scheitert("INSERT INTO domain_inventory.artikel_pflichtdokumente (tenant_id, artikel_id, dokumentart, bezeichnung, "
              "dateiname, inhalt, groesse, sha256, gueltig_ab, angelegt_von) VALUES (:t, 'art-t2', 'kennzeichnung', "
              "'x', 'x.pdf', :x, :n, :s, current_date, 't')", x=b"kein pdf", n=8,
              s=hashlib.sha256(b"kein pdf").hexdigest())
    # erlaubt: Fassung beenden und Belegarten aendern
    verbindung.execute(text("UPDATE domain_inventory.artikel_pflichtdokumente SET gueltig_bis = current_date, "
                            "beilage_belegarten = ARRAY['sales_invoice'] WHERE id = :id"), {"id": dok["id"]})


def test_maske_fuehrt_register_und_aktionen():
    from app.core.screen_definitions_stamm import build_artikel_stamm

    definition = build_artikel_stamm()
    quellen = {q["key"]: q for q in definition["dataSources"]}
    assert quellen["pflichtdokumente"]["endpoint"] == "/api/v1/articles/{entity_id}/pflichtdokumente"
    aktionen = {a["key"]: a for a in definition["actions"]}
    datei = next(f for f in aktionen["pflichtdokument_hinterlegen"]["inputFields"] if f["key"] == "inhalt")
    assert datei["fileContent"] == {"encoding": "base64", "accept": [".pdf"], "maxBytes": 10485760}
    assert aktionen["pflichtdokument_beenden"]["commandEndpoint"].endswith("/pflichtdokumente/actions/beenden")
