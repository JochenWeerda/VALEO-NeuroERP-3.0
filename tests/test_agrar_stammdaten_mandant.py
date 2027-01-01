"""Agrar-Stammdaten je Mandant (agrar_stammdaten_mandant_20270101).

Zeilenschutz fuer PSM, Duenger, Sachkunde, Futterprotokolle und Reklamationen als valeo_app; Artikel- und
Partienummern sind je Mandant eindeutig, nicht systemweit. Pruefhilfe: tests/rls_domain_support.py (valeo_probe,
zurueckgerollt).
"""

from __future__ import annotations

import uuid

import pytest
import sqlalchemy as sa

from app.core.tenant_context import tenant_scope

import rls_domain_support as support
from rls_domain_support import A, B, SYSTEM

TABELLEN = (
    "domain_agrar.agrar_psm",
    "domain_agrar.agrar_duenger",
    "domain_agrar.agrar_sachkunde",
    "domain_agrar.feeding_logs",
    "domain_ops.reklamationen",
)
# Tabelle -> Spalte der fachlichen Nummer, die je Mandant eindeutig ist
NUMMERN = {
    "domain_agrar.agrar_saatgut": "artikelnummer",
    "domain_agrar.agrar_duenger": "artikelnummer",
    "domain_agrar.agrar_psm": "artikelnummer",
    "domain_agrar.agrar_biostimulanzien": "artikelnummer",
    "domain_agrar.agrar_partien": "partie_number",
}


@pytest.fixture(scope="module")
def probe():
    with support.probe(TABELLEN + tuple(NUMMERN)) as conn:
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
def test_mandant_kommt_aus_dem_kontext(db, table):
    conn, _rows, _keys = db
    vorgabe = conn.execute(sa.text(
        "SELECT column_default FROM information_schema.columns "
        "WHERE table_schema || '.' || table_name = :t AND column_name = 'tenant_id'"
    ), {"t": table}).scalar()
    assert "rls_current_tenant" in (vorgabe or "")


@pytest.mark.parametrize("table", sorted(NUMMERN))
def test_nummer_ist_je_mandant_eindeutig(db, table):
    """Zwei Mandanten duerfen dieselbe Nummer fuehren (BVL-Nummer, PAR-<Tag>-001); derselbe Mandant nicht zweimal."""
    conn, _rows, _keys = db
    spalte = NUMMERN[table]
    nummer = f"T-{uuid.uuid4().hex[:10]}"
    for tenant in (A, B):
        with tenant_scope(tenant, "test"):
            support.insert_row(conn, table, tenant, **{spalte: nummer})
    with tenant_scope(A, "test"):
        savepoint = conn.begin_nested()
        with pytest.raises(sa.exc.IntegrityError, match="duplicate key"):
            support.insert_row(conn, table, A, **{spalte: nummer})
        savepoint.rollback()
