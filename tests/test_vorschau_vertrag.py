"""Vorschau ohne Wirkung (ADR-088): Schranke vor dem Fachweg, nur lesende Transaktionen, Vertrag ueber alle Masken.

Befund 30.11.2026: 128 von 342 Maskenaktionen mit Fachweg ignorierten ``_mode`` - ``valeo-cli --modus dryRun`` haette
etwa einen Vordruck oder eine Sammelabrechnung geloescht, die Objektmaske ab Gefahrstufe "moderate" ausgefuehrt.
"""
from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi import Body, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.vorschau import CODE, VORSCHAU, installiere_schranke, vorschau_aktiv, vorschaufaehig
from app.services.mask_action_runtime_service import MaskActionResult


def _mini_app(aufrufe: list[str]) -> FastAPI:
    app = FastAPI()
    installiere_schranke(app)

    @app.delete("/vordruck/{vid}", status_code=204)
    def loesche(vid: str) -> None:
        aufrufe.append(f"geloescht {vid}")

    @app.post("/kommando/{eid}/actions/x", response_model=MaskActionResult)
    def kommando(eid: str, body: dict[str, Any] = Body(default_factory=dict)) -> MaskActionResult:
        aufrufe.append(f"kommando {body.get('_mode', 'execute')} {vorschau_aktiv()} {body.get('wert')}")
        return MaskActionResult(actionKey="x", mode=str(body.get("_mode", "execute")), success=True)

    @app.post("/eigen", status_code=200)
    @vorschaufaehig
    def eigen(body: dict[str, Any] = Body(default_factory=dict)) -> dict:
        aufrufe.append(f"eigen {vorschau_aktiv()}")
        return {"ok": True}

    return app


@pytest.mark.unit
@pytest.mark.parametrize("modus", ["dryRun", "validate", "propose", "irgendwas"])
def test_vorschau_erreicht_einen_weg_ohne_vertrag_nicht(modus):
    aufrufe: list[str] = []
    with TestClient(_mini_app(aufrufe)) as client:
        antwort = client.request("DELETE", "/vordruck/v1", json={"_mode": modus})
    assert antwort.status_code == 409 and antwort.json()["code"] == CODE and antwort.json()["mode"] == modus
    assert aufrufe == [], "der Fachweg darf in der Vorschau nicht laufen"


@pytest.mark.unit
def test_ausfuehrung_und_vertragswege_laufen_mit_unveraendertem_rumpf():
    aufrufe: list[str] = []
    with TestClient(_mini_app(aufrufe)) as client:
        assert client.request("DELETE", "/vordruck/v1", json={"_mode": "execute"}).status_code == 204
        assert client.request("DELETE", "/vordruck/v2").status_code == 204
        assert client.post("/kommando/k1/actions/x", json={"_mode": "dryRun", "wert": 7}).json()["success"]
        assert client.post("/kommando/k1/actions/x", json={"wert": 8}).status_code == 200
        assert client.post("/eigen", json={"_mode": "validate"}).status_code == 200
        assert client.post("/eigen", content=b"kein json", headers={"content-type": "text/plain"}).status_code == 422
    assert aufrufe == ["geloescht v1", "geloescht v2", "kommando dryRun dryRun 7", "kommando execute None 8",
                       "eigen validate"]
    assert VORSCHAU.get() is None


@pytest.mark.integration
def test_in_der_vorschau_schreibt_keine_transaktion():
    from app.core.database import SessionLocal

    kennung = f"vorschau-{uuid.uuid4().hex[:8]}"
    eintrag = text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)")
    marke = VORSCHAU.set("dryRun")
    try:
        with SessionLocal() as db:
            assert db.execute(text("SELECT 1")).scalar() == 1, "Lesen geht"
            with pytest.raises(Exception, match="read-only transaction"):
                db.execute(eintrag, {"id": kennung})
            db.rollback()
            # Auch nach einem Savepoint-Rollback und in einer neuen Transaktion bleibt es beim Lesen.
            with pytest.raises(Exception, match="read-only transaction"):
                with db.begin_nested():
                    db.execute(eintrag, {"id": kennung})
            db.rollback()
            with pytest.raises(Exception, match="read-only transaction"):
                db.execute(eintrag, {"id": kennung})
            db.rollback()
    finally:
        VORSCHAU.reset(marke)
    with SessionLocal() as db:
        try:
            assert db.execute(text("SELECT count(*) FROM domain_shared.tenants WHERE id = :id"),
                              {"id": kennung}).scalar() == 0
            db.execute(eintrag, {"id": kennung})  # ausserhalb der Vorschau wird wieder geschrieben
            db.flush()
        finally:
            db.rollback()


