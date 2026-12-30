"""RLS-Domain Agrar: Saatgut-Katalog als valeo_app (rls_agrar_saatgut_20261229).

Pruefhilfe und Rahmen: tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest

import rls_domain_support as support
from rls_domain_support import A, B, SYSTEM

SAATGUT = "domain_agrar.agrar_saatgut"


@pytest.fixture(scope="module")
def probe():
    with support.probe((SAATGUT,)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        key = support.primary_key(conn, SAATGUT)
        rows = {tenant: str(support.seed_row(conn, SAATGUT, tenant)[key]) for tenant in (A, B, SYSTEM)}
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
    assert support.shape(conn, SAATGUT) == ("getrennt", "")


def test_mandantengrenze(db):
    conn, rows, key = db
    support.assert_tenant_isolation(conn, SAATGUT, rows[A], rows[B], rows[SYSTEM], key=key,
                                    new_row=lambda tenant: support.insert_row(conn, SAATGUT, tenant, key))
