"""HTTP-Vertrag der Chargenrouten mit isolierter Schreibberechtigung und Session."""
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.v1.endpoints import inventory_operations as inventory


@pytest.fixture
def lot_http():
    db = Mock(spec=Session)
    app = FastAPI()
    app.include_router(inventory.router)
    app.dependency_overrides[inventory.get_db] = lambda: db
    app.dependency_overrides[inventory.get_tenant_id] = lambda: "test-tenant"
    for permission in inventory.SCHREIBEN["LAGER"]:
        app.dependency_overrides[permission.dependency] = lambda: None
    with TestClient(app) as client:
        yield client, db


@pytest.mark.parametrize("quantity", [0.0001, 1.0001, 100_000_000_000])
@pytest.mark.parametrize("path", ["/lots", "/lots/test-lot/consume"])
def test_invalid_lot_quantity_rejected_before_sql(lot_http, quantity, path):
    client, db = lot_http
    body = {"quantity": quantity}
    if path == "/lots":
        body = {"article_id": "a", "warehouse_id": "w", "lot_number": "L", "initial_qty": quantity}
    response = client.post(path, json=body)
    assert response.status_code == 422
    assert "NUMERIC(14,3)" in response.json()["detail"]
    db.execute.assert_not_called()
    db.commit.assert_not_called()
