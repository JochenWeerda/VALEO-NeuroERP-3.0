"""DATEV-Journalexport als Buchungssaetze (M3, 30.11.2026): Konto/Gegenkonto, Personenkonto, Steuer brutto mit
BU-Schluessel, keine doppelte Steuer auf Automatikkonten, kein Saldenvortrag im Stapel."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.finance.datev_buchungssatz import Buchungssatz, Steuerschluessel, Zeile, zerlege

SKR03 = [Steuerschluessel("3", D("19"), "1776", "8400"), Steuerschluessel("2", D("7"), "1771", "8300"),
         Steuerschluessel("9", D("19"), "1576", "3400"), Steuerschluessel("8", D("7"), "1571", "3300")]


def _z(konto, betrag, **extra):
    b = D(betrag)
    return Zeile(konto=konto, soll=max(b, D(0)), haben=max(-b, D(0)), **extra)


@pytest.mark.unit
def test_ausgangsrechnung_brutto_mit_bu_auf_personenkonto():
    e = zerlege([_z("1400", "11900", partner_konto="10001"), _z("8400", "-10000"), _z("1776", "-1900")], SKR03, set())
    assert e.saetze == [Buchungssatz(D("11900"), "10001", "8400", "3")]
    assert e.hinweise == []


@pytest.mark.unit
def test_automatikkonto_ohne_bu_schluessel():
    e = zerlege([_z("1400", "11900", partner_konto="10001"), _z("8400", "-10000"), _z("1776", "-1900")], SKR03,
                {"8400"})
    assert e.saetze == [Buchungssatz(D("11900"), "10001", "8400", "")]


@pytest.mark.unit
def test_zwei_steuersaetze_und_eingangsrechnung():
    e = zerlege([_z("1400", "17250", partner_konto="10001"), _z("8400", "-10000"), _z("1776", "-1900"),
                 _z("8300", "-5000"), _z("1771", "-350")], SKR03, set())
    assert sorted((s.haben_konto, s.umsatz, s.bu) for s in e.saetze) == [("8300", D("5350"), "2"),
                                                                         ("8400", D("11900"), "3")]
    ein = zerlege([_z("3400", "1000"), _z("1576", "190"), _z("1600", "-1190", partner_konto="70001")], SKR03, set())
    assert ein.saetze == [Buchungssatz(D("1190"), "3400", "70001", "9")]


@pytest.mark.unit
def test_steuer_auf_mehrere_bemessungszeilen_mit_rundungsrest():
    e = zerlege([_z("1400", "3.57", partner_konto="10001"), _z("8400", "-1"), _z("8400", "-2"), _z("1776", "-0.57")],
                SKR03, set())
    assert sum(s.umsatz for s in e.saetze) == D("3.57")
    assert {s.bu for s in e.saetze} == {"3"}


@pytest.mark.unit
def test_steuerzeile_ohne_bemessung_wird_gemeldet():
    e = zerlege([_z("1776", "190"), _z("1200", "-190")], SKR03, set())
    assert e.saetze == [Buchungssatz(D("190"), "1776", "1200", "")]
    assert e.hinweise and "ohne Bemessungszeile" in e.hinweise[0]


@pytest.mark.unit
def test_mehrzeiliger_beleg_wird_gepaart_und_bleibt_je_konto_gleich():
    # Ergebnisverwendung: Soll 0860 800, Haben 0855 610, 1745 80, 0861 110
    e = zerlege([_z("0860", "800"), _z("0855", "-610"), _z("1745", "-80"), _z("0861", "-110")], SKR03, set())
    assert [(s.soll_konto, s.haben_konto, s.umsatz) for s in e.saetze] == [
        ("0860", "0855", D("610")), ("0860", "1745", D("80")), ("0860", "0861", D("110"))]
    # Viele gegen viele
    e = zerlege([_z("A", "70"), _z("B", "30"), _z("C", "-50"), _z("D", "-50")], [], set())
    je = {}
    for s in e.saetze:
        je[s.soll_konto] = je.get(s.soll_konto, D(0)) + s.umsatz
        je[s.haben_konto] = je.get(s.haben_konto, D(0)) - s.umsatz
    assert je == {"A": D("70"), "B": D("30"), "C": D("-50"), "D": D("-50")}


@pytest.mark.unit
def test_rueckverguetung_mit_steuerschluessel_an_der_zeile():
    e = zerlege([_z("8710", "200", tax_code="3"), _z("1776", "38", tax_code="3"),
                 _z("1747", "-238", partner_konto="70001")], SKR03, set())
    assert e.saetze == [Buchungssatz(D("238"), "8710", "70001", "3")]


# --- gegen die Datenbank ------------------------------------------------------------------------------------------

@pytest.fixture
def mandant():
    from app.core.database import SessionLocal
    from app.finance.steuerschluessel import richte_skr03_ein

    kennung = f"dtv-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kat in (("1200", "Bank", "asset", "current_assets"),
                                       ("1400", "Forderungen", "asset", "current_assets")):
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :n, :a, :k, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "n": name, "a": art, "k": kat})
        db.execute(text("UPDATE domain_erp.chart_of_accounts SET datev_automatikkonto = true "
                        "WHERE tenant_id = :t AND account_number = '8300'"), {"t": kennung})
        db.commit()
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                        "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                        "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.system_properties WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": kennung})
            db.commit()


def _buche(mandant: str, tag: date, zeilen, **kopf) -> None:
    from app.core.database import SessionLocal
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        eintrag = dienst.create(f"DTV-{uuid.uuid4().hex[:8]}", "Beleg", datetime.combine(tag, datetime.min.time()), [
            {"account_id": dienst.account_id_for_number(nr), "debit_amount": str(max(D(b), D(0))),
             "credit_amount": str(max(-D(b), D(0))), **({"partner_konto": pk} if pk else {})}
            for nr, b, pk in zeilen], reference=f"B-{uuid.uuid4().hex[:6]}", **kopf)
        dienst.post(eintrag.id)


def test_journalexport_gegen_die_datenbank(mandant):
    from app.core.database import SessionLocal
    from app.services.finance_datev_service import FinanceDatevService

    _buche(mandant, date(2026, 3, 2), [("1400", "11900", "10001"), ("8400", "-10000", None), ("1776", "-1900", None)])
    _buche(mandant, date(2026, 3, 3), [("1400", "1070", "10002"), ("8300", "-1000", None), ("1771", "-70", None)])
    _buche(mandant, date(2026, 3, 1), [("1200", "5000", None), ("9000", "-5000", None)], source="saldenvortrag")
    with SessionLocal() as db:
        ergebnis = FinanceDatevService(db, mandant).export_journal("2026-03", "2026-03")
    zeilen = [z.split(";") for z in ergebnis["csv"].strip().split("\n")]
    assert zeilen[0][:5] == ["Umsatz", "Soll/Haben", "Konto", "Gegenkonto", "BU-Schlüssel"]
    saetze = sorted((z[0], z[2], z[3], z[4]) for z in zeilen[1:])
    assert saetze == [("1070,00", "10002", "8300", ""), ("11900,00", "10001", "8400", "3")]
    assert ergebnis["zeilen"] == 2 and ergebnis["hinweise"] == []
    assert all(len(z[2]) < 13 for z in zeilen[1:])  # Kontonummer, keine UUID
