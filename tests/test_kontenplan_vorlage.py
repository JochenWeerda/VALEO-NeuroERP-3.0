"""Kontenplan-Vorlage je Mandant (Finanz-Wave D4a) - nur neutrale, erfundene Testdaten.

Geprueft: fuehrende Nullen, zwei Bilanzseiten, GuV-Codes in der Aktiva-Spalte, Konflikte, Wiederholungsimport,
Vorschlag neben bestehender Zuordnung, Auswahl je Mandant, Mandantentrennung, Freigabe.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import os
import uuid
import zipfile
from datetime import date
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]

CSV = (
    "Bilanz-Zuordnungen\n"
    "Sachkonto;Bilanz-Aktiva;Bilanz-Passiva;Bezeichnung Sachkonto\n"
    "7;11101;;Testkonto Software\n"
    "120;12302;23201;Testkonto Bank\n"
    "4711;31101;;Testkonto Erloes\n"
    "4712;;23430;Testkonto Verbindlichkeit\n"
    "4713;21205;21205;Testkonto Sonderfall\n"
    "4714;;;Testkonto ohne Code\n"
    "4711;31102;;Testkonto doppelt\n"
    "abc;11101;;keine Nummer\n"
)


def _ods(zeilen: list[list[str]]) -> bytes:
    """Minimale ODS-Datei mit Zahl- und Textzellen."""
    def zelle(w: str) -> str:
        if w.isdigit():
            return f'<table:table-cell office:value-type="float" office:value="{w}"><text:p>{w}</text:p></table:table-cell>'
        return f'<table:table-cell office:value-type="string"><text:p>{w}</text:p></table:table-cell>'
    reihen = "".join("<table:table-row>" + "".join(zelle(w) for w in z) + "</table:table-row>" for z in zeilen)
    inhalt = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content '
              'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
              'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
              'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet>'
              f'<table:table table:name="T">{reihen}</table:table></office:spreadsheet></office:body>'
              '</office:document-content>')
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        archiv.writestr("content.xml", inhalt)
    return puffer.getvalue()


def test_lesen_trennt_codes_und_erhaelt_fuehrende_nullen():
    from app.finance import kontenplan_vorlage as kv

    zeilen = {z.konto: z for z in kv.zeilen_lesen(kv.tabellenzeilen("x.csv", CSV.encode()))}
    assert zeilen["0007"].aktiva_code == "11101" and zeilen["0007"].pruefstatus == "geprueft"
    assert (zeilen["0120"].aktiva_code, zeilen["0120"].passiva_code, zeilen["0120"].pruefstatus) == (
        "12302", "23201", "offen")
    assert (zeilen["4711"].guv_code, zeilen["4711"].aktiva_code) == ("31101", None)  # GuV aus der Aktiva-Spalte
    assert zeilen["4711"].pruefstatus == "konflikt" and zeilen["4711"].quelle_zeile == 5  # zweite Fundstelle Z. 9
    assert zeilen["4712"].passiva_code == "23430" and zeilen["4712"].pruefstatus == "geprueft"
    assert zeilen["4713"].pruefstatus == "konflikt"  # 2xxxx in der Aktiva-Spalte wird nicht umgedeutet
    assert zeilen["4714"].pruefstatus == "offen"
    assert zeilen["abc"].pruefstatus == "konflikt"
    bericht = kv.probelauf(zeilen.values())
    assert (bericht["zeilen"], bericht["geprueft"], bericht["offen"], bericht["konflikt"]) == (7, 2, 2, 3)
    assert bericht["zwei_bilanzseiten"] == 2 and "Testkonto" not in str(bericht)  # nur Zahlen

    ods = _ods([["Kopf"], ["Sachkonto", "Bilanz-Aktiva", "Bilanz-Passiva", "Bezeichnung Sachkonto"],
                ["7", "11101", "", "Testkonto"]])
    assert kv.zeilen_lesen(kv.tabellenzeilen("x.ods", ods))[0].konto == "0007"
    assert kv.zeilen_lesen(kv.tabellenzeilen("x.ods", ods), kontolaenge=None)[0].konto == "7"


def test_falsche_datei_und_fehlender_kopf():
    from app.core.exceptions import ValidationFailedError
    from app.finance import kontenplan_vorlage as kv

    with pytest.raises(ValidationFailedError):
        kv.tabellenzeilen("x.xlsx", b"")
    with pytest.raises(ValidationFailedError):
        kv.zeilen_lesen([["Konto", "Name"]])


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
            if not conn.execute(text("SELECT to_regclass('domain_erp.kontenrahmen_vorlagen')")).scalar():
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/kontenplan_vorlage_20261204.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            test_t, echt_t = f"kt-{uuid.uuid4().hex[:8]}", f"ke-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) VALUES "
                              "(:a, :a, true, '{\"testmandant\": true}'::jsonb), (:b, :b, true, '{}'::jsonb)"),
                         {"a": test_t, "b": echt_t})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), test_t, echt_t
        finally:
            tx.rollback()


def _import(db, inhalt: str = CSV):
    from app.finance import kontenplan_vorlage as kv

    zeilen = kv.zeilen_lesen(kv.tabellenzeilen("x.csv", inhalt.encode()))
    return kv.importieren(db, zeilen, schluessel=f"test-{uuid.uuid4().hex[:6]}" if inhalt != CSV else "test-agrar",
                          name="Testvorlage", kontenrahmen="SKR03", quelle="x.csv", summe=kv.pruefsumme(inhalt.encode()))


def _konto(db, t, nr, name):
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                    "account_type, category, is_active, posting_blocked) VALUES (gen_random_uuid()::text, :t, :nr, "
                    ":n, 'asset', 'test', true, false)"), {"t": t, "nr": nr, "n": name})


def test_branchenvorlage_testmandant_uebernahme_und_protokoll(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.finance import kontenplan_vorlage as kv

    db, test_t, echt_t = sitzung
    erst = _import(db)
    assert erst["angelegt"] and _import(db) == {**erst, "angelegt": False}  # gleiche Datei, gleiche Version
    vid = erst["vorlage_id"]
    stichtag = date(2026, 1, 1)
    assert kv.ist_testmandant(db, test_t) and not kv.ist_testmandant(db, echt_t)

    with pytest.raises(ValidationFailedError):  # Entwurf nur in Testmandanten
        kv.uebernehmen(db, echt_t, vid, ["0120"], stichtag)

    _konto(db, test_t, "4712", "Eigene Bezeichnung")  # besteht: wird nie veraendert
    kanzlei = kv.zuordnung_erfassen(db, test_t, "0007", aktiva_code="11102", passiva_code=None, guv_code=None,
                                    gueltig_von=stichtag)
    kv.freigeben(db, test_t, [kanzlei], "test", "Kanzleivorgabe")
    v = {z["konto"]: z for z in kv.vergleich(db, test_t, vid, stichtag)}
    assert v["0007"]["status"] == "abweichend" and v["0120"]["status"] == "neu" and v["4712"]["im_kontenplan"]

    ergebnis = kv.uebernehmen(db, test_t, vid, ["0007", "0120", "4711", "4712", "4713", "4714", "9999"], stichtag, "t")
    assert ergebnis["konten_angelegt"] == ["0007", "0120"]
    assert ergebnis["zuordnungen"] == ["0120", "4712"]
    gruende = {u["konto"]: u["grund"] for u in ergebnis["uebersprungen"]}
    assert gruende["4711"].startswith("Konflikt") and gruende["4713"].startswith("Konflikt")
    assert gruende["4714"].startswith("Kontoart nicht ableitbar") and gruende["9999"] == "nicht in der Vorlage"
    assert "freigegeben" in gruende["0007"] and "anderer Bezeichnung" in gruende["4712"]
    assert db.execute(text("SELECT account_name FROM domain_erp.chart_of_accounts WHERE tenant_id = :t "
                           "AND account_number = '4712'"), {"t": test_t}).scalar() == "Eigene Bezeichnung"
    arten = dict(db.execute(text("SELECT account_number, account_type FROM domain_erp.chart_of_accounts "
                                 "WHERE tenant_id = :t AND account_number IN ('0007', '0120')"), {"t": test_t}).all())
    assert arten == {"0007": "asset", "0120": "asset"}
    protokoll = kv.uebernahmen(db, test_t)
    assert protokoll[0]["id"] == ergebnis["protokoll_id"] and protokoll[0]["gewaehlt"] == 7
    assert kv.uebernahmen(db, echt_t) == []

    entwurf = {z["konto"]: z for z in kv.zuordnungen(db, test_t, "entwurf")}
    assert entwurf["0120"]["ausweis"] == "wechsel" and entwurf["4712"]["ausweis"] == "fest"
    assert kv.aktuell(db, test_t, "0120", stichtag) is None  # Entwurf wirkt nicht
    assert kv.freigeben(db, test_t, [z["id"] for z in entwurf.values()], "test", "fachlich geprueft") == 2
    assert kv.aktuell(db, test_t, "0120", stichtag)["ausweis"] == "wechsel"
    with pytest.raises(ValidationFailedError):
        kv.freigeben(db, test_t, [entwurf["0120"]["id"]], "test", "nochmal")

    kv.vorlage_freigeben(db, vid, "test", "fachlich geprueft")  # danach fuer jeden Mandanten
    assert kv.uebernehmen(db, echt_t, vid, ["0120"], stichtag)["zuordnungen"] == ["0120"]
    assert {z["konto"] for z in kv.zuordnungen(db, echt_t)} == {"0120"}
    with pytest.raises(ValidationFailedError):
        kv.vorlage_freigeben(db, vid, "test", "schon freigegeben")
    zweite = _import(db, CSV.replace("Testkonto Bank", "Testkonto Bank neu"))
    assert zweite["angelegt"] and zweite["version"] == 1  # anderer Schluessel im Test, eigene Versionsreihe
    assert {v["id"] for v in kv.vorlagen(db)} >= {vid, zweite["vorlage_id"]}


def test_kontoart_und_eingabefehler(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.finance import kontenplan_vorlage as kv

    assert [kv.kontoart("1", None, None), kv.kontoart(None, "21101", None), kv.kontoart(None, "23101", None),
            kv.kontoart(None, None, "31101"), kv.kontoart(None, None, "36101"), kv.kontoart(None, None, None)] == [
        "asset", "equity", "liability", "revenue", "expense", None]
    db, test_t, _e = sitzung
    vid = _import(db)["vorlage_id"]
    for aufruf in (
        lambda: kv.uebernehmen(db, test_t, vid, [" "], date(2026, 1, 1)),
        lambda: kv.zuordnung_erfassen(db, test_t, "1", aktiva_code=None, passiva_code=None, guv_code=None,
                                      gueltig_von=date(2026, 1, 1)),
        lambda: kv.zuordnung_erfassen(db, test_t, "1", aktiva_code="1", passiva_code=None, guv_code=None,
                                      gueltig_von=date(2026, 1, 1), quelle="raten"),
        lambda: kv.zuordnung_erfassen(db, test_t, "1", aktiva_code="1", passiva_code=None, guv_code=None,
                                      gueltig_von=date(2026, 1, 1), ausweis="wechsel"),
        lambda: kv.zuordnung_erfassen(db, test_t, "1", aktiva_code="1", passiva_code="2", guv_code=None,
                                      gueltig_von=date(2026, 1, 1), ausweis="netto"),
        lambda: kv.freigeben(db, test_t, ["x"], "test", " "),
        lambda: kv.freigeben(db, test_t, [], "test", "Grund genug"),
        lambda: kv.vorlage_freigeben(db, vid, "test", " "),
    ):
        with pytest.raises(ValidationFailedError):
            aufruf()
    with pytest.raises(EntityNotFoundError):
        kv.vergleich(db, test_t, "gibt-es-nicht", date(2026, 1, 1))
    db.execute(text("UPDATE domain_erp.kontenrahmen_vorlagen SET status = 'gesperrt' WHERE id = :v"), {"v": vid})
    with pytest.raises(ValidationFailedError):
        kv.uebernehmen(db, test_t, vid, ["0120"], date(2026, 1, 1))


def test_wege(sitzung):
    from starlette.datastructures import Headers, UploadFile

    from app.api.v1.endpoints import kontenplan_vorlagen as ep
    from app.core.exceptions import ValidationFailedError

    db, test_t, _e = sitzung

    class Anfrage:
        headers: dict = {}
        state = type("S", (), {})()

    def datei(inhalt=CSV.encode()):
        return UploadFile(io.BytesIO(inhalt), filename="plan.csv", headers=Headers({}))

    bericht = asyncio.run(ep.probelauf(datei=datei(), kontolaenge=4))
    assert bericht["zeilen"] == 7 and len(bericht["pruefsumme"]) == 64
    with pytest.raises(ValidationFailedError):
        asyncio.run(ep.probelauf(datei=datei(b"x" * (ep.MAX_BYTES + 1)), kontolaenge=4))
    vid = _import(db)["vorlage_id"]
    assert any(v["id"] == vid for v in ep.liste(db=db)["items"])
    assert len(ep.vergleich(vid, am=None, tenant_id=test_t, db=db)["items"]) == 7
    ergebnis = ep.uebernehmen(vid, ep._Auswahl(konten=["0120"], gueltig_von=date(2026, 1, 1)), Anfrage(),
                              tenant_id=test_t, db=db)
    assert ergebnis["zuordnungen"] == ["0120"]
    assert ep.uebernahmen(tenant_id=test_t, db=db)["items"][0]["gewaehlt"] == 1
    eigene = ep.eigene_zuordnung(ep._Eigene(konto="0999", aktiva_code="12302", passiva_code="23201",
                                            ausweis="personenkonten", gueltig_von=date(2026, 1, 1)),
                                 tenant_id=test_t, db=db)["id"]
    ids = [z["id"] for z in ep.berichtszuordnungen(freigabe="entwurf", tenant_id=test_t, db=db)["items"]]
    assert eigene in ids
    assert ep.freigabe(ep._Freigabe(zuordnungen=ids, grund="fachlich geprueft"), Anfrage(), tenant_id=test_t,
                       db=db)["freigegeben"] == 2


def test_werkzeug(sitzung, tmp_path, capsys, monkeypatch):
    import contextlib
    import importlib

    werkzeug = importlib.import_module("scripts.kontenplan_vorlage_import")
    db, test_t, _e = sitzung
    monkeypatch.setattr(werkzeug, "_sitzung", lambda: contextlib.nullcontext(db))

    assert werkzeug.main(["--datei", str(WURZEL / "README.md")]) == 2  # nie aus dem Repository
    assert werkzeug.main([]) == 2 and werkzeug.main(["--datei", str(tmp_path / "fehlt.csv")]) == 2
    datei = tmp_path / "plan.csv"
    datei.write_text(CSV, encoding="utf-8")
    assert werkzeug.main(["--datei", str(datei)]) == 0
    assert '"zeilen": 7' in capsys.readouterr().out

    assert werkzeug.main(["--datei", str(datei), "--schreiben", "--schluessel", "test-werkzeug",
                          "--stand", "2019-01-29"]) == 0
    ausgabe = capsys.readouterr().out
    assert "Testkonto" not in ausgabe  # nur Zahlen
    vid = next(v["id"] for v in __import__("app.finance.kontenplan_vorlage", fromlist=["x"]).vorlagen(db)
               if v["schluessel"] == "test-werkzeug")
    assert werkzeug.main(["--uebernehmen", vid]) == 2
    assert werkzeug.main(["--uebernehmen", vid, "--mandant", test_t, "--ab", "2026-01-01"]) == 0
    assert '"konten_angelegt": 3' in capsys.readouterr().out  # 0007, 0120, 4712 (4714 ohne Code nicht)
    assert werkzeug.main(["--freigeben", vid, "--grund", "fachlich geprueft"]) == 0


def test_protokoll_ist_unveraenderlich(sitzung):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.finance import kontenplan_vorlage as kv

    db, test_t, _e = sitzung
    vid = _import(db)["vorlage_id"]
    pid = kv.uebernehmen(db, test_t, vid, ["0120"], date(2026, 1, 1))["protokoll_id"]
    for befehl in ("UPDATE domain_erp.kontenplan_uebernahmen SET gewaehlt = 0 WHERE id = :p",
                   "DELETE FROM domain_erp.kontenplan_uebernahmen WHERE id = :p"):
        with pytest.raises(DBAPIError, match="unveraenderlich"):
            with db.begin_nested():
                db.execute(text(befehl), {"p": pid})
