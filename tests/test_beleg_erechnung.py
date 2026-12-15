"""E-Rechnung aus dem DocFlow-Beleg (BELEG-052 Phase 2, 10.11.2026).

Die XRechnung-Wege kannten nur den alten (leeren) Rechnungsspeicher; DocFlow-Rechnungen hatten keine E-Rechnung.
Jetzt: XRechnung aus dem Belegvertrag, erst ins GoBD-Archiv, dann lesbar; nur gebuchte Belege; Einheiten nach UN/ECE,
Unbekanntes wird nicht geraten; Wiederholung legt kein zweites Archivstueck an.
"""
from __future__ import annotations

import asyncio
import base64
import uuid

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

NUTZER = {"sub": "verkauf-1", "roles": ["SALES_BEARBEITEN"]}


@pytest.fixture
def w(require_db):
    from app.core.database import engine
    from testgrenze import pruefstand_erlaubt

    assert pruefstand_erlaubt(engine.url)
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t, kunde = f"er-{uuid.uuid4().hex[:8]}", str(uuid.uuid4())
    # Pflichtangaben des Verkaeufers fuer die XRechnung (BR-DE-2/5/6/7, BT-34) - synthetisch.
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) VALUES (:t, 'Landhandel Nord eG', "
                      "true, CAST(:s AS jsonb))"),
              {"t": t, "s": '{"ust_id": "DE123456789", "anschrift": {"strasse": "Testweg 1", "plz": "26000", '
                            '"ort": "Teststadt"}, "rechnungskontakt": {"name": "Buchhaltung", "telefon": "+49 4941 1", '
                            '"email": "rechnung@example.org"}, "bank": {"iban": "DE02120300000000202051"}}'})
    from app.finance.steuerschluessel import richte_skr03_ein

    richte_skr03_ein(s, t)
    s.execute(sa.text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, email, "
                      "postal_code, city, country) VALUES (:id, :t, 'K-ER', 'Muehle Sued GmbH', "
                      "'einkauf@example.org', '80000', 'Teststadt Sued', 'DE')"), {"id": kunde, "t": t})
    s.flush()
    try:
        yield {"db": s, "t": t, "kunde": kunde}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _rechnung(w, einheit: str = "dt", gebucht: bool = True) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.docflow_service import DocflowService

    beleg = DocflowService(w["db"], w["t"], "verkauf-1").create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_invoice", "doc_number": f"RE-{uuid.uuid4().hex[:6]}", "customer_id": w["kunde"],
        "items": [DocflowLineInput(article_number="W", description="Weizen A", quantity=10, unit=einheit,
                                   unit_price=21.5, tax_code="3").model_dump()]}))
    if gebucht:  # Buchen selbst prueft test_docflow_*; hier zaehlt der gebuchte Stand
        w["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'posted' WHERE id = :id"),
                        {"id": beleg})
    w["db"].commit()  # nur der Sicherungspunkt; die aeussere Transaktion rollt am Ende zurueck
    return beleg


def _erzeuge(w, beleg: str):
    from app.api.v1.endpoints.beleg_erechnung import beleg_erechnung_erzeugen

    return asyncio.run(beleg_erechnung_erzeugen("sales_invoice", beleg, {"_mode": "execute"}, db=w["db"],
                                                tenant_id=w["t"], nutzer=NUTZER))


def _lese(w, beleg: str) -> dict:
    from app.api.v1.endpoints.beleg_erechnung import beleg_erechnung_lesen

    return beleg_erechnung_lesen("sales_invoice", beleg, db=w["db"], tenant_id=w["t"], nutzer=NUTZER)


def test_gebuchte_rechnung_wird_xrechnung_im_archiv(w):
    beleg = _rechnung(w)
    ergebnis = _erzeuge(w, beleg)
    assert ergebnis.success is True, ergebnis
    gelesen = _lese(w, beleg)
    xml = base64.b64decode(gelesen["xml"]).decode("utf-8")
    assert gelesen["dateiname"].startswith("XRechnung_")
    assert "Muehle Sued GmbH" in xml and "Landhandel Nord eG" in xml
    assert 'unitCode="DTN"' in xml  # 10 dt, nicht als Stueck
    # Wiederholung: kein zweites Archivstueck
    assert _erzeuge(w, beleg).success is True
    anzahl = w["db"].execute(sa.text(
        "SELECT count(*) FROM domain_docflow.document_artifacts WHERE header_id = :h AND artifact_type = 'xml'"),
        {"h": beleg}).scalar()
    assert anzahl == 1
    # Neben dem Original: der Pruefbericht des Referenzvalidators (bzw. der Vermerk "nicht geprueft").
    bericht = w["db"].execute(sa.text(
        "SELECT file_name, convert_from(content_bytes, 'UTF8') FROM domain_docflow.document_artifacts "
        "WHERE header_id = :h AND artifact_type = 'other'"), {"h": beleg}).one()
    assert bericht[0].startswith("Pruefbericht_XRechnung_")
    assert "KoSIT" in bericht[1] or 'status="nicht_geprueft"' in bericht[1]


