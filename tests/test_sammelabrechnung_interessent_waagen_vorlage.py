"""Unit tests for Rohware-Sammelabrechnung, Interessenten, eBilanz/ELSTER, Waagenvorlagen."""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from testgrenze import ALLE_FACHROLLEN, ersetze_nutzer

# ---------------------------------------------------------------------------
# Helpers — create minimal test apps per router to avoid full app startup
# ---------------------------------------------------------------------------

def _mock_db():
    """Return a MagicMock that mimics a SQLAlchemy Session."""
    db = MagicMock()
    # execute().mappings().all() → []
    exec_mock = MagicMock()
    exec_mock.mappings.return_value.all.return_value = []
    exec_mock.mappings.return_value.first.return_value = None
    exec_mock.first.return_value = None
    db.execute.return_value = exec_mock
    db.commit.return_value = None
    db.rollback.return_value = None
    return db


TENANT_ID = "00000000-0000-0000-0000-000000000001"


def _app_sammelabrechnung():
    from app.api.v1.endpoints.rohware_sammelabrechnung import router
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id
    app = FastAPI()
    app.include_router(router)
    ersetze_nutzer(app, *ALLE_FACHROLLEN)  # Schreibwege pruefen die Bereichsrolle (19.10.2026)
    db = _mock_db()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_tenant_id] = lambda: TENANT_ID
    return app, db


def _app_customers():
    from app.api.v1.endpoints.customers import router
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id
    app = FastAPI()
    app.include_router(router, prefix="/customers")
    from testgrenze import ersetze_nutzer

    ersetze_nutzer(app, "CRM_BEARBEITEN")  # Interessenten pflegt der Vertrieb
    db = _mock_db()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_tenant_id] = lambda: TENANT_ID
    return app, db


def _app_ebilanz():
    from app.api.v1.endpoints.ebilanz_elster import router
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id
    app = FastAPI()
    app.include_router(router)
    db = _mock_db()
    from app.auth.deps import get_current_user
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test", "roles": ["admin"]}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_tenant_id] = lambda: TENANT_ID
    return app, db


def _app_waagen():
    from app.api.v1.endpoints.waagen_vorlagen import router
    from app.core.database import get_db
    from app.core.tenant import get_tenant_id
    app = FastAPI()
    app.include_router(router)
    ersetze_nutzer(app, *ALLE_FACHROLLEN)  # Schreibwege pruefen die Bereichsrolle (19.10.2026)
    db = _mock_db()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_tenant_id] = lambda: TENANT_ID
    return app, db


# ===========================================================================
# Sammelabrechnung Tests
# ===========================================================================

@pytest.mark.unit
def test_sammelabrechnung_create_returns_id():
    app, db = _app_sammelabrechnung()
    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        m = MagicMock()
        if call_count[0] == 1:
            return m  # INSERT
        m.mappings.return_value.first.return_value = {
            "id": "created-1",
            "bezeichnung": "Abrechnung Aug 2026",
            "abrechnungsperiode": "2026-08",
            "status": "ENTWURF",
            "positionen": [],
            "summe_menge_kg": 0,
            "summe_betrag_eur": 0,
            "erstellt_am": "2026-08-01",
        }
        return m

    db.execute.side_effect = side_effect
    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung", json={
        "bezeichnung": "Abrechnung Aug 2026",
        "abrechnungsperiode": "2026-08",
        "harvest_acceptance_ids": ["id-001", "id-002"],
    })
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["id"] == "created-1"
    assert data["status"] == "ENTWURF"


@pytest.mark.unit
def test_sammelabrechnung_requires_min_2_ids():
    app, _ = _app_sammelabrechnung()
    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung", json={
        "bezeichnung": "Test",
        "abrechnungsperiode": "2026-08",
        "harvest_acceptance_ids": ["only-one"],
    })
    assert resp.status_code == 422


@pytest.mark.unit
def test_sammelabrechnung_berechnen_schema_error_is_503():
    """Fehlende Tabelle / ProgrammingError → fail-closed 503 mit cause/migration_hint."""
    from sqlalchemy.exc import ProgrammingError

    app, db = _app_sammelabrechnung()
    db.execute.side_effect = ProgrammingError(
        "SELECT", {}, Exception('relation "domain_agrar.sammelabrechnungen" does not exist')
    )

    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung/some-id/berechnen")
    assert resp.status_code == 503, resp.text
    detail = resp.json().get("detail") or {}
    assert "cause" in detail
    assert "migration_hint" in detail


@pytest.mark.unit
def test_sammelabrechnung_berechnen_unknown_is_404():
    app, _ = _app_sammelabrechnung()
    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung/missing-id/berechnen")
    assert resp.status_code == 404, resp.text


@pytest.mark.unit
def test_sammelabrechnung_buchen_requires_berechnet():
    app, db = _app_sammelabrechnung()
    select_mock = MagicMock()
    select_mock.mappings.return_value.first.return_value = {
        "id": "some-id",
        "status": "BERECHNET",
        "summe_betrag_eur": 0,
        "bezeichnung": "T",
    }
    update_mock = MagicMock()
    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return select_mock
        return update_mock

    db.execute.side_effect = side_effect

    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung/some-id/buchen")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["gebucht"] is True
    assert data.get("op_angelegt") is False
    assert "buchungsnr" in data


