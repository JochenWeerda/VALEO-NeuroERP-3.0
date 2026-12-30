"""RLS-Domains Lager und Logistik: Silos und Touren als valeo_app (rls_silos_touren_20261229).

Pruefhilfe und Rahmen: tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest

import rls_domain_support as support
from rls_domain_support import A, B, SYSTEM

SILOS, TOUREN = "domain_inventory.silos", "domain_log.log_touren"
TABELLEN = (SILOS, TOUREN)


@pytest.fixture(scope="module")
def probe():
    with support.probe(TABELLEN) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        keys = {t: support.primary_key(conn, t) for t in TABELLEN}
        rows = {t: {tenant: str(support.seed_row(conn, t, tenant)[keys[t]]) for tenant in (A, B, SYSTEM)}
                for t in TABELLEN}
        support.as_app(conn)
        yield conn, rows, keys


@pytest.fixture
def db(probe):
    conn, rows, keys = probe
    savepoint = conn.begin_nested()
    yield conn, rows, keys
    if savepoint.is_active:
        savepoint.rollback()


@pytest.mark.parametrize("table", TABELLEN)
def test_policy_form(db, table):
    conn, _rows, _keys = db
    assert support.shape(conn, table) == ("getrennt", "")


@pytest.mark.parametrize("table", TABELLEN)
def test_mandantengrenze(db, table):
    conn, rows, keys = db
    support.assert_tenant_isolation(conn, table, rows[table][A], rows[table][B], rows[table][SYSTEM], key=keys[table],
                                    new_row=lambda tenant: support.insert_row(conn, table, tenant, keys[table]))
