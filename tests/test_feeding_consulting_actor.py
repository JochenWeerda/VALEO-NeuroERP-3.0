"""Identity must be checked before either consulting service can query data."""

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints.feeding_consulting import _report_service, _service


@pytest.mark.parametrize("factory", [_service, _report_service])
@pytest.mark.parametrize("roles", [["FUTTERMITTEL_LESEN"], ["admin"]])
@pytest.mark.parametrize("subject", [None, "", " ", "unknown", "UNKNOWN", " a", "a ", "a\x00b", 1, True, []])
def test_no_shared_actor(factory, roles, subject):
    user = {"roles": roles}
    if subject is not None:
        user["sub"] = subject
    with pytest.raises(HTTPException) as exc:
        factory(object(), "tenant", user)
    assert exc.value.status_code == 403


@pytest.mark.parametrize("factory", [_service, _report_service])
def test_preserve_exact_subject(factory):
    service = factory(object(), "tenant", {"roles": ["FUTTERMITTEL_BEARBEITEN"], "sub": "AbC-42"})
    assert service.actor == "AbC-42"


@pytest.mark.parametrize("suffix", ["", "/case", "/case/measures", "/case/report-drafts"])
def test_missing_subject_rejected_by_router(suffix):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import feeding_consulting as api

    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[api.get_current_user] = lambda: {"roles": ["FUTTERMITTEL_ADMIN"]}
    app.dependency_overrides[api.get_db] = lambda: object()
    app.dependency_overrides[api.get_tenant_id] = lambda: "tenant"
    with TestClient(app) as client:
        response = client.get("/feeding/consulting-cases" + suffix)
    assert response.status_code == 403
    assert response.json()["detail"] == "Eindeutige Benutzerkennung erforderlich."
