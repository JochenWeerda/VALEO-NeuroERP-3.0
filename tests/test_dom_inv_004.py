"""DOM-INV-004 Unit Tests — LotTrace (.2), CountClose (.3), CorrectionStorno (.4)."""
from __future__ import annotations

import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock


def _mock_db(sql_map: dict):
    """Dispatch db.execute() on SQL keywords → return values."""
    db = MagicMock()

    def side_effect(stmt, params=None):
        sql = str(stmt)
        m = MagicMock()
        for keyword, value in sql_map.items():
            if keyword in sql:
                if isinstance(value, list):
                    m.mappings.return_value.all.return_value = value
                    m.mappings.return_value.first.return_value = value[0] if value else None
                else:
                    m.mappings.return_value.first.return_value = value
                    m.mappings.return_value.all.return_value = [value] if value is not None else []
                return m
        m.mappings.return_value.first.return_value = None
        m.mappings.return_value.all.return_value = []
        return m

    db.execute.side_effect = side_effect
    return db


# ---------------------------------------------------------------------------
# Lot Trace Service
# ---------------------------------------------------------------------------

class TestLotTraceService:
    @pytest.mark.parametrize("quantity", [0, -1, float("inf"), float("nan"), 0.0001, 1.0001, 100_000_000_000])
    def test_invalid_receipt_never_writes_lot_or_journal(self, quantity):
        from app.services.inventory_lot_trace_service import LotTraceError, create_lot

        db = _mock_db({})
        with pytest.raises(LotTraceError):
            create_lot(db, "t1", "article-1", "wh-1", "LOT-001", quantity)
        db.execute.assert_not_called()
        db.commit.assert_not_called()

    @pytest.mark.parametrize("quantity", [0.001, 99_999_999_999.999])
    def test_receipt_limits_match_journal(self, quantity):
        from app.services.inventory_lot_trace_service import create_lot

        db = _mock_db({})
        result = create_lot(db, "t1", "article-1", "wh-1", "LOT-001", quantity)
        lot, movement = db.execute.call_args_list
        assert lot.args[1]["initial_qty"] == movement.args[1]["quantity"] == result["current_qty"] == quantity
        db.commit.assert_called_once()

    def test_create_lot_returns_id(self):
        from app.services.inventory_lot_trace_service import create_lot
        db = _mock_db({})
        result = create_lot(db, "t1", "article-1", "wh-1", "LOT-001", 1000.0)
        assert result["lot_number"] == "LOT-001"
        assert result["current_qty"] == 1000.0
        assert result["status"] == "AKTIV"
        db.commit.assert_called_once()

    def test_consume_lot_ok(self):
        from app.services.inventory_lot_trace_service import consume_lot
        lot_data = {
            "id": "lot-1", "tenant_id": "t1", "current_qty": 500.0,
            "mhd": date.today() + timedelta(days=30), "status": "AKTIV"
        }
        db = _mock_db({"inventory_lots": lot_data})
        result = consume_lot(db, "lot-1", "t1", 200.0)
        assert result["consumed_qty"] == 200.0
        assert result["remaining_qty"] == pytest.approx(300.0)
        assert result["status"] == "AKTIV"

    def test_consume_lot_exhausted(self):
        from app.services.inventory_lot_trace_service import consume_lot
        lot_data = {
            "id": "lot-1", "tenant_id": "t1", "current_qty": 100.0,
            "mhd": None, "status": "AKTIV"
        }
        db = _mock_db({"inventory_lots": lot_data})
        result = consume_lot(db, "lot-1", "t1", 100.0)
        assert result["status"] == "ERSCHÖPFT"

    def test_consume_overdrawn_raises(self):
        from app.services.inventory_lot_trace_service import consume_lot, LotTraceError
        lot_data = {
            "id": "lot-1", "tenant_id": "t1", "current_qty": 50.0,
            "mhd": None, "status": "AKTIV"
        }
        db = _mock_db({"inventory_lots": lot_data})
        with pytest.raises(LotTraceError, match="Unterdeckung"):
            consume_lot(db, "lot-1", "t1", 100.0)

    def test_consume_expired_mhd_raises(self):
        from app.services.inventory_lot_trace_service import consume_lot, LotTraceError
        lot_data = {
            "id": "lot-1", "tenant_id": "t1", "current_qty": 500.0,
            "mhd": date.today() - timedelta(days=1), "status": "AKTIV"
        }
        db = _mock_db({"inventory_lots": lot_data})
        with pytest.raises(LotTraceError, match="abgelaufen"):
            consume_lot(db, "lot-1", "t1", 100.0)

    def test_consume_missing_lot_raises(self):
        from app.services.inventory_lot_trace_service import consume_lot, LotTraceError
        db = _mock_db({"inventory_lots": None})
        with pytest.raises(LotTraceError, match="nicht gefunden"):
            consume_lot(db, "lot-missing", "t1", 50.0)


# ---------------------------------------------------------------------------
# Count Close Service
# ---------------------------------------------------------------------------

