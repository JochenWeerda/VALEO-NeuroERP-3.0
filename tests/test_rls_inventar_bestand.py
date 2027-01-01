"""RLS fuer Partien, Bestaende, Bewegungen und EPCIS-Ereignisse des Inventar-Dienstes.

Migration rls_inventar_bestand_20261231 (Backend) / inventory_0003_bestand_rls (Dienst). Vorher kannte die
Backend-Kette die Tabellen nicht, Partien/Bestaende/Bewegungen hatten keinen Mandanten, und ein Wareneingang fand
die Partie eines anderen Mandanten ueber Artikel und Partienummer. Pruefhilfe tests/rls_domain_support.py
(valeo_probe, zurueckgerollt).
"""

from __future__ import annotations

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from rls_domain_support import A, B, SYSTEM

pytestmark = pytest.mark.integration

LAGER, PLAETZE = "public.inventory_warehouses", "public.inventory_locations"
PARTIEN, BESTAND = "public.inventory_lots", "public.inventory_stock_items"
BEWEGUNGEN, EREIGNISSE = "public.inventory_transactions", "public.inventory_epcis_events"
TABELLEN = (PARTIEN, BESTAND, BEWEGUNGEN, EREIGNISSE)
MANDANTEN = (A, B, SYSTEM)


def _id(row) -> str:
    return str(row["id"])


def _partie(conn, tenant):
    return _id(support.seed_row(conn, PARTIEN, tenant, _parents=False, sku="ART-1", lot_number="P-1"))


def _bestand(conn, tenant, lager, platz, partie):
    return _id(support.seed_row(conn, BESTAND, tenant, _parents=False, warehouse_id=lager, location_id=platz,
                                lot_id=partie))


def _bewegung(conn, tenant, bestand, platz):
    return _id(support.seed_row(conn, BEWEGUNGEN, tenant, _parents=False, stock_item_id=bestand,
                                transaction_type="RECEIPT", to_location_id=platz))


def _ereignis(conn, tenant, partie):
    return _id(support.seed_row(conn, EREIGNISSE, tenant, _parents=False, event_type="OBJECT", lot_id=partie))


@pytest.fixture(scope="module")
def probe():
    with support.probe(TABELLEN + (LAGER, PLAETZE)) as conn:
        support.ensure_tenants(conn, *MANDANTEN)
        lager = {t: _id(support.seed_row(conn, LAGER, t)) for t in MANDANTEN}
        plaetze = {t: _id(support.seed_row(conn, PLAETZE, t, warehouse_id=lager[t])) for t in MANDANTEN}
        partien = {t: _partie(conn, t) for t in MANDANTEN}
        bestand = {t: _bestand(conn, t, lager[t], plaetze[t], partien[t]) for t in MANDANTEN}
        rows = {
            LAGER: lager, PLAETZE: plaetze, PARTIEN: partien, BESTAND: bestand,
            BEWEGUNGEN: {t: _bewegung(conn, t, bestand[t], plaetze[t]) for t in MANDANTEN},
            EREIGNISSE: {t: _ereignis(conn, t, partien[t]) for t in MANDANTEN},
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
    if table == PARTIEN:
        return _partie(conn, tenant)
    if table == BESTAND:
        return _bestand(conn, tenant, rows[LAGER][tenant], rows[PLAETZE][tenant], rows[PARTIEN][tenant])
    if table == BEWEGUNGEN:
        return _bewegung(conn, tenant, rows[BESTAND][tenant], rows[PLAETZE][tenant])
    return _ereignis(conn, tenant, rows[PARTIEN][tenant])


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
    (BESTAND, lambda r: {"warehouse_id": r[LAGER][B], "location_id": r[PLAETZE][A], "lot_id": r[PARTIEN][A]},
     "fk_inventory_stock_items_warehouse_tenant"),
    (BESTAND, lambda r: {"warehouse_id": r[LAGER][A], "location_id": r[PLAETZE][B], "lot_id": r[PARTIEN][A]},
     "fk_inventory_stock_items_location_tenant"),
    (BESTAND, lambda r: {"warehouse_id": r[LAGER][A], "location_id": r[PLAETZE][A], "lot_id": r[PARTIEN][B]},
     "fk_inventory_stock_items_lot_tenant"),
    (BEWEGUNGEN, lambda r: {"stock_item_id": r[BESTAND][B], "transaction_type": "RECEIPT"},
     "fk_inventory_transactions_stock_item_tenant"),
    (BEWEGUNGEN, lambda r: {"stock_item_id": r[BESTAND][A], "transaction_type": "TRANSFER",
                            "from_location_id": r[PLAETZE][B]}, "fk_inventory_transactions_from_location_tenant"),
    (BEWEGUNGEN, lambda r: {"stock_item_id": r[BESTAND][A], "transaction_type": "TRANSFER",
                            "to_location_id": r[PLAETZE][B]}, "fk_inventory_transactions_to_location_tenant"),
    (EREIGNISSE, lambda r: {"event_type": "OBJECT", "lot_id": r[PARTIEN][B]}, "fk_inventory_epcis_events_lot_tenant"),
])
def test_verweis_auf_fremden_mandanten_wird_abgewiesen(db, table, werte, schluessel):
    """Der Verbundschluessel: FK-Pruefungen umgehen RLS, er nicht."""
    conn, rows = db
    with tenant_scope(A, "test"):
        fehler = support.rejected_insert_with(conn, table, A, "id", **werte(rows))
    assert "foreign key" in fehler and schluessel in fehler


def test_partiensuche_findet_nur_die_eigene_partie(db):
    """Der Wareneingang sucht die Partie ueber Artikel und Partienummer - B hat dieselbe Nummer."""
    conn, rows = db
    with tenant_scope(A, "test"):
        gefunden = conn.execute(sa.text(
            "SELECT id::text FROM public.inventory_lots WHERE sku = 'ART-1' AND lot_number = 'P-1'"
        )).scalars().all()
    assert gefunden == [rows[PARTIEN][A]]


@pytest.mark.parametrize("table", (PARTIEN, BESTAND, BEWEGUNGEN, EREIGNISSE))
def test_mandant_kommt_aus_dem_kontext(db, table):
    """Fehlt tenant_id im Befehl, traegt die Vorgabe rls_current_tenant() den Mandanten der Sitzung ein."""
    conn, rows = db
    spalten = {
        PARTIEN: ("sku, lot_number, created_at", "'ART-2', 'P-2', now()", {}),
        BESTAND: ("warehouse_id, location_id, lot_id, quantity, reserved_quantity, created_at",
                  ":w, :l, :p, 0, 0, now()", {"w": rows[LAGER][A], "l": rows[PLAETZE][A], "p": rows[PARTIEN][A]}),
        BEWEGUNGEN: ("stock_item_id, transaction_type, quantity, created_at", ":s, 'RECEIPT', 1, now()",
                     {"s": rows[BESTAND][A]}),
        EREIGNISSE: ("event_type, event_time, created_at", "'OBJECT', now(), now()", {}),
    }[table]
    with tenant_scope(A, "test"):
        neu = conn.execute(sa.text(
            "INSERT INTO " + table + " (id, " + spalten[0] + ") VALUES (gen_random_uuid(), " + spalten[1] + ") "  # nosec B608  # reviewed-safe: Tabellen- und Spaltenliste sind Testliterale
            "RETURNING tenant_id"
        ), spalten[2]).scalar_one()
    assert neu == A