@pytest.mark.unit
def test_zeilensperren_entfallen_nur_in_lesenden_abfragen():
    from app.core.vorschau import ohne_zeilensperre as ohne

    assert ohne("SELECT a FROM t WHERE id = :i FOR UPDATE") == "SELECT a FROM t WHERE id = :i"
    assert ohne("select * from t for update skip locked limit 1") == "select * from t limit 1"
    assert ohne("SELECT 1 FROM t FOR NO KEY UPDATE OF t, u NOWAIT") == "SELECT 1 FROM t"
    assert ohne("WITH x AS (SELECT 1 FROM t FOR SHARE) SELECT * FROM x") == "WITH x AS (SELECT 1 FROM t) SELECT * FROM x"
    assert ohne("SELECT 'for update' FROM forum") == "SELECT 'for update' FROM forum"
    assert ohne("UPDATE t SET a = 1") == "UPDATE t SET a = 1"


@pytest.mark.integration
def test_eine_pruefung_mit_zeilensperre_laeuft_in_der_vorschau():
    """PostgreSQL verbietet FOR UPDATE in einer Nur-Lese-Transaktion; die Pruefung vieler Wege sperrt ihre Zeile."""
    from app.core.database import SessionLocal

    marke = VORSCHAU.set("dryRun")
    try:
        with SessionLocal() as db:
            assert db.execute(text("SELECT count(*) FROM (SELECT id FROM domain_shared.tenants LIMIT 1 FOR UPDATE) s")
                              ).scalar() is not None
            db.rollback()
    finally:
        VORSCHAU.reset(marke)


#: Wege mit eigener Vorschau, deren Vorschauzweig geprueft nichts schreibt und nichts nach aussen ruft (ADR-088).
GEPRUEFT_VORSCHAUFAEHIG = {
    "activities.create_activity_action", "activities.update_activity_action", "activities.delete_activity_action",
    "crm_360.create_activity_action",
    "crm_360.anrufen_action",  # Vorschau nur preview_activity (tests/test_kunden_anruf.py)
    "feeding_feed_analyses.release_action", "feeding_feed_analyses.reject_action",
    "feeding_feed_analyses.validate_action",
}


@pytest.mark.unit
def test_vorschaufaehig_ist_nur_was_geprueft_ist():
    """Die Markierung oeffnet die Schranke; jede neue gehoert in diese Liste - nach Pruefung des Vorschauzweigs."""
    from app.main import app

    markiert = {f"{r.endpoint.__module__.rsplit('.', 1)[-1]}.{r.endpoint.__name__}" for r in app.routes
                if getattr(getattr(r, "endpoint", None), "__valeo_vorschaufaehig__", False)}
    assert markiert == GEPRUEFT_VORSCHAUFAEHIG


def _maskenaktionen() -> list[tuple[str, str, str, str]]:
    from app.core.screen_action_catalog import SCREEN_DEFINITION_BUILDERS
    from app.core.screen_definitions import get_screen_definition
    from app.core.stamm_object_page_parent import ensure_stamm_screen_registry
    from valeo_cli.support import iter_actions, row_command

    ensure_stamm_screen_registry()
    gesehen: set[tuple[str, str]] = set()
    aktionen = []
    for screen_id in sorted(SCREEN_DEFINITION_BUILDERS):
        for aktion in iter_actions(get_screen_definition(screen_id)):
            pfad = aktion.get("commandEndpoint")
            if (not pfad or aktion.get("stubReason") or aktion.get("inputFlow") or aktion.get("localEffect")
                    or aktion.get("commandBinding") or aktion.get("responseAdapter") or row_command(aktion)):
                continue  # Adapter, Ressourcen- und Zeilenbefehle lassen eine Vorschau gar nicht erst zu
            schluessel = ((aktion.get("method") or "POST").upper(), pfad.replace("{screen_id}", screen_id))
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            aktionen.append((screen_id, aktion["key"], *schluessel))
    return aktionen


