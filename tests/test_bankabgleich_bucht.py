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
            for nr, art in (("1200", "asset"), ("1400", "asset"), ("1360", "asset")):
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
