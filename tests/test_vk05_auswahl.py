"""VK-05: Eingabegrenzen und Parameterbindung ohne Prüfstand."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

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


def _item(number, quantity="1.125", currency="EUR", unit="kg"):
    return {
        "customer_id": "K-1", "delivery_id": "LS-" + number, "item_id": number,
        "version": 3, "currency": currency, "unit": unit, "delivered_quantity": Decimal(10),
        "open_quantity": Decimal(quantity), "allocated_quantity": Decimal(10) - Decimal(quantity),
        "article_number": "A1",
        "document_date": datetime(2026, 3, 29, tzinfo=UTC), "doc_number": "LS-" + number, "line_number": 1,
    }


def _preview(*rows):
    db = Mock()
    db.execute.return_value.mappings.return_value = rows
    result = O2CChainService(db, "T").invoice_preview(user={"roles": ["SALES_BEARBEITEN"]}, **FILTERS)
    db.execute.assert_called_once()
    db.commit.assert_not_called()
    return result


def test_preview_preserves_source_versions_and_separates_units_and_currencies():
    rows = [_item("1"), _item("2", "0.001"), _item("3", "2", unit="EH"), _item("4", currency="USD")]
    eur, usd = _preview(*rows)
    assert eur == {
        "customer_id": "K-1", "branch_number": 0, "currency": "EUR", "items": rows[:3],
        "quantities_by_unit": {"kg": Decimal("1.126"), "EH": Decimal(2)},
    }
    assert usd["currency"] == "USD"
    assert usd["items"] == rows[3:]
    assert usd["quantities_by_unit"] == {"kg": Decimal("1.125")}


def test_empty_preview_has_no_invoice_group():
    assert _preview() == []


@pytest.mark.parametrize("change", [
    {"customer_id": "K-2"}, {"unit": None}, {"currency": " "},
    {"open_quantity": Decimal(0)}, {"open_quantity": Decimal(-1)},
    {"open_quantity": Decimal("10.001")}, {"open_quantity": Decimal("NaN")},
])
def test_preview_rejects_entire_selection_for_invalid_item(change):
    with pytest.raises(ValueError):
        _preview(_item("1"), _item("2") | change)


def test_preview_detects_duplicate_even_across_currencies():
    with pytest.raises(ValueError, match="doppelte"):
        _preview(_item("1"), _item("1", currency="USD"))


@pytest.mark.parametrize("output", ["invoice_preview", "invoice_control_pdf"])
@pytest.mark.parametrize("user", [None, {}, {"roles": ["SALES_LESEN"]}, {"roles": ["LAGER_BEARBEITEN"]}])
def test_control_requires_invoice_permissions_before_query(output, user):
    db = Mock()
    with pytest.raises(HTTPException) as exc:
        getattr(O2CChainService(db, "T"), output)(user=user, **FILTERS)
    assert exc.value.status_code == 403
    db.execute.assert_not_called()


@pytest.mark.parametrize("output", ["invoice_preview", "invoice_control_pdf"])
@pytest.mark.parametrize("change", [
    {"article_number": " "}, {"item_id": " "}, {"item_id": "1"},
    {"allocated_quantity": Decimal(-1)}, {"allocated_quantity": Decimal(0)},
    {"delivered_quantity": Decimal("Infinity")}, {"open_quantity": 1.125},
])
def test_both_outputs_reject_the_same_inconsistent_selection(output, change):
    db = Mock()
    db.execute.return_value.mappings.return_value = [_item("1"), _item("2") | change]
    with pytest.raises(ValueError):
        getattr(O2CChainService(db, "T"), output)(user={"roles": ["SALES_BEARBEITEN"]}, **FILTERS)
    db.commit.assert_not_called()