class TestCountCloseService:
    def test_differenz_buchen_creates_corrections(self, monkeypatch):
        book = MagicMock()
        monkeypatch.setattr("app.services.inventory_count_close_service.InventoryService.process_stock_movement", book)
        from app.services.inventory_count_close_service import differenz_buchen
        count_data = {"id": "cnt-1", "tenant_id": "t1", "status": "posted", "warehouse_id": "wh-1"}
        lines = [
            {"id": "line-1", "article_id": "art-1", "expected_qty": 100.0, "counted_qty": 90.0},
            {"id": "line-2", "article_id": "art-2", "expected_qty": 50.0, "counted_qty": 50.0},
        ]
        db = _mock_db({"inventory_counts": count_data, "inventory_count_lines": lines})
        db.query.return_value.filter.return_value.all.return_value = [("art-1", "t")]
        result = differenz_buchen(db, "cnt-1", "t1")
        assert book.call_args.kwargs["unit"] == "t"
        book.assert_called_once()
        assert book.call_args.kwargs["buchungsschluessel"] == "inventur:cnt-1:line-1"
        assert book.call_args.kwargs["quantity"] == -10
        assert book.call_args.kwargs["commit"] is False
        assert result["corrections_created"] == 1
        assert result["lines_skipped_idempotent"] == 0

    def test_differenz_buchen_wrong_status_raises(self):
        from app.services.inventory_count_close_service import differenz_buchen, CountCloseError
        count_data = {"id": "cnt-1", "tenant_id": "t1", "status": "draft", "warehouse_id": "wh-1"}
        db = _mock_db({"inventory_counts": count_data})
        with pytest.raises(CountCloseError, match="posted"):
            differenz_buchen(db, "cnt-1", "t1")

    def test_differenz_buchen_missing_count_raises(self):
        from app.services.inventory_count_close_service import differenz_buchen, CountCloseError
        db = _mock_db({"inventory_counts": None})
        with pytest.raises(CountCloseError, match="nicht gefunden"):
            differenz_buchen(db, "cnt-missing", "t1")


# ---------------------------------------------------------------------------
# Correction Storno Service
# ---------------------------------------------------------------------------

class TestCorrectionStornoService:
    def test_storno_creates_reversal(self):
        from app.services.inventory_correction_service import storno_korrektur
        orig = {
            "id": "corr-1", "tenant_id": "t1",
            "article_id": "art-1", "warehouse_id": "wh-1",
            "movement_type": "ABGANG", "quantity": 100.0, "unit": "kg",
            "source_document_type": "KORREKTUR",
        }
        # differentiate SELECT by id vs SELECT by storno_ref
        db = MagicMock()
        def side_effect(stmt, params=None):
            sql = str(stmt)
            m = MagicMock()
            if "storno_ref" in sql and "SELECT" in sql:
                m.mappings.return_value.first.return_value = None  # no existing storno
            elif "inventory_stock_movements" in sql and "SELECT" in sql:
                m.mappings.return_value.first.return_value = orig
            else:
                m.mappings.return_value.first.return_value = None
            return m
        db.execute.side_effect = side_effect
        result = storno_korrektur(db, "corr-1", "t1")
        assert result["movement_type"] == "ZUGANG"
        assert result["quantity"] == 100.0
        assert result["source_document_type"] == "STORNO"
        assert result["idempotent"] is False

    def test_storno_idempotent(self):
        from app.services.inventory_correction_service import storno_korrektur
        orig = {
            "id": "corr-1", "tenant_id": "t1",
            "article_id": "art-1", "warehouse_id": "wh-1",
            "movement_type": "ABGANG", "quantity": 100.0, "unit": "kg",
            "source_document_type": "KORREKTUR",
        }
        existing_storno = {
            "id": "storno-1", "storno_ref": "corr-1",
            "movement_type": "ZUGANG", "quantity": 100.0,
            "source_document_type": "STORNO",
        }
        # First call returns orig, second (storno check) returns existing_storno
        call_count = [0]
        db = MagicMock()

        def side_effect(stmt, params=None):
            sql = str(stmt)
            m = MagicMock()
            call_count[0] += 1
            if "WHERE id = :id" in sql and "storno_ref" not in sql:
                m.mappings.return_value.first.return_value = orig
            elif "storno_ref" in sql:
                m.mappings.return_value.first.return_value = existing_storno
            else:
                m.mappings.return_value.first.return_value = None
            return m

        db.execute.side_effect = side_effect
        result = storno_korrektur(db, "corr-1", "t1")
        assert result["idempotent"] is True
        assert result["id"] == "storno-1"
        db.commit.assert_not_called()

    def test_storno_of_storno_raises(self):
        from app.services.inventory_correction_service import storno_korrektur, CorrectionError
        storno_data = {
            "id": "storno-1", "tenant_id": "t1",
            "article_id": "art-1", "warehouse_id": "wh-1",
            "movement_type": "ZUGANG", "quantity": 100.0, "unit": "kg",
            "source_document_type": "STORNO",
        }
        db = _mock_db({"inventory_stock_movements": storno_data})
        with pytest.raises(CorrectionError, match="selbst ein Storno"):
            storno_korrektur(db, "storno-1", "t1")


