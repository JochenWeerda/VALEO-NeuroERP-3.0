"""
WMS FEFO-Picking + Lagerplatz-Hierarchie Tests
"""
from __future__ import annotations
import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch, call
from datetime import date


# ── Helpers ────────────────────────────────────────────────────────────────

def make_service():
    from app.services.warehouse_service import WarehouseService
    db = MagicMock()
    return WarehouseService(db, "tenant-test")


def _buchungs_db(svc, bestand=None):
    """Lagerplatz gehoert dem Mandanten; ``bestand`` ist die vorhandene Bin-Zeile."""
    def ausfuehren(sql, params=None):
        ergebnis = MagicMock()
        text_ = str(sql)
        if "SELECT wb.warehouse_id" in text_:
            ergebnis.fetchone.return_value = _row(warehouse_id="wh-1")
        elif "SELECT id, quantity_kg FROM domain_inventory.bin_stock" in text_:
            ergebnis.fetchone.return_value = bestand
        else:
            ergebnis.fetchone.return_value = None
        return ergebnis
    svc.db.execute.side_effect = ausfuehren


def _row(**kwargs):
    """Einfache Namespace-Row für fetchall()-Mocks."""
    obj = MagicMock()
    obj._mapping = kwargs
    for k, v in kwargs.items():
        setattr(obj, k, v)
    return obj


# ── Zone + Bin CRUD ────────────────────────────────────────────────────────

@pytest.mark.unit
def test_list_zones_filters_by_tenant():
    svc = make_service()
    svc.db.execute.return_value.fetchall.return_value = []
    result = svc.list_zones("wh-1")
    assert result == []
    call_args = svc.db.execute.call_args[0][1]
    assert call_args["tid"] == "tenant-test"
    assert call_args["wid"] == "wh-1"


@pytest.mark.unit
def test_create_zone_returns_id_and_payload():
    svc = make_service()
    result = svc.create_zone("wh-1", {"zone_code": "A", "name": "Zone A"})
    assert result["zone_code"] == "A"
    assert "id" in result
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_create_bin_returns_id():
    svc = make_service()
    result = svc.create_bin("zone-1", "wh-1", {"bin_code": "A-01"})
    assert result["bin_code"] == "A-01"
    assert result["zone_id"] == "zone-1"
    assert result["warehouse_id"] == "wh-1"


@pytest.mark.unit
def test_list_aisles_filters_by_zone_and_tenant():
    svc = make_service()
    svc.db.execute.return_value.fetchall.return_value = []
    assert svc.list_aisles("zone-1") == []
    params = svc.db.execute.call_args[0][1]
    assert params["zid"] == "zone-1"
    assert params["tid"] == "tenant-test"


@pytest.mark.unit
def test_create_aisle_requires_active_zone():
    svc = make_service()
    svc.db.execute.return_value.fetchone.return_value = None
    with pytest.raises(ValueError, match="Zone"):
        svc.create_aisle("missing-zone", {"aisle_code": "G1"})
    svc.db.commit.assert_not_called()


@pytest.mark.unit
def test_create_aisle_inserts_row():
    svc = make_service()
    zone_row = MagicMock()
    zone_row.warehouse_id = "wh-99"
    svc.db.execute.return_value.fetchone.return_value = zone_row
    out = svc.create_aisle("zone-1", {"aisle_code": "G1", "name": "Gang 1"})
    assert out["aisle_code"] == "G1"
    assert out["warehouse_id"] == "wh-99"
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_list_bins_filters_by_aisle_id():
    svc = make_service()
    svc.db.execute.return_value.fetchall.return_value = []
    svc.list_bins(aisle_id="aisle-1")
    params = svc.db.execute.call_args[0][1]
    assert params["aid"] == "aisle-1"


@pytest.mark.unit
def test_create_bin_with_valid_aisle_runs_validation_then_insert():
    svc = make_service()
    val_result = MagicMock()
    val_result.fetchone.return_value = MagicMock()
    ins_result = MagicMock()
    svc.db.execute.side_effect = [val_result, ins_result]
    out = svc.create_bin("zone-1", "wh-1", {"bin_code": "R1-01", "aisle_id": "aisle-x"})
    assert out["bin_code"] == "R1-01"
    assert out["aisle_id"] == "aisle-x"
    assert svc.db.execute.call_count == 2
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_create_bin_with_invalid_aisle_raises():
    svc = make_service()
    val_result = MagicMock()
    val_result.fetchone.return_value = None
    svc.db.execute.side_effect = [val_result]
    with pytest.raises(ValueError, match="Gang"):
        svc.create_bin("zone-1", "wh-1", {"bin_code": "R1-01", "aisle_id": "bad"})
    svc.db.commit.assert_not_called()


