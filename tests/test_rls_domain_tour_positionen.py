"""RLS-Domain Logistik: Positionen der Tour (Stopps, Lieferscheine, Ereignisse) als valeo_app.

Migration rls_tour_positionen_20261230; Pruefhilfe tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B, SYSTEM

pytestmark = pytest.mark.integration

TOUREN = "domain_log.log_touren"
STOPPS, LIEFERSCHEINE, EREIGNISSE = ("domain_log.log_tour_stops", "domain_log.log_tour_delivery_notes",
                                     "domain_log.log_tour_events")
KINDER = (STOPPS, LIEFERSCHEINE, EREIGNISSE)


def _kind(conn, table: str, tenant: str, tour: str, stop: str | None = None) -> str:
    values = {"tour_id": tour}
    if table == LIEFERSCHEINE:
        values["stop_id"] = stop
    return str(support.seed_row(conn, table, tenant, **values)["id"])


@pytest.fixture(scope="module")
def probe():
    with support.probe((TOUREN, *KINDER)) as conn:
        support.ensure_tenants(conn, A, B, SYSTEM)
        touren = {t: str(support.seed_row(conn, TOUREN, t)["id"]) for t in (A, B, SYSTEM)}
        stopps = {t: _kind(conn, STOPPS, t, touren[t]) for t in (A, B, SYSTEM)}
        rows = {STOPPS: stopps}
        for table in (LIEFERSCHEINE, EREIGNISSE):
            rows[table] = {t: _kind(conn, table, t, touren[t], stopps[t]) for t in (A, B, SYSTEM)}
        support.as_app(conn)
        yield conn, rows, touren, stopps


@pytest.fixture
def db(probe):
    conn, *rest = probe
    savepoint = conn.begin_nested()
    yield (conn, *rest)
    if savepoint.is_active:
        savepoint.rollback()


@pytest.mark.parametrize("table", KINDER)
def test_policy_form(db, table):
    conn, *_ = db
    assert support.shape(conn, table) == ("getrennt", "")


@pytest.mark.parametrize("table", KINDER)
def test_mandantengrenze(db, table):
    conn, rows, touren, stopps = db
    support.assert_tenant_isolation(
        conn, table, rows[table][A], rows[table][B], rows[table][SYSTEM],
        new_row=lambda tenant: _kind(conn, table, tenant, touren[tenant], stopps[tenant]))


@pytest.mark.parametrize("table", KINDER)
def test_position_unter_fremder_tour_wird_abgewiesen(db, table):
    """Der Verbundschluessel (tour_id, tenant_id): FK-Pruefungen umgehen RLS, er nicht."""
    conn, _rows, touren, _stopps = db
    with tenant_scope(A, "test"):
        values = {"tour_id": touren[B]}
        fehler = support.rejected_insert_with(conn, table, A, "id", **values)
    assert "foreign key" in fehler and "_tour_tenant" in fehler


def test_fachkette_stopp_anlegen_traegt_den_mandanten_der_tour(db):
    import app.infrastructure.models  # noqa: F401  # registriert domain_shared.tenants fuer die ORM-Fremdschluessel
    from fastapi import HTTPException
    from sqlalchemy.orm import Session

    from app.domains.verladung.repository import TourStopRepository

    conn, _rows, touren, _stopps = db
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        with tenant_scope(A, "test"):
            stopp = TourStopRepository(session, A).create({"tour_id": touren[A], "customer_name": "Hof A"})
            assert stopp.tenant_id == A
            with pytest.raises(HTTPException) as fremd:
                TourStopRepository(session, A).create({"tour_id": touren[B], "customer_name": "Hof B"})
            assert fremd.value.status_code == 404
            neu = stopp.id
        with tenant_scope(B, "test"):
            assert TourStopRepository(session, B).get_by_id(neu) is None
            assert neu not in support.keys(conn, STOPPS)
    finally:
        session.close()
