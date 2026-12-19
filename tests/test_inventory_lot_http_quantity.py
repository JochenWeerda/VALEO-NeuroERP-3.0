"""HTTP-Vertrag der Chargenrouten mit isolierter Schreibberechtigung und Session."""
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.v1.endpoints import inventory_operations as inventory


@pytest.fixture
def lot_http(monkeypatch):
    db = Mock(spec=Session)
    app = FastAPI()
    app.include_router(inventory.router)
    monkeypatch.setattr("app.core.database.SessionLocal", lambda: db)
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


@pytest.mark.parametrize("operation", ["list", "create", "consume"])
def test_lot_failure_rolls_back_without_disclosing_internal_details(lot_http, operation):
    client, db = lot_http
    failure = RuntimeError("synthetic-private-db-detail")
    if operation == "list":
        db.execute.side_effect = failure
        response = client.get("/lots")
    elif operation == "create":
        db.execute.side_effect = [None, failure]
        response = client.post("/lots", json={
            "article_id": "a", "warehouse_id": "w", "lot_number": "L", "initial_qty": 1,
        })
    else:
        selected = Mock()
        selected.mappings.return_value.first.return_value = {
            "id": "L", "tenant_id": "test-tenant", "status": "AKTIV", "current_qty": 2,
        }
        db.execute.side_effect = [selected, None, failure]
        response = client.post("/lots/L/consume", json={"quantity": 1})
    if operation != "list":
        assert "inventory_lot_movements" in str(db.execute.call_args.args[0])
    assert response.status_code == 503
    assert str(failure) not in response.text
    db.commit.assert_not_called()
    db.rollback.assert_called_once_with()
    db.close.assert_called_once_with()
