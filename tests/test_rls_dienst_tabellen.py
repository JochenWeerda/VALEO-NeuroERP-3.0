"""RLS fuer die Tabellen der Dienste: Buchungsperioden, Lager, Lagerplaetze, Wareneingaenge und Positionen.

Migration rls_dienst_tabellen_20261231 (Backend) / inventory_0002_mandant_rls (Dienst); Mandantenregel der Dienste
in packages/auth-shared (auth_shared.tenant). Pruefhilfe tests/rls_domain_support.py (valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from fastapi import HTTPException

import rls_domain_support as support
from app.core import finance_periods
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B, SYSTEM

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "auth-shared" / "src"))
from auth_shared.tenant import SITZUNGS_MANDANT, mandant_aus_anfrage, setze_db_mandant, tenant_from_claims  # noqa: E402

pytestmark = pytest.mark.integration

PERIODEN = "public.finance_accounting_periods"
LAGER, PLAETZE = "public.inventory_warehouses", "public.inventory_locations"
EINGAENGE, POSITIONEN = "public.inventory_goods_receipts", "public.inventory_goods_receipt_lines"
TABELLEN = (PERIODEN, LAGER, PLAETZE, EINGAENGE, POSITIONEN)
MANDANTEN = (A, B, SYSTEM)


def _periode(conn, tenant: str, period: str = "2026-10", status: str = "CLOSED") -> str:
    return str(support.seed_row(conn, PERIODEN, tenant, period=period, status=status)["id"])


def _platz(conn, tenant: str, lager: str) -> str:
    return str(support.seed_row(conn, PLAETZE, tenant, warehouse_id=lager)["id"])


def _position(conn, tenant: str, eingang: str, lager: str, platz: str) -> str:
    return str(support.seed_row(conn, POSITIONEN, tenant, goods_receipt_id=eingang, warehouse_id=lager,
                                location_id=platz)["id"])


@pytest.fixture(scope="module")
def probe():
    with support.probe(TABELLEN) as conn:
        support.ensure_tenants(conn, *MANDANTEN)
        lager = {t: str(support.seed_row(conn, LAGER, t)["id"]) for t in MANDANTEN}
        plaetze = {t: _platz(conn, t, lager[t]) for t in MANDANTEN}
        eingaenge = {t: str(support.seed_row(conn, EINGAENGE, t)["id"]) for t in MANDANTEN}
        rows = {
            PERIODEN: {t: _periode(conn, t) for t in MANDANTEN},
            LAGER: lager,
            PLAETZE: plaetze,
            EINGAENGE: eingaenge,
            POSITIONEN: {t: _position(conn, t, eingaenge[t], lager[t], plaetze[t]) for t in MANDANTEN},
        }
        support.as_app(conn)
        yield conn, rows


@pytest.fixture
def db(probe):
    conn, rows = probe
    savepoint = conn.begin_nested()
    yield conn, rows
    if savepoint.is_active:
        savepoint.rollback()


def _neu(conn, rows, table: str, tenant: str) -> str:
    if table == PERIODEN:
        return _periode(conn, tenant, period="2026-11", status="OPEN")
    if table == PLAETZE:
        return _platz(conn, tenant, rows[LAGER][tenant])
    if table == POSITIONEN:
        return _position(conn, tenant, rows[EINGAENGE][tenant], rows[LAGER][tenant], rows[PLAETZE][tenant])
    return str(support.seed_row(conn, table, tenant, _parents=False)["id"])


@pytest.mark.parametrize("table", TABELLEN)
def test_policy_form(db, table):
    conn, _ = db
    assert support.shape(conn, table) == ("getrennt", "")


@pytest.mark.parametrize("table", TABELLEN)
def test_mandantengrenze(db, table):
    conn, rows = db
    support.assert_tenant_isolation(
        conn, table, rows[table][A], rows[table][B], rows[table][SYSTEM],
        new_row=lambda tenant: _neu(conn, rows, table, tenant))


@pytest.mark.parametrize(("table", "werte", "schluessel"), [
    (PLAETZE, lambda r: {"warehouse_id": r[LAGER][B]}, "fk_inventory_locations_warehouse_tenant"),
    (POSITIONEN, lambda r: {"goods_receipt_id": r[EINGAENGE][B], "warehouse_id": r[LAGER][A],
                            "location_id": r[PLAETZE][A]}, "fk_inventory_gr_lines_receipt_tenant"),
    (POSITIONEN, lambda r: {"goods_receipt_id": r[EINGAENGE][A], "warehouse_id": r[LAGER][B],
                            "location_id": r[PLAETZE][A]}, "fk_inventory_gr_lines_warehouse_tenant"),
    (POSITIONEN, lambda r: {"goods_receipt_id": r[EINGAENGE][A], "warehouse_id": r[LAGER][A],
                            "location_id": r[PLAETZE][B]}, "fk_inventory_gr_lines_location_tenant"),
])
def test_verweis_auf_fremden_mandanten_wird_abgewiesen(db, table, werte, schluessel):
    """Der Verbundschluessel: FK-Pruefungen umgehen RLS, er nicht."""
    conn, rows = db
    with tenant_scope(A, "test"):
        fehler = support.rejected_insert_with(conn, table, A, "id", **werte(rows))
    assert "foreign key" in fehler and schluessel in fehler


def test_neue_position_bekommt_den_mandanten_aus_dem_kontext(db):
    """Der Dienst setzt den Mandanten nicht selbst: die Vorgabe rls_current_tenant() traegt ihn ein."""
    conn, rows = db
    with tenant_scope(A, "test"):
        neu = conn.execute(sa.text(
            "INSERT INTO public.inventory_locations (id, warehouse_id, code, location_type, created_at) "
            "VALUES (gen_random_uuid(), :w, 'P-NEU', 'STANDARD', now()) RETURNING tenant_id"
        ), {"w": rows[LAGER][A]}).scalar_one()
    assert neu == A


def test_periodenpruefung_in_fremder_sitzung_bricht_ab(db):
    """Unter RLS waere die geschlossene Periode von B in einer Sitzung von A unsichtbar - "offen" waere falsch."""
    conn, _ = db
    with tenant_scope(A, "test"):
        assert finance_periods.gesperrter_zustand(conn, A, "2026-10") == "CLOSED"
        with pytest.raises(RuntimeError, match="unsichtbar"):
            finance_periods.gesperrter_zustand(conn, B, "2026-10")
    with pytest.raises(RuntimeError, match="unsichtbar"):
        finance_periods.gesperrter_zustand(conn, A, "2026-10")


def test_systemsitzung_sieht_jede_periode(db):
    conn, _ = db
    conn.execute(sa.text("SET LOCAL ROLE valeo_system"))
    try:
        assert finance_periods.gesperrter_zustand(conn, B, "2026-10") == "CLOSED"
    finally:
        support.as_app(conn)


def test_dienstsitzung_setzt_den_mandanten_in_jeder_transaktion(db):
    """auth_shared.setze_db_mandant als after_begin-Listener: die Sitzung sieht nur ihren Mandanten."""
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    conn, rows = db
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    event.listen(session, "after_begin", setze_db_mandant)
    try:
        session.info[SITZUNGS_MANDANT] = B
        sichtbar = {str(r[0]) for r in session.execute(sa.text("SELECT id FROM public.inventory_warehouses"))}
        assert rows[LAGER][B] in sichtbar and not sichtbar & {rows[LAGER][A], rows[LAGER][SYSTEM]}
    finally:
        session.close()


def _anfrage(claims=None):
    return SimpleNamespace(state=SimpleNamespace(**({"auth_claims": claims} if claims is not None else {})))


def test_mandant_kommt_aus_dem_token_nicht_aus_der_kopfzeile():
    assert mandant_aus_anfrage(_anfrage({"tenant_id": "m-1"}), None, "default") == "m-1"
    assert mandant_aus_anfrage(_anfrage({"tenant_id": "m-1"}), " m-1 ", "default") == "m-1"
    for claims, kopf in (({"tenant_id": "m-1"}, "m-2"), ({}, None), ({"tenant_id": "m-1", "mandanten_id": "m-2"}, None)):
        with pytest.raises(HTTPException) as fehler:
            mandant_aus_anfrage(_anfrage(claims), kopf, "default")
        assert fehler.value.status_code == 403


def test_ohne_geprueftes_token_gilt_kopfzeile_oder_standard():
    """Entwicklungsmodus der Middleware oder oeffentlicher Pfad: kein auth_claims."""
    assert mandant_aus_anfrage(_anfrage(), "m-3", "default") == "m-3"
    assert mandant_aus_anfrage(_anfrage(), "  ", "default") == "default"


def test_tenant_from_claims_wie_im_backend():
    from app.auth.tenant import tenant_from_claims as backend

    for raw in ({"tenant_id": "a"}, {"mandanten_id": "a"}, {"tenant_id": "a", "mandanten_id": "a"},
                {"tenant_id": "a", "mandanten_id": "b"}, {"tenant_id": " "}, {"tenant_id": "a b"}, {"tenant_id": 1},
                {"tenant_id": "x" * 65}, None, []):
        assert tenant_from_claims(raw) == backend(raw), raw
