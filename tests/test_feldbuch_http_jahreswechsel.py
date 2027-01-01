"""Exercise the actual FastAPI parameter binding across Berlin midnight."""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import agrar_feldbuch as fb
from app.auth.deps import get_current_user
from app.core import business_time

pytestmark = pytest.mark.unit


def _db() -> MagicMock:
    db = MagicMock()
    query = db.query.return_value
    for name in ("filter", "options", "order_by", "offset", "limit", "join", "outerjoin", "group_by"):
        getattr(query, name).return_value = query
    query.all.return_value = []
    query.count.return_value = 0
    query.first.return_value = None
    query.with_entities.return_value.one.return_value = (0, 0, 0, 0)
    return db


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/feldbuch/duengebilanz"),
    ("GET", "/feldbuch/duengemittelmengen"),
    ("GET", "/feldbuch/cross-compliance"),
    ("POST", "/compliance/qs-export"),
    ("POST", "/compliance/lea-export"),
])
def test_feldbuch_year_per_request(monkeypatch, method, path):
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    app = FastAPI()
    app.include_router(fb.router)
    app.dependency_overrides[fb.get_db] = _db
    app.dependency_overrides[fb.get_tenant_id] = lambda: "test-tenant"

    with TestClient(app) as client:
        if method == "POST":
            app.dependency_overrides[get_current_user] = lambda: {"roles": ["AGRAR_LESEN"]}
            assert client.post(path).status_code == 403
        app.dependency_overrides[get_current_user] = lambda: {"roles": ["AGRAR_BEARBEITEN"]}
        for hour, expected in [(22, 2026), (23, 2027)]:
            instant = datetime(2026, 12, 31, hour, tzinfo=timezone.utc)
            local = instant.astimezone(business_time.business_timezone())
            monkeypatch.setattr(business_time, "business_now", lambda now=local: now)
            for params, year in [({}, expected), ({"jahr": 2024}, 2024)]:
                response = client.request(method, path, params=params)
                assert response.status_code == 200
                assert response.json()["jahr"] == year
        assert client.request(method, path, params={"jahr": "abc"}).status_code == 422
