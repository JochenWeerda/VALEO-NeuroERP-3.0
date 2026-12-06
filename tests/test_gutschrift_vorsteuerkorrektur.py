"""Vorsteuerkorrektur nach Widerspruch gegen eine Gutschrift (Steuer-Wave D3d) - synthetische Daten.

§ 14 Abs. 2 Satz 3 UStG; Widerspruch wirkt ex nunc (BFH XI R 41/20), Berichtigung im Zeitraum des Widerspruchs
(Abschn. 14.3 Abs. 4 UStAE). Die Gutschrift und ihre Buchung bleiben unveraendert.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import ValidationFailedError

D = Decimal


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            # In der CI ist die Migration eingespielt (kein DDL). Lokal ohne sie: Spalte nur in der zurueckgerollten
            # Transaktion mit kurzem lock_timeout - nie ein wartendes ALTER (CI-Haenger #201).
            if not conn.execute(text("SELECT 1 FROM information_schema.columns WHERE table_schema = 'domain_finance' "
                                     "AND table_name = 'self_billing_invoices' "
                                     "AND column_name = 'vorsteuer_korrektur_journal_id'")).scalar():
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                conn.execute(text("ALTER TABLE domain_finance.self_billing_invoices "
                                  "ADD COLUMN vorsteuer_korrektur_journal_id varchar(36)"))
            t = f"vk-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("3400", "expense"), ("1576", "asset"), ("1600", "liability"), ("1590", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            db.execute(text(
                "INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, debit_account, active, "
                "gueltig_von) VALUES (gen_random_uuid()::text, :t, 'VK', 'Vorsteuer Test', 19, '1576', true, "
                "'2026-01-01')"), {"t": t})
            yield db, t, konten
        finally:
            tx.rollback()


def _gutschrift(db, t, konten, gebucht=True):
    from sqlalchemy import text

    gs, je = str(uuid.uuid4()), None
    if gebucht:
        je = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                        "description, status, period) VALUES (:id, :t, :nr, :d, :d, 'Gutschrift', 'posted', '2026-10')"),
                   {"id": je, "t": t, "nr": f"GS-{gs[:8]}", "d": date(2026, 10, 5)})
        for i, (konto, soll, haben) in enumerate((("3400", "1000", "0"), ("1576", "190", "0"), ("1600", "0", "1190")), 1):
            db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                            "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                       {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll),
                        "h": D(haben)})
    db.execute(text(
        "INSERT INTO domain_finance.self_billing_invoices (id, tenant_id, invoice_number, status, dispute_status, "
        "total_net_amount_eur, total_vat_amount_eur, total_gross_amount_eur, vat_rate_percent, journal_entry_id, "
        "created_at) VALUES (:id, :t, :nr, 'issued', 'none', 1000, 190, 1190, 19, :je, now())"),
        {"id": gs, "t": t, "nr": f"GS-{gs[:8]}", "je": je})
    return gs, je


def test_korrektur_im_zeitraum_des_widerspruchs(sitzung):
    from sqlalchemy import text

    from app.finance.steuerfindung.gutschrift import vorsteuer_korrigieren, widerspruch_erfassen
    from app.finance.ustva import kontensalden

    db, t, konten = sitzung
    gs, je = _gutschrift(db, t, konten)
    with pytest.raises(ValidationFailedError, match="Ohne Widerspruch"):
        vorsteuer_korrigieren(db, t, gs, "1590")
    widerspruch_erfassen(db, t, gs, "Steuerausweis nicht anerkannt", "lieferant-1")
    am = db.execute(text("SELECT widerspruch_am FROM domain_finance.self_billing_invoices WHERE id = :id"),
                    {"id": gs}).scalar()
    for falsch, muster in (("", "Gegenkonto"), ("1576", "kein Vorsteuerkonto")):
        with pytest.raises(ValidationFailedError, match=muster):
            vorsteuer_korrigieren(db, t, gs, falsch)

    ergebnis = vorsteuer_korrigieren(db, t, gs, "1590", "buchhaltung")
    assert ergebnis["korrigiert"] == {"1576": "190.00"} and ergebnis["journal_id"]
    periode = am.strftime("%Y-%m")
    kopf = db.execute(text("SELECT period, status, source FROM domain_erp.journal_entries WHERE id = :j"),
                      {"j": ergebnis["journal_id"]}).one()
    assert tuple(kopf) == (periode, "posted", "gutschrift_widerspruch")  # ex nunc: Zeitraum des Widerspruchs
    salden = kontensalden(db, t, [periode])
    assert salden["1576"] == (D("0"), D("190.00")) and salden["1590"] == (D("190.00"), D("0"))
    assert kontensalden(db, t, ["2026-10"])["1576"] == (D("190.00"), D("0"))  # Gutschriftbuchung unveraendert
    zeile = db.execute(text("SELECT vorsteuer_korrektur, vorsteuer_korrektur_journal_id, journal_entry_id "
                            "FROM domain_finance.self_billing_invoices WHERE id = :id"), {"id": gs}).one()
    assert tuple(zeile) == ("erledigt", ergebnis["journal_id"], je)
    with pytest.raises(ValidationFailedError, match="nicht offen"):
        vorsteuer_korrigieren(db, t, gs, "1590")


def test_ungebuchte_gutschrift_und_leseweg(sitzung):
    from app.api.v1.endpoints import self_billing as ep
    from app.finance.steuerfindung.gutschrift import vorsteuer_korrigieren, widerspruch_erfassen

    db, t, konten = sitzung
    gs, _je = _gutschrift(db, t, konten, gebucht=False)
    widerspruch_erfassen(db, t, gs, "Preis nicht anerkannt")
    ergebnis = vorsteuer_korrigieren(db, t, gs, "1590")
    assert ergebnis["journal_id"] is None and "nichts zu buchen" in ergebnis["hinweis"]

    gs2, _ = _gutschrift(db, t, konten)
    widerspruch_erfassen(db, t, gs2, "Steuerausweis nicht anerkannt")
    with pytest.raises(ValidationFailedError):
        vorsteuer_korrigieren(db, t, gs2, "9999")  # Gegenkonto nicht im Kontenplan

    class Anfrage:
        headers: dict = {}
        state = type("S", (), {})()

    antwort = ep.vorsteuerkorrektur(gs2, ep._Vorsteuerkorrektur(gegenkonto="1590"), Anfrage(), tenant_id=t, db=db)
    assert antwort["vorsteuer_korrektur"] == "erledigt"