@pytest.mark.unit
def test_get_bin_returns_mapping():
    svc = make_service()
    r = MagicMock()
    r._mapping = {"id": "b1", "bin_code": "A-1", "tenant_id": "tenant-test"}
    svc.db.execute.return_value.fetchone.return_value = r
    out = svc.get_bin("b1")
    assert out is not None
    assert out["bin_code"] == "A-1"


@pytest.mark.unit
def test_get_bin_missing_returns_none():
    svc = make_service()
    svc.db.execute.return_value.fetchone.return_value = None
    assert svc.get_bin("x") is None


@pytest.mark.unit
def test_update_bin_empty_patch_returns_existing():
    svc = make_service()
    r = MagicMock()
    r._mapping = {"id": "b1", "zone_id": "z1", "warehouse_id": "w1", "bin_code": "X"}
    svc.db.execute.return_value.fetchone.return_value = r
    out = svc.update_bin("b1", {})
    assert out["bin_code"] == "X"
    svc.db.commit.assert_not_called()


@pytest.mark.unit
def test_update_bin_sets_blocked():
    svc = make_service()
    before = MagicMock()
    before._mapping = {"id": "b1", "zone_id": "z1", "warehouse_id": "w1", "bin_code": "X", "is_blocked": False}
    after = MagicMock()
    after._mapping = {**before._mapping, "is_blocked": True}
    svc.db.execute.return_value.fetchone.side_effect = [before, after]
    out = svc.update_bin("b1", {"is_blocked": True})
    assert out["is_blocked"] is True
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_assert_bin_total_within_capacity_raises():
    svc = make_service()
    cap = MagicMock()
    cap.capacity_kg = Decimal("100")
    tot = MagicMock()
    tot.t = Decimal("101")
    svc.db.execute.return_value.fetchone.side_effect = [cap, tot]
    with pytest.raises(ValueError, match="Kapazitaet"):
        svc._assert_bin_total_within_capacity("bin-1")
    svc.db.rollback.assert_called_once()


@pytest.mark.unit
def test_set_bin_stock_line_quantity_updates_and_checks_capacity():
    svc = make_service()
    sel = MagicMock()
    sel.fetchone.return_value = MagicMock()  # line exists
    upd = MagicMock()
    cap = MagicMock()
    cap.capacity_kg = Decimal("1000")
    tot = MagicMock()
    tot.t = Decimal("500")
    out_row = MagicMock()
    out_row._mapping = {"id": "sl1", "quantity_kg": Decimal("500")}
    svc.db.execute.side_effect = [sel, upd, MagicMock(fetchone=MagicMock(return_value=cap)), MagicMock(fetchone=MagicMock(return_value=tot)), MagicMock(fetchone=MagicMock(return_value=out_row))]
    result = svc.set_bin_stock_line_quantity("bin-1", "sl1", Decimal("500"))
    assert result["id"] == "sl1"
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_set_bin_stock_line_unknown_raises():
    svc = make_service()
    sel = MagicMock()
    sel.fetchone.return_value = None
    svc.db.execute.side_effect = [sel]
    with pytest.raises(ValueError, match="Bestandszeile"):
        svc.set_bin_stock_line_quantity("bin-1", "missing", Decimal("1"))
    svc.db.commit.assert_not_called()


# ── FEFO-Picking ───────────────────────────────────────────────────────────

@pytest.mark.unit
def test_fefo_pick_suggestion_respects_fefo_order():
    """FEFO: frühestes MHD zuerst."""
    svc = make_service()
    rows = [
        _row(bin_id="b1", bin_code="A-01", batch_number="CH1",
             best_before_date=date(2026, 6, 1), quantity_kg=Decimal("50")),
        _row(bin_id="b2", bin_code="A-02", batch_number="CH2",
             best_before_date=date(2026, 8, 1), quantity_kg=Decimal("100")),
    ]
    svc.db.execute.return_value.fetchall.return_value = rows

    result = svc.fefo_pick_suggestion("wh-1", "art-1", Decimal("70"))

    assert len(result) == 2
    assert result[0]["bin_id"] == "b1"
    assert result[0]["pick_kg"] == 50.0
    assert result[1]["bin_id"] == "b2"
    assert result[1]["pick_kg"] == 20.0


