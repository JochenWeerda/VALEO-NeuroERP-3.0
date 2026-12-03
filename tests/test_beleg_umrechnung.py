"""Belege in fremder Waehrung: Umrechnung bei der Freigabe (Nutzervorgabe 03.12.2026)."""
from __future__ import annotations

import os
import uuid
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal

import pytest


def _rechnung(**mehr):
    daten = {
        "invoice_number": "RE-1", "invoice_date": "2026-12-03", "invoice_type_code": "380", "currency": "USD",
        "buyer_reference": "B-1", "payment_due_date": "2027-01-02",
        "supplier": {"name": "Handel GmbH", "street": "Weg 1", "postal_code": "26600", "city": "Aurich",
                     "country_code": "DE", "vat_id": "DE123456789"},
        "customer": {"name": "Farm Inc.", "street": "Road 2", "postal_code": "10001", "city": "New York",
                     "country_code": "US"},
        "lines": [{"line_id": "1", "article": "Weizen", "description": "Weizen", "quantity": 10.0, "unit_code": "DTN",
                   "unit_price_net": 21.71, "line_net_amount": 217.10, "vat_rate_percent": 19.0,
                   "vat_category_code": "S"}],
        "total_net": 217.10, "total_vat": 41.25, "total_gross": 258.35,
    }
    return {**daten, **mehr}


def test_e_rechnung_traegt_steuer_in_euro():
    from app.services.einvoice_generator import build_xrechnung_xml, build_zugferd_cii_xml

    mit = _rechnung(tax_currency="EUR", total_vat_tax_currency=38.00,
                    exchange_rate_note="1 EUR = 1,0856 USD, BMF Umsatzsteuer-Umrechnungskurse, Dezember 2026")
    ubl = ET.fromstring(build_xrechnung_xml(mit))
    cbc = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}"
    cac = "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}"
    assert ubl.find(f"{cbc}TaxCurrencyCode").text == "EUR"
    summen = [(t.find(f"{cbc}TaxAmount").get("currencyID"), t.find(f"{cbc}TaxAmount").text)
              for t in ubl.findall(f"{cac}TaxTotal")]
    assert summen == [("USD", "41.25"), ("EUR", "38.00")]
    assert any("Umrechnung: 1 EUR = 1,0856 USD" in (n.text or "") for n in ubl.findall(f"{cbc}Note"))
    cii = build_zugferd_cii_xml(mit)
    assert cii.index("<ram:TaxCurrencyCode>EUR</ram:TaxCurrencyCode>") < cii.index("<ram:InvoiceCurrencyCode>USD")
    assert '<ram:TaxTotalAmount currencyID="EUR">38.00</ram:TaxTotalAmount>' in cii
    # Euro-Rechnung: nichts davon.
    ohne = build_xrechnung_xml(_rechnung(currency="EUR", tax_currency="EUR", total_vat_tax_currency=41.25))
    assert "TaxCurrencyCode" not in ohne and "TaxCurrencyCode" not in build_zugferd_cii_xml(_rechnung())


def test_umrechnung_stichtag_und_pflicht(monkeypatch):
    from app.core.exceptions import ValidationFailedError
    from app.services import beleg_umrechnung, waehrungskurse

    gefragt = []

    def kurs(db, t, waehrung, stichtag, art="UST_MONAT"):
        gefragt.append(stichtag)
        return waehrungskurse.Kurs(waehrung, stichtag.replace(day=1), Decimal("1.0856"), art) if waehrung == "USD" \
            else None

    monkeypatch.setattr(waehrungskurse, "kurs_fuer", kurs)
    kopf = {"doc_type": "sales_invoice", "currency": "usd", "document_date": date(2026, 12, 3),
            "total_net": Decimal("217.10"), "total_tax": Decimal("41.25"), "total_gross": Decimal("258.35"),
            "bausteine": {"lieferung": {"liefertermin": "2026-11-28"}}}
    ergebnis = beleg_umrechnung.umrechnung(None, "t", kopf)
    assert gefragt == [date(2026, 11, 28)]  # Monat der Leistung, nicht Belegdatum
    assert ergebnis == {"waehrung": "USD", "kurs": "1.0856", "kursart": "UST_MONAT", "stichtag": "2026-11-01",
                        "quelle": waehrungskurse.BMF_QUELLE, "netto_eur": "199.98", "steuer_eur": "38.00",
                        "brutto_eur": "237.98",
                        "angabe": "1 EUR = 1,0856 USD, BMF Umsatzsteuer-Umrechnungskurse (§ 16 Abs. 6 UStG), "
                                  "November 2026"}
    assert beleg_umrechnung.umrechnung(None, "t", {**kopf, "currency": "EUR"}) is None
    with pytest.raises(ValidationFailedError, match="Kein Umrechnungskurs fuer GBP"):
        beleg_umrechnung.umrechnung(None, "t", {**kopf, "currency": "GBP"})
    assert beleg_umrechnung.umrechnung(None, "t", {**kopf, "currency": "GBP", "doc_type": "sales_offer"}) is None


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            s = Session(bind=conn, join_transaction_mode="create_savepoint")
            mandant = f"ur-{uuid.uuid4().hex[:8]}"
            s.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": mandant})
            from app.finance.steuerschluessel import richte_skr03_ein

            richte_skr03_ein(s, mandant)
            s.commit()  # in die aeussere Transaktion; eine abgelehnte Freigabe rollt nur ihren Teil zurueck
            yield s, mandant
        finally:
            tx.rollback()


def test_freigabe_haelt_kurs_fest_und_rechnung_ohne_kurs_bleibt_entwurf(sitzung):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService
    from app.services.waehrungskurse import EZB_REFERENZ, Kurs, kurse_speichern

    db, mandant = sitzung
    svc = DocflowService(db, mandant, "verkauf-1")

    def rechnung(waehrung):
        neu = svc.create_document(DocflowCreateRequest.model_validate({
            "doc_type": "sales_invoice", "doc_number": f"E-{uuid.uuid4().hex[:6]}", "currency": waehrung,
            "document_date": "2026-12-03T10:00:00",
            "items": [{"article_number": "W", "quantity": 10, "unit_price": 21.71, "tax_code": "3"}]}))
        return neu["id"] if isinstance(neu, dict) else neu

    kurse_speichern(db, mandant, [Kurs("USD", date(2026, 12, 2), Decimal("1.0856"), EZB_REFERENZ)])
    db.commit()
    beleg = rechnung("USD")
    svc.release(beleg, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    umrechnung = lies_beleg(svc, beleg).bausteine["umrechnung"]
    assert (umrechnung["kurs"], umrechnung["kursart"], umrechnung["steuer_eur"]) == ("1.0856", EZB_REFERENZ, "38.00")
    ohne = rechnung("GBP")
    with pytest.raises(ValidationFailedError, match="Kein Umrechnungskurs"):
        svc.release(ohne, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    db.rollback()
    assert lies_beleg(svc, ohne).status == "draft"
