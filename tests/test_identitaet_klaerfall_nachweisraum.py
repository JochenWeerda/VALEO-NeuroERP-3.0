"""Klaerfall-Inbox und Nachweisraum: der Bearbeiter kommt aus dem geprueften Token, nie aus dem Rumpf (02.12.2026).

Vorher setzten ``resolvedBy`` bzw. ``bediener`` im Rumpf den Audit-Urheber (Rueckfall "KIM"); die Klaerfall-Seite
schickte zudem ``kunden_nr`` statt ``kundenNr`` und scheiterte mit 422.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth.deps import get_current_user
from app.main import app

_HEADERS = {"Authorization": "Bearer dev-token", "X-Tenant-ID": "00000000-0000-0000-0000-000000000001"}
_USER = {"sub": "pruefer-aus-token", "roles": ["admin"], "tenant_id": "00000000-0000-0000-0000-000000000001"}


@pytest.fixture()
def client():
    app.dependency_overrides[get_current_user] = lambda: _USER
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.pop(get_current_user, None)


class _Aufzeichnung:
    def __init__(self) -> None:
        self.aufrufe: list[tuple] = []


@pytest.fixture()
def aufzeichnung(monkeypatch: pytest.MonkeyPatch) -> _Aufzeichnung:
    import app.api.v1.endpoints.crm_capture_inbox as inbox
    import app.api.v1.endpoints.docflow_artifact as artifact
    import app.api.v1.endpoints.docflow_followup as followup
    import app.api.v1.endpoints.docflow_gobd as gobd

    rec = _Aufzeichnung()

    class _Inbox:
        def __init__(self, *_a): pass
        def assign(self, inbox_id, kunden_nr, resolved_by=None):
            rec.aufrufe.append(("assign", inbox_id, kunden_nr, resolved_by))
            return {"ok": True}
        def dismiss(self, inbox_id, resolved_by=None):
            rec.aufrufe.append(("dismiss", inbox_id, resolved_by))
            return {"ok": True}

    class _Artifact:
        def __init__(self, *_a): pass
        def set_freigabe(self, artifact_id, ziel, bediener):
            rec.aufrufe.append(("freigabe", artifact_id, ziel, bediener))
            return {"id": artifact_id}

    class _Followup:
        def __init__(self, *_a): pass
        def complete_followup(self, followup_id, bediener):
            rec.aufrufe.append(("complete", followup_id, bediener))
            return {"id": followup_id, "status": "erledigt"}

    class _Gobd:
        def __init__(self, *_a): pass
        def export_package(self, doc, bediener):
            rec.aufrufe.append(("gobd", doc, bediener))
            return {"found": True}

    monkeypatch.setattr(inbox, "CrmCaptureInboxService", _Inbox)
    monkeypatch.setattr(artifact, "DocflowArtifactService", _Artifact)
    monkeypatch.setattr(followup, "DocflowFollowupService", _Followup)
    monkeypatch.setattr(gobd, "DocflowGobdService", _Gobd)
    return rec


@pytest.mark.unit
def test_klaerfall_zuordnen_nimmt_den_bearbeiter_aus_dem_token(client, aufzeichnung):
    r = client.post("/api/v1/crm/kim/capture-inbox/INB-1/assign",
                    json={"kundenNr": "K-7", "resolvedBy": "fremd"}, headers=_HEADERS)
    assert r.status_code == 200, r.text
    assert aufzeichnung.aufrufe == [("assign", "INB-1", "K-7", "pruefer-aus-token")]


@pytest.mark.unit
def test_klaerfall_verwerfen_ohne_rumpf(client, aufzeichnung):
    r = client.post("/api/v1/crm/kim/capture-inbox/INB-1/dismiss", json={"resolvedBy": "fremd"}, headers=_HEADERS)
    assert r.status_code == 200, r.text
    assert aufzeichnung.aufrufe == [("dismiss", "INB-1", "pruefer-aus-token")]


@pytest.mark.unit
@pytest.mark.parametrize(("aktion", "ziel"), [("freigeben", "freigegeben"), ("archivieren", "archiviert")])
def test_artefakt_aktion_setzt_den_zielstatus_aus_der_aktion(client, aufzeichnung, aktion, ziel):
    r = client.post(f"/api/v1/docflow/evidence/artifacts/A-1/actions/{aktion}",
                    json={"zielStatus": "geloescht", "bediener": "fremd"}, headers=_HEADERS)
    assert r.status_code == 200, r.text
    assert aufzeichnung.aufrufe == [("freigabe", "A-1", ziel, "pruefer-aus-token")]


@pytest.mark.unit
def test_unbekannte_artefakt_aktion_wird_abgelehnt(client, aufzeichnung):
    r = client.post("/api/v1/docflow/evidence/artifacts/A-1/actions/loeschen", json={}, headers=_HEADERS)
    assert r.status_code == 422
    assert aufzeichnung.aufrufe == []


@pytest.mark.unit
def test_freigabe_und_wiedervorlage_und_gobd_ignorieren_bediener_im_rumpf(client, aufzeichnung):
    assert client.post("/api/v1/docflow/evidence/artifacts/A-1/freigabe",
                       json={"zielStatus": "freigegeben", "bediener": "fremd"}, headers=_HEADERS).status_code == 200
    assert client.post("/api/v1/docflow/evidence/followups/F-1/complete",
                       json={"bediener": "fremd"}, headers=_HEADERS).status_code == 200
    assert client.post("/api/v1/docflow/evidence/gobd-export",
                       json={"doc": "RE-1", "bediener": "fremd"}, headers=_HEADERS).status_code == 200
    assert [a[-1] for a in aufzeichnung.aufrufe] == ["pruefer-aus-token"] * 3
