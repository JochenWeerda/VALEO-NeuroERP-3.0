"""Dialog "Beleg bearbeiten" startet mit dem gespeicherten Stand; Waehrung ist Auswahl (Nutzervorgabe 03.12.2026)."""
from __future__ import annotations

import os
import uuid

import pytest

TID = "00000000-0000-0000-0000-000000000001"


def test_waehrung_nur_aus_der_liste():
    from pydantic import ValidationError

    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowUpdateRequest

    assert DocflowCreateRequest(doc_type="sales_offer", doc_number="A-1", currency="usd").currency == "USD"
    assert DocflowUpdateRequest(expected_version=1, idempotency_key="k-12345678").currency is None
    for falsch in ("XYZ", "EU", "Euro"):
        with pytest.raises(ValidationError):
            DocflowCreateRequest(doc_type="sales_offer", doc_number="A-1", currency=falsch)
        with pytest.raises(ValidationError):
            DocflowUpdateRequest(expected_version=1, idempotency_key="k-12345678", currency=falsch)


def test_waehrung_ist_im_dialog_eine_auswahl():
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent("sales_offer", business_purpose="T", example_prompts=["T"], test_id="t")
    feld = next(f for f in next(a for a in definition["actions"] if a["key"] == "bearbeiten")["inputFields"]
                if f["key"] == "currency")
    assert feld["type"] == "select" and feld["options"][0] == {"value": "EUR", "label": "EUR - Euro"}


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            yield Session(bind=conn, join_transaction_mode="create_savepoint")
        finally:
            tx.rollback()


def test_belegausgabe_traegt_bausteine_kontrakt_und_lager(sitzung):
    import json

    from sqlalchemy import text

    from app.api.v1.endpoints.docflow import _row_to_header_out
    from app.services.docflow_service import DocflowService

    kopf = f"h-{uuid.uuid4().hex[:8]}"
    sitzung.execute(text(
        "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, document_date, "
        "bausteine) VALUES (:id, :t, 'sales_offer', :nr, 'draft', now(), CAST(:b AS jsonb))"),
        {"id": kopf, "t": TID, "nr": f"AN-{kopf}", "b": json.dumps({"zahlung": {"zahlungsbedingung": "ZB14"}})})
    sitzung.execute(text(
        "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, article_number, quantity, "
        "contract_ref, metadata) VALUES (:id, :t, :h, 1, 'A-1', 1, 'K-9', CAST(:m AS jsonb))"),
        {"id": f"i-{kopf}", "t": TID, "h": kopf, "m": json.dumps({"lagerplatz": "HL-1"})})
    aus = _row_to_header_out(DocflowService(sitzung, TID, "t"), kopf)
    assert aus.bausteine == {"zahlung": {"zahlungsbedingung": "ZB14"}}
    assert (aus.items[0].contract_ref, aus.items[0].lagerplatz) == ("K-9", "HL-1")
