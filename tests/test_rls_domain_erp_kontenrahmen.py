"""Kontenplan: eigene Konten plus gemeinsamen Kontenrahmen lesen, nur eigene aendern (valeo_app).

Migration rls_erp_kontenrahmen_20261229; Pruefhilfe tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import json

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B, ROOT, SYSTEM

pytestmark = pytest.mark.integration

TABLE = "domain_erp.chart_of_accounts"
NUMMERN = {A: "99001", B: "99002", SYSTEM: "99003"}


@pytest.fixture(scope="module")
def probe():
    with support.probe((TABLE,)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        rows = {tenant: support.insert_row(conn, TABLE, tenant, account_number=NUMMERN[tenant],
                                           account_name=f"Konto {tenant}", account_type="expense")
                for tenant in (A, B, SYSTEM)}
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


def test_eigenes_und_gemeinsames_lesen_nur_eigenes_aendern(db):
    conn, rows = db
    with tenant_scope(A, "test"):
        assert support.keys(conn, TABLE) >= {rows[A], rows[SYSTEM]}
        assert rows[B] not in support.keys(conn, TABLE)
        for other in (rows[B], rows[SYSTEM]):
            assert support.affected(conn, f"UPDATE {TABLE} SET account_name = 'x' WHERE id = :k", {"k": other}) == 0
            assert support.affected(conn, f"UPDATE {TABLE} SET tenant_id = :a WHERE id = :k", {"k": other, "a": A}) == 0
            assert support.affected(conn, f"DELETE FROM {TABLE} WHERE id = :k", {"k": other}) == 0
        assert "row-level security" in support.rejected_insert_with(
            conn, TABLE, SYSTEM, "id", account_number="99004", account_name="neu", account_type="expense")
        assert "row-level security" in support.rejected(
            conn, f"UPDATE {TABLE} SET tenant_id = 'system' WHERE id = :k", {"k": rows[A]})
        neu = support.insert_row(conn, TABLE, A, account_number="99005", account_name="eigen", account_type="expense")
        assert support.affected(conn, f"DELETE FROM {TABLE} WHERE id = :k", {"k": neu}) == 1
    assert support.keys(conn, TABLE) == set()


def test_neues_konto_bekommt_den_mandanten_aus_dem_kontext(db):
    conn, _ = db
    default = conn.execute(sa.text(
        "SELECT column_default FROM information_schema.columns "
        "WHERE table_schema = 'domain_erp' AND table_name = 'chart_of_accounts' AND column_name = 'tenant_id'")).scalar()
    assert "rls_current_tenant" in default


def test_fachkette_steuerfindung_liest_eigene_und_gemeinsame_konten(db):
    from sqlalchemy.orm import Session

    from app.finance import steuerschluessel

    conn, _ = db
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        with tenant_scope(A, "test"):
            konten = steuerschluessel._konten(session, A, list(NUMMERN.values()))
    finally:
        session.close()
    assert set(konten) == {NUMMERN[A], NUMMERN[SYSTEM]}
