from datetime import date
from decimal import Decimal
from unittest.mock import patch

from app.finance.zahlungsbuchung import buche_zahlungsausgang


def test_kreditorenzahlungen_behalten_referenz_aber_nicht_journalnummer():
    reference = "EK-2026-123456789012345"
    with (
        patch("app.finance.zahlungsbuchung._fin") as finance,
        patch("app.finance.zahlungsbuchung._kreditorenkonto", return_value="1600"),
        patch("app.finance.personenkonto.kreditorkonto_fuer_lieferant", return_value="70001"),
    ):
        for number in (reference, reference, reference + "B"):
            buche_zahlungsausgang(None, "test", rechnungsnr=number, lieferant_id="test",
                                  betrag=Decimal("10.50"), tag=date(2026, 12, 5),
                                  bankkonto="1200", bediener="bankabgleich")
    entries = [call.kwargs for call in finance.return_value.create.call_args_list]
    assert [entry["reference"] for entry in entries] == [reference, reference, reference + "B"]
    numbers = {entry["entry_number"] for entry in entries}
    assert len(numbers) == 3
    assert all(number.startswith("ZA-") and len(number) <= 20 for number in numbers)
