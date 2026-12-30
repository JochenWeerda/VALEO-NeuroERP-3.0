from decimal import Decimal
from unittest.mock import Mock, patch

import pytest

from app.finance.zahlungsbuchung import SKONTO_KLAERUNG
from app.services.finance_clearing_service import ClearingError, FinanceClearingService


@pytest.mark.parametrize("payment,discount", [
    (100, -1), (100, "NaN"), (100, "-Infinity"), (100, "invalid"),
    (Decimal("1.001"), 0), ("NaN", 0), ("Infinity", 0), ("invalid", 0),
    (None, 0), (0, 0), (-1, 0), (100, Decimal("0.001")),
    (98, 2),
])
def test_invalid_payment_never_reaches_booking(payment, discount):
    db = Mock()
    service = FinanceClearingService(db, "test")
    with patch.object(service, "_op", return_value={"offen": 100, "konto_typ": "debitoren"}), \
         patch("app.finance.zahlungsbuchung.bank_sachkonto") as account, \
         patch("app.finance.zahlungsbuchung.buche_zahlungseingang") as book:
        with pytest.raises(ClearingError) as error:
            service.record_payment("TEST", payment, skonto_betrag=discount)
        if discount == 2:
            assert str(error.value) == SKONTO_KLAERUNG
        account.assert_not_called()
        book.assert_not_called()
        db.execute.assert_not_called()


def test_exact_cent_partial_payment_reaches_booking_unchanged():
    service = FinanceClearingService(Mock(), "test")
    op = {"id": "test-op", "op_status": "offen", "offen": 100, "konto_typ": "debitoren"}
    with patch.object(service, "_op", return_value=op), \
         patch("app.finance.zahlungsbuchung.bank_sachkonto", return_value="test-bank"), \
         patch("app.finance.zahlungsbuchung.buche_zahlungseingang", return_value="test-entry") as book:
        result = service.record_payment("TEST", Decimal("19.990"))
        book.assert_called_once()
        assert book.call_args.kwargs["betrag"] == Decimal("19.99")
        assert result["neu_offen"] == 80.01
        assert not result["voll_ausgeziffert"]
