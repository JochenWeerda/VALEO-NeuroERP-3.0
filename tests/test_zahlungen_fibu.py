"""Zahlungen in der Fibu (Entscheidung 07.12.2026): Zahlungseingang bucht Bank an Forderung, der Zahlungslauf
Verbindlichkeit an Bank; Skonto bleibt Klaerung. Synthetische Konten, alles in einer zurueckgerollten Transaktion."""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

D = Decimal


@pytest.fixture()
def fibu():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"zf-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerschluessel import KONTENRAHMEN_SCHLUESSEL

            db.execute(text("INSERT INTO domain_shared.system_properties (id, tenant_id, property_key, property_value) "
                            "VALUES (:id, :t, :k, 'SKR03')"),
                       {"id": str(uuid.uuid4()), "t": t, "k": KONTENRAHMEN_SCHLUESSEL})
            konten = {}
            for nr, art in (("1200", "asset"), ("1400", "asset"), ("1600", "liability"), ("1360", "asset")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            db.execute(text("INSERT INTO domain_erp.bank_accounts (id, tenant_id, account_number, bank_name, iban, bic, "
                            "currency, balance, is_active, gl_account_id) VALUES (:id, :t, '1', 'Testbank', "
                            "'DE89370400440532013000', 'COBADEFFXXX', 'EUR', 0, true, :gl)"),
                       {"id": str(uuid.uuid4()), "t": t, "gl": konten["1200"]})
            db.execute(text("INSERT INTO domain_erp.offene_posten (id, tenant_id, rechnungsnr, konto_typ, kunde_id, "
                            "betrag, offen, op_status) VALUES (:id, :t, 'AR-T-1', 'debitoren', 'kd-1', 1000, 1000, "
                            "'offen')"), {"id": str(uuid.uuid4()), "t": t})
            db.commit()  # nur der Sicherungspunkt; der Dienst rollt bei Fehlern seinen eigenen Versuch zurueck
            yield db, t
        finally:
            tx.rollback()


def _salden(db, journal_id):
    from sqlalchemy import text

    return {k: D(str(v)) for k, v in db.execute(text(
        "SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l "
        "JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id WHERE l.journal_entry_id = :j "
        "GROUP BY coa.account_number"), {"j": journal_id}).all()}


def test_zahlungseingang_bucht_bank_an_forderung_und_ziffert_aus(fibu):
    from sqlalchemy import text

    from app.services.finance_clearing_service import ClearingError, FinanceClearingService

    db, t = fibu
    svc = FinanceClearingService(db, t)
    with pytest.raises(ClearingError, match="Skonto"):
        svc.record_payment("AR-T-1", 980.0, skonto_betrag=20.0, zahlungsdatum=date(2026, 12, 5))
    ergebnis = svc.record_payment("AR-T-1", 600.0, zahlungsdatum=date(2026, 12, 5), bediener="test")
    assert _salden(db, ergebnis["journal_entry_id"]) == {"1200": D("600.00"), "1400": D("-600.00")}
    assert ergebnis["neu_offen"] == pytest.approx(400.0)
    status = db.execute(text("SELECT status, period FROM domain_erp.journal_entries WHERE id = :j"),
                        {"j": ergebnis["journal_entry_id"]}).one()
    assert tuple(status) == ("posted", "2026-12")


def test_zahlungseingang_ohne_eindeutiges_bankkonto_bucht_nichts(fibu):
    from sqlalchemy import text

    from app.services.finance_clearing_service import ClearingError, FinanceClearingService

    db, t = fibu
    db.execute(text("UPDATE domain_erp.bank_accounts SET is_active = false WHERE tenant_id = :t"), {"t": t})
    with pytest.raises(ClearingError, match="Bankkonto"):
        FinanceClearingService(db, t).record_payment("AR-T-1", 100.0, zahlungsdatum=date(2026, 12, 5))
    assert db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE tenant_id = :t"), {"t": t}).scalar() == 1000


def test_zahlungslauf_bucht_auftrag_an_geldtransit_bank_erst_mit_bestaetigung(fibu):
    """Zahlungsauftrag (SEPA) ist keine Bankzahlung: Verbindlichkeit an Geldtransit; erst die bestaetigte Bankbewegung
    bucht Geldtransit an Bank (Vorgabe 07.12.2026)."""
    from app.finance.zahlungsbuchung import bank_sachkonto, buche_bankbestaetigung, buche_zahlungslauf

    db, t = fibu
    auftrag = buche_zahlungslauf(db, t, laufnummer="ZL-T-1", tag=date(2026, 12, 6), bediener="test",
                                 posten=[{"amount": D("300"), "invoice_number": "ER-1", "creditor_id": "L1"},
                                         {"amount": D("200"), "invoice_number": "ER-2", "creditor_id": "L2"}])
    assert _salden(db, auftrag) == {"1600": D("500.00"), "1360": D("-500.00")}  # Bank unberuehrt
    bank = bank_sachkonto(db, t, iban="DE89 3704 0044 0532 0130 00")
    bestaetigt = buche_bankbestaetigung(db, t, laufnummer="ZL-T-1", betrag=D("500"), tag=date(2026, 12, 8),
                                        bankkonto=bank, bediener="test")
    assert _salden(db, bestaetigt) == {"1360": D("500.00"), "1200": D("-500.00")}


def test_op_auszifferung_bucht_ueber_den_zahlungseingang_und_storno_bucht_gegen(fibu):
    from datetime import date as _date

    from fastapi import HTTPException
    from sqlalchemy import text

    from app.api.v1.endpoints.op_skonto_auszifferung import (SkontoAuszifferungCreate, create_auszifferung,
                                                             storniere_auszifferung)

    db, t = fibu
    op_id = db.execute(text("SELECT id FROM domain_erp.offene_posten WHERE tenant_id = :t"), {"t": t}).scalar()
    with pytest.raises(HTTPException) as skonto:
        create_auszifferung(SkontoAuszifferungCreate(op_id=op_id, zahlungsdatum=_date(2026, 12, 5),
                                                     zahlungsbetrag_eur=D("980"), skonto_betrag_eur=D("20")),
                            db=db, tenant_id=t)
    assert skonto.value.status_code == 422 and "Skonto" in skonto.value.detail
    with pytest.raises(HTTPException) as falsch:
        create_auszifferung(SkontoAuszifferungCreate(op_id=op_id, rechnungsnr="ANDERE", zahlungsdatum=_date(2026, 12, 5),
                                                     zahlungsbetrag_eur=D("1")), db=db, tenant_id=t)
    assert falsch.value.status_code == 409
    aus = create_auszifferung(SkontoAuszifferungCreate(op_id=op_id, zahlungsdatum=_date(2026, 12, 5),
                                                       zahlungsbetrag_eur=D("1000")), db=db, tenant_id=t)
    journal = db.execute(text("SELECT journal_entry_id FROM domain_shared.op_auszifferungen WHERE id = :id"),
                         {"id": aus.id}).scalar()
    assert journal and _salden(db, journal) == {"1200": D("1000.00"), "1400": D("-1000.00")}
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :id"), {"id": op_id}).scalar())) == 0

    storniert = storniere_auszifferung(aus.id, db=db, tenant_id=t)
    assert storniert.storniert is True
    assert db.execute(text("SELECT status FROM domain_erp.journal_entries WHERE id = :j"), {"j": journal}).scalar() == "reversed"
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :id"),
                            {"id": op_id}).scalar())) == D("1000")
    with pytest.raises(HTTPException) as doppelt:
        storniere_auszifferung(aus.id, db=db, tenant_id=t)
    assert doppelt.value.status_code == 409


