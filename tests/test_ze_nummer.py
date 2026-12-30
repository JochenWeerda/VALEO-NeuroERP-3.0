from datetime import date
from decimal import Decimal
from unittest.mock import patch

from app.finance.zahlungsbuchung import buche_zahlungseingang


def test_teilzahlungen_haben_eigene_nummern_und_gleiche_referenz():
    reference = "RE-2026-123456789012345"
    with patch("app.finance.zahlungsbuchung._fin") as finance, patch(
        "app.finance.personenkonto.debitorkonto_fuer_kunde", return_value="10001"
    ):
        for amount in ("600.23", "399.77"):
            buche_zahlungseingang(None, "test", rechnungsnr=reference, kunde_id="test",
                                  betrag=Decimal(amount), tag=date(2026, 12, 5),
                                  bankkonto="1200", bediener="test")
    entries = [call.kwargs for call in finance.return_value.create.call_args_list]
    assert [entry["reference"] for entry in entries] == [reference, reference]
    numbers = {entry["entry_number"] for entry in entries}
    assert len(numbers) == 2
    assert all(number.startswith("ZE-") and len(number) <= 20 for number in numbers)
