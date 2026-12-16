"""Belegposition mit Artikel-ID und Merkmal-Abbild (ADR artikelvarianten-katalogquellen-20261215, Punkt 13; A2b).

Gegen den Pruefstand, zurueckgerollt. Die Position bekommt die ID ihres Artikels und das Abbild seiner Merkmale bei
der Erfassung; eine spaetere Stammaenderung aendert das Abbild nicht. Eine Nummer ohne Stammartikel bleibt ohne ID
(Docflow kennt keine freien Textzeilen). Nach der Buchung ist der Artikelbezug festgeschrieben.
"""
from __future__ import annotations

import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

from test_artikel_vorlagen import _vorlage, k  # noqa: F401 - Pruefstand-Fixture wiederverwenden

pytestmark = pytest.mark.integration


def _beleg(k, doc_type: str, positionen: list[dict]) -> str:  # noqa: F811
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    return DocflowService(k["db"], k["t"], "anna").create_document(DocflowCreateRequest.model_validate({
        "doc_type": doc_type, "customer_id": k["kunde"], "items": positionen}))


def _positionen(k, kennung: str) -> list[dict]:  # noqa: F811
    return [dict(z) for z in k["db"].execute(sa.text(
        "SELECT id, line_number, article_number, article_id, artikel_abbild FROM domain_docflow.document_items "
        "WHERE header_id = :h AND tenant_id = :t ORDER BY line_number"), {"h": kennung, "t": k["t"]}).mappings()]


@pytest.fixture
def kv(k):  # noqa: F811
    from stammsaetze import lege_kunden_an

    k["kunde"] = str(uuid.uuid4())
    lege_kunden_an(k["db"], k["t"], k["kunde"])
    return k


def test_position_traegt_artikel_id_und_abbild(kv):
    from app.services import artikel_vorlagen as av

    db, t = kv["db"], kv["t"]
    v = _vorlage(kv)
    art = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-ASORY", bezeichnung="Asory Z", akteur="anna",
                              merkmalwerte={"sorte": "Asory"})
    db.execute(sa.text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, is_active) "
                       "VALUES (:id, :t, 'KAS-27', 'Kalkammonsalpeter', TRUE)"), {"id": f"kas-{t}", "t": t})
    kennung = _beleg(kv, "sales_order", [
        {"article_number": "WW-ASORY", "quantity": 4, "unit": "EH", "unit_price": 95},
        {"article_number": "KAS-27", "quantity": 10, "unit": "dt", "unit_price": 40},
        {"article_number": "GIBT-ES-NICHT", "quantity": 1, "unit": "Stk", "unit_price": 1},
    ])
    p = _positionen(kv, kennung)
    assert [(z["article_number"], z["article_id"]) for z in p] == [
        ("WW-ASORY", art["id"]), ("KAS-27", f"kas-{t}"), ("GIBT-ES-NICHT", None)]
    assert p[0]["artikel_abbild"] == {"vorlage_id": v["id"], "merkmale": {
        "beizung": "Standard", "koerner_je_eh": 500000, "kulturart": "Winterweizen", "sorte": "Asory"}}
    assert p[1]["artikel_abbild"] is None  # Hauptartikel ohne Merkmale

    av.merkmalwert_setzen(db, t, art["id"], "beizung", "ungebeizt", "bernd")
    assert _positionen(kv, kennung)[0]["artikel_abbild"]["merkmale"]["beizung"] == "Standard"  # Abbild bleibt

    db.execute(sa.text("UPDATE domain_docflow.document_items SET article_number = 'KAS-27' WHERE id = :id"),
               {"id": p[0]["id"]})
    neu = _positionen(kv, kennung)[0]
    assert (neu["article_id"], neu["artikel_abbild"]) == (f"kas-{t}", None)  # Artikelwechsel im Entwurf


def test_gebuchte_position_haelt_den_artikelbezug(kv):
    from app.services import artikel_vorlagen as av

    db, t = kv["db"], kv["t"]
    v = _vorlage(kv)
    art = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-JULIUS", bezeichnung="Julius Z", akteur="anna",
                              merkmalwerte={"sorte": "Julius"})
    kennung = _beleg(kv, "sales_invoice", [{"article_number": "WW-JULIUS", "quantity": 2, "unit": "EH",
                                            "unit_price": 90}])
    position = _positionen(kv, kennung)[0]
    db.execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'posted' WHERE id = :h"), {"h": kennung})
    for sql in ("UPDATE domain_docflow.document_items SET article_id = NULL WHERE id = :id",
                "UPDATE domain_docflow.document_items SET artikel_abbild = '{}'::jsonb WHERE id = :id",
                "UPDATE domain_docflow.document_items SET article_number = NULL WHERE id = :id"):
        with pytest.raises(DBAPIError, match="festgeschrieben"), db.begin_nested():
            db.execute(sa.text(sql), {"id": position["id"]})
    assert _positionen(kv, kennung)[0]["article_id"] == art["id"]
    with pytest.raises(DBAPIError, match="fk_document_items_article|violates foreign key"), db.begin_nested():
        db.execute(sa.text("DELETE FROM domain_inventory.articles WHERE id = :a"), {"a": art["id"]})


def test_lesemodell_fuehrt_id_und_abbild():
    from app.api.v1.schemas.docflow_schemas import DocflowItemOut

    felder = DocflowItemOut.model_fields
    assert "article_id" in felder and "artikel_abbild" in felder