def test_zahlungsmeldung_bucht_ziffert_aus_und_skonto_ist_klaerung(fibu):
    from datetime import date as _date

    from fastapi import HTTPException
    from sqlalchemy import text

    from app.api.v1.endpoints.fibu_zahlungsmeldungen import meldung_verarbeiten

    db, t = fibu
    for nr, skonto in (("ZM-1", 0), ("ZM-2", 20)):
        db.execute(text("INSERT INTO domain_shared.fibu_zahlungsmeldungen (id, tenant_id, meldungs_nr, kunden_nr, skonto_erlaubt, teilzahlung, aus_fibu, rechnungs_nr, "
                        "zahlungsdatum, zahlungsbetrag_eur, skonto_betrag_eur, status) VALUES (:id, :t, :nr, 'kd-1', false, true, false, 'AR-T-1', "
                        ":d, 400, :s, 'eingegangen')"), {"id": f"{t}-{nr}", "t": t, "nr": nr, "d": _date(2026, 12, 5),
                                                         "s": skonto})
    db.commit()
    with pytest.raises(HTTPException) as skonto:
        meldung_verarbeiten(f"{t}-ZM-2", db=db, tenant_id=t)
    assert skonto.value.status_code == 422
    assert db.execute(text("SELECT status FROM domain_shared.fibu_zahlungsmeldungen WHERE id = :id"),
                      {"id": f"{t}-ZM-2"}).scalar() == "eingegangen"
    assert meldung_verarbeiten(f"{t}-ZM-1", db=db, tenant_id=t).status == "verarbeitet"
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE tenant_id = :t"),
                            {"t": t}).scalar())) == D("600")
    journal = db.execute(text("SELECT journal_entry_id FROM domain_shared.op_auszifferungen WHERE tenant_id = :t"),
                         {"t": t}).scalar()
    assert _salden(db, journal) == {"1200": D("400.00"), "1400": D("-400.00")}


