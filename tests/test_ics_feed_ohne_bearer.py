"""Der ICS-Feed ist ohne Bearer-Token erreichbar, alles andere am Kalender nicht (01.01.2027).

Kalender-Apps abonnieren eine URL und senden keinen Bearer-Token. Der Pfad stand nur in
``settings.API_AUTH_EXEMPT_PATHS`` (liest allein die Mandantenpruefung), nicht in den oeffentlichen Pfaden der
Bearer-Pflicht in ``main.py``: das Abo antwortete in der App immer 401. Der Weg prueft den Abo-Token selbst.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import planung_kalender
from app.core.tenant_binding import install_tenant_bindings
from app.core.tenant_context import current_tenant_or_none
from app.services.calendar_projection_service import CalendarProjectionService
from main import BearerAuthMiddleware

ICS = "/api/v1/planung/kalender/ics"


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(planung_kalender.router, prefix="/api/v1")
    install_tenant_bindings(app, public_paths=BearerAuthMiddleware.PUBLIC_PATHS)
    app.add_middleware(BearerAuthMiddleware)
    gebunden: list[str | None] = []
    monkeypatch.setattr(planung_kalender, "mandant_fuer_ics_token",
                        lambda token: "tenant-ics" if token == "a" * 43 else None)

    def ics(self, tenant_id, von, bis):
        gebunden.append(current_tenant_or_none())
        return "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"

    monkeypatch.setattr(CalendarProjectionService, "ics_content", ics)
    app.dependency_overrides[planung_kalender.get_db] = lambda: None
    return TestClient(app), gebunden


@pytest.mark.unit
def test_feed_ohne_bearer_mit_gueltigem_abo_token(client):
    c, gebunden = client
    antwort = c.get(ICS, params={"token": "a" * 43})
    assert antwort.status_code == 200, antwort.text
    assert antwort.text.startswith("BEGIN:VCALENDAR")
    assert gebunden == ["tenant-ics"]


@pytest.mark.unit
def test_feed_mit_unbekanntem_abo_token_ist_404(client):
    c, gebunden = client
    assert c.get(ICS, params={"token": "b" * 43}).status_code == 404
    assert gebunden == []


@pytest.mark.unit
def test_token_ausstellen_bleibt_hinter_der_anmeldung(client):
    c, _ = client
    assert c.get("/api/v1/planung/kalender/ics-token").status_code == 401
    assert c.get("/api/v1/planung/kalender").status_code == 401


@pytest.mark.unit
def test_nur_der_feed_ist_oeffentlich():
    kalender = {p for p in BearerAuthMiddleware.PUBLIC_PATHS if "kalender" in p}
    assert kalender == {ICS}


@pytest.mark.unit
def test_feed_durch_alle_anmeldeschichten_der_produktionsapp(monkeypatch):
    """Die Anwendung, die uvicorn startet (``main:app``), mit Middleware *und* der globalen Bearer-Abhaengigkeit des
    Sammelrouters. #673 befreite nur die Middleware; ``require_bearer_token`` fuehrt eine eigene Liste
    (``_is_path_exempt``) und antwortete im laufenden Backend weiter 401 - die Tests oben sahen den Router allein."""
    from main import app as produktion

    monkeypatch.setattr(planung_kalender, "mandant_fuer_ics_token", lambda token: None)
    c = TestClient(produktion)
    assert c.get(ICS, params={"token": "c" * 43}).status_code == 404  # eigene Tokenpruefung, nicht 401
    assert c.get("/api/v1/planung/kalender/ics-token").status_code == 401
    assert c.get("/api/v1/planung/kalender").status_code == 401
