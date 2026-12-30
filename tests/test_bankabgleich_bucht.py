"""Z3 (07.12.2026): der Bankabgleich bucht - Bank an Forderung bzw. Verbindlichkeit an Bank in der Transaktion des
OP-Ausgleichs; ein ausgefuehrter Zahlungslauf wird mit der Bankbelastung bestaetigt (Geldtransit an Bank), genau
einmal. Pruefstand, zurueckgerollt, synthetische Daten."""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

D = Decimal


@pytest.fixture()
def bank():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"ba-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerschluessel import richte_skr03_ein

            richte_skr03_ein(db, t)
            konten = {}
            for nr, art in (("1200", "asset"), ("1400", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            konto = str(uuid.uuid4())
            db.execute(text("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, "
                            "currency, balance, is_active, gl_account_id) VALUES (:id, :t, '1', 'Testbank', "
                            "'DE02120300000000202051', 'BYLADEM1001', 'EUR', 0, true, :gl)"),
                       {"id": konto, "t": t, "gl": konten["1200"]})
            auszug = str(uuid.uuid4())
            db.execute(text("INSERT INTO domain_erp.bank_statements (id, tenant_id, bank_account_id, account_iban, "
                            "statement_date, format, status) VALUES (:id, :t, :k, 'DE02120300000000202051', "
                            "DATE '2026-12-10', 'camt053', 'imported')"), {"id": auszug, "t": t, "k": konto})
            for op, typ, betrag in (("AR-B-1", "debitoren", 500), ("ER-B-1", "kreditoren", 200)):
                db.execute(text("INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, konto_typ, betrag, "
                                "offen, op_status, waehrung) VALUES (:id, :t, :nr, :typ, :b, :b, 'offen', 'EUR')"),
                           {"id": f"{t}-{op}", "t": t, "nr": op, "typ": typ, "b": betrag})
            db.commit()
            yield db, t, auszug
        finally:
            tx.rollback()


def _zeile(db, t, auszug, betrag, nr):
    from sqlalchemy import text

    zeile = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.bank_statement_lines (id, tenant_id, statement_id, line_number, booking_date, "
                    "value_date, amount, currency, reference, status) VALUES (:id, :t, :s, :n, DATE '2026-12-10', "
                    "DATE '2026-12-10', :b, 'EUR', :r, 'UNMATCHED')"),
               {"id": zeile, "t": t, "s": auszug, "n": nr, "b": betrag, "r": f"Ref {nr}"})
    return zeile


def _salden(db, t):
    from sqlalchemy import text

    return {k: D(str(v)) for k, v in db.execute(text(
        "SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l "
        "JOIN domain_erp.journal_entries je ON je.id = l.journal_entry_id "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id "
        "WHERE je.tenant_id = :t AND je.status = 'posted' GROUP BY coa.account_number"), {"t": t}).all() if v}


def _abgleich(db, t, zeile, op):
    from sqlalchemy import text

    from app.api.v1.endpoints.payment_matching import _apply_bank_line_match

    line = db.execute(text("SELECT id, amount, currency, status, matched_op_id FROM domain_erp.bank_statement_lines "
                           "WHERE id = :id"), {"id": zeile}).mappings().one()
    return _apply_bank_line_match(db, t, dict(line), op)


def test_abgleich_bucht_eingang_und_ausgang(bank):
    db, t, auszug = bank
    _abgleich(db, t, _zeile(db, t, auszug, 500, 1), f"{t}-AR-B-1")
    _abgleich(db, t, _zeile(db, t, auszug, -200, 2), f"{t}-ER-B-1")
    assert _salden(db, t) == {"1200": D("300.00"), "1400": D("-500.00"), "1600": D("200.00")}


def test_scheitert_die_buchung_wird_nichts_ausgeziffert(bank):
    from sqlalchemy import text

    from app.services.finance_period_service import FinancePeriodService

    db, t, auszug = bank
    FinancePeriodService(db, t).close_period("2026-12", bediener="test")
    db.commit()
    zeile = _zeile(db, t, auszug, 500, 1)
    db.commit()
    with pytest.raises(HTTPException) as abgelehnt:
        with db.begin_nested():
            _abgleich(db, t, zeile, f"{t}-AR-B-1")
    assert abgelehnt.value.status_code == 422
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :id"),
                            {"id": f"{t}-AR-B-1"}).scalar())) == D("500")
    assert db.execute(text("SELECT status FROM domain_erp.bank_statement_lines WHERE id = :id"),
                      {"id": zeile}).scalar() == "UNMATCHED"