@pytest.mark.integration
def test_jede_maskenaktion_ist_in_der_vorschau_ohne_wirkung():
    """Gegen den Pruefstand: Jede Vorschau wird abgelehnt oder laeuft nur lesend - kein Weg schreibt dabei."""
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    from app.auth.deps_oidc import get_current_user as oidc_nutzer
    from app.main import app
    from testgrenze import ALLE_FACHROLLEN, ersetze_bearer, ersetze_mandant, ersetze_nutzer

    aktionen = _maskenaktionen()
    assert len(aktionen) > 200, "der Vertrag prueft alle Maskenaktionen, nicht eine Auswahl"
    vorher = dict(app.dependency_overrides)
    mandant = "vorschau-vertrag"
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, *ALLE_FACHROLLEN)
    ersetze_bearer(app, *ALLE_FACHROLLEN)
    app.dependency_overrides[oidc_nutzer] = lambda: {"sub": "5f0c2a9e", "roles": list(ALLE_FACHROLLEN),
                                                     "scopes": ["admin:all"]}
    befunde, abgelehnt, geprueft = [], 0, 0
    # Die Maskenlaufzeit meldet einen Datenbankfehler nur als "nicht gespeichert"; der Text der Antwort verraet ihn
    # nicht (so blieb "FOR UPDATE" in der Pruefung verborgen). Darum am Engine mithoeren: 25006 = read-only.
    nur_lesen_verletzt: list[str] = []

    def mithoeren(kontext):
        if getattr(kontext.original_exception, "pgcode", None) == "25006":
            nur_lesen_verletzt.append(str(kontext.statement)[:120])

    event.listen(Engine, "handle_error", mithoeren)  # alle Engines, auch die mandantenuebergreifende
    # Ohne Mandant, Anmeldung oder Rechte endete eine Anfrage vor dem Fachweg - das bewiese nichts (Erstfassung).
    vorbei = []
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            for screen_id, key, methode, pfad in aktionen:
                url = pfad.replace("{entity_id}", "vorschau-vertrag-0")
                url = url[len("/api/v1"):] if url.startswith("/api/v1") else url
                antwort = client.request(methode, f"/api/v1{url}", json={"_mode": "dryRun"},
                                         headers={"X-Tenant-ID": mandant})
                if antwort.status_code in (400, 401, 403) and "tenant" in antwort.text.lower()                         or antwort.status_code in (401, 403):
                    vorbei.append(f"{screen_id}:{key} {methode} {pfad} -> {antwort.status_code}")
                    continue
                if antwort.status_code == 409 and antwort.headers.get("content-type", "").startswith("application/json") \
                        and antwort.json().get("code") == CODE:
                    abgelehnt += 1
                    continue
                geprueft += 1
                inhalt = antwort.text
                if antwort.status_code >= 500 or "read-only transaction" in inhalt or nur_lesen_verletzt:
                    befunde.append(f"{screen_id}:{key} {methode} {pfad} -> {antwort.status_code} {inhalt[:160]} "
                                   f"{nur_lesen_verletzt}")
                nur_lesen_verletzt.clear()
    finally:
        event.remove(Engine, "handle_error", mithoeren)
        app.dependency_overrides.clear()
        app.dependency_overrides.update(vorher)
    assert not befunde, "Vorschau versuchte zu schreiben oder brach ab:\n" + "\n".join(befunde)
    assert abgelehnt and geprueft, (abgelehnt, geprueft)