def test_ungebuchte_rechnung_und_unbekannte_einheit_werden_abgelehnt(w):
    offen = _erzeuge(w, _rechnung(w, gebucht=False))
    assert offen.success is False and "gebuchten" in str(offen.validationErrors)
    fremd = _erzeuge(w, _rechnung(w, einheit="Fass"))
    assert fremd.success is False and "UN/ECE" in str(fremd.validationErrors)


def test_ohne_archiv_kein_download(w):
    with pytest.raises(HTTPException) as fehlt:
        _lese(w, _rechnung(w))
    assert fehlt.value.status_code == 404


def test_fehlende_stammangaben_werden_angefordert_statt_ungueltig_erzeugt(w):
    w["db"].execute(sa.text("UPDATE domain_shared.tenants SET settings = settings - 'rechnungskontakt' WHERE id = :t"),
                    {"t": w["t"]})
    ergebnis = _erzeuge(w, _rechnung(w))
    assert ergebnis.success is False and "Rechnungskontakt (Telefon)" in str(ergebnis.validationErrors)


def test_offene_steuerklaerung_ergibt_keine_e_rechnung(w):
    beleg = _rechnung(w)
    w["db"].execute(sa.text("UPDATE domain_docflow.document_items SET metadata = jsonb_build_object("
                            "'steuerentscheidung', jsonb_build_object('kategorie', 'TAX_REVIEW_REQUIRED', "
                            "'begruendung', 'Dreiecksgeschaeft unvollstaendig')) WHERE header_id = :h"), {"h": beleg})
    ergebnis = _erzeuge(w, beleg)
    assert ergebnis.success is False and "Klaerung offen" in str(ergebnis.validationErrors)


# ── Gutschrift 389 (Selbstfakturierung, 15.12.2026) ───────────────────────────

def _gutschrift(w, besteuerung: str = "ustg24_flat_rate", mit_steuernummer: bool = True) -> str:
    """Gebuchte Gutschrift an einen Landwirt (Verkaeufer) - Stammdaten synthetisch."""
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.docflow_service import DocflowService

    db, t = w["db"], w["t"]
    bp, landwirt = f"bp-{uuid.uuid4().hex[:8]}", str(uuid.uuid4())
    db.execute(sa.text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, street, house_number, "
        "postal_code, city, tax_number, email, phone, iban, status, created_at, updated_at) VALUES (:bp, :t, :bp, "
        "'Hof Janssen', 'Feldweg', '3', '26100', 'Dorfstadt', :stnr, 'hof@example.org', '+49 4941 2', "
        "'DE02120300000000202051', 'active', now(), now())"),
        {"bp": bp, "t": t, "stnr": "55/123/45678" if mit_steuernummer else None})
    db.execute(sa.text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, email, "
                       "postal_code, city, country, business_partner_id) VALUES (:id, :t, :nr, 'Hof Janssen', "
                       "'hof@example.org', '26100', 'Dorfstadt', 'DE', :bp)"),
               {"id": landwirt, "t": t, "nr": f"L-{bp[-6:]}", "bp": bp})
    satz = {"ustg24_flat_rate": "10.7", "regular": "7"}.get(besteuerung, "7")
    beleg = DocflowService(db, t, "einkauf-1").create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_invoice", "doc_number": f"GS-{uuid.uuid4().hex[:6]}", "supplier_id": landwirt,
        "items": [DocflowLineInput(article_number="W", description="Weizen B, Abrechnungsmenge", quantity=250, unit="dt",
                                   unit_price=21.5, tax_code="8").model_dump()]}))
    db.execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'posted', source_system = 'self_billing', "
                       "source_ref = :ref WHERE id = :id"), {"id": beleg, "ref": f"HA:{beleg}"})
    db.execute(sa.text("UPDATE domain_docflow.document_items SET metadata = COALESCE(metadata, '{}'::jsonb) || "
                       "jsonb_build_object('gutschriftsverfahren', jsonb_build_object('taxation_type', CAST(:b AS text), "
                       "'rate', CAST(:s AS text))) WHERE header_id = :h"), {"h": beleg, "b": besteuerung, "s": satz})
    db.commit()
    return beleg