@pytest.mark.unit
def test_fefo_pick_suggestion_partial_coverage():
    """Wenn Gesamtbestand < Bedarf, liefert Teilmengen."""
    svc = make_service()
    rows = [
        _row(bin_id="b1", bin_code="A-01", batch_number=None,
             best_before_date=date(2026, 5, 1), quantity_kg=Decimal("30")),
    ]
    svc.db.execute.return_value.fetchall.return_value = rows

    result = svc.fefo_pick_suggestion("wh-1", "art-1", Decimal("100"))
    assert len(result) == 1
    assert result[0]["pick_kg"] == 30.0  # nur was da ist


@pytest.mark.unit
def test_fefo_pick_suggestion_exact_coverage():
    svc = make_service()
    rows = [
        _row(bin_id="b1", bin_code="A-01", batch_number="B1",
             best_before_date=date(2026, 7, 1), quantity_kg=Decimal("100")),
    ]
    svc.db.execute.return_value.fetchall.return_value = rows

    result = svc.fefo_pick_suggestion("wh-1", "art-1", Decimal("100"))
    assert result[0]["pick_kg"] == 100.0


# ── Bestandsbuchung ────────────────────────────────────────────────────────

@pytest.mark.unit
def test_book_stock_movement_insert_new_position():
    svc = make_service()
    # kein bestehender Bestand
    _buchungs_db(svc)

    mv_id = svc.book_stock_movement(
        bin_id="b1", article_id="art-1", batch_number="CH1",
        best_before_date=None, quantity_kg=Decimal("50"),
        unit_cost=Decimal("1.20"), movement_type="EINLAGERUNG",
    )
    assert mv_id is not None
    svc.db.commit.assert_called_once()


@pytest.mark.unit
def test_book_stock_movement_update_existing():
    svc = make_service()
    existing = MagicMock()
    existing.id = "stock-1"
    existing.quantity_kg = Decimal("100")
    _buchungs_db(svc, existing)

    mv_id = svc.book_stock_movement(
        bin_id="b1", article_id="art-1", batch_number=None,
        best_before_date=None, quantity_kg=Decimal("30"),
        unit_cost=None, movement_type="EINLAGERUNG",
    )
    assert mv_id is not None


@pytest.mark.unit
def test_book_stock_movement_raises_on_understock():
    svc = make_service()
    existing = MagicMock()
    existing.id = "stock-1"
    existing.quantity_kg = Decimal("10")
    _buchungs_db(svc, existing)

    with pytest.raises(ValueError, match="Unterdeckung"):
        svc.book_stock_movement(
            bin_id="b1", article_id="art-1", batch_number=None,
            best_before_date=None, quantity_kg=Decimal("-50"),
            unit_cost=None, movement_type="pick_out",
        )


@pytest.mark.unit
def test_book_stock_movement_raises_on_outbound_without_stock():
    svc = make_service()
    _buchungs_db(svc)

    with pytest.raises(ValueError, match="ohne vorhandenen Bestand"):
        svc.book_stock_movement(
            bin_id="b1", article_id="art-1", batch_number=None,
            best_before_date=None, quantity_kg=Decimal("-10"),
            unit_cost=None, movement_type="pick_out",
        )


# ── Pick-Liste ─────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_confirm_pick_list_raises_if_not_found():
    svc = make_service()
    svc.db.execute.return_value.fetchone.return_value = None

    with pytest.raises(ValueError, match="not found"):
        svc.confirm_pick_list("pl-99", [])


@pytest.mark.unit
def test_confirm_pick_list_raises_if_already_completed():
    svc = make_service()
    pl = MagicMock()
    pl.status = "COMPLETED"
    pl.warehouse_id = "wh-1"
    svc.db.execute.return_value.fetchone.return_value = pl

    with pytest.raises(ValueError, match="bereits abgeschlossen"):
        svc.confirm_pick_list("pl-1", [])


# ── MHD-Ampel ──────────────────────────────────────────────────────────────

