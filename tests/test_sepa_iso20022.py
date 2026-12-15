"""SEPA pain.001 gegen das offizielle ISO-20022-Schema (Qualitaetsprinzip 07.12.2026: Referenzvalidatoren).

Synthetische IBANs (Beispiel-IBANs der Banken), keine echten Konten."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.api.v1.endpoints.payment_runs import PaymentItem
from app.core.exceptions import ValidationFailedError
from app.services.iso20022_validierung import pain001_fehler, pruefe_pain001
from app.services.sepa_xml_generator import SEPAXMLGenerator


def _xml() -> str:
    return SEPAXMLGenerator("Testhandel eG", "DE02120300000000202051", "BYLADEM1001").generate_credit_transfer(
        [PaymentItem(creditor_id="L1", creditor_name="Lieferant Test GmbH", iban="DE89370400440532013000",
                     bic="COBADEFFXXX", amount=Decimal("123.45"), purpose="RE 4711", end_to_end_id="E2E-1"),
         PaymentItem(creditor_id="L2", creditor_name="Zweiter Lieferant", iban="NL91ABNA0417164300",
                     amount=Decimal("10.00"), purpose="RE 4712")],
        message_id="MSG-T-1", execution_date=date(2026, 12, 10))


@pytest.fixture(autouse=True)
def _schema():
    if pain001_fehler(_xml()) is None:
        pytest.skip("ISO-20022-Schema nicht ladbar (offline)")


def test_generator_erzeugt_schemakonformes_pain001():
    assert pain001_fehler(_xml()) == []
    pruefe_pain001(_xml())


def test_nicht_schemakonforme_datei_wird_abgelehnt():
    kaputt = _xml().replace("<CtrlSum>", "<Unbekannt>x</Unbekannt><CtrlSum>", 1)
    assert pain001_fehler(kaputt)
    with pytest.raises(ValidationFailedError, match="nicht schemakonform"):
        pruefe_pain001(kaputt)


def test_lange_laufnummer_wird_auf_35_zeichen_gekuerzt():
    """Gefunden vom Schema-Validator: Laufnummern bis 50 Zeichen ergaben eine MsgId > 35 Zeichen (Bank lehnt ab)."""
    lang = "run-" + "a" * 46
    xml = SEPAXMLGenerator("Test", "DE89370400440532013000", "COBADEFFXXX").generate_credit_transfer(
        [PaymentItem(creditor_id="T", creditor_name="Test", iban="DE27100777770209299700", amount=Decimal("5"),
                     purpose="Test", end_to_end_id="E2E-" + "b" * 40)], message_id=lang, execution_date=date(2026, 12, 10))
    assert pain001_fehler(xml) == []
    assert SEPAXMLGenerator._kennung(lang) == SEPAXMLGenerator._kennung(lang) and len(SEPAXMLGenerator._kennung(lang)) == 35
    assert SEPAXMLGenerator._kennung(lang) != SEPAXMLGenerator._kennung(lang + "x")
