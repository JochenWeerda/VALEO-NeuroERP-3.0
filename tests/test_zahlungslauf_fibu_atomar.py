"""Zahlungslauf mit echter Hauptbuchbuchung - ohne Stub (Vorgabe 07.12.2026): scheitert die Buchung, bleiben OP-Ausgleich,
Zahlungslauf- und Positionsstatus und die Freigabe vollstaendig unveraendert. Zurueckgerollte Pruefstand-Transaktion,
synthetische Daten."""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

D = Decimal


@pytest.fixture()
def lauf():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.api.v1.endpoints import payment_runs
    from app.auth.deps import get_current_user
    from app.core.database import get_db
    from testgrenze import ersetze_mandant, pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"zl-{uuid.uuid4().hex[:8]}"
            ids = {"t": t, "run": f"run-{uuid.uuid4().hex[:12]}", "op": str(uuid.uuid4()), "item": str(uuid.uuid4())}
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), ids)
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerschluessel import richte_skr03_ein

            richte_skr03_ein(db, t)  # Kontenrahmen SKR03 mit 1600
            konten = {}
            for nr, art in (("1200", "asset"), ("1360", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            db.execute(text("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, "
                            "currency, balance, is_active, gl_account_id) VALUES (:id, :t, '1', 'Testbank', "
                            "'DE89370400440532013000', 'COBADEFFXXX', 'EUR', 0, true, :gl)"),
                       {"id": str(uuid.uuid4()), "t": t, "gl": konten["1200"]})
            # Echte, mit Vier Augen freigegebene Empfaenger-Bankverbindung (Z1) - kein Stub.
            db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                            "status, country, created_at, updated_at) VALUES ('L1', :t, 'L1', 'Testlieferant', "
                            "'active', 'DE', now(), now())"), ids)
            from app.finance import bankverbindungen as bv

            verbindung = bv.erfassen(db, t, bv.BankverbindungIn(partner_id="L1", iban="DE27100777770209299700",
                                                               gueltig_von=date(2026, 1, 1)), "erfasser")
            bv.freigeben(db, t, verbindung.id, "zweite-person")
            db.execute(text("INSERT INTO domain_erp.payment_runs (id, tenant_id, run_number, execution_date, "
                            "initiator_name, initiator_iban, initiator_bic, total_amount, payment_count, status) VALUES "
                            "(:run, :t, :run, DATE '2026-11-20', 'Test', 'DE89370400440532013000', 'COBADEFFXXX', 500, "
                            "1, 'approved')"), ids)
            db.execute(text("INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, konto_typ, offen, "
                            "op_status) VALUES (:op, :t, 'ER-ZL-1', 'kreditoren', 500, 'offen')"), ids)
            db.execute(text("INSERT INTO domain_erp.payment_run_items (id, tenant_id, payment_run_id, creditor_id, "
                            "creditor_name, iban, bic, amount, purpose, op_id, invoice_number) VALUES (:item, :t, :run, "
                            "'L1', 'Testlieferant', 'DE27100777770209299700', 'DEUTDEFF', 500, 'ER-ZL-1', :op, "
                            "'ER-ZL-1')"), ids)
            from app.services.finance_freigabe import ZahlungslaufFreigabe

            freigabe = ZahlungslaufFreigabe(db, t)
            antrag = freigabe.beantrage(ids["run"], "post", "erfasser", "Pruefstand")
            freigabe.entscheide(ids["run"], str(antrag["id"]), {"sub": "zweite-person", "roles": ["FINANCE_ADMIN"]},
                                True, "Geprueft")
            ids["approval"] = str(antrag["id"])
            db.commit()  # Sicherungspunkt; der Endpunkt rollt bei Fehlern nur seinen Versuch zurueck
            app = FastAPI()
            ersetze_mandant(app)
            app.include_router(payment_runs.router, prefix="/finance")
            app.dependency_overrides[get_db] = lambda: db
            app.dependency_overrides[get_current_user] = lambda: {"sub": "ausfuehrer", "roles": ["FINANCE_ADMIN"]}
            with TestClient(app) as client:
                yield db, client, ids
        finally:
            tx.rollback()


def _ausfuehren(client, ids):
    return client.post(f"/finance/payment-runs/{ids['run']}/execute", headers={"X-Tenant-ID": ids["t"]},
                       json={"executed_by": "ausfuehrer"})


def _stand(db, ids):
    from sqlalchemy import text

    return (db.execute(text("SELECT status FROM domain_erp.payment_runs WHERE id = :run"), ids).scalar(),
            D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :op"), ids).scalar())),
            db.execute(text("SELECT status FROM domain_erp.payment_run_items WHERE id = :item"), ids).scalar(),
            db.execute(text("SELECT status FROM domain_docflow.approvals WHERE id = :approval"), ids).scalar())


def test_scheitert_die_hauptbuchbuchung_bleibt_alles_unveraendert(lauf):
    from app.services.finance_period_service import FinancePeriodService

    db, client, ids = lauf
    FinancePeriodService(db, ids["t"]).close_period("2026-11", bediener="test")
    db.commit()
    antwort = _ausfuehren(client, ids)
    assert antwort.status_code == 422 and "gesperrt" in antwort.json()["detail"]
    assert _stand(db, ids) == ("approved", D("500.00"), "pending", "granted")


def test_ausfuehren_bucht_zahlungsauftrag_an_geldtransit(lauf):
    from sqlalchemy import text

    db, client, ids = lauf
    assert _ausfuehren(client, ids).status_code == 200
    assert _stand(db, ids) == ("executed", D("0.00"), "executed", "consumed")
    salden = {k: D(str(v)) for k, v in db.execute(text(
        "SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l "
        "JOIN domain_erp.journal_entries je ON je.id = l.journal_entry_id "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id "
        "WHERE je.tenant_id = :t AND je.status = 'posted' GROUP BY coa.account_number"), ids).all()}
    assert salden == {"1600": D("500.00"), "1360": D("-500.00")}  # Bank erst mit der Bankbestaetigung
    assert _ausfuehren(client, ids).status_code == 400  # kein zweiter Auftrag
