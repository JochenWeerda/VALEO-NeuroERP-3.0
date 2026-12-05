"""Bilanzausweis nach freigegebenen Berichtszuordnungen (Wave D4b) - synthetische Konten und Buchungen.

Fest, Wechselkonto (Soll/Haben/Null), Sammelkonto brutto je Personenkonto (kreditorischer Debitor nicht saldiert),
Bilanzgleichheit, Klaerungen, Sperre des Abschlusses zum Geschaeftsjahresende.
"""
from __future__ import annotations

import importlib.util
import os
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
D = Decimal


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
            t = f"ba-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("1000", "asset"), ("1200", "asset"), ("1400", "asset"), ("1590", "asset"),
                            ("0800", "equity"), ("8400", "revenue")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, "
                                "account_name, account_type, category, is_active, posting_blocked) VALUES (:id, :t, "
                                ":nr, :nr, :art, 'test', true, false)"),
                           {"id": konten[nr], "t": t, "nr": nr, "art": art})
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
    for i, (konto, soll, haben, partner) in enumerate(zeilen, 1):
        db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                        "tenant_id, debit_amount, credit_amount, partner_konto) VALUES (:id, :je, :k, :n, :t, :s, "
                        ":h, :pk)"),
                   {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll),
                    "h": D(haben), "pk": partner})


def _zuordnungen(db, t, *eintraege):
    from app.finance import kontenplan_vorlage as kv

    ids = [kv.zuordnung_erfassen(db, t, konto, aktiva_code=a, passiva_code=p, guv_code=None,
                                 gueltig_von=date(2026, 1, 1), quelle="manuell", ausweis=ausweis)
           for konto, a, p, ausweis in eintraege]
    kv.freigeben(db, t, ids, "test", "Testzuordnung")


def _grundfall(db, t, konten):
    _zuordnungen(db, t, ("1000", "12301", None, "fest"), ("1200", "12302", "23201", "wechsel"),
                 ("1400", "12205", "23430", "personenkonten"), ("0800", None, "21101", "fest"))
    _buchung(db, t, konten, "2026-01", [("1000", "500", "0", None), ("1200", "500", "0", None),
                                        ("0800", "0", "1000", None)])
    _buchung(db, t, konten, "2026-02", [("1400", "300", "0", "D1"), ("8400", "0", "300", None)])
    _buchung(db, t, konten, "2026-03", [("1200", "50", "0", None), ("1400", "0", "50", "D2")])


def test_verfahren_brutto_und_bilanzgleichheit(sitzung):
    from app.finance.bilanzausweis import AKTIVA, PASSIVA, bilanzausweis

    db, t, konten = sitzung
    _grundfall(db, t, konten)
    a = bilanzausweis(db, t, "2026-03")
    pos = {(p.seite, p.code): p for p in a.positionen.values()}
    assert pos[(AKTIVA, "12301")].betrag == D("500.00")
    assert pos[(AKTIVA, "12302")].betrag == D("550.00")  # Bank im Soll -> aktiv
    assert pos[(AKTIVA, "12205")].betrag == D("300.00")  # Debitor D1
    assert pos[(PASSIVA, "23430")].betrag == D("50.00")  # kreditorischer Debitor D2 - nicht mit D1 saldiert
    assert [x.personenkonto for x in pos[(PASSIVA, "23430")].anteile] == ["D2"]
    assert pos[(PASSIVA, "21101")].betrag == D("1000.00") and a.jahresergebnis == D("300.00")
    assert (a.summe_aktiva, a.summe_passiva) == (D("1350.00"), D("1350.00"))
    assert a.ausgeglichen and a.abschlussfaehig and a.klaerungen == [] and a.zuordnungen_genutzt == 4
    d = a.als_dict()
    assert d["abschlussfaehig"] is True and any(p["code"] == "23430" for p in d["positionen"])


