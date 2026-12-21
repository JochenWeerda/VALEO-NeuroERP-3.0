"""SPEC-P1-08 — FEFO-Pick berücksichtigt MHD vor Eingangsdatum."""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest


def _mock_db_fefo(lots: list[dict]):
    """Return lots on SELECT inventory_lots; support consume updates."""
    db = MagicMock()
    store = {lot["id"]: dict(lot) for lot in lots}

    def side_effect(stmt, params=None):
        sql = str(stmt)
        m = MagicMock()
        if "FROM domain_inventory.inventory_lots" in sql and "ORDER BY" in sql:
            sorted_lots = sorted(
                store.values(),
                key=lambda x: (x.get("mhd") is None, x.get("mhd") or date.max, x.get("created_at") or date.min),
            )
            active = [lot for lot in sorted_lots if lot.get("status") == "AKTIV" and float(lot.get("current_qty", 0)) > 0]
            m.mappings.return_value.all.return_value = active
            return m
        if "FROM domain_inventory.inventory_lots" in sql and "WHERE id" in sql:
            lot_id = (params or {}).get("id")
            lot = store.get(lot_id)
            m.mappings.return_value.first.return_value = lot
            return m
        if "UPDATE domain_inventory.inventory_lots" in sql:
            lot_id = (params or {}).get("id")
            if lot_id in store:
                store[lot_id]["current_qty"] = params.get("qty")
                store[lot_id]["status"] = params.get("status")
            return m
        if "INSERT INTO domain_inventory.inventory_lot_movements" in sql:
            return m
        m.mappings.return_value.first.return_value = None
        m.mappings.return_value.all.return_value = []
        return m

    db.execute.side_effect = side_effect
    return db, store


pytestmark = pytest.mark.unit


class TestSpecP108FefoPick:
    def test_pick_uses_earliest_mhd_first(self):
        from app.services.inventory_lot_trace_service import pick_lots_fefo

        today = date.today()
        lots = [
            {
                "id": "lot-late",
                "tenant_id": "t1",
                "article_id": "art-1",
                "warehouse_id": "wh-1",
                "current_qty": 100.0,
                "mhd": today + timedelta(days=60),
                "status": "AKTIV",
                "created_at": today - timedelta(days=30),
            },
            {
                "id": "lot-early-mhd",
                "tenant_id": "t1",
                "article_id": "art-1",
                "warehouse_id": "wh-1",
                "current_qty": 50.0,
                "mhd": today + timedelta(days=5),
                "status": "AKTIV",
                "created_at": today - timedelta(days=1),
            },
        ]
        db, store = _mock_db_fefo(lots)
        allocations = pick_lots_fefo(db, "t1", "art-1", "wh-1", 40.0)

        assert len(allocations) == 1
        assert allocations[0]["lot_id"] == "lot-early-mhd"
        assert allocations[0]["consumed_qty"] == 40.0

    def test_pick_spans_multiple_lots_in_fefo_order(self):
        from app.services.inventory_lot_trace_service import pick_lots_fefo

        today = date.today()
        lots = [
            {
                "id": "lot-a",
                "tenant_id": "t1",
                "article_id": "art-1",
                "warehouse_id": "wh-1",
                "current_qty": 30.0,
                "mhd": today + timedelta(days=10),
                "status": "AKTIV",
                "created_at": today,
            },
            {
                "id": "lot-b",
                "tenant_id": "t1",
                "article_id": "art-1",
                "warehouse_id": "wh-1",
                "current_qty": 30.0,
                "mhd": today + timedelta(days=20),
                "status": "AKTIV",
                "created_at": today,
            },
        ]
        db, _store = _mock_db_fefo(lots)
        allocations = pick_lots_fefo(db, "t1", "art-1", "wh-1", 50.0)

        assert [a["lot_id"] for a in allocations] == ["lot-a", "lot-b"]
        assert sum(a["consumed_qty"] for a in allocations) == pytest.approx(50.0)
        db.commit.assert_called_once_with()
        sql = str(db.execute.call_args_list[0].args[0])
        assert "mhd >= CURRENT_DATE" in sql and "FOR UPDATE" in sql

    def test_list_lots_fefo_sql_orders_mhd_before_created_at(self):
        from app.services.inventory_lot_trace_service import list_lots_fefo

        today = date.today()
        lots = [
            {"id": "1", "mhd": today + timedelta(days=30), "created_at": today - timedelta(days=10), "status": "AKTIV", "tenant_id": "t1"},
            {"id": "2", "mhd": today + timedelta(days=5), "created_at": today, "status": "AKTIV", "tenant_id": "t1"},
        ]
        db = MagicMock()

        def side_effect(stmt, params=None):
            m = MagicMock()
            if "ORDER BY mhd ASC NULLS LAST, created_at ASC" in str(stmt):
                sorted_lots = sorted(lots, key=lambda x: (x["mhd"], x["created_at"]))
                m.mappings.return_value.all.return_value = sorted_lots
            else:
                m.mappings.return_value.all.return_value = []
            return m

        db.execute.side_effect = side_effect
        result = list_lots_fefo(db, "t1", article_id="art-1")
        assert [r["id"] for r in result] == ["2", "1"]


