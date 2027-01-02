"""Externe Quellen und fehlende Einrichtung: welcher Status, welche Meldung (Nutzerentscheidung 02.01.2027).

- Durchreich-Routen zu externen Diensten (FAOSTAT) ruft der Runtime-Sweep nicht auf; ihr Verhalten sichern diese Tests
  mit nachgestellter Quelle. Ein Ausfall der Quelle ist 503 - ohne deren Antworttext oder Fehlermeldung.
- "Nicht eingerichtet" (kein TSE-Anbieter) ist ein Zustand des Mandanten: 409. Ein Ausfall des Anbieters bleibt 503.
"""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import yaml
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)
HEADERS = {
    "Authorization": "Bearer dev-token",
    "X-Tenant-Id": "00000000-0000-0000-0000-000000000001",
}
NAEHRSTOFFE = "/api/v1/sustainability/nutrients/crop"
GEHEIM = "interner-server-xyz.fao.local geheim-token-123"


class _Quelle:
    """Ersetzt httpx.AsyncClient in sustainability.py; liefert eine feste Antwort oder wirft."""

    antwort: httpx.Response | Exception

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, params=None):
        if isinstance(self.antwort, Exception):
            raise self.antwort
        return self.antwort


@pytest.fixture
def quelle(monkeypatch):
    from app.api.v1.endpoints import sustainability

    monkeypatch.setattr(sustainability.httpx, "AsyncClient", _Quelle)
    return _Quelle


def test_sweep_ruft_die_faostat_durchreiche_nicht_auf():
    liste = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/runtime_sweep_allowlist.yaml")
                           .read_text(encoding="utf-8"))
    assert NAEHRSTOFFE in liste["skip_paths"]
    assert liste["allowed_503"] == [], "fehlende Faehigkeiten bleiben rot - keine 503-Ausnahmen"


def test_faostat_ausfall_ist_503_ohne_antworttext_der_quelle(quelle):
    quelle.antwort = httpx.Response(521, text=f"Web server is down {GEHEIM}")
    resp = client.get(NAEHRSTOFFE, headers=HEADERS)
    assert resp.status_code == 503, resp.text
    assert resp.json()["detail"] == "FAOSTAT nicht verfuegbar (HTTP 521)"
    assert "geheim" not in resp.text


def test_faostat_nicht_erreichbar_ist_503_ohne_fehlermeldung(quelle):
    quelle.antwort = httpx.ConnectError(f"connect to {GEHEIM} failed")
    resp = client.get(NAEHRSTOFFE, headers=HEADERS)
    assert resp.status_code == 503, resp.text
    assert resp.json()["detail"] == "FAOSTAT nicht erreichbar (ConnectError)"
    assert "geheim" not in resp.text


def test_faostat_antwort_wird_durchgereicht(quelle):
    quelle.antwort = httpx.Response(200, json={"data": [{"Item": "Nitrogen"}]})
    resp = client.get(NAEHRSTOFFE, headers=HEADERS, params={"limit": 5})
    assert resp.status_code == 200, resp.text
    assert resp.json()["result"] == {"data": [{"Item": "Nitrogen"}]}


def test_fiskalisierung_nicht_eingerichtet_409_ausfall_503():
    from app.api.v1.endpoints.pos_fiscalization import _provider_error
    from app.services.fiscalization.providers import FiscalKonfigurationsfehler, FiscalProviderError
    from app.services.fiscalization.service import FiscalNotConfiguredError

    nicht = _provider_error(FiscalNotConfiguredError("Fiskalisierungsprovider ist nicht konfiguriert"))
    assert nicht.status_code == 409
    assert nicht.detail.startswith("Fiskalisierung nicht eingerichtet")
    assert _provider_error(FiscalKonfigurationsfehler("Zugang fehlt")).status_code == 409
    assert _provider_error(FiscalProviderError("TSE antwortet nicht")).status_code == 503


@pytest.mark.parametrize(("fehler", "status"), [
    ("nicht_konfiguriert", 409), ("konfiguration", 409), ("ausfall", 503),
])
def test_kasse_nicht_eingerichtet_409_tse_ausfall_503(fehler, status):
    from app.api.v1.endpoints.pos_verkauf import _fehlerweg
    from app.services.fiscalization.providers import FiscalKonfigurationsfehler, FiscalProviderError
    from app.services.fiscalization.service import FiscalNotConfiguredError

    ausnahme = {
        "nicht_konfiguriert": FiscalNotConfiguredError("Fiskalisierungsprovider ist nicht konfiguriert"),
        "konfiguration": FiscalKonfigurationsfehler("fiskaly-Zugang fehlt"),
        "ausfall": FiscalProviderError("TSE antwortet nicht"),
    }[fehler]

    class Kasse:
        class db:  # noqa: N801 - Attrappe fuer kasse.db.rollback()
            zurueckgerollt = False

            @classmethod
            def rollback(cls):
                cls.zurueckgerollt = True

    with pytest.raises(HTTPException) as gefangen:
        with _fehlerweg(Kasse):
            raise ausnahme
    assert gefangen.value.status_code == status
    assert Kasse.db.zurueckgerollt, "nie ein halb gespeicherter Bon"
