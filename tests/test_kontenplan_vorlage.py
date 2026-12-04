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


def test_werkzeug_liest_nichts_aus_dem_repository(tmp_path, capsys):
    import importlib

    werkzeug = importlib.import_module("scripts.kontenplan_vorlage_import")
    assert werkzeug.main(["--datei", str(WURZEL / "README.md")]) == 2
    datei = tmp_path / "plan.csv"
    datei.write_text(CSV, encoding="utf-8")
    assert werkzeug.main(["--datei", str(datei)]) == 0
    ausgabe = capsys.readouterr().out
    assert '"zeilen": 7' in ausgabe and "Testkonto" not in ausgabe
    assert werkzeug.main(["--datei", str(datei), "--schreiben"]) == 2  # ohne Mandant
    assert werkzeug.main(["--datei", str(tmp_path / "fehlt.csv")]) == 2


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
            if not conn.execute(text("SELECT to_regclass('domain_erp.konto_berichtszuordnungen')")).scalar():
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/kontenplan_vorlage_20261204.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            a, b = f"ka-{uuid.uuid4().hex[:8]}", f"kb-{uuid.uuid4().hex[:8]}"
            for t in (a, b):
                conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"),
                             {"t": t})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), a, b
        finally:
            tx.rollback()


def _import(db, t):
    from app.finance import kontenplan_vorlage as kv

    zeilen = kv.zeilen_lesen(kv.tabellenzeilen("x.csv", CSV.encode()))
    return kv.importieren(db, t, zeilen, name="Testvorlage", kontenrahmen="SKR03", quelle="x.csv",
                          summe=kv.pruefsumme(CSV.encode()), wer="test")


def test_import_wiederholbar_vergleich_auswahl_und_mandanten(sitzung):
    from app.core.exceptions import EntityNotFoundError
    from app.finance import kontenplan_vorlage as kv

    db, a, b = sitzung
    erst = _import(db, a)
    assert erst["angelegt"] and _import(db, a) == {**erst, "angelegt": False}  # gleiche Datei, gleiche Vorlage
    vid = erst["vorlage_id"]
    stichtag = date(2026, 1, 1)

    # Kanzleizuordnung fuer 0007 besteht schon und weicht ab - sie bleibt, bis der Mandant waehlt.
    kanzlei = kv.zuordnung_erfassen(db, a, "0007", aktiva_code="11102", passiva_code=None, guv_code=None,
                                    gueltig_von=stichtag)
    kv.freigeben(db, a, [kanzlei], "test", "Kanzleivorgabe")
    v = {z["konto"]: z for z in kv.vergleich(db, a, vid, stichtag)}
    assert v["0007"]["status"] == "abweichend" and v["0007"]["bestehend"]["quelle"] == "kanzlei"
    assert v["0120"]["status"] == "neu" and v["0120"]["vorschlag"]["passiva_code"] == "23201"
    assert not v["0120"]["im_kontenplan"]

    ergebnis = kv.uebernehmen(db, a, vid, ["0120", "4712", "4713", "9999", "0007"], stichtag)
    assert ergebnis["uebernommen"] == ["0120", "4712"]
    gruende = {u["konto"]: u["grund"] for u in ergebnis["uebersprungen"]}
    assert gruende["4713"].startswith("Konflikt") and gruende["9999"] == "nicht in der Vorlage"
    assert "freigegeben" in gruende["0007"]  # freigegebene Kanzleizuordnung wird nicht ueberschrieben
    assert kv.aktuell(db, a, "0007", stichtag)["aktiva_code"] == "11102"
    assert kv.aktuell(db, a, "0120", stichtag) is None  # Entwurf wirkt nicht
    assert kv.uebernehmen(db, a, vid, ["0120"], stichtag)["uebernommen"] == ["0120"]  # Entwurf erneut: gleich

    entwuerfe = [z["id"] for z in kv.zuordnungen(db, a, "entwurf")]
    assert kv.freigeben(db, a, entwuerfe, "test", "fachlich geprueft") == 2
    assert kv.aktuell(db, a, "0120", stichtag)["passiva_code"] == "23201"
    with pytest.raises(Exception):
        kv.freigeben(db, a, entwuerfe, "test", "nochmal")  # nur Entwuerfe

    # Mandant B sieht nichts von A und kann dasselbe Konto anders zuordnen.
    assert kv.vorlagen(db, b) == [] and kv.zuordnungen(db, b) == []
    with pytest.raises(EntityNotFoundError):
        kv.vergleich(db, b, vid, stichtag)
    kv.zuordnung_erfassen(db, b, "0120", aktiva_code="12301", passiva_code=None, guv_code=None,
                          gueltig_von=stichtag, quelle="manuell")
    assert {z["aktiva_code"] for z in kv.zuordnungen(db, b)} == {"12301"}
    assert kv.aktuell(db, a, "0120", stichtag)["aktiva_code"] == "12302"


