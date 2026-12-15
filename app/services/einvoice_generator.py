"""
E-Rechnung XRechnung/ZUGFeRD Generator (EN 16931).

Datenmodell-neutraler Generator für strukturierte elektronische Rechnungen
nach EN 16931 (deutscher Standard: XRechnung 3.0, Hybrid: ZUGFeRD 2.x Profil EN 16931).

Schließt die gesetzliche Lücke aus dem Wachstumschancengesetz
(B2B-Pflicht-Empfang ab 01.01.2025, B2B-Pflicht-Versand ab 01.01.2027/2028).

Slice-006: Für reguläre B2B-Verkaufsrechnungen (SalesInvoice).
Der bestehende Self-Billing-Generator (modules/agrar/services/self_billing_service.py)
bleibt für Agrar-Gutschriften zuständig.

Optional kann ein externer Generator (z. B. zugpferd-xrechnung-peppol-generator) via
set_xrechnung_generator() registriert werden für volle Schematron-Konformität.
"""
from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Callable, Optional
from xml.sax.saxutils import escape as xml_escape

from typing_extensions import TypedDict

logger = logging.getLogger(__name__)

UBL_NS = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
CAC_NS = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC_NS = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"

XRECHNUNG_CUSTOMIZATION_ID = (
    "urn:cen.eu:en16931:2017"
    "#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
)
XRECHNUNG_PROFILE_ID = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"

ZUGFERD_CII_NS = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
ZUGFERD_RAM_NS = (
    "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
)
ZUGFERD_UDT_NS = "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"
ZUGFERD_RSM_NS = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
ZUGFERD_GUIDELINE_EN16931 = (
    "urn:cen.eu:en16931:2017"
)


class PartyAddress(TypedDict, total=False):
    name: str
    street: str
    postal_code: str
    city: str
    country_code: str
    vat_id: str
    tax_number: str  # BT-32 Steuernummer des Verkaeufers (z. B. Landwirt ohne USt-IdNr. in der Gutschrift 389)
    party_id: str  # BT-29 Kennung des Verkaeufers (Gutschrift 389: unsere Lieferantennummer des Landwirts)
    email: str
    endpoint: str  # BT-34/BT-49 elektronische Adresse (schemeID EM)
    contact_name: str  # BT-41
    phone: str  # BT-42
    iban: str  # BT-84 (nur Verkaeufer)


class InvoiceLineDict(TypedDict, total=False):
    line_id: str
    article: str
    description: str
    quantity: float
    unit_code: str
    unit_price_net: float
    line_net_amount: float
    vat_rate_percent: float
    vat_category_code: str


class EInvoiceInput(TypedDict, total=False):
    invoice_number: str
    invoice_date: str
    invoice_type_code: str
    currency: str
    supplier: PartyAddress
    customer: PartyAddress
    lines: list[InvoiceLineDict]
    total_net: float
    total_vat: float
    total_gross: float
    payment_terms_text: str
    payment_due_date: str
    buyer_reference: str
    notes: list[str]  # BT-22
    delivery_date: str  # BT-72
    delivery_country: str  # BT-80
    delivery_street: str  # BT-75
    delivery_city: str  # BT-77
    delivery_postal_code: str  # BT-78
    #: Steuerkategorie -> {"code": BT-121 (VATEX), "reason": BT-120}
    tax_exemptions: dict[str, dict[str, str]]
    prepaid_amount: float  # BT-113 bereits gezahlte/verrechnete Anzahlungen
    preceding_invoices: list[dict[str, str]]  # BG-3: BT-25 Nummer, BT-26 Datum (Anzahlungsrechnungen)


_xrechnung_generator: Optional[Callable[[EInvoiceInput], str]] = None


def set_xrechnung_generator(callable_or_none: Optional[Callable[[EInvoiceInput], str]]) -> None:
    """Setzt optionalen externen XRechnung-Generator für volle Schematron-Konformität."""
    global _xrechnung_generator
    _xrechnung_generator = callable_or_none


def _steuerwaehrung(data: dict, currency: str) -> tuple[str, float] | None:
    """(Steuerwaehrung, Steuersumme darin), wenn sie von der Rechnungswaehrung abweicht (§ 16 Abs. 6 UStG)."""
    code = _esc(str(data.get("tax_currency") or "")).upper()
    if not code or code == currency.upper() or data.get("total_vat_tax_currency") is None:
        return None
    return code, float(data["total_vat_tax_currency"])


def _money(value: Any, *, places: int = 2) -> str:
    """Formatiert Geldbetrag für UBL/CII (2 Nachkommastellen, Punkt als Dezimaltrenner)."""
    if value is None:
        return "0.00"
    if isinstance(value, str):
        value = Decimal(value.replace(",", "."))
    elif not isinstance(value, Decimal):
        value = Decimal(str(value))
    q = Decimal(10) ** -places
    return str(value.quantize(q, rounding=ROUND_HALF_UP))


def _quantity(value: Any, *, places: int = 4) -> str:
    """Formatiert Mengen-Wert (4 Nachkommastellen üblich)."""
    if value is None:
        return "0"
    if isinstance(value, str):
        value = Decimal(value.replace(",", "."))
    elif not isinstance(value, Decimal):
        value = Decimal(str(value))
    q = Decimal(10) ** -places
    return str(value.quantize(q, rounding=ROUND_HALF_UP))


def _esc(value: Any) -> str:
    """XML-escape mit None-Schutz."""
    if value is None:
        return ""
    return xml_escape(str(value))


def _zahlungsart(supplier: PartyAddress) -> str:
    """BT-81: 58 = SEPA-Ueberweisung mit IBAN, sonst 1 (nicht festgelegt)."""
    return "58" if supplier.get("iban") else "1"


