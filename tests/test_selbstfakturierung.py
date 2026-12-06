"""Gutschriftsverfahren: vorherige Vereinbarung mit Gueltigkeit, steuerlicher Widerspruch (Steuer-Wave B3).

Vorgabe 03.12.2026, Abschnitt 4 und Testfaelle 23 (ohne vorherige Vereinbarung) und 24 (Widerspruch).
"""
from __future__ import annotations

import importlib.util
import os
import uuid
from datetime import date, datetime
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
TID = "00000000-0000-0000-0000-000000000001"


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
            vorhanden = conn.execute(text(
                "SELECT 1 FROM information_schema.columns WHERE table_schema = 'domain_finance' "
                "AND table_name = 'self_billing_invoices' AND column_name = 'widerspruch_am'")).scalar()
            if not vorhanden:  # ungemergte Migration nur in dieser zurueckgerollten Transaktion
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/selbstfakturierung_20261203.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            bp = f"bp-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                              "status, created_at, updated_at) VALUES (:bp, :t, :bp, 'Hof', 'active', now(), now())"),
                         {"bp": bp, "t": TID})
            conn.execute(text(
                "INSERT INTO domain_crm.business_partner_billing_configs (id, partner_id, self_billing_purchase, "
                "self_billing_sales, account_statement_print, account_statement_separate, account_statement_reprint, "
                "print_ad_text, shipping_expenses_enabled, bonus_eligible, remarkable_claim, vat_optimizer, tenant_id, "
                "gutschrift_vereinbart_am, gutschrift_gueltig_ab, gutschrift_gueltig_bis) VALUES (:id, :bp, true, "
                "false, false, false, false, false, false, false, false, false, :t, DATE '2026-03-01', "
                "DATE '2026-03-01', DATE '2026-12-31')"), {"id": str(uuid.uuid4()), "bp": bp, "t": TID})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), bp
        finally:
            tx.rollback()


def test_23_gutschrift_ohne_vorherige_vereinbarung_wird_abgelehnt(sitzung):
    from app.core.exceptions import ValidationFailedError
    from modules.agrar.services.tax_profile_service import require_self_billing_agreement

    db, bp = sitzung
    require_self_billing_agreement(db, TID, bp, date(2026, 8, 15))
    require_self_billing_agreement(db, TID, bp, datetime(2026, 8, 15, 9, 30))  # Lieferzeitpunkt als datetime
    with pytest.raises(ValidationFailedError, match="vorherige Vereinbarung"):
        require_self_billing_agreement(db, TID, bp, date(2026, 2, 20))  # Lieferung vor der Vereinbarung
    with pytest.raises(ValidationFailedError, match="gilt am 05.01.2027 nicht"):
        require_self_billing_agreement(db, TID, bp, date(2027, 1, 5))
    with pytest.raises(ValidationFailedError, match="fehlt"):
        require_self_billing_agreement(db, TID, f"bp-ohne-{uuid.uuid4().hex[:6]}", date(2026, 8, 15))


def test_24_widerspruch_nimmt_die_rechnungswirkung_ohne_ueberschreiben(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung.gutschrift import widerspruch_erfassen

    db, _bp = sitzung
    gs = f"sb-{uuid.uuid4().hex[:8]}"
    db.execute(text(
        "INSERT INTO domain_finance.self_billing_invoices (id, tenant_id, invoice_number, status, dispute_status, "
        "total_net_amount_eur, total_vat_amount_eur, total_gross_amount_eur, vat_rate_percent, einvoice_xml, "
        "created_at) VALUES (:id, :t, :nr, 'issued', 'none', 1000, 78, 1078, 7.8, '<xml/>', now())"),
        {"id": gs, "t": TID, "nr": f"GS-{gs}"})
    ergebnis = widerspruch_erfassen(db, TID, gs, "Menge und Preis nicht anerkannt", "lieferant-1")
    assert ergebnis["rechnungswirkung"] is False and ergebnis["vorsteuer_korrektur"] == "offen"
    zeile = db.execute(text("SELECT status, einvoice_xml, vorsteuer_korrektur, widerspruch_grund FROM "
                            "domain_finance.self_billing_invoices WHERE id = :id"), {"id": gs}).one()
    assert tuple(zeile) == ("issued", "<xml/>", "offen", "Menge und Preis nicht anerkannt")  # Dokument unveraendert
    with pytest.raises(ValidationFailedError, match="bereits Widerspruch"):
        widerspruch_erfassen(db, TID, gs, "nochmal")
    with pytest.raises(ValidationFailedError, match="Grund"):
        widerspruch_erfassen(db, TID, gs, "  ")


def test_widerspruch_fehlerzweige_und_protokoll_am_beleg(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.finance.steuerfindung.gutschrift import widerspruch_erfassen

    db, _bp = sitzung
    with pytest.raises(EntityNotFoundError):
        widerspruch_erfassen(db, TID, "gibt-es-nicht", "Grund")
    kopf = f"h-{uuid.uuid4().hex[:8]}"
    db.execute(text("INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, "
                    "document_date) VALUES (:id, :t, 'purchase_invoice', :nr, 'open', now())"),
               {"id": kopf, "t": TID, "nr": f"GS-{kopf}"})
    for gs, status in ((f"sb-e-{uuid.uuid4().hex[:6]}", "draft"), (f"sb-b-{uuid.uuid4().hex[:6]}", "booked")):
        db.execute(text(
            "INSERT INTO domain_finance.self_billing_invoices (id, tenant_id, invoice_number, status, dispute_status, "
            "total_net_amount_eur, total_vat_amount_eur, total_gross_amount_eur, vat_rate_percent, docflow_header_id, "
            "created_at) VALUES (:id, :t, :nr, :st, 'none', 1000, 78, 1078, 7.8, :kopf, now())"),
            {"id": gs, "t": TID, "nr": f"GS-{gs}", "st": status, "kopf": kopf})
        if status == "draft":
            with pytest.raises(ValidationFailedError, match="ausgestellte"):
                widerspruch_erfassen(db, TID, gs, "Grund")
        else:
            widerspruch_erfassen(db, TID, gs, "Preis nicht anerkannt", "lieferant-1")
            protokoll = db.execute(text("SELECT payload FROM domain_docflow.document_command_log WHERE header_id = :h "
                                        "AND command = 'gutschrift_widerspruch'"), {"h": kopf}).scalar()
            assert protokoll["gutschrift"] == gs and protokoll["vorsteuer"] == "78.00"


def test_widerspruch_endpunkt(monkeypatch):
    from app.api.v1.endpoints import self_billing
    from app.finance.steuerfindung import gutschrift

    aufrufe = []

    class Sitzung:
        def commit(self):
            aufrufe.append("commit")

    monkeypatch.setattr(gutschrift, "widerspruch_erfassen",
                        lambda db, t, gid, grund, von: aufrufe.append((t, gid, grund, von)) or {"gutschrift": gid})
    monkeypatch.setattr(self_billing, "_get_user_id_from_request", lambda request: "lieferant-1")
    antwort = self_billing.widerspruch("gs-1", self_billing._Widerspruch(grund="Menge falsch"), request=None,
                                       tenant_id="t", db=Sitzung())
    assert antwort == {"gutschrift": "gs-1"} and aufrufe == [("t", "gs-1", "Menge falsch", "lieferant-1"), "commit"]