def test_eingabefehler(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.finance import kontenplan_vorlage as kv

    db, a, _b = sitzung
    vid = _import(db, a)["vorlage_id"]
    for aufruf in (
        lambda: kv.uebernehmen(db, a, vid, [" "], date(2026, 1, 1)),
        lambda: kv.zuordnung_erfassen(db, a, "1", aktiva_code=None, passiva_code=None, guv_code=None,
                                      gueltig_von=date(2026, 1, 1)),
        lambda: kv.zuordnung_erfassen(db, a, "1", aktiva_code="1", passiva_code=None, guv_code=None,
                                      gueltig_von=date(2026, 1, 1), quelle="raten"),
        lambda: kv.freigeben(db, a, ["x"], "test", " "),
        lambda: kv.freigeben(db, a, [], "test", "Grund genug"),
    ):
        with pytest.raises(ValidationFailedError):
            aufruf()


def test_wege(sitzung):
    from starlette.datastructures import Headers, UploadFile

    from app.api.v1.endpoints import kontenplan_vorlagen as ep

    db, a, _b = sitzung

    class Anfrage:
        headers: dict = {}
        state = type("S", (), {})()

    def datei(name="plan.csv", inhalt=CSV.encode()):
        return UploadFile(io.BytesIO(inhalt), filename=name, headers=Headers({}))

    bericht = asyncio.run(ep.probelauf(datei=datei(), kontolaenge=4))
    assert bericht["zeilen"] == 7 and len(bericht["pruefsumme"]) == 64
    angelegt = asyncio.run(ep.importieren(Anfrage(), datei=datei(), name="Testvorlage", kontenrahmen="SKR03",
                                          quelle_stand=date(2019, 1, 29), kontolaenge=4, tenant_id=a, db=db))
    vid = angelegt["vorlage_id"]
    assert angelegt["angelegt"] and ep.liste(tenant_id=a, db=db)["items"][0]["quelle_stand"] == "2019-01-29"
    assert len(ep.vergleich(vid, am=None, tenant_id=a, db=db)["items"]) == 7
    assert ep.uebernehmen(vid, ep._Auswahl(konten=["0120"], gueltig_von=date(2026, 1, 1)), tenant_id=a,
                          db=db)["uebernommen"] == ["0120"]
    eigene = ep.eigene_zuordnung(ep._Eigene(konto="0999", guv_code="31101", gueltig_von=date(2026, 1, 1)),
                                 tenant_id=a, db=db)["id"]
    ids = [z["id"] for z in ep.berichtszuordnungen(freigabe="entwurf", tenant_id=a, db=db)["items"]]
    assert eigene in ids
    assert ep.freigabe(ep._Freigabe(zuordnungen=ids, grund="fachlich geprueft"), Anfrage(), tenant_id=a,
                       db=db)["freigegeben"] == 2
    from app.core.exceptions import ValidationFailedError

    with pytest.raises(ValidationFailedError):
        asyncio.run(ep.probelauf(datei=datei(inhalt=b"x" * (ep.MAX_BYTES + 1)), kontolaenge=4))
