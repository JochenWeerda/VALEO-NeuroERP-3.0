"""Satzungsprofile und Kontenrollen einer eG gegen die echte Datenbank (M3, ADR-087)."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import SessionLocal
from app.core.exceptions import BadRequestError, ConflictError
from app.finance.satzungsprofil import referenzprofil_daten
from app.services import genossenschaft_satzung_service as dienst

pytestmark = pytest.mark.integration
KONTEN = (
    ("0846", "Gesetzliche Rücklage", "equity", "equity"),
    ("1200", "Bank", "asset", "current_assets"),
    ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"),
)


@pytest.fixture
def mandant():
    kennung = f"geno-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        for nummer, name, art, kategorie in KONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :name, :art, :kat, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "name": name, "art": art, "kat": kategorie})
        db.commit()
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for tabelle in (dienst.PROFILE, dienst.ROLLEN, "domain_erp.chart_of_accounts"):
                db.execute(text(f"DELETE FROM {tabelle} WHERE tenant_id = :t"), {"t": kennung})  # nosec B608  # reviewed-safe: Testtabellen sind Literale
            db.commit()


def _anlegen(mandant: str, ab: date, daten: dict | None = None) -> dienst.Profilversion:
    with SessionLocal() as db:
        return dienst.lege_profil_an(db, mandant, daten or referenzprofil_daten(), gueltig_ab=ab,
                                     quelle="Satzung i. d. F. vom 25.03.2024", akteur="pruefer",
                                     beschluss_organ="GENERAL_ASSEMBLY")


def test_versionen_folgen_aufeinander_und_gelten_ab_ihrem_beginn(mandant):
    erste = _anlegen(mandant, date(2024, 7, 1))
    assert erste.version == 1 and erste.profil.gj_beginn_monat == 7
    geaendert = referenzprofil_daten()
    geaendert["legal_reserve"]["minimum_allocation_rate"] = "0.10"
    zweite = _anlegen(mandant, date(2026, 7, 1), geaendert)
    assert zweite.version == 2

    with SessionLocal() as db:
        assert dienst.profil_am(db, mandant, date(2026, 6, 30)).profil.gesetzlich_mindestsatz == Decimal("0.50")
        assert dienst.profil_am(db, mandant, date(2026, 7, 1)).profil.gesetzlich_mindestsatz == Decimal("0.10")
        assert [v.version for v in dienst.profilversionen(db, mandant)] == [1, 2]
        with pytest.raises(ConflictError, match="kein Satzungsprofil"):
            dienst.profil_am(db, mandant, date(2024, 6, 30))


def test_keine_rueckwirkende_version(mandant):
    _anlegen(mandant, date(2025, 7, 1))
    with pytest.raises(ConflictError, match="nach der letzten"):
        _anlegen(mandant, date(2025, 7, 1))
    with pytest.raises(ConflictError, match="nach der letzten"):
        _anlegen(mandant, date(2024, 1, 1))


def test_ungueltiges_profil_wird_nicht_abgelegt(mandant):
    daten = referenzprofil_daten()
    del daten["dividend"]
    with pytest.raises(BadRequestError, match="dividend"):
        _anlegen(mandant, date(2025, 7, 1), daten)
    with SessionLocal() as db:
        assert dienst.profilversionen(db, mandant) == []


def test_version_ist_unveraenderlich(mandant):
    _anlegen(mandant, date(2025, 7, 1))
    with SessionLocal() as db, pytest.raises(DBAPIError, match="unveraenderlich"):
        db.execute(text(f"UPDATE {dienst.PROFILE} SET quelle = 'anders' WHERE tenant_id = :t"), {"t": mandant})  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal


def test_kontenrolle_prueft_die_kontoart(mandant):
    with SessionLocal() as db:
        with pytest.raises(ConflictError, match="Kontoart asset, verlangt ist equity"):
            dienst.setze_kontenrolle(db, mandant, "gesetzliche_ruecklage", "1200", akteur="pruefer")
        with pytest.raises(ConflictError, match="nicht bebuchbar"):
            dienst.setze_kontenrolle(db, mandant, "gesetzliche_ruecklage", "0999", akteur="pruefer")
        with pytest.raises(BadRequestError, match="unbekannt"):
            dienst.setze_kontenrolle(db, mandant, "phantasie", "0846", akteur="pruefer")
        with pytest.raises(ConflictError, match="keinem Konto zugeordnet"):
            dienst.konto_der_rolle(db, mandant, "gesetzliche_ruecklage")
        dienst.setze_kontenrolle(db, mandant, "gesetzliche_ruecklage", "0846", akteur="pruefer")
        dienst.setze_kontenrolle(db, mandant, "dividende_verbindlichkeit", "1745", akteur="pruefer")
        assert dienst.konto_der_rolle(db, mandant, "gesetzliche_ruecklage") == "0846"
        db.execute(text("UPDATE domain_erp.chart_of_accounts SET posting_blocked = true WHERE tenant_id = :t "
                        "AND account_number = '0846'"), {"t": mandant})
        db.commit()
        with pytest.raises(ConflictError, match="nicht \\(mehr\\) bebuchbar"):
            dienst.konto_der_rolle(db, mandant, "gesetzliche_ruecklage")


def test_kontenrollen_sind_mandantengetrennt(mandant):
    with SessionLocal() as db:
        dienst.setze_kontenrolle(db, mandant, "gesetzliche_ruecklage", "0846", akteur="pruefer")
        assert dienst.kontenrollen(db, "geno-fremd") == {}
        with pytest.raises(ConflictError):
            dienst.setze_kontenrolle(db, "geno-fremd", "gesetzliche_ruecklage", "0846", akteur="pruefer")
    _anlegen(mandant, date(2025, 7, 1))
    with SessionLocal() as db:
        assert dienst.profilversionen(db, "geno-fremd") == []


def _client(mandant: str, rolle: str):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import genossenschaft_satzung
    from app.core.database import get_db
    from app.core.exceptions import register_domain_exception_handlers
    from testgrenze import ersetze_mandant, ersetze_nutzer

    app = FastAPI()
    register_domain_exception_handlers(app)
    app.include_router(genossenschaft_satzung.router)

    def sitzung():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = sitzung
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, rolle)
    return TestClient(app)


def test_rest_wege(mandant):
    with _client(mandant, "FINANCE_ADMIN") as client:
        beides = client.post("/genossenschaft/satzungsprofile", json={
            "gueltig_ab": "2025-07-01", "quelle": "Satzung", "profil": referenzprofil_daten(),
            "referenzprofil_uebernehmen": True})
        keins = client.post("/genossenschaft/satzungsprofile", json={"gueltig_ab": "2025-07-01", "quelle": "Satzung"})
        angelegt = client.post("/genossenschaft/satzungsprofile", json={
            "gueltig_ab": "2025-07-01", "quelle": "Satzung RWG", "referenzprofil_uebernehmen": True})
        gueltig = client.get("/genossenschaft/satzungsprofile/gueltig", params={"stichtag": "2026-01-15"})
        zu_frueh = client.get("/genossenschaft/satzungsprofile/gueltig", params={"stichtag": "2025-01-15"})
        falsch = client.put("/genossenschaft/kontenrollen/gesetzliche_ruecklage", json={"account_number": "1200"})
        richtig = client.put("/genossenschaft/kontenrollen/gesetzliche_ruecklage", json={"account_number": "0846"})
    assert (beides.status_code, keins.status_code) == (400, 400)
    assert angelegt.status_code == 201, angelegt.text
    assert angelegt.json()["version"] == 1 and angelegt.json()["erfasst_von"]
    assert gueltig.status_code == 200 and gueltig.json()["profil"]["fiscal_year"]["start_month"] == 7
    assert zu_frueh.status_code == 409
    assert falsch.status_code == 409
    rollen = {r["rolle"]: r for r in richtig.json()}
    assert rollen["gesetzliche_ruecklage"]["account_number"] == "0846"
    assert rollen["dividende_verbindlichkeit"]["account_number"] is None
    assert rollen["dividende_verbindlichkeit"]["kontoart"] == "liability"


def test_lesen_darf_nicht_schreiben(mandant):
    with _client(mandant, "FINANCE_LESEN") as client:
        liste = client.get("/genossenschaft/kontenrollen")
        anlegen = client.post("/genossenschaft/satzungsprofile", json={
            "gueltig_ab": "2025-07-01", "quelle": "Satzung", "referenzprofil_uebernehmen": True})
    assert liste.status_code == 200
    assert anlegen.status_code == 403
