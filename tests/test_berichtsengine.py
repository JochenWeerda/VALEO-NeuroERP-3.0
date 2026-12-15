"""Berichts-Engine (Wave D4c): Formeln ohne eval, Zyklen, Doppelzaehlung, BWA-Entwurf, Import, Laeufe.

Synthetische Konten und Buchungen; der BWA-Entwurf ist ein fachlicher Vorschlag, kein L3-Original.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.exceptions import ValidationFailedError

WURZEL = Path(__file__).resolve().parents[1]
D = Decimal


def test_formeln_vorrang_klammern_und_division():
    from app.finance import berichtsengine as be

    werte = {"A": D("10"), "B": D("4"), "C": D("0"), "L": None}
    assert be.auswerten(be.parse("[A] + [B] * 2"), werte) == D("18")
    assert be.auswerten(be.parse("([A] + [B]) * 2"), werte) == D("28")
    assert be.auswerten(be.parse("-[A] - -[B]"), werte) == D("-6")
    assert be.auswerten(be.parse("[A] / [B]"), werte) == D("2.5")
    assert be.auswerten(be.parse("[A] / [C]"), werte) is None  # Division durch null: kein Wert
    assert be.auswerten(be.parse("[A] + [L]"), werte) is None
    assert be.auswerten(be.parse("1,5 * [B]"), werte) == D("6.0")
    assert be.verweise(be.parse("[A] - ([B] + [C])")) == {"A", "B", "C"}
    for kaputt in ("", "[A] +", "[A] [B]", "__import__('os')", "[A] ** 2", "([A]", "[A] )"):
        with pytest.raises(ValidationFailedError):
            be.parse(kaputt)


def test_reihenfolge_zyklen_und_pruefung():
    from app.finance import berichtsengine as be

    zeilen = [{"zeile": "A", "art": "konten"}, {"zeile": "S", "art": "formel", "formel": "[T] + [A]"},
              {"zeile": "T", "art": "formel", "formel": "[A] * 2", "bezug_zeile": "S"}]
    assert be.reihenfolge(zeilen) == ["T", "S"]
    zyklus = [{"zeile": "X", "art": "formel", "formel": "[Y]"}, {"zeile": "Y", "art": "formel", "formel": "[X]"}]
    assert any("Zyklus" in f for f in be.pruefe(zyklus, []))
    assert any("unbekannte" in f for f in be.pruefe([{"zeile": "X", "art": "formel", "formel": "[Q]"}], []))
    sel = [be.Selektor("A", "4000", "4199"), be.Selektor("B", "4100", "4299"),
           be.Selektor("A", "8000", "8999", "soll"), be.Selektor("C", "8000", "8999", "haben")]
    fehler = be.pruefe([{"zeile": z, "art": "konten"} for z in "ABC"] + [{"zeile": "F", "art": "formel",
                                                                          "formel": "[A]", "bezug_zeile": "Z"}], sel)
    assert any("4000-4199" in f and "4100-4299" in f for f in fehler)  # Ueberschneidung
    assert not any("8000-8999 (Zeile A) und 8000-8999 (Zeile C)" in f for f in fehler)  # soll/haben getrennt
    assert any("Bezugszeile Z" in f for f in fehler)
    assert any("keine Kontenzeile" in f for f in be.pruefe([{"zeile": "F", "art": "formel", "formel": "1"}],
                                                          [be.Selektor("F", "1", "2")]))
    s = be.Selektor("A", "4000", "4999", "soll")
    assert s.trifft("4100", D("5")) and not s.trifft("4100", D("-5")) and not s.trifft("41000", D("5"))
    assert be.pruefe(be.BWA_AGRAR_ENTWURF["zeilen"],
                     [be.Selektor(**x) for x in be.BWA_AGRAR_ENTWURF["selektoren"]]) == []


@pytest.fixture()
def sitzung():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            if not conn.execute(text("SELECT to_regclass('domain_erp.berichtsschemata')")).scalar():
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                spec = importlib.util.spec_from_file_location("m", WURZEL / "alembic/versions/berichtsschemata_20261205.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            t = f"be-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("1200", "asset"), ("8400", "revenue"), ("8730", "revenue"), ("3400", "expense"),
                            ("4120", "expense"), ("4530", "expense"), ("2100", "expense"), ("9990", "revenue")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            yield db, t, konten
        finally:
            tx.rollback()


def _buchung(db, t, konten, periode, zeilen):
    from sqlalchemy import text

    je = str(uuid.uuid4())
    tag = date.fromisoformat(periode + "-10")
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "description, status, period) VALUES (:id, :t, :nr, :d, :d, 'Test', 'posted', :p)"),
               {"id": je, "t": t, "nr": f"B-{uuid.uuid4().hex[:8]}", "d": tag, "p": periode})
    for i, (konto, soll, haben) in enumerate(zeilen, 1):
        db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                        "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                   {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll), "h": D(haben)})


def _buchungen(db, t, konten):
    _buchung(db, t, konten, "2026-01", [("1200", "1000", "0"), ("8400", "0", "1000")])  # Umsatz 1000
    _buchung(db, t, konten, "2026-01", [("8730", "20", "0"), ("1200", "0", "20")])  # Skonto gewaehrt 20
    _buchung(db, t, konten, "2026-01", [("3400", "600", "0"), ("1200", "0", "600")])  # Wareneinsatz 600
    _buchung(db, t, konten, "2026-02", [("4120", "150", "0"), ("4530", "50", "0"), ("2100", "10", "0"),
                                        ("1200", "0", "210")])


def test_bwa_entwurf_berechnung_drilldown_und_klaerung(sitzung):
    from app.finance import berichtsengine as be

    db, t, konten = sitzung
    _buchungen(db, t, konten)
    _buchung(db, t, konten, "2026-02", [("1200", "5", "0"), ("9990", "0", "5")])  # Erfolgskonto ohne Zeile
    sid = be.schema_anlegen(db, t, be.BWA_AGRAR_ENTWURF, date(2026, 1, 1))
    r = be.berechne(db, t, sid, "2026-01", "2026-02")
    w = {z["zeile"]: z for z in r["zeilen"]}
    assert (w["U"]["wert"], w["ES"]["wert"], w["SE"]["wert"], w["GL"]["wert"]) == (
        "1000.00", "-20.00", "0.00", "980.00")  # Skonto 8730 mindert als Erloesschmaelerung
    assert (w["WE"]["wert"], w["RE"]["wert"], w["PK"]["wert"], w["FZ"]["wert"]) == ("600.00", "380.00", "150.00",
                                                                                   "50.00")
    assert (w["GK"]["wert"], w["BE"]["wert"], w["NB"]["wert"], w["EV"]["wert"]) == ("200.00", "180.00", "-10.00",
                                                                                   "170.00")
    assert w["RE"]["prozent"] == "38.8" and w["PK"]["prozent"] == "39.5"  # PK bezogen auf den Rohertrag
    assert w["PK"]["konten"] == [{"konto": "4120", "saldo": "150.00"}]
    assert r["klaerungen"] == ["Erfolgskonto 9990 (-5.00) ist keiner Zeile zugeordnet."]
    assert r["abstimmung"]["nicht_zugeordnet"] == "-5.00"


def test_import_freigabe_version_und_lauf(sitzung):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.finance import berichtsengine as be

    db, t, konten = sitzung
    _buchungen(db, t, konten)
    sid = be.schema_anlegen(db, t, be.BWA_AGRAR_ENTWURF, date(2026, 1, 1))
    csv = ("zeile;konto_von;konto_bis;bedingung\nNB;9990;9990;haben\nXX;1;2;alle\nPK;41;4199;alle\n"
           "GL;1000;1000;alle\nNB;9990;9990;haben\n").encode()
    ergebnis = be.selektoren_importieren(db, t, sid, csv, "l3")
    assert ergebnis["uebernommen"] == 1 and len(ergebnis["abgelehnt"]) == 3 and ergebnis["pruefung"] == []
    assert any(s["herkunft"] == "l3" and s["von"] == "9990" for s in be.schema_lesen(db, t, sid)["selektoren"])

    be.freigeben(db, t, sid, "test", "fachlich geprueft")
    with pytest.raises(ValidationFailedError):
        be.selektoren_importieren(db, t, sid, csv, "l3")  # freigegeben: unveraenderlich
    with pytest.raises(ValidationFailedError):
        be.freigeben(db, t, sid, "test", "nochmal")
    neu = be.neue_version(db, t, sid, date(2026, 7, 1))
    lesen = be.schema_lesen(db, t, neu)
    assert lesen["version"] == 2 and lesen["status"] == "entwurf" and len(lesen["selektoren"]) == 15
    ueber = be.selektoren_importieren(db, t, neu, b"PK;4100;4500;alle\n", "kanzlei")
    assert any("ueberschneiden" in f for f in ueber["pruefung"])
    with pytest.raises(ValidationFailedError):
        be.freigeben(db, t, neu, "test", "nicht berechenbar")
    with pytest.raises(ValidationFailedError):
        be.berechne(db, t, neu, "2026-01", "2026-02")

    lauf = be.lauf_speichern(db, t, sid, "2026-01", "2026-02", "test")
    assert be.lauf_lesen(db, t, sid, lauf["lauf_id"]) == lauf
    from app.core.exceptions import EntityNotFoundError
    with pytest.raises(EntityNotFoundError):
        be.lauf_lesen(db, "fremder-testmandant", sid, lauf["lauf_id"])
    with pytest.raises(ValidationFailedError, match="Schemagültigkeit"):
        be.lauf_speichern(db, t, sid, "2025-12", "2026-01", "test")
    assert lauf["version"] == 1 and be.laeufe(db, t, sid)[0]["id"] == lauf["lauf_id"]
    with pytest.raises(DBAPIError, match="unveraenderlich"):
        with db.begin_nested():
            db.execute(text("DELETE FROM domain_erp.berichtslaeufe WHERE id = :l"), {"l": lauf["lauf_id"]})
    assert {s["id"] for s in be.schemata(db, t)} == {sid, neu}
    with pytest.raises(ValidationFailedError):
        be.selektoren_importieren(db, t, neu, b"", "geraten")
    with pytest.raises(ValidationFailedError):
        be.freigeben(db, t, neu, "test", " ")


def test_wege(sitzung):
    from starlette.datastructures import Headers, UploadFile

    from app.api.v1.endpoints import berichtsschemata as ep
    from app.core.exceptions import EntityNotFoundError

    db, t, konten = sitzung
    _buchungen(db, t, konten)

    class Anfrage:
        headers: dict = {}
        state = type("S", (), {"token_claims": {"sub": "synthetisch"}})()

    sid = ep.aus_vorlage("bwa-agrar", gueltig_von=date(2026, 1, 1), tenant_id=t, db=db)["id"]
    with pytest.raises(EntityNotFoundError):
        ep.aus_vorlage("gibt-es-nicht", gueltig_von=None, tenant_id=t, db=db)
    assert ep.liste(tenant_id=t, db=db)["items"][0]["id"] == sid
    assert ep.lesen(sid, tenant_id=t, db=db)["pruefung"] == []
    datei = UploadFile(io.BytesIO(b"NB;9990;9990;haben\n"), filename="bwa.csv", headers=Headers({}))
    assert asyncio.run(ep.selektoren(sid, datei=datei, herkunft="l3", tenant_id=t, db=db))["uebernommen"] == 1
    with pytest.raises(ValidationFailedError):
        gross = UploadFile(io.BytesIO(b"x" * (ep.MAX_BYTES + 1)), filename="bwa.csv", headers=Headers({}))
        asyncio.run(ep.selektoren(sid, datei=gross, herkunft="l3", tenant_id=t, db=db))
    assert ep.auswertung(sid, von="2026-01", bis="2026-02", tenant_id=t, db=db)["zeilen"][0]["wert"] == "1000.00"
    ep.freigabe(sid, ep._Freigabe(grund="fachlich geprueft"), Anfrage(), tenant_id=t, db=db)
    lauf = ep.lauf(sid, ep._Lauf(von="2026-01", bis="2026-02"), Anfrage(), tenant_id=t, db=db)
    assert ep.laeufe(sid, tenant_id=t, db=db)["items"][0]["id"] == lauf["lauf_id"]
    assert ep.neue_version(sid, gueltig_von=None, tenant_id=t, db=db)["id"] != sid

def test_schemafreigabe_schuetzt_positionen_und_laufzuordnung(sitzung):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from app.finance import berichtsengine as be

    db, tenant, _ = sitzung
    sid = be.schema_anlegen(db, tenant, be.BWA_AGRAR_ENTWURF, date(2026, 1, 1))
    with pytest.raises(ValidationFailedError, match="freigegebenes Schema"):
        be.lauf_speichern(db, tenant, sid, "2026-01", "2026-01", "test")
    be.freigeben(db, tenant, sid, "test", "synthetischer Freigabetest")
    with pytest.raises(DBAPIError, match="Schemaentwurf"), db.begin_nested():
        db.execute(text("UPDATE domain_erp.berichtszeilen SET vorzeichen = -vorzeichen WHERE schema_id = :s"),
                   {"s": sid})
    with pytest.raises(DBAPIError) as fehler, db.begin_nested():
        db.execute(text("""
            INSERT INTO domain_erp.berichtslaeufe(tenant_id, schema_id, schema_version, von, bis, ergebnis)
            VALUES ('anderer-synthetischer-mandant', :s, 1, '2026-01', '2026-01', '{}')
        """), {"s": sid})
    assert fehler.value.orig.pgcode == "23503"
