from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.bank_reconciliation import _comparison, _money


def compare(statement_iban, account_iban):
    db = Mock()
    db.execute.return_value.mappings.return_value.one_or_none.return_value = dict(
        statement_date=date(2026, 9, 28), account_iban=statement_iban, current_iban=account_iban,
        lines_valid=True, total_lines=1, imported_lines=1, actual_total=1, format="MT940",
        opening_balance=0, closing_balance=25, amount_sum=25, gl_account_id=None,
        bad_refs=False, ledger_valid=True, currency="EUR", matched=1, unmatched=0,
        partial=0, unknown=0, difference_rows=[],
    )
    return _comparison("statement", "bank", "tenant", db)


@pytest.mark.parametrize("statement,account", [
    ("  ", None), (" ", " "), ("\t", "\t"), ("DE01", "DE02"),
])
def test_bank_comparison_rejects_missing_or_different_identifiers(statement, account):
    with pytest.raises(HTTPException) as error:
        compare(statement, account)
    assert error.value.status_code == 409


def test_formatted_iban_matches_without_inventing_a_ledger_balance():
    result = compare("de89 3704 0044 0532 0130 00", "DE89370400440532013000")
    balance = result.balance_comparison
    assert balance.bank_statement_balance == Decimal("25.00")
    assert balance.accounting_balance is None
    assert balance.difference is None


@pytest.mark.parametrize("amount", ["invalid", "1E+100", "NaN", "0.001", None])
def test_invalid_stored_amount_is_a_conflict(amount):
    with pytest.raises(HTTPException) as error:
        _money(amount)
    assert error.value.status_code == 409
