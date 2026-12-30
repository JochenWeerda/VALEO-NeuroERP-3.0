"""The aggregate action forwards explicit quantities to the same DocFlow command."""
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ValidationFailedError
from app.services import docflow_belegaktionen as actions


@pytest.fixture
def service(monkeypatch):
    svc = MagicMock()
    svc.fetch_header.return_value = {"doc_type": "sales_order", "version": 7, "doc_number": "SYNTH-1"}
    svc.convert.return_value = {"target_doc_id": "synthetic-delivery"}
    monkeypatch.setattr(actions, "DocflowService", lambda db, tenant_id, actor: svc)
    return svc


def run(values):
    return actions.fuehre_aus(object(), "tenant-a", "sales_order", "doc-1", "umwandeln:sales_delivery",
                            {"sub": "synthetic-actor"}, values)


def test_explizite_teilmenge_wird_nicht_durch_gesamten_rest_ersetzt(service):
    assert "synthetic-delivery" in run({"quantities_by_source_item_id": {"line-1": 4}})
    doc_id, request = service.convert.call_args.args
    assert doc_id == "doc-1"
    assert request.quantities_by_source_item_id == {"line-1": 4}
    assert request.expected_version == 7
    assert request.target_doc_type == "sales_delivery"
    service.fetch_items.assert_not_called()
    service.umgewandelte_mengen.assert_not_called()


@pytest.mark.parametrize("value", [{}, [], {"line-1": True}, {"line-1": False}, {"line-1": -1}, {"line-1": float("nan")}])
def test_ungueltige_explizite_mengen_fuehren_nicht_zum_kommando(service, value):
    with pytest.raises(ValidationFailedError):
        run({"quantities_by_source_item_id": value})
    service.convert.assert_not_called()


def test_dialogfixture_entspricht_dem_echten_studio_builder():
    import json
    from pathlib import Path
    from app.core.screen_definitions_beleg import build_beleg_screen_definition
    fixture = Path(__file__).resolve().parents[1] / "packages/frontend-web/src/__tests__/fixtures/docflow-sales-order-conversion.json"
    actual = next(a for a in build_beleg_screen_definition("sales_order")["actions"] if a["key"] == "umwandeln:sales_delivery")
    assert json.loads(fixture.read_text(encoding="utf-8")) == actual


@pytest.mark.parametrize("value", [True, False, 0, 1, "2.5"])
def test_positionsmengen_in_einzel_und_sammelbeleg(value):
    from pydantic import ValidationError
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowQuelleUebernehmen

    for model, extra in ((DocflowConvertRequest, {"target_doc_type": "sales_delivery"}),
                         (DocflowQuelleUebernehmen, {"quelle": "SYNTH-1"})):
        payload = dict(extra, idempotency_key="synthetic-key", quantities_by_source_item_id={"a": 3, "b": value})
        if isinstance(value, bool):
            with pytest.raises(ValidationError) as error:
                model.model_validate(payload)
            assert error.value.errors()[0]["loc"] == ("quantities_by_source_item_id", "b")
        else:
            assert model.model_validate(payload).quantities_by_source_item_id == {"a": 3, "b": float(value)}


def test_sammelbeleg_leere_auswahl_ist_keine_wiederholung_der_volluebernahme():
    from pydantic import ValidationError
    from app.api.v1.schemas.docflow_schemas import DocflowQuelleUebernehmen

    payload = {"quelle": "LS-SYNTH", "idempotency_key": "synthetic-replay"}
    assert DocflowQuelleUebernehmen(**payload).quantities_by_source_item_id is None
    assert DocflowQuelleUebernehmen(**payload, quantities_by_source_item_id=None).quantities_by_source_item_id is None
    with pytest.raises(ValidationError) as error:
        DocflowQuelleUebernehmen(**payload, quantities_by_source_item_id={})
    assert error.value.errors()[0]["loc"] == ("quantities_by_source_item_id",)


def test_decimal_belegmengen_reject_booleans():
    from pydantic import ValidationError
    from app.api.v1.schemas.docflow_schemas import DocflowKorrekturzeile, DocflowQualitaetsabrechnung

    with pytest.raises(ValidationError):
        DocflowKorrekturzeile.model_validate({"item_id": "synthetic-item", "quantity": True})
    with pytest.raises(ValidationError):
        DocflowQualitaetsabrechnung.model_validate({
            "item_id": "synthetic-item",
            "abrechnungsmenge": True,
            "regelversion": "v1",
            "nachweis_hash": "12345678",
            "grund": "synthetic",
            "idempotency_key": "synthetic-key",
        })
