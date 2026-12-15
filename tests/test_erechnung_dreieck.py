"""EN-16931-Abbildung aus der Steuerentscheidung (Vorgabe 07.12.2026): Dreiecksgeschaeft AE/VATEX-EU-AE mit BT-22,
BT-31/BT-48 der verwendeten USt-IdNrn., innergemeinschaftliche Lieferung K, Ausfuhr G - UBL und CII, eigene
§-25b-Pruefung zusaetzlich zum Validator; optional der offizielle KoSIT-Validator (``EINVOICE_VALIDATOR_DIR``)."""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from einvoice_beispiele import BEISPIELE, DREIECK, kunde, rechnung  # noqa: E402

from app.core.exceptions import ValidationFailedError  # noqa: E402
from app.services.einvoice_generator import build_xrechnung_xml, build_zugferd_cii_xml  # noqa: E402
from app.services.erechnung_steuer import GRUND_AE, HINWEIS_DREIECK, pruefe_dreieck, steuerangaben  # noqa: E402

UBL = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
       "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"}
CII = {"ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
       "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"}


def test_dreieck_ubl_bt22_bt31_bt48_ae_vatex_und_steuer_null():
    xml = ET.fromstring(build_xrechnung_xml(BEISPIELE["dreieck-ae"]))
    assert HINWEIS_DREIECK in [n.text for n in xml.findall("cbc:Note", UBL)]
    verkaeufer = xml.find("cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID", UBL).text
    kaeufer = xml.find("cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID", UBL).text
    assert (verkaeufer, kaeufer) == (DREIECK["ust_id_erster_abnehmer"], DREIECK["ust_id_letzter_abnehmer"])
    kat = xml.find("cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory", UBL)
    assert (kat.find("cbc:ID", UBL).text, kat.find("cbc:Percent", UBL).text) == ("AE", "0.00")
    assert kat.find("cbc:TaxExemptionReasonCode", UBL).text == "VATEX-EU-AE"
    assert kat.find("cbc:TaxExemptionReason", UBL).text == GRUND_AE
    assert xml.find("cac:TaxTotal/cbc:TaxAmount", UBL).text == "0.00"
    zeile = xml.find("cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory", UBL)
    assert (zeile.find("cbc:ID", UBL).text, zeile.find("cbc:Percent", UBL).text) == ("AE", "0.00")


def test_dreieck_cii_gleiche_abbildung():
    xml = ET.fromstring(build_zugferd_cii_xml(BEISPIELE["dreieck-ae"]))
    assert xml.find("rsm:ExchangedDocument/ram:IncludedNote/ram:Content", CII).text == HINWEIS_DREIECK
    steuer = xml.find(".//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax", CII)
    assert steuer.find("ram:CategoryCode", CII).text == "AE"
    assert steuer.find("ram:ExemptionReasonCode", CII).text == "VATEX-EU-AE"
    assert steuer.find("ram:ExemptionReason", CII).text == GRUND_AE
    assert steuer.find("ram:CalculatedAmount", CII).text == "0.00"
    ids = [e.text for e in xml.findall(".//ram:SpecifiedTaxRegistration/ram:ID", CII)]
    assert ids == [DREIECK["ust_id_erster_abnehmer"], DREIECK["ust_id_letzter_abnehmer"]]


def test_eu_lieferung_k_mit_lieferland_und_datum_ausfuhr_g():
    k = ET.fromstring(build_xrechnung_xml(BEISPIELE["eu-lieferung-k"]))
    kat = k.find("cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory", UBL)
    assert (kat.find("cbc:ID", UBL).text, kat.find("cbc:TaxExemptionReasonCode", UBL).text) == ("K", "VATEX-EU-IC")
    assert k.find("cac:Delivery/cbc:ActualDeliveryDate", UBL).text == "2026-11-30"
    assert k.find("cac:Delivery/cac:DeliveryLocation/cac:Address/cac:Country/cbc:IdentificationCode", UBL).text == "NL"
    assert HINWEIS_DREIECK not in [n.text for n in k.findall("cbc:Note", UBL)]
    g = ET.fromstring(build_xrechnung_xml(BEISPIELE["ausfuhr-g"]))
    assert g.find("cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode", UBL).text == "VATEX-EU-G"


def test_13b_und_dreieck_teilen_ae_bleiben_intern_getrennt():
    rc = rechnung("DE_REVERSE_CHARGE", kunde("DE", "DE987654321"))
    assert rc["lines"][0]["vat_category_code"] == "AE" and rc["notes"] == []  # kein § 25b-Hinweis
    assert "delivery_country" not in rc


def _beleg(steuer="0", bausteine=None):
    return SimpleNamespace(positionen=[SimpleNamespace(pos_nr=1, steuer=Decimal(steuer))], bausteine=bausteine or {},
                           belegdatum=date(2026, 11, 30))


def _zeilen():
    return [{"line_id": "1", "vat_category_code": "E", "vat_rate_percent": 0.0}]