def _beleg(w, beleg: str):
    from app.api.v1.endpoints.belege import beleg_lesen

    return beleg_lesen("purchase_invoice", beleg, w["t"], w["db"], {"sub": "einkauf-1", "roles": ["EINKAUF_BEARBEITEN"]})


def test_gutschrift_389_verkaeufer_ist_der_landwirt(w):
    from app.services.beleg_erechnung import HINWEIS_P24, xrechnung_eingabe
    from app.services.einvoice_generator import build_xrechnung_xml
    from app.services import einvoice_validierung

    beleg = _gutschrift(w)
    daten = xrechnung_eingabe(w["db"], w["t"], _beleg(w, beleg))
    assert daten["invoice_type_code"] == "389"
    assert daten["supplier"]["name"] == "Hof Janssen" and daten["supplier"]["tax_number"] == "55/123/45678"
    assert daten["supplier"]["iban"] == "DE02120300000000202051"  # gezahlt wird an den Landwirt
    assert daten["customer"]["name"] == "Landhandel Nord eG"
    assert daten["notes"] == ["Gutschrift", HINWEIS_P24]
    xml = build_xrechnung_xml(daten)
    assert "<cbc:InvoiceTypeCode>389</cbc:InvoiceTypeCode>" in xml
    assert f"<cac:PartyIdentification><cbc:ID>{daten['supplier']['party_id']}</cbc:ID>" in xml  # BT-29
    assert "<cbc:CompanyID>55/123/45678</cbc:CompanyID><cac:TaxScheme><cbc:ID>FC</cbc:ID>" in xml
    if einvoice_validierung.verfuegbar():  # Referenzvalidator (KoSIT): angenommen, nicht nur wohlgeformt
        pruefung = einvoice_validierung.pruefe_xrechnung(xml.encode("utf-8"), "gutschrift.xml")
        assert pruefung is not None and pruefung.angenommen, pruefung.meldungen if pruefung else None


def test_gutschrift_kleinunternehmer_ohne_steuer_kategorie_e(w):
    from app.services.beleg_erechnung import GRUND_P19, _gutschrift_steuer, xrechnung_eingabe
    from app.services.einvoice_generator import build_xrechnung_xml
    from app.services import einvoice_validierung

    beleg = _gutschrift(w, "small_business")
    with pytest.raises(Exception, match="Kleinunternehmer"):  # 7 % ausgewiesen: widerspricht § 19
        xrechnung_eingabe(w["db"], w["t"], _beleg(w, beleg))
    gelesen = _beleg(w, beleg)
    zeilen = [{"line_id": "1", "vat_rate_percent": 0.0, "vat_category_code": "S"}]
    steuer = _gutschrift_steuer(w["db"], w["t"], gelesen, zeilen)
    assert zeilen[0]["vat_category_code"] == "E" and steuer["tax_exemptions"] == {"E": {"code": "", "reason": GRUND_P19}}
    if einvoice_validierung.verfuegbar():  # dieselbe Gutschrift ohne Steuer: KoSIT nimmt Kategorie E mit Grund an
        from app.services.beleg_erechnung import _gutschrift_eingabe

        w["db"].execute(sa.text("UPDATE domain_docflow.document_items SET tax_rate = 0, line_total_tax = 0, "
                                "line_total_gross = line_total_net WHERE header_id = :h"), {"h": beleg})
        w["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET total_tax = 0, total_gross = total_net "
                                "WHERE id = :h"), {"h": beleg})
        xml = build_xrechnung_xml(_gutschrift_eingabe(w["db"], w["t"], _beleg(w, beleg)))
        assert "<cbc:ID>E</cbc:ID>" in xml and GRUND_P19 in xml
        pruefung = einvoice_validierung.pruefe_xrechnung(xml.encode("utf-8"), "gutschrift-p19.xml")
        assert pruefung is not None and pruefung.angenommen, pruefung.meldungen if pruefung else None


def test_eingangsrechnung_und_fehlende_stammangaben_ergeben_keine_389(w):
    from app.core.exceptions import ValidationFailedError
    from app.services.beleg_erechnung import xrechnung_eingabe

    beleg = _gutschrift(w, mit_steuernummer=False)
    with pytest.raises(ValidationFailedError, match="Steuernummer oder USt-IdNr. des Landwirts"):
        xrechnung_eingabe(w["db"], w["t"], _beleg(w, beleg))
    w["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET source_system = 'manual' WHERE id = :h"),
                    {"h": beleg})
    with pytest.raises(ValidationFailedError, match="Gutschriftsverfahren"):
        xrechnung_eingabe(w["db"], w["t"], _beleg(w, beleg))
