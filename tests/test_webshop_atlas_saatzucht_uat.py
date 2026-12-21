"""Tests for webshop_integration, atlas_zollausfuhr, saatzucht, o2c_uat_scaffold endpoints."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.api.v1.endpoints import (
    atlas_zollausfuhr,
    o2c_uat_scaffold,
)
from testgrenze import ALLE_FACHROLLEN, ersetze_nutzer


# ── Client factories ──────────────────────────────────────────────────────────

def _mock_db():
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = []
    db.execute.return_value.fetchone.return_value = None
    db.commit.return_value = None
    db.rollback.return_value = None
    return db


def _atlas_client() -> TestClient:
    app = FastAPI()
    db = _mock_db()
    app.dependency_overrides[atlas_zollausfuhr.get_db] = lambda: db
    app.dependency_overrides[atlas_zollausfuhr.get_tenant_id] = lambda: "test-tenant"
    app.include_router(atlas_zollausfuhr.router)
    ersetze_nutzer(app, *ALLE_FACHROLLEN)  # Schreibwege pruefen die Bereichsrolle (19.10.2026)
    return TestClient(app)


def _uat_client() -> TestClient:
    app = FastAPI()
    db = _mock_db()
    app.dependency_overrides[o2c_uat_scaffold.get_db] = lambda: db
    app.dependency_overrides[o2c_uat_scaffold.get_tenant_id] = lambda: "test-tenant"
    app.include_router(o2c_uat_scaffold.router)
    ersetze_nutzer(app, *ALLE_FACHROLLEN)  # Schreibwege pruefen die Bereichsrolle (19.10.2026)
    return TestClient(app)


# Webshop-Tests: tests/test_webshop_persistenz.py (Pruefstand-Datenbank statt Speicher-Ersatz, 20.10.2026).

@pytest.mark.unit
def test_atlas_anmeldung_create_entwurf():
    # Clear in-memory store before test
    atlas_zollausfuhr._store.clear()
    client = _atlas_client()
    payload = {
        "referenz_nr": "REF-2026-001",
        "ausfuhrland_code": "DE",
        "bestimmungsland_code": "FR",
        "anmelder_eori": "DE123456789",
        "waren_positionen": [
            {
                "warennummer_hs8": "10019900",
                "bezeichnung": "Weizen",
                "menge": 100.0,
                "einheit": "t",
                "statistischer_wert_eur": 20000.0,
                "ursprungsland": "DE",
            }
        ],
        "befoerderungsart": 30,
        "ausfuehrender_nr": "LF-001",
        "ausfuhrdatum": "2026-06-01",
        "lieferbedingung": "FCA",
    }
    resp = client.post("/zoll/ausfuhranmeldungen", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "ENTWURF"


@pytest.mark.unit
def test_atlas_uebermitteln_mrn_format():
    atlas_zollausfuhr._store.clear()
    # Seed one record directly into the store
    from uuid import uuid4
    from datetime import datetime
    rec_id = str(uuid4())
    atlas_zollausfuhr._store[rec_id] = {
        "id": rec_id,
        "referenz_nr": "REF-X",
        "ausfuhrland_code": "DE",
        "bestimmungsland_code": "PL",
        "anmelder_eori": "DE999",
        "waren_positionen": [],
        "befoerderungsart": 30,
        "ausfuehrender_nr": "LF-X",
        "ausfuhrdatum": "2026-06-01",
        "lieferbedingung": "FOB",
        "status": "ENTWURF",
        "atlas_mrn": None,
        "erstellt_am": datetime.utcnow().isoformat(),
    }

    client = _atlas_client()
    resp = client.post(f"/zoll/ausfuhranmeldungen/{rec_id}/uebermitteln")
    assert resp.status_code == 200
    body = resp.json()
    # Entwicklung: ausdruecklich Simulation, keine Uebermittlung (20.10.2026).
    assert body["uebermittelt"] is False and body["simuliert"] is True
    assert body["neuer_status"] == "SIMULIERT"
    assert body["atlas_mrn"].startswith("DE")


@pytest.mark.unit
def test_atlas_uebermitteln_ausserhalb_der_entwicklung_wird_nicht_vorgetaeuscht(monkeypatch):
    from app.core.config import settings

    atlas_zollausfuhr._store.clear()
    monkeypatch.setattr(settings, "APP_ENV", "production")
    resp = _atlas_client().post("/zoll/ausfuhranmeldungen/egal/uebermitteln")
    assert resp.status_code == 503
    assert "nicht eingerichtet" in resp.json()["detail"]


@pytest.mark.unit
def test_atlas_warennummern_suche_weizen():
    client = _atlas_client()
    resp = client.get("/zoll/warennummern/suche", params={"q": "weizen"})
    assert resp.status_code == 200
    body = resp.json()
    hs_codes = [item["hs8"] for item in body]
    assert "10019900" in hs_codes


# Saatzucht: Saatgutpartien gegen den Pruefstand in tests/test_saatgut_partien.py (S1b, ohne Speicher-Rueckfall).

# ── O2C UAT tests ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_o2c_uat_readiness_covers_o2c_p2p_partie_chain():
    client = _uat_client()

    resp = client.get("/uat/o2c/readiness")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "repo_ready"
    assert body["scenario_steps"] == 7
    assert {item["domain"] for item in body["coverage"]} == {"O2C", "P2P", "PARTIE"}
    assert "goods_receipt_to_settlement" in body["coverage"][1]["covered_paths"]
    assert "signed_uat_protocol" in body["required_external_gates"]


@pytest.mark.unit
def test_o2c_uat_szenario_7_schritte():
    o2c_uat_scaffold._store.clear()
    client = _uat_client()
    payload = {
        "szenario_name": "Weizen-Vollkette Q2/2026",
        "rohwarengruppe": "GETREIDE",
        "region": "NRW",
        "test_menge_t": 100.0,
        "test_preis_eur_t": 220.0,
    }
    resp = client.post("/uat/o2c/szenarien", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["schritte"]) == 7
    assert body["gesamtstatus"] == "OFFEN"


@pytest.mark.unit
def test_o2c_uat_schritt_bestanden():
    o2c_uat_scaffold._store.clear()
    client = _uat_client()
    # Create scenario
    create_resp = client.post("/uat/o2c/szenarien", json={
        "szenario_name": "Test NDS",
        "rohwarengruppe": "OELFRUECHTE",
        "region": "NDS",
    })
    szenario_id = create_resp.json()["id"]

    # Mark step 1 as BESTANDEN
    resp = client.post(
        f"/uat/o2c/szenarien/{szenario_id}/schritt/1/ausfuehren",
        json={"status": "BESTANDEN", "dauer_ms": 120},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["schritt_nr"] == 1
    assert body["status"] == "BESTANDEN"


@pytest.mark.unit
def test_o2c_uat_alle_bestanden_gesamtstatus():
    o2c_uat_scaffold._store.clear()
    client = _uat_client()
    create_resp = client.post("/uat/o2c/szenarien", json={
        "szenario_name": "Volltest BY",
        "rohwarengruppe": "LEGUMINOSEN",
        "region": "BY",
    })
    szenario_id = create_resp.json()["id"]

    # Mark all 7 steps as BESTANDEN
    for nr in range(1, 8):
        resp = client.post(
            f"/uat/o2c/szenarien/{szenario_id}/schritt/{nr}/ausfuehren",
            json={"status": "BESTANDEN"},
        )
        assert resp.status_code == 200

    final = resp.json()
    assert final["gesamtstatus"] == "BESTANDEN"


@pytest.mark.unit
def test_o2c_uat_bericht_deckungsgrad():
    o2c_uat_scaffold._store.clear()
    client = _uat_client()
    create_resp = client.post("/uat/o2c/szenarien", json={
        "szenario_name": "Teiltest SH",
        "rohwarengruppe": "HACKFRUECHTE",
        "region": "SH",
    })
    szenario_id = create_resp.json()["id"]

    # Mark 3 of 7 steps as BESTANDEN
    for nr in range(1, 4):
        client.post(
            f"/uat/o2c/szenarien/{szenario_id}/schritt/{nr}/ausfuehren",
            json={"status": "BESTANDEN"},
        )

    resp = client.get(f"/uat/o2c/szenarien/{szenario_id}/bericht")
    assert resp.status_code == 200
    body = resp.json()
    summary = body["zusammenfassung"]
    assert summary["bestanden"] == 3
    assert abs(summary["deckungsgrad_prozent"] - 42.86) < 0.01
