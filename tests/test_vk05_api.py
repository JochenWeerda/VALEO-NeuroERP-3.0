"""VK-05: HTTP-Vertrag am echten Router, ohne Prüfstand und ohne echte Identitäten."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints.o2c_chain import router
from app.core import identity_session, security
from app.core.config import settings
from app.core.database import get_db

pytestmark = pytest.mark.unit
PREVIEW = "/sales/o2c/invoice-preview"
PDF = "/sales/o2c/invoice-control.pdf"
FILTER = {"customer_id": "K1", "branch_number": 0, "start": "2026-03-29", "end": "2026-03-29"}
AUTH = {"Authorization": "Bearer test-user"}


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    db = Mock()
    db.execute.return_value.mappings.return_value = [{
        "customer_id": "K1", "currency": "EUR", "delivery_id": "LS1", "doc_number": "L1",
        "document_date": datetime(2026, 3, 29, 8, tzinfo=UTC), "version": 4,
        "item_id": "P1", "line_number": 1, "article_number": "A1", "description": None, "unit": "kg",
        "delivered_quantity": Decimal("1.234"), "allocated_quantity": Decimal("0.001"),
        "open_quantity": Decimal("1.233"), "unit_price": "intern",
    }]
    app.dependency_overrides[get_db] = lambda: db
    claims = {"tenant_id": "T1", "sub": "u1", "roles": ["SALES_BEARBEITEN"],
              "iss": "test-provider", "aud": "test-client", "exp": 4102444800}
    monkeypatch.setattr(settings, "OIDC_CLIENT_ID", claims["aud"])
    monkeypatch.setattr(security, "_resolve_issuer", lambda: claims["iss"])
    monkeypatch.setattr(security, "_validate_jwt", lambda token: claims)
    monkeypatch.setattr(identity_session, "validate", lambda *args, **kwargs: None)
    with TestClient(app) as client:
        yield client, db, claims
    db.commit.assert_not_called()
    db.flush.assert_not_called()


@pytest.mark.parametrize("path", [PREVIEW, PDF])
def test_control_reads_once_from_authenticated_tenant(api, path):
    client, db, _ = api
    response = client.post(path, headers=AUTH, json=FILTER)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    db.execute.assert_called_once()
    statement, params = db.execute.call_args.args
    assert str(statement).strip().startswith("SELECT")
    assert (params["tenant"], params["customer"], params["branch"]) == ("T1", "K1", "0")
    if path == PREVIEW:
        group, = response.json()
        item, = group["items"]
        assert group["quantities_by_unit"] == {"kg": "1.233"}
        assert (item["version"], item["open_quantity"]) == (4, "1.233")
        assert "unit_price" not in item
    else:
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF-")
        assert "K1" not in response.headers["content-disposition"]


@pytest.mark.parametrize("path", [PREVIEW, PDF])
def test_denied_before_selection(api, path):
    client, db, claims = api
    assert client.post(path, json=FILTER).status_code == 401
    assert client.post(path, headers=AUTH | {"X-Tenant-ID": "T2"}, json=FILTER).status_code == 403
    assert client.post(path + "?tenant_id=T2", headers=AUTH, json=FILTER).status_code == 403
    claims["roles"] = ["SALES_LESEN"]
    assert client.post(path, headers=AUTH, json=FILTER).status_code == 403
    db.execute.assert_not_called()


@pytest.mark.parametrize("path", [PREVIEW, PDF])
@pytest.mark.parametrize("change", [
    {"tenant_id": "T2"}, {"roles": ["ADMIN"]}, {"customer_id": "  "}, {"branch_number": True},
    {"branch_number": 20}, {"start": 0}, {"start": "2026-03-30"}, {"end": "9999-12-31"},
])
def test_filter_rejected_without_query(api, path, change):
    client, db, _ = api
    assert client.post(path, headers=AUTH, json=FILTER | change).status_code == 422
    db.execute.assert_not_called()


@pytest.mark.parametrize("path", [PREVIEW, PDF])
def test_inconsistent_rows_do_not_leak_details(api, path):
    client, db, _ = api
    db.execute.return_value.mappings.return_value[0]["customer_id"] = "anderer-kunde"
    response = client.post(path, headers=AUTH, json=FILTER)
    assert response.status_code == 422
    assert "anderer-kunde" not in response.text
