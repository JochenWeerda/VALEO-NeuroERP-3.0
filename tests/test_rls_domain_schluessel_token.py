"""RLS fuer API-Schluessel und ICS-Abo-Token als valeo_app (01.01.2027).

Die drei Tabellen standen ohne RLS (Ausnahmegrund "identitaet"). Der ICS-Feed wird ohne Anmeldung ueber den Token
abgerufen: Das Nachschlagen des Mandanten laeuft darum ueber valeo_system, das Lesen der Termine danach im Kontext
dieses Mandanten. Vorher las der Feed ``calendar_items`` (seit 2026 unter RLS) ohne Kontext und waere in Produktion
leer gewesen.

Pruefhilfe und Rahmen: tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import inspect

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from app.api.v1.endpoints import planung_kalender
from app.services import calendar_projection_service as kalender
from rls_domain_support import A, B, SYSTEM

SH = "domain_shared"
API_KEYS, ADMIN_KEYS, ICS = f"{SH}.api_keys", f"{SH}.admin_api_keys", f"{SH}.calendar_ics_tokens"
ISOLATED = (API_KEYS, ADMIN_KEYS, ICS)


@pytest.fixture(scope="module")
def probe():
    with support.probe(ISOLATED) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        rows = {}
        for table in ISOLATED:
            for tenant in (A, B, SYSTEM):
                rows[table, tenant] = str(support.seed_row(conn, table, tenant)["id"])
        support.as_app(conn)
        yield conn, rows


@pytest.fixture
def db(probe):
    conn, rows = probe
    savepoint = conn.begin_nested()
    yield conn, rows
    if savepoint.is_active:
        savepoint.rollback()


@pytest.mark.integration
@pytest.mark.parametrize("table", ISOLATED)
def test_schluessel_und_token_nur_im_eigenen_mandanten(db, table):
    conn, rows = db
    support.assert_tenant_isolation(conn, table, rows[table, A], rows[table, B], rows[table, SYSTEM])


@pytest.mark.integration
def test_ics_token_nur_ueber_die_systemrolle_ohne_kontext_auffindbar(db):
    conn, rows = db
    support.assert_background_needs_explicit_context(conn, ICS, rows[ICS, A], rows[ICS, B])


@pytest.mark.unit
def test_feed_schlaegt_ueber_valeo_system_nach_und_liest_im_mandantenkontext():
    quelle = inspect.getsource(kalender.mandant_fuer_ics_token)
    assert "cross_tenant_scope(" in quelle and "system_session()" in quelle and "READ ONLY" in quelle
    feed = inspect.getsource(planung_kalender.get_ics_feed)
    assert "mandant_fuer_ics_token(token)" in feed
    assert feed.index("tenant_scope(tenant_id") < feed.index(".ics_content(")
    assert "tenant_for_ics_token" not in feed  # nie ueber die Anwendungsanmeldung ohne Mandant


@pytest.mark.integration
def test_feed_ohne_systemzugang_findet_keinen_token(db, monkeypatch):
    """Ohne SYSTEM_DATABASE_URL faellt system_session auf die Anwendungsanmeldung zurueck: sie sieht keinen Token."""
    conn, _ = db
    from app.core.tenant_context import cross_tenant_scope

    hash_a = support.as_owner(conn, f"SELECT token_hash FROM {ICS} WHERE tenant_id = :t LIMIT 1", {"t": A})[0][0]
    with cross_tenant_scope("test: Anwendungsanmeldung ohne Systemzugang"):
        gefunden = conn.execute(sa.text(f"SELECT tenant_id FROM {ICS} WHERE token_hash = :h"), {"h": hash_a}).all()
    assert gefunden == []
