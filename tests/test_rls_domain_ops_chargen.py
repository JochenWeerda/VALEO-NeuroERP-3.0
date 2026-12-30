"""RLS-Domain Operations: Chargen als valeo_app (rls_ops_chargen_20261229).

Pruefhilfe und Rahmen: tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from rls_domain_support import A, B, SYSTEM

CHARGEN = "domain_ops.ops_chargen"


@pytest.fixture(scope="module")
def probe():
    with support.probe((CHARGEN,)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        key = support.primary_key(conn, CHARGEN)
        rows = {tenant: str(support.seed_row(conn, CHARGEN, tenant)[key]) for tenant in (A, B, SYSTEM)}
        support.as_app(conn)
        yield conn, rows, key


@pytest.fixture
def db(probe):
    conn, rows, key = probe
    savepoint = conn.begin_nested()
    yield conn, rows, key
    if savepoint.is_active:
        savepoint.rollback()


def test_policy_form(db):
    conn, _rows, _key = db
    assert support.shape(conn, CHARGEN) == ("getrennt", "")


def test_mandantengrenze(db):
    conn, rows, key = db
    support.assert_tenant_isolation(conn, CHARGEN, rows[A], rows[B], rows[SYSTEM], key=key,
                                    new_row=lambda tenant: support.insert_row(conn, CHARGEN, tenant, key))


def test_neue_charge_bekommt_den_mandanten_aus_dem_kontext(db):
    """Bis 29.12.2026 landete eine Charge ohne Mandant im Befehl still bei 'legacy-unassigned'."""
    conn, _rows, _key = db
    default = conn.execute(sa.text(
        "SELECT column_default FROM information_schema.columns "
        "WHERE table_schema = 'domain_ops' AND table_name = 'ops_chargen' AND column_name = 'tenant_id'")).scalar()
    assert "rls_current_tenant" in default
