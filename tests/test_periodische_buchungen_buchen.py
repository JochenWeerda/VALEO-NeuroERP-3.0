"""Periodische Buchungen buchen wirklich: je faelligem Termin ein Buchungsentwurf (27.12.2026).

Vorher schlug die Maske nur vor, und der Zweitweg ``/fibu/geschaeftsjahre/periodisch`` zaehlte beim "Ausfuehren"
einen Zaehler hoch, ohne Buchung.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]

PFAD = "/api/v1/fibu/periodische-buchungen"
KONTEN = (("4210", "Miete", "expense", "operating_expenses"), ("1200", "Bank", "asset", "current_assets"))


def _mandant_anlegen(kennung: str) -> None:
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                   {"i": kennung})
        for nummer, name, art, kategorie in KONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :name, :art, :kat, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "name": name, "art": art, "kat": kategorie})
        db.commit()


def _aufraeumen(kennung: str) -> None:
    with SessionLocal() as db:
        for sql in ("DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                    "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                    "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                    "DELETE FROM domain_shared.periodische_buchungen WHERE tenant_id = :t",
                    "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t"):
            db.execute(text(sql), {"t": kennung})
        db.commit()


@pytest.fixture
def welt():
    a, b = f"wza-{uuid.uuid4().hex[:8]}", f"wza-{uuid.uuid4().hex[:8]}"
    for kennung in (a, b):
        _mandant_anlegen(kennung)
    from app.main import app

    def kopf(t: str) -> dict[str, str]:
        return {"Authorization": "Bearer dev-token", "X-Tenant-ID": t, "Content-Type": "application/json"}

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, kopf, a, b
    for kennung in (a, b):
        _aufraeumen(kennung)


def _anlegen(client, kopf, **mehr) -> dict:
    antwort = client.post(PFAD, headers=kopf, json={
        "bezeichnung": "Miete Halle", "konto": "4210", "gegenkonto": "1200", "betrag": "1500.00",
        "turnus": "monatlich", "gueltig_ab": "2024-01-31", "gueltig_bis": "2024-04-30", **mehr})
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


def _entwuerfe(kennung: str) -> list[tuple]:
    with SessionLocal() as db:
        return db.execute(text(
            "SELECT e.entry_date::date, e.status, e.reference, l.debit_amount, l.credit_amount, c.account_number "
            "FROM domain_erp.journal_entries e JOIN domain_erp.journal_entry_lines l ON l.journal_entry_id = e.id "
            "JOIN domain_erp.chart_of_accounts c ON c.id = l.account_id WHERE e.tenant_id = :t "
            "ORDER BY e.entry_date, c.account_number"), {"t": kennung}).fetchall()


def test_faellige_termine_werden_entwuerfe_und_nicht_doppelt_gebucht(welt):
    client, kopf, a, _ = welt
    pb = _anlegen(client, kopf(a))
    assert (pb["naechster_termin"], pb["gebucht_bis"], pb["anzahl_erzeugte_belege"]) == ("2024-01-31", None, 0)

    erst = client.post(f"{PFAD}/{pb['id']}/buchen", headers=kopf(a), json={"stichtag": "2024-03-15"})
    assert erst.status_code == 200, erst.text
    assert erst.json()["termine"] == ["2024-01-31", "2024-02-29"] and erst.json()["erzeugte_belege"] == 2
    zeilen = _entwuerfe(a)
    assert {z[1] for z in zeilen} == {"draft"} and len(zeilen) == 4
    assert [(str(z[0]), z[3], z[4], z[5]) for z in zeilen[:2]] == [
        ("2024-01-31", Decimal("0.00"), Decimal("1500.00"), "1200"),
        ("2024-01-31", Decimal("1500.00"), Decimal("0.00"), "4210")]
    assert zeilen[0][2] == f"WZA-{pb['id']}-20240131"[:50]

    nochmal = client.post(f"{PFAD}/{pb['id']}/buchen", headers=kopf(a), json={"stichtag": "2024-03-15"})
    assert nochmal.json()["erzeugte_belege"] == 0 and len(_entwuerfe(a)) == 4

    rest = client.post(f"{PFAD}/{pb['id']}/buchen", headers=kopf(a), json={"stichtag": "2025-12-31"})
    assert rest.json()["termine"] == ["2024-03-31", "2024-04-30"]
    liste = {z["id"]: z for z in client.get(PFAD, headers=kopf(a)).json()}
    assert (liste[pb["id"]]["gebucht_bis"], liste[pb["id"]]["naechster_termin"],
            liste[pb["id"]]["anzahl_erzeugte_belege"]) == ("2024-04-30", None, 4)
    assert client.get(f"{PFAD}/faellig?stichtag=2025-12-31", headers=kopf(a)).json() == []


def test_gesperrt_fremder_mandant_und_unbekanntes_konto_buchen_nichts(welt):
    client, kopf, a, b = welt
    pb = _anlegen(client, kopf(a))
    assert client.post(f"{PFAD}/{pb['id']}/buchen", headers=kopf(b), json={}).status_code == 404
    assert client.patch(f"{PFAD}/{pb['id']}/sperren?gesperrt=true", headers=kopf(a)).status_code == 200
    gesperrt = client.post(f"{PFAD}/{pb['id']}/buchen", headers=kopf(a), json={"stichtag": "2024-03-15"})
    assert gesperrt.status_code == 409 and "gesperrt" in gesperrt.text

    falsch = _anlegen(client, kopf(a), konto="9999")
    antwort = client.post(f"{PFAD}/{falsch['id']}/buchen", headers=kopf(a), json={"stichtag": "2024-03-15"})
    assert antwort.status_code in (404, 409, 422), antwort.text
    assert _entwuerfe(a) == []
    liste = {z["id"]: z for z in client.get(PFAD, headers=kopf(a)).json()}
    assert liste[falsch["id"]]["gebucht_bis"] is None


def test_faellig_zeigt_offene_termine_auch_nach_laufzeitende(welt):
    client, kopf, a, _ = welt
    pb = _anlegen(client, kopf(a), turnus="quartalsweise", gueltig_ab="2024-01-15", gueltig_bis="2024-06-30")
    faellig = client.get(f"{PFAD}/faellig?stichtag=2024-12-31", headers=kopf(a)).json()
    assert [(z["id"], z["termine"]) for z in faellig] == [(pb["id"], ["2024-01-15", "2024-04-15"])]
