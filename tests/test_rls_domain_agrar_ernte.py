"""RLS-Domain Agrar: Ernteannahme und Erzeugerabrechnung als valeo_app (rls_agrar_ernte_abrechnung_20261231).

Pruefhilfe und Rahmen: tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.tenant_context import tenant_scope

import rls_domain_support as support
from rls_domain_support import A, B, SYSTEM

TABELLEN = (
    "domain_agrar.harvest_acceptances",
    "domain_agrar.agrar_selbstabrechnungen",
    "domain_agrar.agrar_selbstabrechnung_status_log",
    "domain_agrar.agrar_trocknung_abrechnungen",
    "domain_agrar.agrar_partie_links",
)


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


@pytest.mark.parametrize("table", TABELLEN)
def test_mandant_ist_pflicht(db, table):
    conn, _rows, _keys = db
    spalte = conn.execute(text(
        "SELECT is_nullable, column_default FROM information_schema.columns "
        "WHERE table_schema || '.' || table_name = :t AND column_name = 'tenant_id'"
    ), {"t": table}).one()
    assert spalte.is_nullable == "NO"
    assert "rls_current_tenant" in (spalte.column_default or "")


def test_sammelabrechnung_sieht_die_annahme_eines_anderen_mandanten_nicht(db):
    """``_load_harvest_row`` liest nur ueber die ID; die Grenze zieht der Zeilenschutz."""
    conn, rows, _keys = db
    fremd = rows["domain_agrar.harvest_acceptances"][B]
    with tenant_scope(A, "test"):
        sql = text("SELECT 1 FROM domain_agrar.harvest_acceptances WHERE id = :id")
        assert conn.execute(sql, {"id": fremd}).first() is None