def test_auszifferung_und_zahlungsmeldung_fehlerwege_aendern_nichts(fibu, monkeypatch):
    from datetime import date as _date

    from fastapi import HTTPException
    from sqlalchemy import text

    from app.api.v1.endpoints.fibu_zahlungsmeldungen import meldung_verarbeiten
    from app.api.v1.endpoints.op_skonto_auszifferung import (SkontoAuszifferungCreate, create_auszifferung,
                                                             storniere_auszifferung)
    from app.core.exceptions import ValidationFailedError
    from app.services.finance_transaction_service import FinanceTransactionService

    db, t = fibu
    op_id = db.execute(text("SELECT id FROM domain_erp.offene_posten WHERE tenant_id = :t"), {"t": t}).scalar()

    def _status(aufruf):
        with pytest.raises(HTTPException) as fehler:
            aufruf()
        return fehler.value.status_code

    tag = _date(2026, 12, 5)
    assert _status(lambda: create_auszifferung(SkontoAuszifferungCreate(op_id="gibt-es-nicht", zahlungsdatum=tag,
                                                                        zahlungsbetrag_eur=D("1")), db=db, tenant_id=t)) == 404
    assert _status(lambda: create_auszifferung(SkontoAuszifferungCreate(op_id=op_id, zahlungsdatum=tag,
                                                                        zahlungsbetrag_eur=D("5000")), db=db, tenant_id=t)) == 422
    assert _status(lambda: storniere_auszifferung("gibt-es-nicht", db=db, tenant_id=t)) == 404

    aus = create_auszifferung(SkontoAuszifferungCreate(op_id=op_id, zahlungsdatum=tag, zahlungsbetrag_eur=D("100")),
                              db=db, tenant_id=t)

    def _gesperrt(self, *a, **k):
        raise ValidationFailedError("Periode 2026-12 ist gesperrt")

    monkeypatch.setattr(FinanceTransactionService, "reverse", _gesperrt)
    assert _status(lambda: storniere_auszifferung(aus.id, db=db, tenant_id=t)) == 422
    assert db.execute(text("SELECT storniert FROM domain_shared.op_auszifferungen WHERE id = :id"),
                      {"id": aus.id}).scalar() is False
    assert D(str(db.execute(text("SELECT offen FROM domain_erp.offene_posten WHERE id = :id"),
                            {"id": op_id}).scalar())) == D("900")

    for nr, rechnung, betrag in (("ZM-L", None, 10), ("ZM-X", "AR-UNBEKANNT", 10)):
        db.execute(text("INSERT INTO domain_shared.fibu_zahlungsmeldungen (id, tenant_id, meldungs_nr, kunden_nr, "
                        "skonto_erlaubt, teilzahlung, aus_fibu, rechnungs_nr, zahlungsdatum, zahlungsbetrag_eur, "
                        "skonto_betrag_eur, status) VALUES (:id, :t, :nr, 'kd-1', false, true, false, :r, :d, :b, 0, "
                        "'eingegangen')"), {"id": f"{t}-{nr}", "t": t, "nr": nr, "r": rechnung, "d": tag, "b": betrag})
    db.commit()
    assert _status(lambda: meldung_verarbeiten(f"{t}-ZM-L", db=db, tenant_id=t)) == 422
    assert _status(lambda: meldung_verarbeiten(f"{t}-ZM-X", db=db, tenant_id=t)) == 422
    assert db.execute(text("SELECT status FROM domain_shared.fibu_zahlungsmeldungen WHERE id = :id"),
                      {"id": f"{t}-ZM-X"}).scalar() == "eingegangen"