def test_zahlungslauf_wird_mit_der_bankbelastung_bestaetigt_genau_einmal(bank):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.zahlungsbuchung import buche_zahlungslauf, zahlungslauf_bestaetigen

    db, t, auszug = bank
    lauf = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.payment_runs (id, tenant_id, run_number, execution_date, initiator_name, "
                    "initiator_iban, initiator_bic, total_amount, payment_count, status) VALUES (:id, :t, 'ZL-B-1', "
                    "DATE '2026-12-08', 'Test', 'DE02120300000000202051', 'BYLADEM1001', 200, 1, 'executed')"),
               {"id": lauf, "t": t})
    buche_zahlungslauf(db, t, laufnummer="ZL-B-1", tag=date(2026, 12, 8), bediener="test",
                       posten=[{"amount": D("200"), "invoice_number": "ER-B-1", "creditor_id": "L1"}])
    assert _salden(db, t) == {"1600": D("200.00"), "1360": D("-200.00")}
    with pytest.raises(ValidationFailedError, match="passt nicht"):  # abgelehnte/abweichende Ueberweisung
        zahlungslauf_bestaetigen(db, t, lauf, _zeile(db, t, auszug, -150, 3), "test")
    zeile = _zeile(db, t, auszug, -200, 4)
    zahlungslauf_bestaetigen(db, t, lauf, zeile, "test")
    assert _salden(db, t) == {"1600": D("200.00"), "1200": D("-200.00")}  # Geldtransit ausgeglichen
    assert db.execute(text("SELECT status FROM domain_erp.payment_runs WHERE id = :id"), {"id": lauf}).scalar() == "confirmed"
    with pytest.raises(ConflictError):
        zahlungslauf_bestaetigen(db, t, lauf, _zeile(db, t, auszug, -200, 5), "test")


def _lauf(db, t, summe=200, status="executed"):
    from sqlalchemy import text

    lauf = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.payment_runs (id, tenant_id, run_number, execution_date, initiator_name, "
                    "initiator_iban, initiator_bic, total_amount, payment_count, status) VALUES (:id, :t, :nr, "
                    "DATE '2026-12-08', 'Test', 'DE02120300000000202051', 'BYLADEM1001', :s, 1, :st)"),
               {"id": lauf, "t": t, "nr": f"ZL-{lauf[:6]}", "s": summe, "st": status})
    return lauf


def test_endpunkt_bankbestaetigung_und_fehlercodes(bank):
    import asyncio

    from app.api.v1.endpoints.payment_runs import BankBestaetigung, bank_confirm_payment_run
    from app.finance.zahlungsbuchung import buche_zahlungslauf

    db, t, auszug = bank
    nutzer = {"sub": "pruefer", "roles": ["FINANCE_ADMIN"]}
    lauf = _lauf(db, t)
    buche_zahlungslauf(db, t, laufnummer="ZL-E-1", tag=date(2026, 12, 8), bediener="test",
                       posten=[{"amount": D("200"), "invoice_number": "ER-B-1", "creditor_id": "L1"}])
    zeile = _zeile(db, t, auszug, -200, 7)
    entwurf_lauf = _lauf(db, t, status="approved")
    db.commit()  # Sicherungspunkt: der Endpunkt rollt bei Fehlern nur seinen eigenen Versuch zurueck

    def bestaetigen(run, line):
        return asyncio.run(bank_confirm_payment_run(run, BankBestaetigung(line_id=line), tenant_id=t, db=db, user=nutzer))

    with pytest.raises(HTTPException) as fehlt:
        bestaetigen(str(uuid.uuid4()), zeile)
    assert fehlt.value.status_code == 404
    with pytest.raises(HTTPException) as entwurf:
        bestaetigen(entwurf_lauf, zeile)
    assert entwurf.value.status_code == 409
    ergebnis = bestaetigen(lauf, zeile)
    assert (ergebnis.status, ergebnis.run_id) == ("confirmed", lauf)
    with pytest.raises(HTTPException) as doppelt:
        bestaetigen(lauf, zeile)
    assert doppelt.value.status_code == 409