@pytest.mark.unit
def test_mhd_alert_classifies_critical_and_warning():
    svc = make_service()
    rows = [
        _row(article_id="art-1", batch_number="B1",
             best_before_date=date(2026, 5, 18), total_qty=Decimal("20"),
             bin_codes="A-01", days_remaining=1),   # critical
        _row(article_id="art-2", batch_number="B2",
             best_before_date=date(2026, 6, 1), total_qty=Decimal("50"),
             bin_codes="B-02", days_remaining=15),  # warning
    ]
    svc.db.execute.return_value.fetchall.return_value = rows

    result = svc.get_mhd_alert("wh-1", days_warning=30, days_critical=7)

    assert result[0]["alert_level"] == "critical"
    assert result[1]["alert_level"] == "warning"


# ── Bin-to-Bin Transfer ────────────────────────────────────────────────────

@pytest.mark.unit
def test_transfer_bin_to_bin_calls_both_movements():
    svc = make_service()
    call_count = 0
    ids = ["mv-out-1", "mv-in-1"]

    def side_effect(*args, **kwargs):
        nonlocal call_count
        result = ids[call_count]
        call_count += 1
        return result

    svc.book_stock_movement = MagicMock(side_effect=side_effect)

    result = svc.transfer_bin_to_bin("b1", "b2", "art-1", None, Decimal("25"))

    assert result["from_movement_id"] == "mv-out-1"
    assert result["to_movement_id"] == "mv-in-1"
    assert result["quantity_kg"] == 25.0
    assert svc.book_stock_movement.call_args_list == [
        call("b1", "art-1", None, None, Decimal("-25"), None, "transfer_out", commit=False),
        call("b2", "art-1", None, None, Decimal("25"), None, "transfer_in", commit=False),
    ]
    svc.db.commit.assert_called_once_with()
    svc.db.rollback.assert_not_called()


@pytest.mark.parametrize("stage", ["out", "in", "commit"])
def test_transfer_rolls_back_on_failure(stage):
    svc = make_service()
    failure = RuntimeError("transfer failed")
    svc.book_stock_movement = MagicMock(side_effect={
        "out": [failure], "in": ["out", failure], "commit": ["out", "in"],
    }[stage])
    if stage == "commit":
        svc.db.commit.side_effect = failure
    with pytest.raises(RuntimeError, match="transfer failed"):
        svc.transfer_bin_to_bin("b1", "b2", "art-1", None, Decimal("25"))
    svc.db.rollback.assert_called_once_with()
    assert svc.db.commit.call_count == int(stage == "commit")


@pytest.mark.parametrize(("target", "qty"), [
    ("b1", "1"), ("b2", "0"), ("b2", "-1"), ("b2", "NaN"), ("b2", "Infinity"),
])
def test_invalid_transfer_does_not_book(target, qty):
    svc = make_service()
    svc.book_stock_movement = MagicMock()
    with pytest.raises(ValueError):
        svc.transfer_bin_to_bin("b1", target, "art-1", None, Decimal(qty))
    svc.book_stock_movement.assert_not_called()
    svc.db.commit.assert_not_called()


# ── Stock Valuation ────────────────────────────────────────────────────────

@pytest.mark.unit
def test_stock_valuation_aggregates_correctly():
    svc = make_service()
    rows = [
        _row(article_id="art-1", batch_number="B1",
             total_qty=Decimal("100"), total_value=Decimal("120"),
             avg_cost=Decimal("1.20")),
    ]
    svc.db.execute.return_value.fetchall.return_value = rows

    result = svc.get_stock_valuation("wh-1")
    assert len(result) == 1
    assert result[0]["total_value_eur"] == 120.0
    assert result[0]["avg_cost_per_kg"] == 1.20


def test_fefo_partial_stock_keeps_unassigned_remainder():
    svc = make_service()
    svc.db.execute.return_value.scalar.return_value = 1
    svc.db.execute.return_value.fetchall.return_value = [
        _row(bin_id="b1", bin_code="A", batch_number="CH1",
             best_before_date=None, quantity_kg=Decimal("1.2")),
    ]
    result = svc.create_pick_list("wh", [{"article_id": "a", "quantity_required": Decimal("1.3")}])
    assert [(line["bin_id"], Decimal(str(line["pick_kg"]))) for line in result["lines"]] == [
        ("b1", Decimal("1.2")), (None, Decimal("0.1")),
    ]
