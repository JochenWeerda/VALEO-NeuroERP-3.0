"""MHD an den drei Lagerendpunkten ohne Datenbank prüfen."""
from datetime import date
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import warehouse_wms as wms


@pytest.fixture(params=["movement", "transfer", "putaway"])
def operation(request):
    svc = Mock()

    def submit(value):
        common = dict(article_id="A", quantity_kg=10, best_before_date=value)
        if request.param == "movement":
            payload = wms.StockMovementIn(bin_id="B", movement_type="receipt", **common)
            return wms.book_stock_movement(payload, svc)
        if request.param == "transfer":
            payload = wms.BinTransferIn(from_bin_id="B", to_bin_id="C", **common)
            return wms.bin_transfer(payload, svc)
        return wms.suggest_putaway("W", wms.PutawayRequest(**common), svc)

    return submit, svc


@pytest.mark.parametrize("value", ["2025-02-29", "31.12.2026", "2026-04-31"])
def test_invalid_mhd_blocks_service(operation, value):
    submit, svc = operation
    with pytest.raises(HTTPException) as error:
        submit(value)
    assert error.value.status_code == 422
    assert value not in error.value.detail
    assert not svc.mock_calls


@pytest.mark.parametrize(("value", "expected"), [
    (None, None), ("", None), ("2028-02-29", date(2028, 2, 29)),
])
def test_optional_mhd_reaches_service(operation, value, expected):
    submit, svc = operation
    submit(value)
    assert len(svc.method_calls) == 1
    assert svc.method_calls[0].kwargs["best_before_date"] == expected
