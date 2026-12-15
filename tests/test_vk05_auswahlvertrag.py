"""VK-05: exakte, weiterhin nur lesende Lieferscheinauswahl."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints.o2c_chain import InvoiceSelection, router
from app.core import identity_session, security
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ConflictError
from app.services.o2c_chain_service import O2CChainService

pytestmark = pytest.mark.unit


def _row(delivery: str, item: str, *, version: int = 4, currency: str = "EUR") -> dict:
    return {
        "customer_id": "K1", "currency": currency, "delivery_id": delivery,
        "doc_number": delivery, "document_date": datetime(2026, 3, 29, 8, tzinfo=UTC),
        "version": version, "item_id": item, "line_number": 1, "article_number": "A1",
        "description": None, "unit": "kg", "delivered_quantity": Decimal("2.000"),
        "allocated_quantity": Decimal("0.500"), "open_quantity": Decimal("1.500"),
    }


def _service(rows: list[dict]) -> O2CChainService:
    service = O2CChainService(MagicMock(), "T1")
    service._require_invoice_control = MagicMock()  # type: ignore[method-assign]
    service.list_invoice_candidates = MagicMock(return_value=rows)  # type: ignore[method-assign]
    return service


def _selection(*deliveries: tuple[str, int]) -> list[dict]:
    return [{"delivery_id": delivery, "expected_version": version} for delivery, version in deliveries]


def test_exakte_auswahl_liefert_nur_gewaehlte_aktuelle_restmenge():
    service = _service([_row("D1", "P1"), _row("D2", "P2", version=5)])
    result = service.invoice_selection(
        user=object(), customer_id="K1", branch_number=0, start=date(2026, 3, 29), end=date(2026, 3, 29),
        deliveries=_selection(("D2", 5)),
    )
    assert [item["delivery_id"] for item in result["items"]] == ["D2"]
    assert result["quantities_by_unit"] == {"kg": Decimal("1.500")}
    service.db.execute.assert_not_called()
    service.db.commit.assert_not_called()


@pytest.mark.parametrize("deliveries", [[], _selection(("D1", 4), ("D1", 4))])
def test_leere_oder_doppelte_auswahl_stoppt_vor_der_abfrage(deliveries):
    service = _service([_row("D1", "P1")])
    with pytest.raises(ValueError):
        service.invoice_selection(
            user=object(), customer_id="K1", branch_number=0, start=date(2026, 3, 29), end=date(2026, 3, 29),
            deliveries=deliveries,
        )
    service.list_invoice_candidates.assert_not_called()


@pytest.mark.parametrize("rows, deliveries", [
    ([_row("D1", "P1")], _selection(("D2", 4))),
    ([_row("D1", "P1", version=5)], _selection(("D1", 4))),
    ([_row("D1", "P1"), _row("D2", "P2", currency="CHF")], _selection(("D1", 4), ("D2", 4))),
])
def test_fehlende_veraltete_oder_gemischte_auswahl_ist_konflikt(rows, deliveries):
    service = _service(rows)
    with pytest.raises(ConflictError):
        service.invoice_selection(
            user=object(), customer_id="K1", branch_number=0, start=date(2026, 3, 29), end=date(2026, 3, 29),
            deliveries=deliveries,
        )


def test_http_schema_verwirft_doppelte_lieferscheine():
    with pytest.raises(ValueError):
        InvoiceSelection(
            customer_id="K1", branch_number=0, start="2026-03-29", end="2026-03-29",
            deliveries=_selection(("D1", 4), ("D1", 4)),
        )


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    db = MagicMock()
    db.execute.return_value.mappings.return_value = [_row("D1", "P1")]
    app.dependency_overrides[get_db] = lambda: db
    claims = {"tenant_id": "T1", "sub": "u1", "roles": ["SALES_BEARBEITEN"],
              "iss": "test-provider", "aud": "test-client", "exp": 4102444800}
    monkeypatch.setattr(settings, "OIDC_CLIENT_ID", claims["aud"])
    monkeypatch.setattr(security, "_resolve_issuer", lambda: claims["iss"])
    monkeypatch.setattr(security, "_validate_jwt", lambda token: claims)
    monkeypatch.setattr(identity_session, "validate", lambda *args, **kwargs: None)
    with TestClient(app) as client:
        yield client, db


def test_http_vertrag_liefert_nur_die_exakte_aktuelle_auswahl(api):
    client, db = api
    response = client.post("/sales/o2c/invoice-selection", headers={"Authorization": "Bearer test-user"}, json={
        "customer_id": "K1", "branch_number": 0, "start": "2026-03-29", "end": "2026-03-29",
        "deliveries": _selection(("D1", 4)),
    })
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["items"][0]["delivery_id"] == "D1"
    db.commit.assert_not_called()


def test_http_vertrag_meldet_veraltete_auswahl_ohne_rohdaten(api):
    client, _ = api
    response = client.post("/sales/o2c/invoice-selection", headers={"Authorization": "Bearer test-user"}, json={
        "customer_id": "K1", "branch_number": 0, "start": "2026-03-29", "end": "2026-03-29",
        "deliveries": _selection(("D1", 3)),
    })
    assert response.status_code == 409
    assert response.json() == {"detail": "Auswahl ist nicht mehr aktuell"}
    assert "P1" not in response.text