def test_dauerauftrag_legt_rechnungsentwurf_an_statt_op_ohne_buchung(fibu):
    from datetime import date as _date

    from fastapi import HTTPException
    from sqlalchemy import text

    from app.api.v1.endpoints.dauerauftraege import dauerauftrag_starten

    db, t = fibu
    db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, "
                    "country, created_at, updated_at) VALUES (:bp, :t, :bp, 'Testkunde', 'active', 'DE', now(), now())"),
               {"bp": f"{t}-bp", "t": t})
    db.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
                    "is_active, created_at, updated_at) VALUES (:id, :t, 'K-DA', 'Testkunde', :bp, true, now(), now())"),
               {"id": f"{t}-kd", "t": t, "bp": f"{t}-bp"})
    for nr, kunde in (("DA-1", "K-DA"), ("DA-2", "K-FEHLT")):
        db.execute(text("INSERT INTO domain_shared.dauerauftraege (id, tenant_id, da_nr, kunden_nr, da_anfang, "
                        "da_naechster) VALUES (:id, :t, :nr, :k, :d, :d)"),
                   {"id": f"{t}-{nr}", "t": t, "nr": nr, "k": kunde, "d": _date(2026, 12, 1)})
        db.execute(text("INSERT INTO domain_shared.dauerauftrag_positionen (id, tenant_id, dauerauftrag_id, pos_nr, "
                        "artikel_nr, menge, preis_eur) VALUES (:id, :t, :da, 1, 'MIETE', 1, 250)"),
                   {"id": f"{t}-{nr}-p", "t": t, "da": f"{t}-{nr}"})
    db.commit()
    ops_vorher = db.execute(text("SELECT count(*) FROM domain_erp.offene_posten WHERE tenant_id = :t"), {"t": t}).scalar()

    with pytest.raises(HTTPException) as fehlt:
        dauerauftrag_starten("DA-2", db=db, tenant_id=t)
    assert fehlt.value.status_code == 422
    aus = dauerauftrag_starten("DA-1", db=db, tenant_id=t)
    beleg = db.execute(text("SELECT status, doc_type, customer_id FROM domain_docflow.document_headers "
                            "WHERE tenant_id = :t AND doc_number = :nr"), {"t": t, "nr": aus.belegnummer}).mappings().one()
    assert dict(beleg) == {"status": "draft", "doc_type": "sales_invoice", "customer_id": f"{t}-kd"}
    assert db.execute(text("SELECT count(*) FROM domain_erp.offene_posten WHERE tenant_id = :t"),
                      {"t": t}).scalar() == ops_vorher
    assert db.execute(text("SELECT count(*) FROM domain_shared.dauerauftrag_ausfuehrungen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 1


def test_dauerauftrag_fehlerwege_aendern_nichts(fibu, monkeypatch):
    from datetime import date as _date

    from fastapi import HTTPException
    from sqlalchemy import text

    from app.api.v1.endpoints.dauerauftraege import dauerauftrag_starten
    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_service import DocflowService

    db, t = fibu
    db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, "
                    "country, created_at, updated_at) VALUES (:bp, :t, :bp, 'Testkunde', 'active', 'DE', now(), now())"),
               {"bp": f"{t}-bp", "t": t})
    db.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
                    "is_active, created_at, updated_at) VALUES (:id, :t, 'K-DA', 'Testkunde', :bp, true, now(), now())"),
               {"id": f"{t}-kd", "t": t, "bp": f"{t}-bp"})
    for nr, preis in (("DA-LEER", None), ("DA-ABGELEHNT", 250)):
        db.execute(text("INSERT INTO domain_shared.dauerauftraege (id, tenant_id, da_nr, kunden_nr, da_anfang, "
                        "da_naechster) VALUES (:id, :t, :nr, 'K-DA', :d, :d)"),
                   {"id": f"{t}-{nr}", "t": t, "nr": nr, "d": _date(2026, 12, 1)})
        db.execute(text("INSERT INTO domain_shared.dauerauftrag_positionen (id, tenant_id, dauerauftrag_id, pos_nr, "
                        "artikel_nr, menge, preis_eur) VALUES (:id, :t, :da, 1, 'MIETE', 1, :p)"),
                   {"id": f"{t}-{nr}-p", "t": t, "da": f"{t}-{nr}", "p": preis})
    db.commit()

    def _status(nr):
        with pytest.raises(HTTPException) as fehler:
            dauerauftrag_starten(nr, db=db, tenant_id=t)
        return fehler.value.status_code

    assert _status("GIBT-ES-NICHT") == 404
    assert _status("DA-LEER") == 422

    def _abgelehnt(self, payload):
        raise ValidationFailedError("Kunde fuer Rechnungen gesperrt")

    monkeypatch.setattr(DocflowService, "create_document", _abgelehnt)
    assert _status("DA-ABGELEHNT") == 422
    assert db.execute(text("SELECT count(*) FROM domain_shared.dauerauftrag_ausfuehrungen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 0
    assert db.execute(text("SELECT letzter_lauf FROM domain_shared.dauerauftraege WHERE id = :id"),
                      {"id": f"{t}-DA-ABGELEHNT"}).scalar() is None


@pytest.mark.usefixtures("require_db")
def test_teilzahlung_und_restzahlung_buchen_genau_zweimal(fibu):
    from sqlalchemy import text

    from app.services.finance_clearing_service import ClearingError, FinanceClearingService

    db, tenant = fibu
    service = FinanceClearingService(db, tenant)

    def pay(amount):
        return service.record_payment("AR-T-1", amount, zahlungsdatum=date(2026, 12, 5))

    def state():
        return tuple(db.execute(text(
            "SELECT offen, op_status, "
            "(SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t), "
            "(SELECT count(*) FROM domain_shared.op_auszifferungen WHERE tenant_id = :t) "
            "FROM domain_erp.offene_posten WHERE tenant_id = :t AND rechnungsnr = 'AR-T-1'"
        ), {"t": tenant}).one())

    first = pay(600.23)
    assert _salden(db, first["journal_entry_id"]) == {"1200": D("600.23"), "1400": D("-600.23")}
    assert state() == (D("399.77"), "offen", 1, 1)
    with pytest.raises(ClearingError, match="übersteigt"):
        pay(400)
    assert state() == (D("399.77"), "offen", 1, 1)

    last = pay(399.77)
    assert last["journal_entry_id"] != first["journal_entry_id"]
    assert _salden(db, last["journal_entry_id"]) == {"1200": D("399.77"), "1400": D("-399.77")}
    assert state() == (D("0"), "ausgeziffert", 2, 2)
    with pytest.raises(ClearingError, match="bereits ausgeziffert"):
        pay(399.77)
    assert state() == (D("0"), "ausgeziffert", 2, 2)


@pytest.mark.usefixtures("require_db")
def test_direkte_kreditorenzahlungen_getrennt_im_journal(fibu):
    from sqlalchemy import text

    from app.finance.zahlungsbuchung import buche_zahlungsausgang

    db, tenant = fibu
    reference = "EK-2026-123456789012345"
    numbers = set()
    for amount in (D("350.19"), D("649.81")):
        journal = buche_zahlungsausgang(
            db, tenant, rechnungsnr=reference, lieferant_id=None, betrag=amount,
            tag=date(2026, 12, 5), bankkonto="1200", bediener="test",
        )
        assert _salden(db, journal) == {"1600": amount, "1200": -amount}
        number, ref, status = db.execute(text(
            "SELECT entry_number, reference, status FROM domain_erp.journal_entries "
            "WHERE tenant_id = :tenant AND id = :journal"
        ), {"tenant": tenant, "journal": journal}).one()
        assert (ref, status) == (reference, "posted")
        numbers.add(number)
    assert len(numbers) == 2
