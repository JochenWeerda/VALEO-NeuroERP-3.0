"""Geschaeftsjahr anlegen: dieselben Regeln wie beim Lesen, Perioden aus den Monaten des Jahres (27.12.2026).

Vorher nahm die Maske jedes Datumspaar an (erst Bilanz und Vortrag wiesen es ab), liess Ueberschneidungen zu und
legte beim abweichenden Jahr 01.07.-30.06. die Perioden Januar bis Dezember von ``jahr_nr`` an.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]

PFAD = "/api/v1/fibu/geschaeftsjahre"


@pytest.fixture
def mandant():
    kennung = f"gj-{uuid.uuid4().hex[:10]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                   {"i": kennung})
        db.commit()
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        kopf = {"Authorization": "Bearer dev-token", "X-Tenant-ID": kennung, "Content-Type": "application/json"}
        yield client, kopf, kennung
    with SessionLocal() as db:
        db.execute(text("DELETE FROM domain_shared.fibu_perioden WHERE tenant_id = :t"), {"t": kennung})
        db.execute(text("DELETE FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t"), {"t": kennung})
        db.commit()


def _anlegen(client, kopf, jahr, beginn, ende, **mehr):
    return client.post(PFAD, headers=kopf, json={"jahr_nr": jahr, "bezeichnung": f"GJ {jahr}",
                                                 "datum_beginn": beginn, "datum_ende": ende, **mehr})


def test_abweichendes_jahr_bekommt_die_perioden_seiner_monate(mandant):
    client, kopf, _ = mandant
    antwort = _anlegen(client, kopf, 2026, "2025-07-01", "2026-06-30")
    assert antwort.status_code == 201, antwort.text
    assert (antwort.json()["anzahl_perioden_ware"], antwort.json()["anzahl_perioden_fibu"]) == (12, 12)
    perioden = client.get(f"{PFAD}/2026/perioden", headers=kopf).json()
    assert [(p["periode_nr"], p["datum_von"], p["datum_bis"]) for p in (perioden[0], perioden[6], perioden[-1])] == [
        (1, "2025-07-01", "2025-07-31"), (7, "2026-01-01", "2026-01-31"), (12, "2026-06-01", "2026-06-30")]
    assert perioden[7]["datum_bis"] == "2026-02-28"


def test_rumpfjahr_hat_weniger_perioden(mandant):
    client, kopf, _ = mandant
    antwort = _anlegen(client, kopf, 2025, "2025-01-01", "2025-06-30")
    assert antwort.status_code == 201, antwort.text
    assert antwort.json()["anzahl_perioden_fibu"] == 6
    assert len(client.get(f"{PFAD}/2025/perioden", headers=kopf).json()) == 6
    falsch = _anlegen(client, kopf, 2024, "2024-01-01", "2024-06-30", anzahl_perioden_ware=12)
    assert falsch.status_code == 422 and "6 Monate" in falsch.text


@pytest.mark.parametrize(("jahr", "beginn", "ende", "grund"), [
    (2026, "2026-01-15", "2027-01-14", "Monatsersten"),
    (2026, "2026-01-01", "2027-03-31", "15 Monate"),
    (2030, "2026-01-01", "2026-12-31", "passt nicht"),
])
def test_ungueltige_jahre_werden_beim_anlegen_abgewiesen(mandant, jahr, beginn, ende, grund):
    client, kopf, kennung = mandant
    antwort = _anlegen(client, kopf, jahr, beginn, ende)
    assert antwort.status_code == 422 and grund in antwort.text, antwort.text
    with SessionLocal() as db:
        assert db.execute(text("SELECT count(*) FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t"),
                          {"t": kennung}).scalar() == 0


def test_ueberschneidung_wird_abgewiesen_fremde_mandanten_stoeren_nicht(mandant):
    client, kopf, _ = mandant
    assert _anlegen(client, kopf, 2026, "2025-07-01", "2026-06-30").status_code == 201
    ueber = _anlegen(client, kopf, 2025, "2025-01-01", "2025-12-31")
    assert ueber.status_code == 409 and "Geschäftsjahr 2026" in ueber.text, ueber.text
    assert _anlegen(client, kopf, 2027, "2026-07-01", "2027-06-30").status_code == 201
    fremd = {**kopf, "X-Tenant-ID": f"gj-fremd-{uuid.uuid4().hex[:6]}"}
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                   {"i": fremd["X-Tenant-ID"]})
        db.commit()
    try:
        assert _anlegen(client, fremd, 2026, "2026-01-01", "2026-12-31").status_code == 201
    finally:
        with SessionLocal() as db:
            for tabelle in ("fibu_perioden", "fibu_geschaeftsjahre"):
                db.execute(text(f"DELETE FROM domain_shared.{tabelle} WHERE tenant_id = :t"),  # noqa: S608 - fester Name
                           {"t": fremd["X-Tenant-ID"]})
            db.commit()


def test_periode_sperren_meldet_unbekannte_periode(mandant):
    client, kopf, _ = mandant
    assert _anlegen(client, kopf, 2025, "2025-01-01", "2025-06-30").status_code == 201
    assert client.patch(f"{PFAD}/2025/perioden/9/sperren", headers=kopf).status_code == 404
    gesperrt = client.patch(f"{PFAD}/2025/perioden/6/sperren", headers=kopf)
    assert gesperrt.status_code == 200 and gesperrt.json() == {"jahr_nr": 2025, "periode_nr": 6, "gesperrt": True}
