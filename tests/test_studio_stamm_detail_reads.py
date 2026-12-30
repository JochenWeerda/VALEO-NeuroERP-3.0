"""Signed HTTP reads with actual SQL and two tenants on the shared probe database.

JWT validation is real RSA/JWKS. Shared-session enforcement is isolated here;
its Redis contracts remain separate. Business data lives in the probe (TEST_DATABASE_URL),
read as valeo_app under RLS and rolled back. Until 30.12.2026 it was hand-made SQLite tables.
"""
import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.routing import Match

from app.api.v1.endpoints import artikel_mengeneinheiten as units, individuelle_artikelnummern as numbers
from app.core import security
from app.core.config import settings
from app.core.database import get_db
from app.core.tenant_context import tenant_scope
import rls_domain_support as support
from rls_domain_support import A, B

ISSUER = "https://studio-stamm.invalid/realm"
EINHEITEN, NUMMERN = "domain_shared.artikel_mengeneinheiten", "domain_shared.individuelle_artikelnummern"


@pytest.fixture(scope="module")
def daten():
    with support.probe((EINHEITEN, NUMMERN)) as conn:
        support.ensure_tenants(conn, A, B)
        for tenant, active, key in [(A, True, "own"), (B, True, "foreign"), (A, False, "inactive")]:
            conn.execute(text(f"INSERT INTO {EINHEITEN} (id, tenant_id, einheit_kuerzel, bezeichnung, dezimalstellen, aktiv) "
                              "VALUES (:key, :tenant, :key, :tenant, 3, :active)"), dict(key=key, tenant=tenant, active=active))
            conn.execute(text(f"INSERT INTO {NUMMERN} (id, tenant_id, artikel_nr, partner_nr, partner_typ, indiv_artikel_nr, aktiv) "
                              "VALUES (:key, :tenant, 'SYNTH-ARTICLE', :partner, 'kunden', :key, :active)"),
                         dict(key=key, tenant=tenant, active=active, partner=f"SYNTH-PARTNER-{key}"))
        support.as_app(conn)
        yield conn


@pytest.fixture
def probe(monkeypatch, daten):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    jwk.update(kid="studio-stamm", alg="RS256", use="sig")
    monkeypatch.setattr(settings, "OIDC_ISSUER_URL", ISSUER)
    monkeypatch.setattr(settings, "OIDC_CLIENT_ID", "valeo-api")
    monkeypatch.setattr(settings, "OIDC_JWKS_URL", ISSUER + "/certs")
    monkeypatch.setattr(security, "_get_jwks", lambda *a, **k: [jwk])
    monkeypatch.setattr("app.core.identity_session.validate", lambda *a, **k: None)
    app = FastAPI()
    app.include_router(units.router, prefix="/api/v1")
    app.include_router(numbers.router, prefix="/api/v1")
    savepoint = daten.begin_nested()

    async def session():
        # wie die zentrale Mandantenbindung: der Mandant aus dem geprueften Token
        with tenant_scope(A, "test"), Session(bind=daten, join_transaction_mode="create_savepoint") as db:
            yield db
    app.dependency_overrides[get_db] = session
    claims = {"iss": ISSUER, "aud": "valeo-api", "sub": "synthetic-studio-user", "tenant_id": A, "exp": int(time.time()) + 300, "iat": int(time.time()), "sid": "synthetic-studio-session"}
    token = jwt.encode(claims, private, algorithm="RS256", headers={"kid": "studio-stamm"})
    with TestClient(app) as client:
        yield client, {"Authorization": "Bearer " + token}, app
    if savepoint.is_active:
        savepoint.rollback()


@pytest.mark.parametrize("path,identity", [
    ("/api/v1/artikel/mengeneinheiten/stamm/", "einheit_kuerzel"),
    ("/api/v1/artikel/individuelle-nummern/", "id"),
])
def test_signed_detail_returns_one_own_record(probe, path, identity):
    client, headers, _ = probe
    response = client.get(path + "own", headers=headers)
    assert response.status_code == 200, response.text
    record = response.json()
    assert isinstance(record, dict) and record[identity] == "own"
    assert "tenant_id" not in record


@pytest.mark.parametrize("key", ["foreign", "inactive", "missing"])
@pytest.mark.parametrize("path", ["/api/v1/artikel/mengeneinheiten/stamm/", "/api/v1/artikel/individuelle-nummern/"])
def test_foreign_missing_and_inactive_are_indistinguishable(probe, path, key):
    client, headers, _ = probe
    assert client.get(path + key, headers=headers).status_code == 404


@pytest.mark.parametrize("path", ["/api/v1/artikel/mengeneinheiten/stamm/own", "/api/v1/artikel/individuelle-nummern/own"])
def test_missing_token_and_forged_selector_cannot_read(probe, path):
    client, headers, _ = probe
    assert client.get(path).status_code == 401
    assert client.get(path, headers={**headers, "X-Tenant-ID": B}).status_code == 403
    assert client.get(path, headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_static_lookup_and_conversion_routes_keep_precedence(probe):
    _, _, app = probe
    for path, name in [("/api/v1/artikel/mengeneinheiten/stamm/umrechnen", "umrechnen"), ("/api/v1/artikel/individuelle-nummern/lookup", "lookup_interne_nummer")]:
        matches = [route for route in app.routes if route.matches({"type": "http", "path": path, "method": "GET"})[0] == Match.FULL]
        assert matches[0].endpoint.__name__ == name
