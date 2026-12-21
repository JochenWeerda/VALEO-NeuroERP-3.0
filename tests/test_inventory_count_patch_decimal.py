"""Partial count edits must preserve SQL numeric arithmetic."""
import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.api.v1.endpoints import inventory_counts as counts


@pytest.mark.unit
@pytest.mark.parametrize(("patch", "difference"), [
    ({"counted_qty": 0.3}, "0.2"),
    ({"expected_qty": 0.3}, "-0.1"),
    ({"expected_qty": 0, "counted_qty": 0.2}, "0.2"),
])
def test_patch_numeric_count_line(monkeypatch, patch, difference):
    line = SimpleNamespace(article_id="item", counted_qty=Decimal("0.2"), expected_qty=Decimal("0.1"))
    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = line
    monkeypatch.setattr(counts, "count_units", lambda *_: {"item": "kg"})
    monkeypatch.setattr(counts, "_line_response", lambda row, units: row)
    result = asyncio.run(counts.update_count_line("line", counts.InventoryCountLineUpdate(**patch), "tenant", db))
    assert result.difference == Decimal(difference)
    db.commit.assert_called_once()
