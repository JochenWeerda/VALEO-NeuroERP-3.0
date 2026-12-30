"""Exercise the actual finance handlers against the shared probe database.

Runs on TEST_DATABASE_URL as valeo_app under RLS and is rolled back. Until 30.12.2026 the table
was created from the ORM model in in-memory SQLite: no migration schema, no row-level security.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import rls_domain_support as support
from app.auth.deps import get_tenant_id
from app.core.database import get_db
from app.core.tenant_context import tenant_scope
from app.finance.models import NebenbuchAbstimmung
from app.finance.router import router
from rls_domain_support import A, B
from testgrenze import ersetze_nutzer

TABELLE = "public.nebenbuch_abstimmungen"


@pytest.fixture(scope="module")
def probe():
    with support.probe((TABELLE,)) as conn:
        support.ensure_tenants(conn, A, B)
        support.as_app(conn)
        yield conn


@pytest.fixture
def api(probe):
    application = FastAPI()
    application.include_router(router)
    tenant = {"id": A}
    savepoint = probe.begin_nested()
    session = Session(bind=probe, join_transaction_mode="create_savepoint")

    async def db_override():
        # wie die Mandanten-Middleware: jede Anfrage traegt ihren Mandanten in die Sitzung
        with tenant_scope(tenant["id"], "test"):
            yield session

    try:
        with tenant_scope(A, "test"):
            assert session.execute(select(NebenbuchAbstimmung)).scalars().all() == []
        application.dependency_overrides[get_db] = db_override
        ersetze_nutzer(application, "FINANCE_BEARBEITEN")
        application.dependency_overrides[get_tenant_id] = lambda: tenant["id"]
        with TestClient(application) as client:
            yield client, session, tenant
    finally:
        session.close()
        if savepoint.is_active:
            savepoint.rollback()


@pytest.mark.parametrize("datum,periode", [("2026-01-01", "2026-01"),
                                          ("2026-12-31", "2026-12")])
def test_creation_is_persisted_and_readable_with_complete_response(api, datum, periode):
    client, session, _ = api
    response = client.post("/finance/abstimmung/nebenbuch", json={
        "abstimmungs_datum": datum, "buchungskreis": "DE01"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["periode"] == periode
    assert body["tenant_id"] == A
    assert body["status"] == "OFFEN"
    assert [body[k] for k in ("nebenbuch_saldo", "hauptbuch_saldo", "differenz")] == [0, 0, 0]
    assert body["nicht_abgestimmte"] == []
    session.expire_all()
    with tenant_scope(A, "test"):
        saved = session.execute(select(NebenbuchAbstimmung).where(
            NebenbuchAbstimmung.id == body["id"])).scalar_one()
    assert saved.periode == periode
    assert saved.tenant_id == A
    detail = client.get(f'/finance/abstimmung/nebenbuch/{body["id"]}')
    assert detail.status_code == 200
    assert detail.json() == body


def test_other_tenant_cannot_read_or_list_saved_reconciliation(api):
    client, _, tenant = api
    response = client.post("/finance/abstimmung/nebenbuch", json={
        "abstimmungs_datum": "2026-10-06", "buchungskreis": "DE01"})
    assert response.status_code == 200, response.text
    tenant["id"] = B
    detail = client.get(f'/finance/abstimmung/nebenbuch/{response.json()["id"]}')
    assert detail.status_code == 404
    listed = client.get("/finance/abstimmung/nebenbuch")
    assert listed.status_code == 200
    assert listed.json() == []


def test_missing_record_returns_not_found(api):
    client, _, _ = api
    response = client.get("/finance/abstimmung/nebenbuch/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"] == "Abstimmung nicht gefunden"