@pytest.mark.unit
def test_sammelabrechnung_buchen_op_failure_is_not_gebucht():
    """Betrag > 0 und OP-INSERT scheitert → kein gebucht:true (Belegbruch)."""
    from sqlalchemy.exc import ProgrammingError

    app, db = _app_sammelabrechnung()
    select_mock = MagicMock()
    select_mock.mappings.return_value.first.return_value = {
        "id": "some-id",
        "status": "BERECHNET",
        "summe_betrag_eur": 100.0,
        "bezeichnung": "T",
    }
    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return select_mock  # load header
        if call_count[0] == 2:
            return MagicMock()  # UPDATE status
        raise ProgrammingError(
            "INSERT", {}, Exception('relation "domain_erp.offene_posten" does not exist')
        )

    db.execute.side_effect = side_effect

    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung/some-id/buchen")
    assert resp.status_code == 503, resp.text
    body = resp.json()
    assert body.get("gebucht") is not True
    detail = body.get("detail") or {}
    assert "cause" in detail
    db.rollback.assert_called()


@pytest.mark.unit
def test_sammelabrechnung_buchen_entwurf_is_409():
    app, db = _app_sammelabrechnung()
    select_mock = MagicMock()
    select_mock.mappings.return_value.first.return_value = {
        "id": "some-id",
        "status": "ENTWURF",
        "summe_betrag_eur": 0,
        "bezeichnung": "T",
    }
    db.execute.return_value = select_mock

    client = TestClient(app)
    resp = client.post("/agrar/sammelabrechnung/some-id/buchen")
    assert resp.status_code == 409, resp.text


@pytest.mark.unit
def test_sammelabrechnung_delete_entwurf_ok():
    app, db = _app_sammelabrechnung()

    # Mock: first execute for SELECT status → return a row with status=ENTWURF
    select_mock = MagicMock()
    select_mock.mappings.return_value.first.return_value = {"status": "ENTWURF"}
    delete_mock = MagicMock()

    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return select_mock
        return delete_mock

    db.execute.side_effect = side_effect

    client = TestClient(app)
    resp = client.delete("/agrar/sammelabrechnung/some-id")
    assert resp.status_code == 204


# ===========================================================================
# Interessenten Tests
# ===========================================================================

