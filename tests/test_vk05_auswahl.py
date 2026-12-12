"""VK-05: Eingabegrenzen und Parameterbindung ohne Prüfstand."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest

from app.services.o2c_chain_service import O2CChainService

pytestmark = pytest.mark.unit
DAY = date(2026, 3, 29)
FILTERS = {"customer_id": "K-1", "branch_number": 0, "start": DAY, "end": DAY}


@pytest.mark.parametrize(
    "change",
    [
        {"customer_id": " "},
        {"branch_number": True},
        {"branch_number": -1},
        {"branch_number": 20},
        {"branch_number": 1.5},
        {"end": date(2026, 3, 28)},
        {"end": date.max},
        {"start": datetime(2026, 3, 29, tzinfo=UTC)},
    ],
)
def test_invalid_selection_never_queries_database(change):
    db = Mock()
    with pytest.raises(ValueError):
        O2CChainService(db, "T").list_invoice_candidates(**(FILTERS | change))
    db.execute.assert_not_called()


@pytest.mark.parametrize(
    ("day", "hours"),
    [(DAY, 23), (date(2026, 10, 25), 25)],
)
def test_local_calendar_day_and_exact_quantities(monkeypatch, day, hours):
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    db = Mock()
    row = {"open_quantity": Decimal("12.34567890123456789")}
    db.execute.return_value.mappings.return_value = [row]
    customer = "K'42"
    result = O2CChainService(db, "T").list_invoice_candidates(
        customer_id=customer, branch_number=19, start=day, end=day,
    )
    assert result == [row]
    db.execute.assert_called_once()
    statement, params = db.execute.call_args.args
    assert customer not in str(statement)
    assert (params["tenant"], params["customer"], params["branch"]) == ("T", customer, "19")
    assert params["since"].date() == day
    assert params["since"].hour == params["until"].hour == 0
    assert params["until"].timestamp() - params["since"].timestamp() == hours * 3600
