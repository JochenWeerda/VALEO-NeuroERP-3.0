"""Nutzerprofile: eigene Nutzer und System-Konten lesen, nur eigene aendern (valeo_app).

Migration rls_shared_users_20261230 (Nutzerentscheidung 30.12.2026); Pruefhilfe tests/rls_domain_support.py
(valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B, ROOT, SYSTEM

pytestmark = pytest.mark.integration

TABLE = "domain_shared.users"
MIGRATION = ROOT / "alembic" / "versions" / "rls_shared_users_20261230.py"


def _nutzer(conn, tenant: str, name: str) -> str:
    return support.insert_row(conn, TABLE, tenant, id=f"rls-users-{name}", keycloak_id=f"rls-users-{name}",
                              username=f"rls-users-{name}", email=f"rls-users-{name}@example.invalid",
                              first_name="Probe", last_name=name, is_active=True)


@pytest.fixture(scope="module")
def probe():
    with support.probe((TABLE,)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        rows = {tenant: _nutzer(conn, tenant, name) for tenant, name in ((A, "a"), (B, "b"), (SYSTEM, "system"))}
        support.as_app(conn)
        yield conn, rows


@pytest.fixture
def db(probe):
    conn, rows = probe
    savepoint = conn.begin_nested()
    yield conn, rows
    if savepoint.is_active:
        savepoint.rollback()


def test_freigabe_begruendet_und_form(db):
    conn, _ = db
    exceptions = json.loads((ROOT / "docs" / "admin" / "rls-exceptions.json").read_text(encoding="utf-8"))
    assert TABLE in exceptions["system_lesbar"]
    assert TABLE not in exceptions["zurueckgestellt"]
    assert support.shape(conn, TABLE) == ("getrennt_system", "")


def test_eigene_und_system_konten_lesen_nur_eigene_aendern(db):
    conn, rows = db
    with tenant_scope(A, "test"):
        assert support.keys(conn, TABLE) >= {rows[A], rows[SYSTEM]}
        assert rows[B] not in support.keys(conn, TABLE)
        for other in (rows[B], rows[SYSTEM]):
            assert support.affected(conn, f"UPDATE {TABLE} SET last_name = 'x' WHERE id = :k", {"k": other}) == 0
            assert support.affected(conn, f"UPDATE {TABLE} SET tenant_id = :a WHERE id = :k", {"k": other, "a": A}) == 0
            assert support.affected(conn, f"DELETE FROM {TABLE} WHERE id = :k", {"k": other}) == 0
        assert "row-level security" in support.rejected(
            conn, f"UPDATE {TABLE} SET tenant_id = 'system' WHERE id = :k", {"k": rows[A]})
        assert "row-level security" in support.rejected_insert_with(
            conn, TABLE, SYSTEM, "id", id="rls-users-x", keycloak_id="rls-users-x", username="rls-users-x",
            email="rls-users-x@example.invalid", first_name="P", last_name="x")
    assert support.keys(conn, TABLE) == set()


def test_neuer_nutzer_bekommt_den_mandanten_aus_dem_kontext(db):
    conn, _ = db
    spalte = conn.execute(sa.text(
        "SELECT column_default, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'domain_shared' AND table_name = 'users' AND column_name = 'tenant_id'")).one()
    assert "rls_current_tenant" in spalte[0] and spalte[1] == "NO"


def test_migration_loescht_nur_die_benannten_testkonten():
    quelle = MIGRATION.read_text(encoding="utf-8")
    assert 'TESTKONTEN = ("test-export-user", "test-delete-user")' in quelle
    assert "WHERE id = ANY(:ids) AND tenant_id = 'default'" in quelle
    assert "_verweise(bind)" in quelle


def test_fachkette_akteur_und_anmeldung_nur_im_eigenen_mandanten(db):
    from fastapi import HTTPException

    from app.core.akteur import bekannter_nutzer

    conn, rows = db
    with tenant_scope(A, "test"):
        assert bekannter_nutzer(conn, rows[A], tenant_id=A) == rows[A]
        with pytest.raises(HTTPException) as fremd:
            bekannter_nutzer(conn, rows[B], tenant_id=B)
        assert fremd.value.status_code == 403


def test_fachkette_doppelte_email_bei_anderem_mandanten_ist_konflikt(db):
    from sqlalchemy.orm import Session

    from app.core.exceptions import ConflictError
    from app.services.personal_service import PersonalService

    conn, _ = db
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        with tenant_scope(A, "test"):
            payload = SimpleNamespace(email="rls-users-b@example.invalid", name="Probe Doppelt", position=None,
                                      status="aktiv", abteilung=None)
            with pytest.raises(ConflictError):
                PersonalService(session, A).create_mitarbeiter(payload)
    finally:
        session.close()

