"""Abnahme-Server: ``app.main`` auf 127.0.0.1 gegen den Pruefstand, Identitaet ersetzt wie in tests/conftest.py.

Nur fuer die Abnahme auf ``valeo_probe``. Kein Keycloak, kein Dev-Token im System: Die Anmeldung wird in diesem
Prozess ersetzt, der Mandant ist fest (``ABNAHME_MANDANT``, Standard ``abnahme``), die Rollen kommen je Anfrage aus
dem unsignierten Bearer-JWT des Abnahme-Browsers oder fuer curl aus dem Kopf ``X-Abnahme-Rollen`` (Standard ``admin``). Aufruf aus der Wurzel des Arbeitsbaums, der geprueft werden soll.
"""
import base64
import json
import os
import sys

sys.path.insert(0, os.getcwd())

import sqlalchemy as sa  # noqa: E402

_url = sa.engine.make_url(os.environ["DATABASE_URL"])
if _url.database != "valeo_probe" or _url.host not in ("127.0.0.1", "localhost"):
    sys.exit(f"Abnahme-Server laeuft nur gegen valeo_probe auf diesem Rechner, nicht gegen {_url.host}/{_url.database}.")

import uvicorn  # noqa: E402
from fastapi import Request  # noqa: E402

from app.auth.deps import get_current_user  # noqa: E402
from app.core import security  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.dependencies import get_tenant_id as get_tenant_id_kopf  # noqa: E402
from app.core.tenant import get_tenant_id  # noqa: E402
from app.main import app  # noqa: E402

T = os.environ.get("ABNAHME_MANDANT", "abnahme")
PORT = int(os.environ.get("ABNAHME_PORT", "8019"))

# Die Mandanten-Middleware verlangt X-Tenant-ID, faellt aber mit gesetztem API_DEV_TOKEN auf DEFAULT_TENANT_ID
# zurueck - noetig fuer interne Datenabrufe der Masken, die den Kopf nicht weiterreichen.
settings.API_DEV_TOKEN = "abnahme"
settings.DEFAULT_TENANT_ID = T


def _token_rollen(request: Request) -> list[str] | None:
    """Rollen aus dem unsignierten Abnahme-JWT im Bearer-Kopf (wie in Produktion aus dem Token).

    Der Kopf reist mit, wenn der Server Maskendaten an sich selbst delegiert (mask_data_read); ein eigener
    Rollen-Kopf ginge dort verloren, und die Delegation liefe als admin.
    """
    teile = (request.headers.get("Authorization") or "").removeprefix("Bearer ").split(".")
    if len(teile) != 3:
        return None
    try:
        rollen = json.loads(base64.urlsafe_b64decode(teile[1] + "=" * (-len(teile[1]) % 4))).get("roles")
    except ValueError:
        return None
    return [str(r) for r in rollen] if isinstance(rollen, list) and rollen else None


def _rollen(request: Request) -> list[str]:
    kopf = request.headers.get("X-Abnahme-Rollen")
    if kopf:
        return [r.strip() for r in kopf.split(",") if r.strip()]
    return _token_rollen(request) or ["admin"]


def identitaet(request: Request):
    request.state.tenant_id = T
    request.state.tenant_verified = True
    request.state.token_claims = {"sub": "abnahme", "tenant_id": T, "roles": _rollen(request)}
    request.state.authenticated_token = "abnahme"
    return "abnahme"


def nutzer(request: Request):
    identitaet(request)
    return {"sub": "abnahme", "roles": _rollen(request), "raw": request.state.token_claims}


app.dependency_overrides[security.require_bearer_token] = identitaet
app.dependency_overrides[get_current_user] = nutzer
app.dependency_overrides[get_tenant_id] = lambda: T
# Fachwege mit Pflichtkopf X-Tenant-ID (app.core.dependencies): Produktion (main:app) fuellt den fehlenden Kopf aus dem
# Token; app.main nicht, und die Maskendelegation reicht nur Authorization weiter - ohne Override 422.
app.dependency_overrides[get_tenant_id_kopf] = lambda: T



class SynthetischerPsmStamm:
    """Leserouten des PSM-Stamms mit ``synthetisch=true``: Testdaten bleiben als synthetisch gekennzeichnet, die
    Masken zeigen sie trotzdem. Nur in diesem Abnahme-Prozess; das Produkt zeigt weiter nur echte Datenstaende."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] == "http" and scope["method"] == "GET" and "/stammdaten/psm-stamm" in scope["path"]
                and b"synthetisch=" not in scope["query_string"]):
            scope = {**scope, "query_string": b"&".join(filter(None, (scope["query_string"], b"synthetisch=true")))}
        await self.app(scope, receive, send)


if __name__ == "__main__":
    print(f"Abnahme-Server: http://127.0.0.1:{PORT}  Mandant {T}", flush=True)
    uvicorn.run(SynthetischerPsmStamm(app), host="127.0.0.1", port=PORT, workers=1, log_level="warning")