@pytest.mark.unit
def test_interessent_create_generates_nr():
    app, db = _app_customers()

    year_mock = MagicMock()
    year_mock.scalar.return_value = 2026
    max_mock = MagicMock()
    max_mock.scalar.return_value = 7
    insert_mock = MagicMock()
    insert_mock.mappings.return_value.first.return_value = {
        "id": "00000000-0000-0000-0000-000000000008",
        "tenant_id": TENANT_ID,
        "company": "Mustermann GmbH",
        "email": "info@mustermann.de",
        "source": "website",
        "status": "NEW",
        "notes": "[INT-2026-00008]",
    }
    db.execute.side_effect = [year_mock, max_mock, insert_mock]

    client = TestClient(app)
    resp = client.post("/customers/interessenten", json={
        "name": "Mustermann GmbH",
        "email": "info@mustermann.de",
        "herkunft": "WEBSITE",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["interessenten_nr"] == "INT-2026-00008"
    assert data["name"] == "Mustermann GmbH"
    assert data["status"] == "NEW"
    assert data["tenant_id"] == TENANT_ID
    calls = db.execute.call_args_list
    assert "MAX(SUBSTRING" in str(calls[1].args[0])
    assert calls[1].args[1]["tid"] == TENANT_ID
    assert "INSERT INTO domain_crm.crm_leads" in str(calls[2].args[0])
    assert calls[2].args[1]["notizen"] == "[INT-2026-00008]"
    assert calls[2].args[1]["tid"] == TENANT_ID
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize("method,path,status", [
    ("GET", "/customers/interessenten", 503),
    ("POST", "/customers/interessenten", 409),
])
def test_interessent_database_error_is_an_http_response(method, path, status):
    app, db = _app_customers()
    db.execute.side_effect = RuntimeError("Datenbank nicht erreichbar")
    kwargs = {"json": {"name": "Testfirma"}} if method == "POST" else {}
    response = TestClient(app).request(method, path, **kwargs)
    assert response.status_code == status
    hint = response.headers["X-Migration-Hint"]
    assert "domain_crm.crm_leads" in hint
    assert "alembic upgrade head" in hint
    assert response.json()["detail"]["migration_hint"] == hint
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.unit
def test_interessent_konvertieren_returns_kunden_nr():
    app, db = _app_customers()

    interessent_row = {
        "id": "int-001",
        "interessenten_nr": "INT-2026-00001",
        "name": "Mustermann GmbH",
        "email": "info@mustermann.de",
        "telefon": None,
        "status": "INTERESSENT",
    }
    load_mock = MagicMock()
    load_mock.mappings.return_value.first.return_value = interessent_row
    update_mock = MagicMock()

    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return load_mock
        return update_mock

    db.execute.side_effect = side_effect

    client = TestClient(app)
    # Seit 28.12.2026 wandelt der Weg ueber den Lead-Dienst um (eine Kundennummer je Lead).
    from unittest.mock import patch

    with patch(
        "app.services.crm_lead_gen_service.CrmLeadGenService.convert_lead",
        return_value={"lead_id": "int-001", "kunden_nr": "LINT001", "kunden_id": "k-1", "status": "CONVERTED"},
    ) as umwandeln:
        resp = client.post("/customers/interessenten/int-001/konvertieren")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kunden_nr"] == "LINT001"
    assert data["status"] == "KUNDE"
    umwandeln.assert_called_once_with("int-001")


# ===========================================================================
# eBilanz / ELSTER Tests
# ===========================================================================

@pytest.mark.unit
def test_ebilanz_export_taxonomie_69():
    app, _ = _app_ebilanz()
    client = TestClient(app)
    resp = client.post("/ebilanz/export/erstellen", json={
        "wirtschaftsjahr": 2025,
        "bilanzart": "HGB",
        "berichtsperiode_von": "2025-01-01",
        "berichtsperiode_bis": "2025-12-31",
        "steuernummer": "123/456/78901",
        "finanzamt_nr": "2845",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["taxonomie_version"] == "6.9"
    assert "export_id" in data
    assert data["status"] == "ERSTELLT"


@pytest.mark.unit
def test_ebilanz_validation_requires_existing_export():
    app, db = _app_ebilanz()
    response = TestClient(app).post("/ebilanz/export/some-export-id/validieren")
    assert response.status_code == 404
    db.commit.assert_not_called()


@pytest.mark.unit
def test_ebilanz_transmission_cannot_invent_a_ticket():
    app, db = _app_ebilanz()
    response = TestClient(app).post("/ebilanz/export/some-export-id/uebertragen")
    assert response.status_code == 404
    assert "elster_transfer_ticket" not in response.json()
    db.commit.assert_not_called()


@pytest.mark.unit
def test_ebilanz_eric_readiness_declares_external_gates():
    app, _ = _app_ebilanz()
    client = TestClient(app)
    resp = client.get("/ebilanz/eric-readiness")
    assert resp.status_code == 200
    data = resp.json()
    assert data["repo_contract_ready"] is False
    assert data["status"] == "NOT_READY_EXTERNAL_GATE"
    assert data["xbrl_taxonomie_version"] == "6.9"
    assert any("ERiC" in gate for gate in data["external_gates"])


# ===========================================================================
# Waagenvorlagen Tests
# ===========================================================================

@pytest.mark.unit
def test_waagen_vorlage_create_and_apply():
    app, db = _app_waagen()

    created_id = None

    # Track calls: first is INSERT (create), second is SELECT (anwenden)
    insert_mock = MagicMock()
    vorlage_data = {
        "id": "vorlage-001",
        "name": "Standard Weizen",
        "waage_id": "W01",
        "kontrakt_nr": "KNR-2026-001",
        "lieferant_nr": "LF-001",
        "fahrer_name": "Hans Müller",
        "kfz_kennzeichen": "MÜ-AB-123",
        "lager_id": "LAG-01",
        "silo_id": "SILO-03",
        "sorte_nr": "WZ001",
        "artikel_nr": "ART-WZ",
        "charge_nr": None,
        "ist_aktiv": True,
        "verwendungen_count": 5,
    }
    select_mock = MagicMock()
    select_mock.mappings.return_value.first.return_value = vorlage_data
    update_mock = MagicMock()

    call_count = [0]

    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            return insert_mock
        elif call_count[0] == 2:
            return select_mock
        return update_mock

    db.execute.side_effect = side_effect

    client = TestClient(app)

    # Create
    resp_create = client.post("/waagen/vorlagen", json={
        "name": "Standard Weizen",
        "waage_id": "W01",
        "kontrakt_nr": "KNR-2026-001",
        "lieferant_nr": "LF-001",
    })
    assert resp_create.status_code == 201
    created = resp_create.json()
    assert "id" in created

    # Apply
    resp_apply = client.post(f"/waagen/vorlagen/vorlage-001/anwenden")
    assert resp_apply.status_code == 200
    data = resp_apply.json()
    assert "vorausgefuellt" in data
    assert data["vorausgefuellt"]["waage_id"] == "W01"
    assert "hinweis" in data


@pytest.mark.unit
def test_waagen_vorlage_soft_delete():
    app, db = _app_waagen()
    client = TestClient(app)
    resp = client.delete("/waagen/vorlagen/vorlage-001")
    assert resp.status_code == 204
    # Verify an UPDATE was issued (ist_aktiv=FALSE) — inspect the TextClause text directly
    db.execute.assert_called()
    first_call = db.execute.call_args_list[0]
    # first positional arg is the sqlalchemy TextClause
    sql_clause = first_call[0][0]
    sql_text = str(sql_clause).lower()
    assert "ist_aktiv" in sql_text