def test_klaerungen_der_bestaetigung(bank):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
    from app.finance import zahlungsbuchung as zb

    db, t, auszug = bank
    lauf = _lauf(db, t)
    with pytest.raises(EntityNotFoundError):
        zb.zahlungslauf_bestaetigen(db, t, lauf, str(uuid.uuid4()), "test")
    vergeben = _zeile(db, t, auszug, -200, 8)
    db.execute(text("UPDATE domain_erp.bank_statement_lines SET status = 'MATCHED' WHERE id = :id"), {"id": vergeben})
    with pytest.raises(ConflictError, match="schon zugeordnet"):
        zb.zahlungslauf_bestaetigen(db, t, lauf, vergeben, "test")
    with pytest.raises(ValidationFailedError, match="Kontoauszug nicht gefunden"):
        zb.bankkonto_des_auszugs(db, t, str(uuid.uuid4()))
    assert zb.bankkonto_des_auszugs(db, t, auszug) == "1200"
    db.execute(text("DELETE FROM domain_shared.system_properties WHERE tenant_id = :t"), {"t": t})
    with pytest.raises(ValidationFailedError, match="Kreditorenkonto"):
        zb.buche_zahlungsausgang(db, t, rechnungsnr="ER-X", lieferant_id=None, betrag=D("1"), tag=date(2026, 12, 10),
                                 bankkonto="1200", bediener="test")


def test_zweiter_abgleichsweg_delegiert_und_bucht(bank):
    import asyncio
    from types import SimpleNamespace

    from sqlalchemy import text

    from app.api.v1.endpoints.auto_matching import apply_match

    db, t, auszug = bank
    zeile = _zeile(db, t, auszug, 500, 9)
    db.commit()
    anfrage = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "abgleicher"}))
    ergebnis = asyncio.run(apply_match(zeile, op_id=f"{t}-AR-B-1", tenant_id=t, db=db, request=anfrage))
    assert ergebnis["status"] == "ok" and ergebnis["match"]["match_type"] == "FULL"
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :id"),
                            {"id": f"{t}-AR-B-1"}).scalar())) == D("0")
    assert _salden(db, t) == {"1200": D("500.00"), "1400": D("-500.00")}
    with pytest.raises(HTTPException) as fehlt:
        asyncio.run(apply_match(str(uuid.uuid4()), op_id=f"{t}-AR-B-1", tenant_id=t, db=db, request=anfrage))
    assert fehlt.value.status_code == 404


@pytest.mark.usefixtures("require_db")
@pytest.mark.parametrize("invoice,amount,account", [
    ("ER-B-1", -100, "1600"),
    ("AR-B-1", 250, "1400"),
])
def test_gleiche_betraege_je_bankzeile_genau_einmal(bank, invoice, amount, account):
    import asyncio

    from sqlalchemy import text

    from app.api.v1.endpoints.payment_matching import match_payment

    db, tenant, statement = bank
    op = f"{tenant}-{invoice}"
    lines = [_zeile(db, tenant, statement, amount, nr) for nr in (1, 2)]
    db.commit()

    def match(line):
        return asyncio.run(match_payment(payment_id=line, op_id=op, tenant_id=tenant, db=db))

    def verify(count):
        row = db.execute(text(
            "SELECT offen, op_status, (SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id=:t) "
            "FROM domain_erp.offene_posten WHERE tenant_id=:t AND id=:op"
        ), {"t": tenant, "op": op}).one()
        assert tuple(row) == (abs(amount) * (2 - count), "teilweise" if count == 1 else "geschlossen", count)
        assert _salden(db, tenant) == {"1200": D(amount * count), account: D(-amount * count)}

    for count, line in enumerate(lines, start=1):
        assert match(line).match_type == ("PARTIAL" if count == 1 else "FULL")
        verify(count)
        assert match(line).matched_op_id == op
        verify(count)
    assert match(lines[0]).matched_op_id == op
    verify(2)
