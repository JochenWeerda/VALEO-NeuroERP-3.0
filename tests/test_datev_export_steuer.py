"""DATEV-Journal mit Umsatz- und Vorsteuer gegen den Pruefstand: Bruttosatz mit BU-Schluessel statt Satz auf das
Automatikkonto (M3, 01.12.2026). Alles in einer Transaktion, die zurueckgerollt wird."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.finance.steuerschluessel import richte_skr03_ein
from app.services.finance_datev_service import FinanceDatevService
from app.services.finance_transaction_service import FinanceTransactionService

pytestmark = pytest.mark.integration


@pytest.fixture
def db():
    with SessionLocal() as sitzung:
        try:
            yield sitzung
        finally:
            sitzung.rollback()


def _buche(db, t: str, zeilen: list[tuple[str, str, str]]) -> None:
    dienst = FinanceTransactionService(db, t)
    eintrag = dienst.create(f"RE-{uuid.uuid4().hex[:6]}", "Rechnung", datetime(2026, 3, 15), [
        {"account_id": dienst.account_id_for_number(nr), "debit_amount": soll, "credit_amount": haben}
        for nr, soll, haben in zeilen], reference="RE")
    dienst.post(eintrag.id)


def _saetze(db, t: str) -> list[list[str]]:
    export = FinanceDatevService(db, t).export_journal("2026-03", "2026-03")
    kopf, *zeilen = list(csv.reader(io.StringIO(export["csv"]), delimiter=";"))
    assert kopf[:5] == ["Umsatz", "Soll/Haben", "Konto", "Gegenkonto", "BU-Schlüssel"]
    return [z[:5] for z in zeilen]


def test_rechnungen_mit_steuer_als_bruttosatz_mit_bu_schluessel(db, monkeypatch):
    t = f"dvs-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": t})
    monkeypatch.setattr(db, "commit", db.flush)  # Einrichtung und Buchungsdienst committen; hier bleibt alles offen
    richte_skr03_ein(db, t)
    db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                    "account_type, category, is_active) VALUES (:id, :t, '1400', 'Forderungen', 'asset', "
                    "'current_assets', true)"), {"id": f"{t}-1400", "t": t})
    _buche(db, t, [("1400", "226.00", "0"), ("8400", "0", "100.00"), ("1776", "0", "19.00"),
                   ("8300", "0", "100.00"), ("1771", "0", "7.00")])
    _buche(db, t, [("3400", "200.00", "0"), ("1576", "38.00", "0"), ("1600", "0", "238.00")])
    assert sorted(_saetze(db, t)) == sorted([["119,00", "S", "1400", "8400", "3"],
                                             ["107,00", "S", "1400", "8300", "2"],
                                             ["238,00", "S", "3400", "1600", "9"]])


def test_unstimmige_steuer_bricht_den_export_ab(db, monkeypatch):
    t = f"dvs-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": t})
    monkeypatch.setattr(db, "commit", db.flush)  # Einrichtung und Buchungsdienst committen; hier bleibt alles offen
    richte_skr03_ein(db, t)
    db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                    "account_type, category, is_active) VALUES (:id, :t, '1400', 'Forderungen', 'asset', "
                    "'current_assets', true)"), {"id": f"{t}-1400", "t": t})
    _buche(db, t, [("1400", "120.00", "0"), ("8400", "0", "100.00"), ("1776", "0", "20.00")])
    with pytest.raises(ValueError, match="keine passende Bemessungsgrundlage"):
        FinanceDatevService(db, t).export_journal("2026-03", "2026-03")


def test_automatikkonto_der_kanzlei_brutto_ohne_bu_schluessel(db, monkeypatch):
    """Kennzeichen ueber den Weg der Kontenpflege (PUT /accounts/{id} -> AccountRepository.update) gesetzt."""
    import asyncio

    from app.api.v1.schemas.finance import AccountUpdate
    from app.infrastructure.repositories.implementations import AccountRepositoryImpl

    t = f"dvs-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": t})
    monkeypatch.setattr(db, "commit", db.flush)
    richte_skr03_ein(db, t)
    db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                    "account_type, category, is_active) VALUES (:id, :t, '1400', 'Forderungen', 'asset', "
                    "'current_assets', true)"), {"id": f"{t}-1400", "t": t})
    konto_8400 = db.execute(text("SELECT id FROM domain_erp.chart_of_accounts WHERE tenant_id = :t "
                                 "AND account_number = '8400'"), {"t": t}).scalar_one()
    aenderung = AccountUpdate(datev_automatikkonto=True).model_dump(exclude_unset=True)
    assert asyncio.run(AccountRepositoryImpl(db).update(konto_8400, aenderung, t)) is not None
    _buche(db, t, [("1400", "226.00", "0"), ("8400", "0", "100.00"), ("1776", "0", "19.00"),
                   ("8300", "0", "100.00"), ("1771", "0", "7.00")])
    _buche(db, t, [("8400", "50.00", "0"), ("8300", "0", "50.00")])  # Umbuchung ohne Steuer
    assert sorted(_saetze(db, t)) == sorted([["119,00", "S", "1400", "8400", ""],
                                             ["107,00", "S", "1400", "8300", "2"],
                                             ["50,00", "S", "8400", "8300", "40"]])

def test_freigegebener_bu_je_belegdatum_und_automatikkonto(db, monkeypatch):
    t = f"dvs-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": t})
    monkeypatch.setattr(db, "commit", db.flush)
    richte_skr03_ein(db, t)
    db.execute(text("""
        INSERT INTO domain_erp.chart_of_accounts
            (id, tenant_id, account_number, account_name, account_type, category, is_active)
        VALUES (:id, :t, '1400', 'Synthetische Forderungen', 'asset', 'current_assets', true)
    """), {"id": f"{t}-1400", "t": t})
    _buche(db, t, [("1400", "119", "0"), ("8400", "0", "100"), ("1776", "0", "19")])
    db.execute(text("""
        INSERT INTO domain_erp.steuerzuordnungen
            (tenant_id, kontenrahmen, kategorie, richtung, gueltig_von, quelle, freigabe,
             erloes_konto, steuer_konto, steuerschluessel, datev_bu)
        VALUES (:t, 'SKR03', 'DE_DOMESTIC_STANDARD', 'verkauf', DATE '2026-03-16', 'manuell',
                'freigegeben', '8400', '1776', '3', '123')
    """), {"t": t})
    assert _saetze(db, t)[0][4] == "3"
    db.execute(text("UPDATE domain_erp.steuerzuordnungen SET gueltig_von = DATE '2026-03-15' "
                    "WHERE tenant_id = :t AND gueltig_von = DATE '2026-03-16' AND datev_bu = '123'"),
               {"t": t})
    assert _saetze(db, t) == [["119,00", "S", "1400", "8400", "123"]]
    db.execute(text("UPDATE domain_erp.chart_of_accounts SET datev_automatikkonto = true "
                    "WHERE tenant_id = :t AND account_number = '8400'"), {"t": t})
    assert _saetze(db, t) == [["119,00", "S", "1400", "8400", ""]]

def test_festgeschriebener_stapel_ist_wiederholbar_und_belege_sind_eindeutig(db, monkeypatch):
    from app.core.exceptions import ConflictError

    t = f"dvs-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": t})
    monkeypatch.setattr(db, "commit", db.flush)
    richte_skr03_ein(db, t)
    _buche(db, t, [("3400", "100", "0"), ("1576", "19", "0"), ("1600", "0", "119")])
    dienst = FinanceDatevService(db, t)
    original = dienst.journalexport_festschreiben("2026-03", "2026-03", "export-original", "test-buchhaltung")
    assert original["belege"] == original["zeilen"] == 1
    assert "119,00" in original["csv"]
    assert dienst.journalexport_festschreiben("2026-03", "2026-03", "export-original", "test-anders") == original
    with pytest.raises(ConflictError, match="keine noch nicht exportierten"):
        dienst.journalexport_festschreiben("2026-02", "2026-03", "export-zweite", "test-buchhaltung")
    with pytest.raises(ConflictError, match="anderen Exportzeitraum"):
        dienst.journalexport_festschreiben("2026-02", "2026-03", "export-original", "test-buchhaltung")
    assert db.execute(text("SELECT bearbeiter FROM domain_erp.datev_journalexporte WHERE tenant_id = :t"),
                      {"t": t}).scalar_one() == "test-buchhaltung"
    _buche(db, t, [("3400", "200", "0"), ("1576", "38", "0"), ("1600", "0", "238")])
    nachtrag = dienst.journalexport_festschreiben("2026-03", "2026-03", "export-nachtrag", "test-buchhaltung")
    assert nachtrag["belege"] == 1 and "238,00" in nachtrag["csv"] and "119,00" not in nachtrag["csv"]
    assert dienst.journalexport_festschreiben("2026-03", "2026-03", "export-original", "test-buchhaltung") == original