def _aggregate_tax_subtotals(lines: list[InvoiceLineDict]) -> list[dict]:
    """Aggregiert TaxSubtotal pro VAT-Rate für BG-23 TaxBreakdown."""
    groups: dict[tuple[float, str], dict] = {}
    for ln in lines:
        rate = float(ln.get("vat_rate_percent", 0) or 0)
        cat = str(ln.get("vat_category_code", "S"))
        net = Decimal(str(ln.get("line_net_amount", 0) or 0))
        key = (rate, cat)
        if key not in groups:
            groups[key] = {
                "rate": rate,
                "category": cat,
                "taxable_amount": Decimal("0"),
                "tax_amount": Decimal("0"),
            }
        groups[key]["taxable_amount"] += net
        groups[key]["tax_amount"] += (net * Decimal(str(rate)) / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    return list(groups.values())


def build_xrechnung_xml(data: EInvoiceInput) -> str:
    """
    Generiert XRechnung-3.0-konformes UBL-2.1-XML mit EN-16931-Pflichtfeldern.

    Implementiert (Business Terms nach EN 16931):
    - BT-1 Invoice number (cbc:ID)
    - BT-2 Invoice issue date (cbc:IssueDate)
    - BT-3 Invoice type code (cbc:InvoiceTypeCode, default 380)
    - BT-5 Invoice currency (cbc:DocumentCurrencyCode)
    - BT-9 Payment due date (cbc:DueDate)
    - BT-10 Buyer reference (cbc:BuyerReference)
    - BT-22 Note (cbc:Note)
    - BT-27/28/30 Seller details (cac:AccountingSupplierParty)
    - BT-31 Seller VAT identifier
    - BT-44/47/49 Buyer details (cac:AccountingCustomerParty)
    - BT-48 Buyer VAT identifier
    - BG-22 Document totals (cac:LegalMonetaryTotal)
      BT-106 Sum of line net amounts, BT-109 Invoice total net, BT-110 Invoice total VAT,
      BT-112 Invoice total with VAT, BT-115 Amount due for payment
    - BG-23 VAT breakdown (cac:TaxTotal/cac:TaxSubtotal) pro VAT-Rate
      BT-110/116/118/119
    - BG-25 Invoice lines (cac:InvoiceLine)
      BT-126/127/129/130/131/146/148/152

    Externer Generator (Schematron-volle Lib) wird verwendet, falls registriert.
    """
    if _xrechnung_generator is not None:
        try:
            return _xrechnung_generator(data)
        except Exception as e:  # noqa: BLE001
            logger.warning("External xrechnung generator failed, using fallback: %s", e)

    invoice_number = _esc(data.get("invoice_number", ""))
    invoice_date = data.get("invoice_date") or date.today().isoformat()
    invoice_type = _esc(data.get("invoice_type_code", "380"))
    currency = _esc(data.get("currency", "EUR"))
    buyer_reference = _esc(data.get("buyer_reference", invoice_number))
    payment_due = data.get("payment_due_date") or invoice_date
    payment_terms = _esc(data.get("payment_terms_text") or "Zahlbar gemäß Vereinbarung")  # nie leer (R008)

    supplier = data.get("supplier") or {}
    customer = data.get("customer") or {}
    lines = data.get("lines") or []

    total_net = data.get("total_net", sum(float(ln.get("line_net_amount", 0) or 0) for ln in lines))
    total_vat = data.get("total_vat", 0)
    if total_vat == 0 and lines:
        total_vat = sum(
            float(ln.get("line_net_amount", 0) or 0)
            * float(ln.get("vat_rate_percent", 0) or 0)
            / 100.0
            for ln in lines
        )
    total_gross = data.get("total_gross", float(total_net) + float(total_vat))

    tax_subtotals = _aggregate_tax_subtotals(lines)
    prepaid = Decimal(str(data.get("prepaid_amount") or 0)).quantize(Decimal("0.01"))  # BT-113

    parts: list[str] = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append(
        f'<Invoice xmlns="{UBL_NS}"'
        f' xmlns:cac="{CAC_NS}"'
        f' xmlns:cbc="{CBC_NS}">'
    )
    parts.append(f"<cbc:CustomizationID>{XRECHNUNG_CUSTOMIZATION_ID}</cbc:CustomizationID>")
    parts.append(f"<cbc:ProfileID>{XRECHNUNG_PROFILE_ID}</cbc:ProfileID>")
    parts.append(f"<cbc:ID>{invoice_number}</cbc:ID>")
    parts.append(f"<cbc:IssueDate>{_esc(invoice_date)}</cbc:IssueDate>")
    parts.append(f"<cbc:DueDate>{_esc(payment_due)}</cbc:DueDate>")
    parts.append(f"<cbc:InvoiceTypeCode>{invoice_type}</cbc:InvoiceTypeCode>")
    note = data.get("payment_terms_text")
    if note:
        parts.append(f"<cbc:Note>{_esc(note)}</cbc:Note>")
    if data.get("exchange_rate_note"):  # BT-22: Kurs und Quelle der Umrechnung
        parts.append(f"<cbc:Note>Umrechnung: {_esc(data['exchange_rate_note'])}</cbc:Note>")
    for hinweis in data.get("notes") or []:  # BT-22: z. B. Dreiecksgeschaeft nach § 25b UStG
        parts.append(f"<cbc:Note>{_esc(hinweis)}</cbc:Note>")
    parts.append(f"<cbc:DocumentCurrencyCode>{currency}</cbc:DocumentCurrencyCode>")
    steuerwaehrung = _steuerwaehrung(data, currency)
    if steuerwaehrung:  # BT-6: Steuerbetrag zusaetzlich in Euro (fremde Rechnungswaehrung)
        parts.append(f"<cbc:TaxCurrencyCode>{steuerwaehrung[0]}</cbc:TaxCurrencyCode>")
    parts.append(f"<cbc:BuyerReference>{buyer_reference}</cbc:BuyerReference>")
    for vorher in data.get("preceding_invoices") or []:  # BG-3 (BT-25/26)
        parts.append("<cac:BillingReference><cac:InvoiceDocumentReference>"
                     f"<cbc:ID>{_esc(vorher['id'])}</cbc:ID>"
                     + (f"<cbc:IssueDate>{_esc(vorher['date'])}</cbc:IssueDate>" if vorher.get("date") else "")
                     + "</cac:InvoiceDocumentReference></cac:BillingReference>")

    parts.append("<cac:AccountingSupplierParty><cac:Party>")
    if supplier.get("endpoint"):  # BT-34
        parts.append(f'<cbc:EndpointID schemeID="EM">{_esc(supplier["endpoint"])}</cbc:EndpointID>')
    if supplier.get("party_id"):  # BT-29 (BR-CO-26: ohne USt-IdNr. identifiziert diese Kennung den Verkaeufer)
        parts.append(f"<cac:PartyIdentification><cbc:ID>{_esc(supplier['party_id'])}</cbc:ID></cac:PartyIdentification>")
    parts.append(f"<cac:PartyName><cbc:Name>{_esc(supplier.get('name', ''))}</cbc:Name></cac:PartyName>")
    parts.append("<cac:PostalAddress>")
    if supplier.get("street"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:StreetName>{_esc(supplier['street'])}</cbc:StreetName>")
    if supplier.get("city"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:CityName>{_esc(supplier['city'])}</cbc:CityName>")
    if supplier.get("postal_code"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:PostalZone>{_esc(supplier['postal_code'])}</cbc:PostalZone>")
    parts.append(
        f"<cac:Country><cbc:IdentificationCode>"
        f"{_esc(supplier.get('country_code', 'DE'))}"
        f"</cbc:IdentificationCode></cac:Country>"
    )
    parts.append("</cac:PostalAddress>")
    if supplier.get("vat_id"):
        parts.append(
            "<cac:PartyTaxScheme>"
            f"<cbc:CompanyID>{_esc(supplier['vat_id'])}</cbc:CompanyID>"
            "<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
            "</cac:PartyTaxScheme>"
        )
    if supplier.get("tax_number"):  # BT-32: Steuernummer, TaxScheme nicht VAT (XRechnung: "FC")
        parts.append(
            "<cac:PartyTaxScheme>"
            f"<cbc:CompanyID>{_esc(supplier['tax_number'])}</cbc:CompanyID>"
            "<cac:TaxScheme><cbc:ID>FC</cbc:ID></cac:TaxScheme>"
            "</cac:PartyTaxScheme>"
        )
    parts.append(
        f"<cac:PartyLegalEntity><cbc:RegistrationName>{_esc(supplier.get('name', ''))}"
        "</cbc:RegistrationName></cac:PartyLegalEntity>"
    )
    if supplier.get("email") or supplier.get("contact_name") or supplier.get("phone"):  # BG-6
        parts.append(
            "<cac:Contact>"
            + (f"<cbc:Name>{_esc(supplier['contact_name'])}</cbc:Name>" if supplier.get("contact_name") else "")
            + (f"<cbc:Telephone>{_esc(supplier['phone'])}</cbc:Telephone>" if supplier.get("phone") else "")
            + (f"<cbc:ElectronicMail>{_esc(supplier['email'])}</cbc:ElectronicMail>" if supplier.get("email") else "")
            + "</cac:Contact>"
        )
    parts.append("</cac:Party></cac:AccountingSupplierParty>")

    parts.append("<cac:AccountingCustomerParty><cac:Party>")
    if customer.get("endpoint"):  # BT-49
        parts.append(f'<cbc:EndpointID schemeID="EM">{_esc(customer["endpoint"])}</cbc:EndpointID>')
    parts.append(f"<cac:PartyName><cbc:Name>{_esc(customer.get('name', ''))}</cbc:Name></cac:PartyName>")
    parts.append("<cac:PostalAddress>")
    if customer.get("street"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:StreetName>{_esc(customer['street'])}</cbc:StreetName>")
    if customer.get("city"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:CityName>{_esc(customer['city'])}</cbc:CityName>")
    if customer.get("postal_code"):  # leere Elemente sind unzulaessig (PEPPOL-EN16931-R008)
        parts.append(f"<cbc:PostalZone>{_esc(customer['postal_code'])}</cbc:PostalZone>")
    parts.append(
        f"<cac:Country><cbc:IdentificationCode>"
        f"{_esc(customer.get('country_code', 'DE'))}"
        f"</cbc:IdentificationCode></cac:Country>"
    )
    parts.append("</cac:PostalAddress>")
    if customer.get("vat_id"):
        parts.append(
            "<cac:PartyTaxScheme>"
            f"<cbc:CompanyID>{_esc(customer['vat_id'])}</cbc:CompanyID>"
            "<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
            "</cac:PartyTaxScheme>"
        )
    parts.append(
        f"<cac:PartyLegalEntity><cbc:RegistrationName>{_esc(customer.get('name', ''))}"
        "</cbc:RegistrationName></cac:PartyLegalEntity>"
    )
    parts.append("</cac:Party></cac:AccountingCustomerParty>")

    if data.get("delivery_date") or data.get("delivery_country"):  # BG-13: BT-72, BT-80
        parts.append(
            "<cac:Delivery>"
            + (f"<cbc:ActualDeliveryDate>{_esc(data['delivery_date'])}</cbc:ActualDeliveryDate>"
               if data.get("delivery_date") else "")
            + ("<cac:DeliveryLocation><cac:Address>"
               + (f"<cbc:StreetName>{_esc(data['delivery_street'])}</cbc:StreetName>" if data.get("delivery_street")
                  else "")
               + (f"<cbc:CityName>{_esc(data['delivery_city'])}</cbc:CityName>" if data.get("delivery_city") else "")
               + (f"<cbc:PostalZone>{_esc(data['delivery_postal_code'])}</cbc:PostalZone>"
                  if data.get("delivery_postal_code") else "")
               + f"<cac:Country><cbc:IdentificationCode>{_esc(data['delivery_country'])}</cbc:IdentificationCode>"
               "</cac:Country></cac:Address></cac:DeliveryLocation>" if data.get("delivery_country") else "")
            + "</cac:Delivery>"
        )
    parts.append(  # BG-16 Zahlungsanweisungen (BR-DE-1)
        f"<cac:PaymentMeans><cbc:PaymentMeansCode>{_zahlungsart(supplier)}</cbc:PaymentMeansCode>"
        + (f"<cac:PayeeFinancialAccount><cbc:ID>{_esc(supplier['iban'])}</cbc:ID></cac:PayeeFinancialAccount>"
           if supplier.get("iban") else "")
        + "</cac:PaymentMeans>"
    )
    parts.append(
        f'<cac:PaymentTerms><cbc:Note>{payment_terms}</cbc:Note></cac:PaymentTerms>'
    )
    befreiung = data.get("tax_exemptions") or {}

    parts.append(
        f'<cac:TaxTotal>'
        f'<cbc:TaxAmount currencyID="{currency}">{_money(total_vat)}</cbc:TaxAmount>'
    )
    for sub in tax_subtotals:
        parts.append(
            "<cac:TaxSubtotal>"
            f'<cbc:TaxableAmount currencyID="{currency}">{_money(sub["taxable_amount"])}</cbc:TaxableAmount>'
            f'<cbc:TaxAmount currencyID="{currency}">{_money(sub["tax_amount"])}</cbc:TaxAmount>'
            "<cac:TaxCategory>"
            f'<cbc:ID>{_esc(sub["category"])}</cbc:ID>'
            f'<cbc:Percent>{_money(sub["rate"])}</cbc:Percent>'
            + (f'<cbc:TaxExemptionReasonCode>{_esc(befreiung[sub["category"]]["code"])}</cbc:TaxExemptionReasonCode>'
               if befreiung.get(sub["category"], {}).get("code") else "")
            + (f'<cbc:TaxExemptionReason>{_esc(befreiung[sub["category"]]["reason"])}</cbc:TaxExemptionReason>'
               if befreiung.get(sub["category"], {}).get("reason") else "")
            + "<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
            "</cac:TaxCategory>"
            "</cac:TaxSubtotal>"
        )
    parts.append("</cac:TaxTotal>")
    if steuerwaehrung:  # BT-111: Steuersumme in der Steuerwaehrung, ohne Aufgliederung
        parts.append(f'<cac:TaxTotal><cbc:TaxAmount currencyID="{steuerwaehrung[0]}">{_money(steuerwaehrung[1])}'
                     "</cbc:TaxAmount></cac:TaxTotal>")

    parts.append(
        "<cac:LegalMonetaryTotal>"
        f'<cbc:LineExtensionAmount currencyID="{currency}">{_money(total_net)}</cbc:LineExtensionAmount>'
        f'<cbc:TaxExclusiveAmount currencyID="{currency}">{_money(total_net)}</cbc:TaxExclusiveAmount>'
        f'<cbc:TaxInclusiveAmount currencyID="{currency}">{_money(total_gross)}</cbc:TaxInclusiveAmount>'
        + (f'<cbc:PrepaidAmount currencyID="{currency}">{_money(prepaid)}</cbc:PrepaidAmount>' if prepaid else "")
        + f'<cbc:PayableAmount currencyID="{currency}">{_money(Decimal(str(total_gross)) - prepaid)}</cbc:PayableAmount>'
        "</cac:LegalMonetaryTotal>"
    )

    for idx, ln in enumerate(lines, start=1):
        line_id = _esc(ln.get("line_id", str(idx)))
        qty = _quantity(ln.get("quantity", 0))
        unit = _esc(ln.get("unit_code", "C62"))
        net = _money(ln.get("line_net_amount", 0))
        unit_price = _money(ln.get("unit_price_net", 0))
        article = _esc(ln.get("article", ""))
        description = _esc(ln.get("description", ln.get("article", "")))
        rate = ln.get("vat_rate_percent", 0)
        category = _esc(ln.get("vat_category_code", "S"))
        parts.append(
            "<cac:InvoiceLine>"
            f"<cbc:ID>{line_id}</cbc:ID>"
            f'<cbc:InvoicedQuantity unitCode="{unit}">{qty}</cbc:InvoicedQuantity>'
            f'<cbc:LineExtensionAmount currencyID="{currency}">{net}</cbc:LineExtensionAmount>'
            # UBL-Reihenfolge: Description (BT-154) vor Name (BT-153).
            f"<cac:Item><cbc:Description>{description}</cbc:Description>"
            f"<cbc:Name>{article}</cbc:Name>"
            "<cac:ClassifiedTaxCategory>"
            f"<cbc:ID>{category}</cbc:ID>"
            f"<cbc:Percent>{_money(rate)}</cbc:Percent>"
            "<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
            "</cac:ClassifiedTaxCategory>"
            "</cac:Item>"
            "<cac:Price>"
            f'<cbc:PriceAmount currencyID="{currency}">{unit_price}</cbc:PriceAmount>'
            "</cac:Price>"
            "</cac:InvoiceLine>"
        )

    parts.append("</Invoice>")
    return "".join(parts)


def _cii_kontakt(partei: PartyAddress) -> str:
    """BG-6 DefinedTradeContact: BT-41 Name, BT-42 Telefon, BT-43 E-Mail."""
    if not (partei.get("contact_name") or partei.get("phone") or partei.get("email")):
        return ""
    return ("<ram:DefinedTradeContact>"
            + (f"<ram:PersonName>{_esc(partei['contact_name'])}</ram:PersonName>" if partei.get("contact_name") else "")
            + (f"<ram:TelephoneUniversalCommunication><ram:CompleteNumber>{_esc(partei['phone'])}</ram:CompleteNumber>"
               "</ram:TelephoneUniversalCommunication>" if partei.get("phone") else "")
            + (f"<ram:EmailURIUniversalCommunication><ram:URIID>{_esc(partei['email'])}</ram:URIID>"
               "</ram:EmailURIUniversalCommunication>" if partei.get("email") else "")
            + "</ram:DefinedTradeContact>")


def _cii_adresse(partei: PartyAddress) -> str:
    """BT-34/BT-49 elektronische Adresse."""
    if not partei.get("endpoint"):
        return ""
    return (f'<ram:URIUniversalCommunication><ram:URIID schemeID="EM">{_esc(partei["endpoint"])}</ram:URIID>'
            "</ram:URIUniversalCommunication>")


def build_zugferd_cii_xml(data: EInvoiceInput) -> str:
    """
    Generiert ZUGFeRD-2.x-konformes CII-XML (CrossIndustryInvoice, Profil EN 16931 "Comfort").
    Wird in PDF/A-3 eingebettet (siehe build_zugferd_pdf).
    """
    invoice_number = _esc(data.get("invoice_number", ""))
    invoice_date = data.get("invoice_date") or date.today().isoformat()
    invoice_type = _esc(data.get("invoice_type_code", "380"))
    currency = _esc(data.get("currency", "EUR"))
    issue_date_compact = invoice_date.replace("-", "")

    supplier = data.get("supplier") or {}
    customer = data.get("customer") or {}
    lines = data.get("lines") or []

    total_net = data.get("total_net", sum(float(ln.get("line_net_amount", 0) or 0) for ln in lines))
    total_vat = data.get("total_vat", 0)
    if total_vat == 0 and lines:
        total_vat = sum(
            float(ln.get("line_net_amount", 0) or 0)
            * float(ln.get("vat_rate_percent", 0) or 0)
            / 100.0
            for ln in lines
        )
    total_gross = data.get("total_gross", float(total_net) + float(total_vat))

    tax_subtotals = _aggregate_tax_subtotals(lines)
    prepaid = Decimal(str(data.get("prepaid_amount") or 0)).quantize(Decimal("0.01"))  # BT-113

    parts: list[str] = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append(
        '<rsm:CrossIndustryInvoice'
        f' xmlns:rsm="{ZUGFERD_RSM_NS}"'
        f' xmlns:ram="{ZUGFERD_RAM_NS}"'
        f' xmlns:udt="{ZUGFERD_UDT_NS}">'
    )
    parts.append(
        "<rsm:ExchangedDocumentContext>"
        "<ram:GuidelineSpecifiedDocumentContextParameter>"
        f"<ram:ID>{ZUGFERD_GUIDELINE_EN16931}</ram:ID>"
        "</ram:GuidelineSpecifiedDocumentContextParameter>"
        "</rsm:ExchangedDocumentContext>"
    )
    parts.append(
        "<rsm:ExchangedDocument>"
        f"<ram:ID>{invoice_number}</ram:ID>"
        f"<ram:TypeCode>{invoice_type}</ram:TypeCode>"
        "<ram:IssueDateTime>"
        f'<udt:DateTimeString format="102">{issue_date_compact}</udt:DateTimeString>'
        "</ram:IssueDateTime>"
        + "".join(f"<ram:IncludedNote><ram:Content>{_esc(h)}</ram:Content></ram:IncludedNote>"
                  for h in data.get("notes") or [])  # BT-22
        + "</rsm:ExchangedDocument>"
    )

    parts.append("<rsm:SupplyChainTradeTransaction>")
    for idx, ln in enumerate(lines, start=1):
        parts.append(
            "<ram:IncludedSupplyChainTradeLineItem>"
            f"<ram:AssociatedDocumentLineDocument><ram:LineID>{_esc(ln.get('line_id', str(idx)))}</ram:LineID></ram:AssociatedDocumentLineDocument>"
            "<ram:SpecifiedTradeProduct>"
            f"<ram:Name>{_esc(ln.get('article', ''))}</ram:Name>"
            "</ram:SpecifiedTradeProduct>"
            "<ram:SpecifiedLineTradeAgreement>"
            "<ram:NetPriceProductTradePrice>"
            f'<ram:ChargeAmount>{_money(ln.get("unit_price_net", 0))}</ram:ChargeAmount>'
            "</ram:NetPriceProductTradePrice>"
            "</ram:SpecifiedLineTradeAgreement>"
            "<ram:SpecifiedLineTradeDelivery>"
            f'<ram:BilledQuantity unitCode="{_esc(ln.get("unit_code", "C62"))}">{_quantity(ln.get("quantity", 0))}</ram:BilledQuantity>'
            "</ram:SpecifiedLineTradeDelivery>"
            "<ram:SpecifiedLineTradeSettlement>"
            "<ram:ApplicableTradeTax>"
            "<ram:TypeCode>VAT</ram:TypeCode>"
            f"<ram:CategoryCode>{_esc(ln.get('vat_category_code', 'S'))}</ram:CategoryCode>"
            f"<ram:RateApplicablePercent>{_money(ln.get('vat_rate_percent', 0))}</ram:RateApplicablePercent>"
            "</ram:ApplicableTradeTax>"
            "<ram:SpecifiedTradeSettlementLineMonetarySummation>"
            f'<ram:LineTotalAmount>{_money(ln.get("line_net_amount", 0))}</ram:LineTotalAmount>'
            "</ram:SpecifiedTradeSettlementLineMonetarySummation>"
            "</ram:SpecifiedLineTradeSettlement>"
            "</ram:IncludedSupplyChainTradeLineItem>"
        )

    parts.append(
        "<ram:ApplicableHeaderTradeAgreement>"
        "<ram:SellerTradeParty>"
        + (f"<ram:ID>{_esc(supplier['party_id'])}</ram:ID>" if supplier.get("party_id") else "")
        + f"<ram:Name>{_esc(supplier.get('name', ''))}</ram:Name>"
        + _cii_kontakt(supplier)
        + "<ram:PostalTradeAddress>"
        + (f"<ram:PostcodeCode>{_esc(supplier['postal_code'])}</ram:PostcodeCode>" if supplier.get('postal_code') else "")
        + (f"<ram:LineOne>{_esc(supplier['street'])}</ram:LineOne>" if supplier.get('street') else "")
        + (f"<ram:CityName>{_esc(supplier['city'])}</ram:CityName>" if supplier.get('city') else "")
        + f"<ram:CountryID>{_esc(supplier.get('country_code', 'DE'))}</ram:CountryID>"
        "</ram:PostalTradeAddress>"
        + _cii_adresse(supplier)
        + (
            "<ram:SpecifiedTaxRegistration>"
            f'<ram:ID schemeID="VA">{_esc(supplier.get("vat_id", ""))}</ram:ID>'
            "</ram:SpecifiedTaxRegistration>"
            if supplier.get("vat_id") else ""
        )
        + (
            "<ram:SpecifiedTaxRegistration>"
            f'<ram:ID schemeID="FC">{_esc(supplier.get("tax_number", ""))}</ram:ID>'
            "</ram:SpecifiedTaxRegistration>"
            if supplier.get("tax_number") else ""
        )
        + "</ram:SellerTradeParty>"
        "<ram:BuyerTradeParty>"
        f"<ram:Name>{_esc(customer.get('name', ''))}</ram:Name>"
        "<ram:PostalTradeAddress>"
        + (f"<ram:PostcodeCode>{_esc(customer['postal_code'])}</ram:PostcodeCode>" if customer.get('postal_code') else "")
        + (f"<ram:LineOne>{_esc(customer['street'])}</ram:LineOne>" if customer.get('street') else "")
        + (f"<ram:CityName>{_esc(customer['city'])}</ram:CityName>" if customer.get('city') else "")
        + f"<ram:CountryID>{_esc(customer.get('country_code', 'DE'))}</ram:CountryID>"
        "</ram:PostalTradeAddress>"
        + _cii_adresse(customer)
        + (
            "<ram:SpecifiedTaxRegistration>"
            f'<ram:ID schemeID="VA">{_esc(customer.get("vat_id", ""))}</ram:ID>'
            "</ram:SpecifiedTaxRegistration>"
            if customer.get("vat_id") else ""
        )
        + "</ram:BuyerTradeParty>"
        "</ram:ApplicableHeaderTradeAgreement>"
    )

    if data.get("delivery_date") or data.get("delivery_country"):  # BT-80, BT-72
        parts.append(
            "<ram:ApplicableHeaderTradeDelivery>"
            + ("<ram:ShipToTradeParty><ram:PostalTradeAddress>"
               + (f"<ram:PostcodeCode>{_esc(data['delivery_postal_code'])}</ram:PostcodeCode>"
                  if data.get("delivery_postal_code") else "")
               + (f"<ram:LineOne>{_esc(data['delivery_street'])}</ram:LineOne>" if data.get("delivery_street") else "")
               + (f"<ram:CityName>{_esc(data['delivery_city'])}</ram:CityName>" if data.get("delivery_city") else "")
               + f"<ram:CountryID>{_esc(data['delivery_country'])}</ram:CountryID>"
               "</ram:PostalTradeAddress></ram:ShipToTradeParty>" if data.get("delivery_country") else "")
            + (f'<ram:ActualDeliverySupplyChainEvent><ram:OccurrenceDateTime><udt:DateTimeString format="102">'
               f'{_esc(str(data["delivery_date"]).replace("-", ""))}</udt:DateTimeString></ram:OccurrenceDateTime>'
               "</ram:ActualDeliverySupplyChainEvent>" if data.get("delivery_date") else "")
            + "</ram:ApplicableHeaderTradeDelivery>"
        )
    else:
        parts.append("<ram:ApplicableHeaderTradeDelivery/>")
    parts.append("<ram:ApplicableHeaderTradeSettlement>")
    steuerwaehrung = _steuerwaehrung(data, currency)
    if steuerwaehrung:  # BT-6 steht im CII-Schema vor der Rechnungswaehrung
        parts.append(f"<ram:TaxCurrencyCode>{steuerwaehrung[0]}</ram:TaxCurrencyCode>")
    parts.append(f"<ram:InvoiceCurrencyCode>{currency}</ram:InvoiceCurrencyCode>")
    parts.append(  # BG-16 Zahlungsanweisungen
        f"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>{_zahlungsart(supplier)}</ram:TypeCode>"
        + (f"<ram:PayeePartyCreditorFinancialAccount><ram:IBANID>{_esc(supplier['iban'])}</ram:IBANID>"
           "</ram:PayeePartyCreditorFinancialAccount>" if supplier.get("iban") else "")
        + "</ram:SpecifiedTradeSettlementPaymentMeans>"
    )
    befreiung = data.get("tax_exemptions") or {}
    for sub in tax_subtotals:
        grund = befreiung.get(sub["category"]) or {}
        parts.append(
            "<ram:ApplicableTradeTax>"
            f"<ram:CalculatedAmount>{_money(sub['tax_amount'])}</ram:CalculatedAmount>"
            "<ram:TypeCode>VAT</ram:TypeCode>"
            + (f"<ram:ExemptionReason>{_esc(grund['reason'])}</ram:ExemptionReason>" if grund.get("reason") else "")
            + f"<ram:BasisAmount>{_money(sub['taxable_amount'])}</ram:BasisAmount>"
            f"<ram:CategoryCode>{_esc(sub['category'])}</ram:CategoryCode>"
            + (f"<ram:ExemptionReasonCode>{_esc(grund['code'])}</ram:ExemptionReasonCode>" if grund.get("code") else "")
            + f"<ram:RateApplicablePercent>{_money(sub['rate'])}</ram:RateApplicablePercent>"
            "</ram:ApplicableTradeTax>"
        )
    parts.append(
        "<ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
        f"<ram:LineTotalAmount>{_money(total_net)}</ram:LineTotalAmount>"
        f"<ram:TaxBasisTotalAmount>{_money(total_net)}</ram:TaxBasisTotalAmount>"
        f'<ram:TaxTotalAmount currencyID="{currency}">{_money(total_vat)}</ram:TaxTotalAmount>'
        + (f'<ram:TaxTotalAmount currencyID="{steuerwaehrung[0]}">{_money(steuerwaehrung[1])}</ram:TaxTotalAmount>'
           if steuerwaehrung else "")
        + f"<ram:GrandTotalAmount>{_money(total_gross)}</ram:GrandTotalAmount>"
        + (f"<ram:TotalPrepaidAmount>{_money(prepaid)}</ram:TotalPrepaidAmount>" if prepaid else "")
        + f"<ram:DuePayableAmount>{_money(Decimal(str(total_gross)) - prepaid)}</ram:DuePayableAmount>"
        "</ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
        + "".join(f"<ram:InvoiceReferencedDocument><ram:IssuerAssignedID>{_esc(v['id'])}</ram:IssuerAssignedID>"
                  "</ram:InvoiceReferencedDocument>" for v in data.get("preceding_invoices") or [])  # BT-25
    )
    parts.append("</ram:ApplicableHeaderTradeSettlement>")
    parts.append("</rsm:SupplyChainTradeTransaction>")
    parts.append("</rsm:CrossIndustryInvoice>")
    return "".join(parts)


def build_zugferd_pdf(data: EInvoiceInput, *, base_pdf: Optional[bytes] = None) -> bytes:
    """
    Generiert ZUGFeRD PDF/A-3 mit eingebettetem CII-XML (Profil EN 16931).

    Geprueft mit Mustangproject (inkl. veraPDF, 07.12.2026): eingebettete Schriften, OutputIntent (sRGB), XMP mit
    PDF/A-3- und Factur-X-Kennung, ``factur-x.xml`` als zugeordnete Datei.

    Raises:
        RuntimeError: wenn factur-x/reportlab fehlen oder die Erzeugung scheitert
    """
    cii_xml = build_zugferd_cii_xml(data)

    if base_pdf is None:
        base_pdf = _build_minimal_pdf(data)

    try:
        from facturx import generate_from_binary  # type: ignore[import-not-found]
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "factur-x Library nicht verfügbar — bitte 'pip install factur-x' installieren"
        ) from e

    try:
        pdf = generate_from_binary(base_pdf, cii_xml.encode("utf-8"), flavor="factur-x", level="en16931",
                                   check_xsd=True)
    except Exception as e:  # noqa: BLE001 — Library-/API-Fehler → klarer RuntimeError
        raise RuntimeError(f"ZUGFeRD-PDF-Erzeugung fehlgeschlagen: {e}") from e
    return _mit_output_intent(pdf)


def _srgb_profil() -> bytes:
    """sRGB-ICC-Profil (littlecms ueber Pillow) - kein mitgeliefertes Binaerprofil noetig."""
    from PIL import ImageCms

    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _mit_output_intent(pdf: bytes) -> bytes:
    """PDF/A verlangt einen OutputIntent, sobald geraetabhaengige Farben (DeviceRGB) vorkommen (ISO 19005-3, 6.2.4.3)."""
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, \
        TextStringObject

    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf)))
    profil = DecodedStreamObject()
    profil.set_data(_srgb_profil())
    profil.update({NameObject("/N"): NumberObject(3)})
    intent = DictionaryObject({
        NameObject("/Type"): NameObject("/OutputIntent"), NameObject("/S"): NameObject("/GTS_PDFA1"),
        NameObject("/OutputConditionIdentifier"): TextStringObject("sRGB"),
        NameObject("/Info"): TextStringObject("sRGB IEC61966-2.1"),
        NameObject("/DestOutputProfile"): writer._add_object(profil),
    })
    writer._root_object[NameObject("/OutputIntents")] = ArrayObject([writer._add_object(intent)])
    aus = BytesIO()
    writer.write(aus)
    return aus.getvalue()


def _schriften() -> tuple[str, str]:
    """Eingebettete TrueType-Schriften (PDF/A verlangt eingebettete Schriftprogramme): Vera aus reportlab."""
    import os

    import reportlab
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if "Vera" not in pdfmetrics.getRegisteredFontNames():
        ordner = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
        for name, datei in (("Vera", "Vera.ttf"), ("VeraBd", "VeraBd.ttf"), ("VeraIt", "VeraIt.ttf"),
                            ("VeraBI", "VeraBI.ttf")):
            pdfmetrics.registerFont(TTFont(name, os.path.join(ordner, datei)))
        addMapping("Vera", 0, 0, "Vera")
        addMapping("Vera", 1, 0, "VeraBd")
        addMapping("Vera", 0, 1, "VeraIt")
        addMapping("Vera", 1, 1, "VeraBI")
    return "Vera", "VeraBd"


def _build_minimal_pdf(data: EInvoiceInput) -> bytes:
    """Lesbarer Teil der ZUGFeRD-Hybridrechnung - mit den Pflichthinweisen (z. B. § 25b UStG, Befreiungsgruende)."""
    try:
        from io import BytesIO

        from reportlab.lib import colors  # type: ignore[import-not-found]
        from reportlab.lib.pagesizes import A4  # type: ignore[import-not-found]
        from reportlab.lib.styles import getSampleStyleSheet  # type: ignore[import-not-found]
        from reportlab.platypus import (  # type: ignore[import-not-found]
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "reportlab Library nicht verfügbar — bitte 'pip install reportlab' installieren"
        ) from e

    normal, fett = _schriften()
    styles = getSampleStyleSheet()
    for stil in styles.byName.values():
        stil.fontName = fett if getattr(stil, "fontName", "").endswith("Bold") else normal
    buf = BytesIO()
    story: list = []
    story.append(Paragraph(f"<b>Rechnung {_esc(data.get('invoice_number', ''))}</b>", styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Datum: {_esc(data.get('invoice_date', ''))}", styles["Normal"]))
    story.append(Paragraph(f"Währung: {_esc(data.get('currency', 'EUR'))}", styles["Normal"]))
    story.append(Spacer(1, 12))

    supplier = data.get("supplier") or {}
    customer = data.get("customer") or {}
    story.append(Paragraph(f"<b>Lieferant:</b> {_esc(supplier.get('name', ''))}", styles["Normal"]))
    story.append(Paragraph(f"{_esc(supplier.get('street', ''))}, {_esc(supplier.get('postal_code', ''))} "
                           f"{_esc(supplier.get('city', ''))}", styles["Normal"]))
    if supplier.get("vat_id"):
        story.append(Paragraph(f"USt-IdNr.: {_esc(supplier['vat_id'])}", styles["Normal"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"<b>Kunde:</b> {_esc(customer.get('name', ''))}", styles["Normal"]))
    story.append(Paragraph(f"{_esc(customer.get('street', ''))}, {_esc(customer.get('postal_code', ''))} "
                           f"{_esc(customer.get('city', ''))}", styles["Normal"]))
    if customer.get("vat_id"):
        story.append(Paragraph(f"USt-IdNr.: {_esc(customer['vat_id'])}", styles["Normal"]))
    story.append(Spacer(1, 18))

    rows = [["Pos", "Artikel", "Menge", "Einzelpreis", "Netto"]]
    for idx, ln in enumerate(data.get("lines") or [], start=1):
        rows.append([
            str(idx),
            str(ln.get("article", "")),
            _quantity(ln.get("quantity", 0)),
            _money(ln.get("unit_price_net", 0)),
            _money(ln.get("line_net_amount", 0)),
        ])
    tbl = Table(rows, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), normal),
        ("FONTNAME", (0, 0), (-1, 0), fett),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 12))

    total_net = data.get("total_net", 0)
    total_vat = data.get("total_vat", 0)
    total_gross = data.get("total_gross", 0)
    story.append(Paragraph(f"<b>Netto:</b> {_money(total_net)} {_esc(data.get('currency', 'EUR'))}", styles["Normal"]))
    story.append(Paragraph(f"<b>USt:</b> {_money(total_vat)} {_esc(data.get('currency', 'EUR'))}", styles["Normal"]))
    story.append(Paragraph(f"<b>Brutto:</b> {_money(total_gross)} {_esc(data.get('currency', 'EUR'))}",
                           styles["Normal"]))
    # Pflichthinweise im lesbaren Teil wie im XML (BT-22, BT-120) - § 14a Abs. 7 UStG verlangt sie auf der Rechnung.
    hinweise = [*(data.get("notes") or []),
                *(g.get("reason") for g in (data.get("tax_exemptions") or {}).values() if g.get("reason"))]
    if hinweise:
        story.append(Spacer(1, 12))
        story.extend(Paragraph(_esc(h), styles["Normal"]) for h in hinweise)

    # Startschrift der Seite ebenfalls eingebettet - sonst haengt eine nicht eingebettete Helvetica in den Ressourcen.
    SimpleDocTemplate(buf, pagesize=A4, initialFontName=normal).build(story)
    return buf.getvalue()


__all__ = [
    "EInvoiceInput",
    "InvoiceLineDict",
    "PartyAddress",
    "build_xrechnung_xml",
    "build_zugferd_cii_xml",
    "build_zugferd_pdf",
    "set_xrechnung_generator",
]
