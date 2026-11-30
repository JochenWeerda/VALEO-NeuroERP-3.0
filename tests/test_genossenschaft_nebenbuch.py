"""Mitglieder-Nebenbuch einer eG gegen die echte Datenbank (M3, ADR-087)."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.finance.geschaeftsjahr import geschaeftsjahr
from app.finance.satzungsprofil import lade_profil, referenzprofil_daten
from app.services import genossenschaft_nebenbuch_service as nb
from app.services import genossenschaft_satzung_service as satzung
from app.services.genossenschaft_service import BEWEGUNGEN, MITGLIEDER

pytestmark = pytest.mark.integration
NULL = D("0.00")
JAHR = 2025


@pytest.fixture
def mandant():
    kennung = f"gnb-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        for nummer, name, art, kat in (("0900", "Geschäftsguthaben", "equity", "equity"),
                                       ("1200", "Bank", "asset", "current_assets"),
                                       ("1600", "Verbindlichkeiten", "liability", "current_liabilities")):
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :n, :a, :k, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "n": name, "a": art, "k": kat})
        db.execute(text(
            "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
            "datum_ende, status) VALUES (:id, :t, :j, 'GJ', :von, :bis, 'offen')"),
            {"id": uuid.uuid4().hex, "t": kennung, "j": JAHR, "von": date(JAHR, 7, 1), "bis": date(JAHR + 1, 6, 30)})
        db.commit()
        satzung.setze_kontenrolle(db, kennung, "geschaeftsguthaben", "0900", akteur="test")
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_shared.geno_guthabenbewegungen WHERE tenant_id = :t",
                        f"DELETE FROM {BEWEGUNGEN} WHERE tenant_id = :t",
                        f"DELETE FROM {MITGLIEDER} WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_kontenrollen WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                        "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                        "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": kennung})  # nosec B608  # reviewed-safe: Testtabellen sind Literale
            db.commit()


def _mitglied(mandant: str, nr: str, eintritt: date, anteile: int) -> str:
    mitglied = str(uuid.uuid4())
    with SessionLocal() as db:
        db.execute(text(
            f"INSERT INTO {MITGLIEDER} (id, tenant_id, mitglieds_nr, name, adresse, eintrittsdatum, anteilswert_eur, "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
            "status, iban, bank_name) VALUES (:id, :t, :nr, :n, 'Hof 1', :e, 1000, 'AKTIV', 'DE00', 'Bank')"),
            {"id": mitglied, "t": mandant, "nr": nr, "n": f"Mitglied {nr}", "e": eintritt})
        db.execute(text(
            f"INSERT INTO {BEWEGUNGEN} (id, tenant_id, mitglieds_id, bewegungstyp, anzahl_anteile, wert_eur, datum) "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
            "VALUES (:id, :t, :m, 'ZEICHNUNG', :a, :w, :d)"),
            {"id": str(uuid.uuid4()), "t": mandant, "m": mitglied, "a": anteile, "w": anteile * 1000, "d": eintritt})
        db.commit()
    return mitglied


def _bewegung(mandant: str, mitglied: str, art: str, betrag: str, tag: date) -> None:
    with SessionLocal() as db:
        nb.schreibe_bewegung(db, mandant, mitglied, art=art, betrag=D(betrag), datum=tag, quelle_id=uuid.uuid4().hex)
        db.commit()


def _konto(mandant: str, mitglied: str, tag: date) -> nb.Mitgliedskonto:
    with SessionLocal() as db:
        return next(k for k in nb.konten(db, mandant, tag) if k.mitglieds_id == mitglied)


def test_teileinzahlung_verlust_und_wiederauffuellung(mandant):
    a = _mitglied(mandant, "M-1", date(2020, 1, 1), 2)
    _bewegung(mandant, a, "EINZAHLUNG", "1000", date(2020, 1, 1))
    _bewegung(mandant, a, "EINZAHLUNG", "100", date(2024, 3, 1))  # 10 % auf den zweiten Anteil (Satzung § 37)
    k = _konto(mandant, a, date(2024, 12, 31))
    assert (k.soll, k.guthaben, k.offene_einzahlung, k.verlustminderung) == (
        D("2000.00"), D("1100.00"), D("900.00"), NULL)

    _bewegung(mandant, a, "VERLUSTABSCHREIBUNG", "300", date(2025, 1, 10))
    k = _konto(mandant, a, date(2025, 1, 31))
    assert (k.guthaben, k.offene_einzahlung, k.verlustminderung) == (D("800.00"), D("900.00"), D("300.00"))
    # Stichtag zaehlt: vor der Abschreibung war das Guthaben voll.
    assert _konto(mandant, a, date(2025, 1, 9)).guthaben == D("1100.00")


def test_vorzeichen_und_einmaligkeit_sind_in_der_datenbank_gesichert(mandant):
    a = _mitglied(mandant, "M-2", date(2020, 1, 1), 1)
    with SessionLocal() as db:
        with pytest.raises(Exception, match="ck_geno_guthaben_vorzeichen"):
            db.execute(text("INSERT INTO domain_shared.geno_guthabenbewegungen (id, tenant_id, mitglieds_id, datum, "
                            "art, betrag, quelle_id) VALUES ('x1', :t, :m, '2025-01-01', 'EINZAHLUNG', -5, 'q')"),
                       {"t": mandant, "m": a})
        db.rollback()
        nb.schreibe_bewegung(db, mandant, a, art="DIVIDENDE_ZUSCHREIBUNG", betrag=D("40"), datum=date(2025, 12, 1),
                             quelle_id="EV-2025")
        db.commit()
        with pytest.raises(Exception, match="uq_geno_guthaben_quelle"):
            nb.schreibe_bewegung(db, mandant, a, art="DIVIDENDE_ZUSCHREIBUNG", betrag=D("40"),
                                 datum=date(2025, 12, 1), quelle_id="EV-2025")
        db.rollback()


def test_dividendenbasis_quartalsregel_und_unterjaehriger_eintritt(mandant):
    a = _mitglied(mandant, "M-3", date(2020, 1, 1), 3)
    _bewegung(mandant, a, "EINZAHLUNG", "2000", date(2020, 1, 1))
    _bewegung(mandant, a, "EINZAHLUNG", "1200", date(JAHR, 8, 15))       # ab 01.10.: 9/12 -> 900
    b = _mitglied(mandant, "M-4", date(JAHR + 1, 2, 10), 1)
    _bewegung(mandant, b, "EINZAHLUNG", "1000", date(JAHR + 1, 2, 10))   # ab 01.04.: 3/12 -> 250
    profil = lade_profil(referenzprofil_daten())
    with SessionLocal() as db:
        basen = nb.dividendenbasen(db, mandant, geschaeftsjahr(db, mandant, JAHR), profil)
    assert basen == {a: D("2900.00"), b: D("250.00")}


def _buche_gl(mandant: str, tag: date, betrag: str) -> None:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        konto = dienst.account_id_for_number
        eintrag = dienst.create(f"GNB-{uuid.uuid4().hex[:8]}", "Einzahlung", datetime.combine(tag, datetime.min.time()),
                                [{"account_id": konto("1200"), "debit_amount": betrag, "credit_amount": "0"},
                                 {"account_id": konto("0900"), "debit_amount": "0", "credit_amount": betrag}],
                                reference=f"B-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)


def test_abstimmung_mit_dem_hauptbuch_centgenau(mandant):
    a = _mitglied(mandant, "M-5", date(JAHR, 7, 1), 1)
    _bewegung(mandant, a, "EINZAHLUNG", "1000", date(JAHR, 7, 1))
    _buche_gl(mandant, date(JAHR, 7, 1), "1000.00")
    with SessionLocal() as db:
        assert nb.stimme_ab(db, mandant, date(JAHR, 12, 31)).abgestimmt
    _bewegung(mandant, a, "EINZAHLUNG", "0.01", date(JAHR, 9, 1))  # nur im Nebenbuch
    with SessionLocal() as db:
        a2 = nb.stimme_ab(db, mandant, date(JAHR, 12, 31))
    assert not a2.abgestimmt and a2.differenz == D("0.01")


def test_anteilsbewegung_schreibt_das_nebenbuch_mit(mandant):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import genossenschaft, genossenschaft_nebenbuch
    from app.core.database import get_db
    from testgrenze import ersetze_mandant, ersetze_nutzer

    app = FastAPI()
    app.include_router(genossenschaft.router)
    app.include_router(genossenschaft_nebenbuch.router)

    def sitzung():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = sitzung
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, "admin")
    with TestClient(app) as client:
        angelegt = client.post("/genossenschaft/mitglieder", json={
            "name": "Hof Janssen", "adresse": "Dorfstr. 1", "eintrittsdatum": f"{JAHR}-08-01",
            "genossenschaftsanteile": 2, "anteilswert_eur": 1000, "iban": "DE02120300000000202051",
            "bank_name": "Bank"})
        assert angelegt.status_code == 201, angelegt.text
        mitglied = angelegt.json()["id"]
        erhoeht = client.post(f"/genossenschaft/mitglieder/{mitglied}/anteilsbewegung", json={
            "bewegungstyp": "ERHOEHUNG", "anzahl_anteile": 1, "wert_eur": 1000, "datum": f"{JAHR}-09-01"})
        assert erhoeht.status_code == 201, erhoeht.text
        buch = client.get("/genossenschaft/nebenbuch", params={"stichtag": f"{JAHR}-12-31"})
        abgleich = client.get("/genossenschaft/nebenbuch/abstimmung", params={"stichtag": f"{JAHR}-12-31"})
    konto = next(k for k in buch.json()["konten"] if k["mitglieds_id"] == mitglied)
    assert (konto["anteile"], D(konto["guthaben"]), D(konto["offene_einzahlung"])) == (3, D("3000.00"), NULL)
    assert abgleich.json()["abgestimmt"] is True, abgleich.json()
    assert D(abgleich.json()["hauptbuch"]) == D("3000.00")
    with SessionLocal() as db:
        assert nb.konten(db, "gnb-fremd", date(JAHR, 12, 31)) == []
        assert db.execute(text("SELECT status FROM domain_erp.journal_entries WHERE tenant_id = :t "
                               "AND source = 'genossenschaft_anteile'"), {"t": mandant}).scalars().all() == [
            "posted", "posted"]