def test_offene_klaerung_steuerausweis_und_fehlende_lieferanschrift_ergeben_keine_e_rechnung():
    with pytest.raises(ValidationFailedError, match="Klaerung offen"):
        steuerangaben(_beleg(), {1: {"kategorie": "TAX_REVIEW_REQUIRED", "begruendung": "x"}}, _zeilen(), {}, {})
    with pytest.raises(ValidationFailedError, match="ausgewiesener Steuer"):
        steuerangaben(_beleg("190"), {1: {"kategorie": "EU_TRIANGULAR_INTERMEDIARY_SALE"}}, _zeilen(), {}, {})
    with pytest.raises(ValidationFailedError, match="Lieferanschrift"):
        steuerangaben(_beleg(bausteine={"warenbewegung": {"bestimmungsland": "NL"}}),
                      {1: {"kategorie": "EU_INTRA_COMMUNITY_SUPPLY"}}, _zeilen(), {}, {"country_code": "BE"})


@pytest.mark.parametrize("aendern,grund", [
    (lambda d: d["notes"].clear(), None),  # ohne Hinweis kein Dreieck - die Freigabesperre greift vorher (§ 14a)
    (lambda d: d["supplier"].update(vat_id="DE999999999"), "BT-31"),
    (lambda d: d["customer"].update(vat_id="DK00000000"), "BT-48"),
    (lambda d: d["tax_exemptions"]["AE"].update(code="VATEX-EU-IC"), "BT-121"),
    (lambda d: d["lines"][0].update(vat_rate_percent=19.0), "Steuersatz"),
    (lambda d: d.update(total_vat=190.0), "BT-110"),
])
def test_eigene_25b_pruefung_ueber_den_validator_hinaus(aendern, grund):
    import copy

    daten = copy.deepcopy(BEISPIELE["dreieck-ae"])
    aendern(daten)
    if grund is None:
        pruefe_dreieck(daten, DREIECK)
        return
    with pytest.raises(ValidationFailedError, match=grund):
        pruefe_dreieck(daten, DREIECK)


@pytest.mark.skipif(not os.environ.get("EINVOICE_VALIDATOR_DIR"),
                    reason="offizieller KoSIT-Validator nur mit EINVOICE_VALIDATOR_DIR (scripts/einvoice_validator.py)")
def test_referenzvalidatoren_nehmen_alle_referenzrechnungen_an():
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import einvoice_validator as v

    with tempfile.TemporaryDirectory() as ordner:
        ergebnis = v.validieren(v.beispiele(Path(ordner)))
    abgelehnt = {name: meldungen for name, (ok, meldungen) in ergebnis.items() if not ok}
    assert len(ergebnis) == 3 * len(BEISPIELE) and not abgelehnt, abgelehnt  # UBL, CII (KoSIT), PDF (Mustang)


def test_zugferd_pdf_hat_eingebettete_schriften_output_intent_und_xml():
    from io import BytesIO

    from pypdf import PdfReader

    from app.services.einvoice_generator import build_zugferd_pdf

    pdf = PdfReader(BytesIO(build_zugferd_pdf(BEISPIELE["dreieck-ae"])))
    assert "/OutputIntents" in pdf.trailer["/Root"]
    assert "factur-x.xml" in (pdf.attachments or {})
    text_ = pdf.pages[0].extract_text()
    assert HINWEIS_DREIECK in text_ and GRUND_AE in text_  # Pflichthinweise auch im lesbaren Teil

    def beschreibung(schrift):
        if "/DescendantFonts" in schrift:
            schrift = schrift["/DescendantFonts"][0].get_object()
        return schrift["/FontDescriptor"].get_object()

    schriften = [f.get_object() for f in pdf.pages[0]["/Resources"]["/Font"].values()]
    assert schriften and all("/FontFile2" in beschreibung(f) for f in schriften)  # eingebettet (PDF/A 6.2.11.4)


def test_schlussrechnung_bt113_bt115_bt25_in_ubl_und_cii():
    daten = BEISPIELE["schlussrechnung-k"]
    ubl = ET.fromstring(build_xrechnung_xml(daten))
    summen = ubl.find("cac:LegalMonetaryTotal", UBL)
    assert summen.find("cbc:TaxInclusiveAmount", UBL).text == "1000.00"
    assert (summen.find("cbc:PrepaidAmount", UBL).text, summen.find("cbc:PayableAmount", UBL).text) == (
        "300.00", "700.00")
    assert ubl.find("cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID", UBL).text == "AZ-T-1"
    cii = ET.fromstring(build_zugferd_cii_xml(daten))
    summe = cii.find(".//ram:SpecifiedTradeSettlementHeaderMonetarySummation", CII)
    assert (summe.find("ram:TotalPrepaidAmount", CII).text, summe.find("ram:DuePayableAmount", CII).text) == (
        "300.00", "700.00")
    assert cii.find(".//ram:InvoiceReferencedDocument/ram:IssuerAssignedID", CII).text == "AZ-T-1"