def test_shortage_does_not_consume_first_lot():
    from app.services.inventory_lot_trace_service import LotTraceError, pick_lots_fefo

    db, store = _mock_db_fefo([{"id": "a", "tenant_id": "t1", "status": "AKTIV", "current_qty": 3}])
    with pytest.raises(LotTraceError, match="Unterdeckung"):
        pick_lots_fefo(db, "t1", "art", "wh", 4)
    assert store["a"]["current_qty"] == 3
    db.commit.assert_not_called()
    db.rollback.assert_called_once_with()


def test_second_lot_failure_rolls_back_without_intermediate_commit(monkeypatch):
    from app.services import inventory_lot_trace_service as service

    db, _ = _mock_db_fefo([{"id": key, "tenant_id": "t1", "status": "AKTIV", "current_qty": 2}
                           for key in ("a", "b")])
    original = service.consume_lot

    def consume(session, lot_id, *args, **kwargs):
        if lot_id == "b":
            raise RuntimeError("journal failed")
        return original(session, lot_id, *args, **kwargs)

    monkeypatch.setattr(service, "consume_lot", consume)
    with pytest.raises(RuntimeError, match="journal failed"):
        service.pick_lots_fefo(db, "t1", "art", "wh", 3)
    db.commit.assert_not_called()
    db.rollback.assert_called_once_with()


@pytest.mark.parametrize("quantity", [0, -1, float("inf"), float("nan"), 0.0001, 1.0001, 100_000_000_000])
def test_invalid_consumption_before_lock(quantity):
    from app.services.inventory_lot_trace_service import LotTraceError, consume_lot, pick_lots_fefo

    db = MagicMock()
    with pytest.raises(LotTraceError):
        consume_lot(db, "a", "t", quantity)
    with pytest.raises(LotTraceError):
        pick_lots_fefo(db, "t", "art", "wh", quantity)
    db.execute.assert_not_called()


@pytest.mark.parametrize("status,reason", [("GESPERRT", None), ("AKTIV", "QS"), (None, None)])
def test_direct_consumption_respects_hold(status, reason):
    from app.services.inventory_lot_trace_service import LotTraceError, consume_lot

    db, store = _mock_db_fefo([dict(id="a", tenant_id="t", status=status, sperrgrund=reason, current_qty=1)])
    with pytest.raises(LotTraceError, match="gesperrt"):
        consume_lot(db, "a", "t", 1)
    assert db.execute.call_count == 1
    assert store["a"]["current_qty"] == 1
    db.commit.assert_not_called()


def test_smallest_consumption():
    from app.services.inventory_lot_trace_service import consume_lot

    db, store = _mock_db_fefo([dict(id="a", tenant_id="t", status="AKTIV", current_qty=0.001)])
    consume_lot(db, "a", "t", 0.001)
    assert store["a"]["current_qty"] == 0
