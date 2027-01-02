"""A consent write must not acknowledge failed persistence or leak SQL details."""
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError, TimeoutError as SQLTimeoutError

from app.services import consent_engine

from app.api.v1.endpoints import neuro_consent
from app.auth.deps import get_current_user

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("action", "status"), [("grant", "granted"), ("revoke", "revoked")])
@pytest.mark.parametrize("failure", [None, "write", "audit", "commit", "rollback"])
def test_consent_receipt_requires_commit(action, status, failure, caplog):
    db = Mock()
    error = RuntimeError("synthetic-private-sql-value")
    if failure == "write":
        db.execute.side_effect = error
    elif failure == "audit":
        db.execute.side_effect = [Mock(), error]
    elif failure in ("commit", "rollback"):
        db.commit.side_effect = error
        if failure == "rollback":
            db.rollback.side_effect = error

    app = FastAPI()
    app.include_router(neuro_consent.router)
    app.dependency_overrides[neuro_consent.get_db] = lambda: db
    app.dependency_overrides[neuro_consent.get_tenant_id] = lambda: "tenant-a"
    app.dependency_overrides[get_current_user] = lambda: {"roles": ["AGRAR_BEARBEITEN"]}
    payload = {"entity_id": "customer-a", "consent_type": "marketing_email"}
    if action == "grant":
        payload["purpose"] = "test"
    with TestClient(app) as client:
        response = client.post(f"/neuro/consent/{action}", json=payload)

    assert db.execute.call_args_list[0].args[1]["tid"] == "tenant-a"
    if failure != "write":
        assert "domain_shared.audit_logs" in str(db.execute.call_args_list[1].args[0])
    if failure is None:
        db.commit.assert_called_once_with()
        db.rollback.assert_not_called()
        assert response.status_code == 200
        assert response.json()["status"] == status
    else:
        db.rollback.assert_called_once_with()
        assert db.commit.call_count == int(failure in ("commit", "rollback"))
        assert response.status_code == 503
        assert "status" not in response.json()
        assert "consent_id" not in response.json()
        assert str(error) not in response.text
        assert str(error) not in caplog.text
        phase = "commit" if failure == "rollback" else failure
        assert f"Consent {action} failed phase={phase} category=other" in caplog.messages
        assert (f"Consent {action} rollback failed" in caplog.messages) == (failure == "rollback")


@pytest.mark.parametrize(("error", "category"), [
    (IntegrityError("private-query", {"id": "private-value"}, Exception("private-origin")), "integrity"),
    (OperationalError("private-query", {}, Exception("private-origin")), "operational"),
    (SQLTimeoutError("private-timeout"), "timeout"),
    (TimeoutError("private-timeout"), "timeout"),
])
def test_consent_error_logs_only_fixed_categories(error, category, caplog):
    db = Mock()
    db.execute.side_effect = error
    with pytest.raises(consent_engine.HTTPException) as raised:
        consent_engine.grant_consent("private-id", "private-type", "private-purpose", "private-tenant", db)
    assert raised.value.status_code == 503
    assert f"Consent grant failed phase=write category={category}" in caplog.messages
    assert "private" not in caplog.text
    db.rollback.assert_called_once_with()