def test_regular_inventory_posting_prevents_second_difference(monkeypatch):
    from app.services.inventory_count_close_service import differenz_buchen

    book = MagicMock()
    monkeypatch.setattr("app.services.inventory_count_close_service.InventoryService.process_stock_movement", book)
    db = _mock_db({
        "inventory_counts": {"tenant_id": "t1", "status": "posted"},
        "inventory_count_lines": [{"id": "L", "article_id": "a", "counted_qty": 5, "expected_qty": 0}],
        "bestandsbuchung_schluessel": {"bewegung_id": "M"},
    })
    result = differenz_buchen(db, "C", "t1")
    assert result["lines_skipped_idempotent"] == 1
    assert db.execute.call_args.args[1] == {"ref": "L", "tid": "t1", "key": "inventur:C:L"}
    book.assert_not_called()


@pytest.mark.parametrize("unit", ["kg", "t", "Stk", "  ", None])
def test_count_valuation_and_movement_use_same_article_unit(monkeypatch, unit):
    import asyncio
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.api.v1.endpoints.inventory_counts import post_inventory_count

    header, lines, articles = MagicMock(), MagicMock(), MagicMock()
    header.filter.return_value.first.return_value = SimpleNamespace(status="counted", warehouse_id="W")
    lines.filter.return_value.all.return_value = [
        SimpleNamespace(id="L", article_id="A", counted_qty=8, expected_qty=5,
                        warehouse_id=None, batch_number=None)
    ]
    articles.filter.return_value.all.return_value = [("A", unit)]
    db = MagicMock()
    db.query.side_effect = [header, lines, articles]
    valuation = MagicMock(return_value="draft")
    movement = MagicMock()
    monkeypatch.setattr("app.services.bestandsbewertung.entwerfe_bestandsbuchung", valuation)
    monkeypatch.setattr("app.domains.inventory.application.services.inventory_service."
                        "InventoryService.process_stock_movement", movement)
    if not (unit or "").strip():
        with pytest.raises(HTTPException) as failure:
            asyncio.run(post_inventory_count("C", "T", db))
        assert failure.value.status_code == 422
        valuation.assert_not_called()
        movement.assert_not_called()
        db.commit.assert_not_called()
        return

    asyncio.run(post_inventory_count("C", "T", db))
    assert valuation.call_args.args[-1] == [("A", 3, unit)]
    assert movement.call_args.args[3] == 3
    assert movement.call_args.kwargs["unit"] == unit
    db.commit.assert_called_once_with()


def test_difference_without_article_unit_rolls_back(monkeypatch):
    from app.services.inventory_count_close_service import CountCloseError, differenz_buchen

    db = _mock_db({
        "inventory_counts": {"tenant_id": "t1", "status": "posted"},
        "inventory_count_lines": [{"id": "L", "article_id": "A", "counted_qty": 3, "expected_qty": 0}],
    })
    db.query.return_value.filter.return_value.all.return_value = []
    book = MagicMock()
    monkeypatch.setattr("app.services.inventory_count_close_service.InventoryService.process_stock_movement", book)
    with pytest.raises(CountCloseError):
        differenz_buchen(db, "C", "t1")
    book.assert_not_called()
    db.rollback.assert_called_once_with()
    db.commit.assert_not_called()


def test_count_lines_load_units_in_one_query_and_leave_unknown_unit_empty():
    import asyncio
    from types import SimpleNamespace
    from app.api.v1.endpoints.inventory_counts import get_count_lines

    db = MagicMock()
    header, lines, articles = MagicMock(), MagicMock(), MagicMock()
    db.query.side_effect = [header, lines, articles]
    lines.filter.return_value.all.return_value = [
        SimpleNamespace(id=article_id, article_id=article_id, inventory_count_id="C")
        for article_id in ("A", "B", "D")
    ]
    articles.filter.return_value.all.return_value = [("A", "kg"), ("B", "t")]
    result = asyncio.run(get_count_lines("C", "T", db))
    assert [line.unit for line in result] == ["kg", "t", None]
    assert db.query.call_count == 3
    assert "tenant_id" in str(lines.filter.call_args.args[1])
    assert "tenant_id" in str(articles.filter.call_args.args[0])


def test_compat_inventory_queries_start_with_tenant_filter():
    from app.core.exceptions import EntityNotFoundError
    from app.infrastructure.models import InventoryCount
    from app.services.inventory_compat_service import InventoryCompatService

    db = MagicMock()
    query = db.query.return_value
    scoped = query.filter.return_value
    scoped.order_by.return_value.limit.return_value.all.return_value = []
    scoped.filter.return_value.update.return_value = 0
    scoped.filter.return_value.first.return_value = None
    inventory = InventoryCompatService(db, "T")
    assert inventory.list_inventur_counts()["total"] == 0
    assert inventory.complete_inventur_counts(["other"])["updated"] == 0
    with pytest.raises(EntityNotFoundError):
        inventory.delete_inventur_count("other")
    db.delete.assert_not_called()
    assert query.filter.call_count == 3
    for call in query.filter.call_args_list:
        assert call.args[0].compare(InventoryCount.tenant_id == "T")
