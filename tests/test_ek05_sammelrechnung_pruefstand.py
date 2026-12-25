"""EK-05: Eine Eingangsrechnung aus mehreren Wareneingaengen (L3 "Lieferschein-Auswahl") - gegen den Pruefstand.

Die Umwandlung Wareneingang > Eingangsrechnung nimmt genau eine Quelle; weitere Wareneingaenge desselben Lieferanten
sammelt ``DocflowService.quelle_uebernehmen`` (Maskenaktion "Wareneingang uebernehmen") in die ungebuchte Rechnung.
"""
from __future__ import annotations

import uuid

import pytest
import sqlalchemy as sa

from test_drei_wege_abgleich_docflow import _nummer, _svc, _wandle, e  # noqa: F401 - e ist die Pruefstand-Fixture

pytestmark = pytest.mark.integration


def _bestellung(e, lieferant: str = "L-1") -> tuple[str, str, str]:  # noqa: F811
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput

    svc = _svc(e)
    kennung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_order", "doc_number": f"ENTWURF-{uuid.uuid4().hex[:6]}", "supplier_id": lieferant,
        "items": [DocflowLineInput(article_number="DUE-1", quantity=10, unit="dt", unit_price=30).model_dump()]}))
    svc.release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    position = e["db"].execute(sa.text("SELECT id FROM domain_docflow.document_items WHERE header_id = :id"),
                               {"id": kennung}).scalar()
    return kennung, _nummer(e, kennung), str(position)


def _sammeln(e, rechnung: str, quelle: str):  # noqa: F811
    return _svc(e).quelle_uebernehmen(rechnung, quelle, None, f"sammel-{uuid.uuid4().hex}")


def test_zwei_wareneingaenge_in_einer_eingangsrechnung(e):  # noqa: F811
    from app.services.procurement_match_service import ProcurementMatchService

    bestellung, nummer, position = _bestellung(e)
    erster = _wandle(e, bestellung, "goods_receipt", {position: 4})
    zweiter = _wandle(e, bestellung, "goods_receipt", {position: 6})
    rechnung = _wandle(e, erster, "purchase_invoice")

    ergebnis = _sammeln(e, rechnung, _nummer(e, zweiter))  # die Maske nimmt die Belegnummer
    assert ergebnis["status"] == "ok", ergebnis
    zeilen = e["db"].execute(sa.text("SELECT line_number, quantity FROM domain_docflow.document_items "
                                     "WHERE header_id = :id ORDER BY line_number"), {"id": rechnung}).all()
    assert [(z.line_number, float(z.quantity)) for z in zeilen] == [(1, 4.0), (2, 6.0)]
    quellen = {str(q) for q in e["db"].execute(sa.text(
        "SELECT from_header_id FROM domain_docflow.document_header_links WHERE tenant_id = :t AND to_header_id = :z"),
        {"t": e["t"], "z": rechnung}).scalars()}
    assert quellen == {erster, zweiter}

    abgleich = ProcurementMatchService(e["db"], e["t"]).match_three_way(nummer)
    assert abgleich["three_way"]["geliefert_wert"] == 300.0 and abgleich["three_way"]["fakturiert_netto"] == 300.0
    assert abgleich["three_way"]["status"] == "abgeglichen"
    # Eine Zeile je Rechnung, beide Wareneingaenge genannt (vorher zweimal und im Wert doppelt).
    assert [(r["rechnungsnummer"], r["zugeordneter_lieferschein"]) for r in abgleich["rechnungen"]] == [
        (_nummer(e, rechnung), ", ".join(sorted([_nummer(e, erster), _nummer(e, zweiter)])))]


def test_doppelt_ohne_rest_und_fremder_lieferant_werden_abgewiesen(e):  # noqa: F811
    from app.core.exceptions import ConflictError, ValidationFailedError

    bestellung, _, position = _bestellung(e)
    erster = _wandle(e, bestellung, "goods_receipt", {position: 4})
    zweiter = _wandle(e, bestellung, "goods_receipt", {position: 6})
    rechnung = _wandle(e, erster, "purchase_invoice")
    _sammeln(e, rechnung, zweiter)
    with pytest.raises(ConflictError, match="schon"):
        _sammeln(e, rechnung, zweiter)

    # Eine zweite, frei erfasste Rechnung desselben Lieferanten findet am voll berechneten Eingang nichts mehr.
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest

    frei = _svc(e).create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_invoice", "doc_number": f"ENTWURF-{uuid.uuid4().hex[:6]}", "supplier_id": "L-1",
        "items": []}))
    with pytest.raises(ConflictError, match="Restmenge"):
        _sammeln(e, frei, erster)

    fremd, _, fremd_position = _bestellung(e, "L-2")
    fremder_eingang = _wandle(e, fremd, "goods_receipt", {fremd_position: 5})
    with pytest.raises(ValidationFailedError, match="Partnern"):
        _sammeln(e, rechnung, fremder_eingang)
