"""auth_shared (Dienste unter services/*) schliesst ohne Konfiguration ab.

Bis 31.12.2026 schaltete ein fehlendes ``AUTH_DEV_MODE`` die Token-Pruefung aus, und
ohne ``OIDC_JWKS_URI`` las der Validator jedes Token ohne Signaturpruefung - ein selbst
gebautes Token mit fremdem Mandanten ging durch. Keine Compose-Datei setzte die Variable.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import jwt
import pytest
import yaml
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "packages" / "auth-shared" / "src"
sys.path.insert(0, str(SRC))
from auth_shared.config import AuthConfig  # noqa: E402
from auth_shared.jwt_validator import JWTValidator  # noqa: E402
from auth_shared.middleware import AuthMiddleware  # noqa: E402

# Dienste, deren main.py die AuthMiddleware aus auth_shared einbindet.
DIENSTE = ("ai", "crm", "finance", "inventory", "workflow")


def _fremdes_token() -> str:
    return jwt.encode({"sub": "x", "tenant_id": "fremd", "exp": 4102444800}, "geraten-aber-lang-genug-fuer-hs256-0123", algorithm="HS256")


@pytest.mark.unit
def test_dev_mode_ist_ohne_variable_aus():
    env = {k: v for k, v in os.environ.items() if k != "AUTH_DEV_MODE"}
    env["PYTHONPATH"] = str(SRC)
    out = subprocess.run(
        [sys.executable, "-c", "from auth_shared.config import AuthConfig; print(AuthConfig().DEV_MODE)"],
        env=env, capture_output=True, text=True, check=True,
    )
    assert out.stdout.strip() == "False"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_ohne_jwks_wird_kein_token_angenommen():
    validator = JWTValidator(AuthConfig(DEV_MODE=False, OIDC_JWKS_URI="", OIDC_ISSUER="", OIDC_AUDIENCE=""))
    assert await validator.validate(_fremdes_token()) is None


@pytest.mark.unit
def test_middleware_weist_ungepruefte_anfragen_ab():
    async def daten(request):
        return PlainTextResponse("daten")

    app = Starlette(routes=[Route("/api/v1/daten", daten), Route("/health", daten)])
    app.add_middleware(AuthMiddleware, config=AuthConfig(DEV_MODE=False, OIDC_JWKS_URI=""))
    client = TestClient(app)
    assert client.get("/api/v1/daten").status_code == 401
    assert client.get("/api/v1/daten", headers={"Authorization": f"Bearer {_fremdes_token()}"}).status_code == 401
    assert client.get("/health").status_code == 200


def _dienst_container(datei: Path):
    """(Name, Umgebung) je Container, der aus services/<auth_shared-Dienst>/ gebaut wird."""
    text = datei.read_text(encoding="utf-8")
    daten = yaml.safe_load(text) or {}
    for name, dienst in (daten.get("services") or {}).items():
        build = dienst.get("build") or {}
        ort = build if isinstance(build, str) else f"{build.get('context', '')}/{build.get('dockerfile', '')}"
        ort = ort.replace("\\", "/")
        if not any(f"services/{d}/Dockerfile" in ort or ort.rstrip("/").endswith(f"services/{d}/Dockerfile")
                   or f"./services/{d}/" in ort for d in DIENSTE):
            continue
        env = dienst.get("environment") or {}
        if isinstance(env, list):
            env = dict(e.split("=", 1) if "=" in e else (e, "") for e in env)
        yield name, {k: str(v) for k, v in env.items()}


def _compose_dateien():
    for datei in sorted(ROOT.glob("docker-compose*.yml")):
        try:
            yaml.safe_load(datei.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue  # Compose-eigene Tags (!reset, !override) - Ueberlagerungen ohne Dienstbau
        yield datei


@pytest.mark.unit
def test_jeder_dienstcontainer_setzt_auth_dev_mode_ausdruecklich():
    fehlend = [f"{d.name}:{n}" for d in _compose_dateien() for n, env in _dienst_container(d)
               if "AUTH_DEV_MODE" not in env]
    gefunden = [n for d in _compose_dateien() for n, _ in _dienst_container(d)]
    assert "inventory-service" in gefunden, gefunden
    assert fehlend == []


@pytest.mark.unit
def test_produktion_prueft_tokens_mit_schluessel():
    datei = ROOT / "docker-compose.production.yml"
    container = dict(_dienst_container(datei))
    assert container, "kein Dienstcontainer in docker-compose.production.yml"
    for name, env in container.items():
        assert env.get("AUTH_DEV_MODE") == "false", name
        assert env.get("OIDC_JWKS_URI", "").startswith("http"), name
        assert env.get("OIDC_ISSUER"), name


@pytest.mark.unit
def test_containermuster_erkennt_nur_dienstbauten(tmp_path, monkeypatch):
    datei = tmp_path / "docker-compose.x.yml"
    datei.write_text(yaml.safe_dump({"services": {
        "a": {"build": {"context": ".", "dockerfile": "services/inventory/Dockerfile"}, "environment": ["X=1"]},
        "b": {"build": {"context": "./services/finance", "dockerfile": "Dockerfile"}},
        "c": {"build": {"context": "./services/crm-core"}},
        "d": {"image": "postgres:15"},
    }}), encoding="utf-8")
    assert [n for n, _ in _dienst_container(datei)] == ["a", "b"]
