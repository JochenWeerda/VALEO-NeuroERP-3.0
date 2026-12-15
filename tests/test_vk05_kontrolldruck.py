"""VK-05: Kontrollausdruck ohne Buchung und ohne Preisangaben."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.core.vk05_kontrolldruck import kontrollgruppen
from app.services.o2c_chain_service import O2CChainService

pytestmark = pytest.mark.unit
FILTER = {"customer_id": "K<&>", "branch_number": 0, "start": date(2026, 12, 1), "end": date(2026, 12, 31)}


def position(index=1, **change):
    return {
        "customer_id": FILTER["customer_id"], "item_id": str(index), "currency": "EUR",
        "unit": "kg", "article_number": "A&1", "line_number": index,
        "document_date": datetime(2026, 12, 1, 23, 30, tzinfo=UTC), "doc_number": "LS<1>",
        "delivered_quantity": Decimal("12.750"), "allocated_quantity": Decimal("2.500"),
        "open_quantity": Decimal("10.250"), "unit_price": "VERTRAULICH",
    } | change


@pytest.mark.parametrize("role", ["LAGER_BEARBEITEN", "SALES_LESEN", "FINANCE_BEARBEITEN", "EINKAUF_ADMIN", ""])
def test_keine_abfrage_ohne_fakturierungsrecht(role):
    db = Mock()
    with pytest.raises(HTTPException) as exc:
        O2CChainService(db, "T").invoice_control_pdf(user={"roles": [role]}, **FILTER)
    assert exc.value.status_code == 403
    db.execute.assert_not_called()


def test_kontrolle_getrennt_nach_waehrung_artikel_und_einheit(monkeypatch):
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    rows = [position(), position(2), position(3, unit="Sack"), position(4, article_number="B"),
            position(5, currency="CHF")]
    groups = kontrollgruppen(rows, FILTER["customer_id"])
    lines, totals = groups["EUR"]
    assert lines[0] == ["02.12.2026", "LS<1>", 1, "A&1", "kg", "12,750", "2,500", "10,250"]
    assert totals == {("A&1", "kg"): Decimal("20.5"), ("A&1", "Sack"): Decimal("10.25"),
                      ("B", "kg"): Decimal("10.25")}
    assert groups["CHF"][1] == {("A&1", "kg"): Decimal("10.25")}


@pytest.mark.parametrize("change", [
    {"customer_id": "fremd"}, {"unit": " "}, {"currency": None}, {"article_number": ""},
    {"open_quantity": Decimal("0")}, {"allocated_quantity": Decimal("-1")},
    {"delivered_quantity": Decimal("NaN")}, {"open_quantity": Decimal("11")}, {"open_quantity": 10.25},
])
def test_unstimmige_auswahl_abgewiesen(change):
    with pytest.raises(ValueError):
        kontrollgruppen([position(**change)], FILTER["customer_id"])


def test_doppelte_position_auch_in_anderer_waehrung_abweisen():
    with pytest.raises(ValueError, match="doppelte"):
        kontrollgruppen([position(), position(currency="CHF")], FILTER["customer_id"])


@pytest.mark.parametrize("count", [0, 1, 85])
def test_pdf_aus_einer_lesenden_abfrage_ohne_buchung(count):
    db = Mock()
    db.execute.return_value.mappings.return_value = [position(i) for i in range(count)]
    result = O2CChainService(db, "T").invoice_control_pdf(user={"roles": ["SALES_BEARBEITEN"]}, **FILTER)
    assert result.startswith(b"%PDF-") and result.rstrip().endswith(b"%%EOF")
    db.execute.assert_called_once()
    sql, params = db.execute.call_args.args
    assert str(sql).strip().startswith("SELECT")
    assert params["tenant"] == "T" and params["customer"] == FILTER["customer_id"]
    db.commit.assert_not_called()
    db.flush.assert_not_called()
