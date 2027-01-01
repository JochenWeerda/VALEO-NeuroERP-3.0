"""Calendar boundaries at the real FastAPI routes, with isolated data sources."""
from datetime import datetime, timezone
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import agrar_feldbuch as fields
from app.api.v1.endpoints import mask_frontend_bridges as assets
from app.auth.deps import get_current_user
from app.core import business_time

pytestmark = pytest.mark.unit


def test_calendar_binds_both_dates_across_new_year():
    db = MagicMock()
    query = db.query.return_value
    query.filter.return_value.order_by.return_value.all.return_value = []
    app = FastAPI()
    app.include_router(fields.router)
    app.dependency_overrides[fields.get_db] = lambda: db
    app.dependency_overrides[fields.get_tenant_id] = lambda: "farm-a"
    dates = {"von": "2026-12-31", "bis": "2027-01-02"}
    with TestClient(app) as client:
        response = client.get("/feldbuch/calendar", params=dates)
    assert response.status_code == 200
    assert response.json()["by_date"] == {}
    tenant, start, end = query.filter.call_args.args
    assert tenant.right.value == "farm-a"
    assert start.right.value == datetime(2026, 12, 31)
    assert end.right.value == datetime(2027, 1, 2)


def test_depreciation_uses_request_year_and_scopes_asset(monkeypatch):
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    rows = Mock(return_value=[{"acquisition_cost": 1200, "useful_life_years": 4}])
    monkeypatch.setattr(assets, "_safe_rows", rows)
    app = FastAPI()
    app.include_router(assets.router)
    app.dependency_overrides[assets.get_db] = lambda: MagicMock()
    app.dependency_overrides[assets.get_tenant_id] = lambda: "farm-a"
    app.dependency_overrides[get_current_user] = lambda: {"roles": ["FINANCE_LESEN"]}
    path = "/finance/fixed-assets/traktor/depreciation"
    with TestClient(app) as client:
        for hour, year in [(22, 2026), (23, 2027)]:
            instant = datetime(2026, 12, 31, hour, tzinfo=timezone.utc)
            local = instant.astimezone(business_time.business_timezone())
            monkeypatch.setattr(business_time, "business_now", lambda now=local: now)
            response = client.get(path)
            assert response.status_code == 200
            assert response.json()["year"] == year
            assert response.json()["jahres_afa"] == 300
            assert rows.call_args.args[2] == {"id": "traktor", "t": "farm-a"}
        assert client.get(path, params={"year": 2024}).json()["year"] == 2024
        assert client.get(path, params={"year": "abc"}).status_code == 422
        rows.return_value = []
        assert client.get(path).status_code == 404
