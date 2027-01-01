"""Calendar defaults must survive a Berlin year boundary without a restart."""
from datetime import datetime, timezone

from fastapi import FastAPI, Query
from fastapi.testclient import TestClient

from app.core import business_time


def test_default_year_is_resolved_for_each_request(monkeypatch):
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    app = FastAPI()

    @app.get("/report")
    def report(year: int = Query(default_factory=business_time.business_calendar_year)):
        return year

    with TestClient(app) as client:
        schema = app.openapi()["paths"]["/report"]["get"]["parameters"][0]
        assert not schema["required"]
        assert "default" not in schema["schema"]
        for hour, expected in [(22, 2026), (23, 2027)]:
            instant = datetime(2026, 12, 31, hour, tzinfo=timezone.utc)
            local = instant.astimezone(business_time.business_timezone())
            monkeypatch.setattr(business_time, "business_now", lambda now=local: now)
            assert client.get("/report").json() == expected
            assert client.get("/report?year=2024").json() == 2024
        assert client.get("/report?year=invalid").status_code == 422


def test_published_calendar_queries_have_no_frozen_year():
    import json
    from pathlib import Path

    spec = Path(__file__).resolve().parents[1] / "docs/schnittstellen/openapi.json"
    paths = json.loads(spec.read_text(encoding="utf-8"))["paths"]
    for route in (
        "agrar/compliance/lea-export",
        "agrar/compliance/qs-export",
        "agrar/feldbuch/cross-compliance",
        "agrar/feldbuch/duengebilanz",
        "agrar/feldbuch/duengemittelmengen",
        "finance/fixed-assets/{asset_id}/depreciation",
    ):
        operations = paths["/api/v1/" + route].values()
        params = [p for op in operations for p in op.get("parameters", [])
                  if p["name"] in ("jahr", "year")]
        assert len(params) == 1, route
        assert not params[0]["required"], route
        assert params[0]["schema"]["type"] == "integer", route
        assert "default" not in params[0]["schema"], route