def test_wechselkonto_haben_und_null(sitzung):
    from app.finance.bilanzausweis import AKTIVA, PASSIVA, bilanzausweis

    db, t, konten = sitzung
    _zuordnungen(db, t, ("1200", "12302", "23201", "wechsel"), ("1000", "12301", None, "fest"))
    _buchung(db, t, konten, "2026-01", [("1000", "800", "0", None), ("1200", "0", "800", None)])  # Bank ueberzogen
    a = bilanzausweis(db, t, "2026-01")
    pos = {(p.seite, p.code): p.betrag for p in a.positionen.values()}
    assert pos == {(AKTIVA, "12301"): D("800.00"), (PASSIVA, "23201"): D("800.00")}
    _buchung(db, t, konten, "2026-02", [("1200", "800", "0", None), ("1000", "0", "800", None)])
    a = bilanzausweis(db, t, "2026-02")
    assert a.positionen == {} or all(p.betrag == D("0.00") for p in a.positionen.values())  # Null: kein Ausweis
    assert a.ausgeglichen


def test_klaerungen_blockieren_abschluss(sitzung):
    from app.finance.bilanzausweis import NICHT_ZUGEORDNET, abschluss_blocker, bilanzausweis
    from app.services.finance_period_service import FinancePeriodService, PeriodError

    db, t, konten = sitzung
    _grundfall(db, t, konten)
    _buchung(db, t, konten, "2026-12", [("1590", "20", "0", None), ("1400", "0", "20", None)])  # ohne Personenkonto
    a = bilanzausweis(db, t, "2026-12")
    assert not a.abschlussfaehig and a.ausgeglichen
    assert any("1590" in k and "keine freigegebene" in k for k in a.klaerungen)
    assert any("1400" in k and "ohne Personenkonto" in k for k in a.klaerungen)
    assert any(p.code == NICHT_ZUGEORDNET for p in a.positionen.values())
    assert abschluss_blocker(db, t, "2026-12") and abschluss_blocker(db, t, "2026-06") == []  # nur Jahresende
    with pytest.raises(PeriodError, match="Bilanzausweis nicht abschlussfaehig"):
        FinancePeriodService(db, t).close_period("2026-12", bediener="test", force=True)


def test_ohne_zuordnungen_bleibt_abschluss_unveraendert_und_fester_ausweis_braucht_einen_code(sitzung):
    from app.finance.bilanzausweis import abschluss_blocker, bilanzausweis, nutzt_berichtszuordnungen

    db, t, konten = sitzung
    _buchung(db, t, konten, "2026-12", [("1000", "10", "0", None), ("0800", "0", "10", None)])
    assert not nutzt_berichtszuordnungen(db, t) and abschluss_blocker(db, t, "2026-12") == []
    _zuordnungen(db, t, ("1000", "12301", "23201", "fest"))  # zwei Codes, aber fest
    a = bilanzausweis(db, t, "2026-12")
    assert any("genau einen Bilanzcode" in k for k in a.klaerungen)


def test_leseweg(sitzung):
    from fastapi import HTTPException

    from app.api.v1.endpoints import financial_reports as ep

    db, t, konten = sitzung
    _grundfall(db, t, konten)
    ergebnis = ep.get_balance_sheet_ausweis(period="2026-03", tenant_id=t, db=db)
    assert ergebnis["summe_aktiva"] == "1350.00" and ergebnis["abschlussfaehig"] is True
    with pytest.raises(HTTPException):
        ep.get_balance_sheet_ausweis(period="2026-13", tenant_id=t, db=db)


def test_fehlende_tabelle_blockiert_abschluss():
    from app.core.exceptions import ValidationFailedError
    from app.finance.bilanzausweis import abschluss_blocker, nutzt_berichtszuordnungen

    class Ergebnis:
        def scalar(self):
            return None

    class OhneTabelle:
        def execute(self, *_a, **_k):
            return Ergebnis()

    with pytest.raises(ValidationFailedError, match="Berichtszuordnungen fehlt"):
        nutzt_berichtszuordnungen(OhneTabelle(), "t")
    with pytest.raises(ValidationFailedError, match="Berichtszuordnungen fehlt"):
        abschluss_blocker(OhneTabelle(), "t", "2026-12")
