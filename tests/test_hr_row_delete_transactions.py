"""HR-Zeilen loeschen: Revision, Wiederholung, Audit, Outbox und Fehlerwege in einer echten Transaktion.

Laeuft auf dem frischen Pruefstand (TEST_DATABASE_URL) als valeo_app unter RLS und wird
zurueckgerollt. Bis 30.12.2026 lief der Test auf SQLite: die Revision (sha256 ueber to_jsonb
der Zeile), FOR UPDATE, SET LOCAL TIME ZONE und der Advisory-Lock wurden dort per Regex
ersetzt, die Tabellen hatten keine Pflichtspalten, Fremdschluessel oder Zeilenschutz.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Session

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from app.services import hr_row_delete_commands as service
from rls_domain_support import A, B

TABELLEN = {
    "onboarding": "domain_hr.onboarding_runs",
    "qualification": "domain_hr.qualification_profiles",
    "assignment": "domain_hr.training_assignments",
}
NEBEN = (
    "domain_hr.onboarding_checklists",
    "domain_hr.training_courses",
    "public.mcp_tool_executions",
    "domain_crm.crm_action_audit_log",
    "public.outbox_events",
)
REVISION = "SELECT encode(sha256(convert_to(to_jsonb(r)::text, 'UTF8')), 'hex') FROM {table} r WHERE id = :id"


@pytest.fixture(autouse=True)
def verified_identity(monkeypatch):
    monkeypatch.setattr(service, "current_identity", lambda: SimpleNamespace(
        subject="person-1", tenant_id=A, roles={"PERSONAL_BEARBEITEN"}, claims={"identity_type": "human"}))


@pytest.fixture(scope="module")
def probe():
    with support.probe((*TABELLEN.values(), *NEBEN)) as conn:
        support.ensure_tenants(conn, A, B)
        rows = {kind: {t: str(support.seed_row(conn, table, t, id=f"hrdel-{t}-{uuid4().hex[:8]}")["id"])
                       for t in (A, B)}
                for kind, table in TABELLEN.items()}
        support.as_app(conn)
        yield conn, rows


@pytest.fixture
def db(probe):
    conn, rows = probe
    savepoint = conn.begin_nested()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        with tenant_scope(A, "test"):
            yield session, conn, rows
    finally:
        session.close()
        if savepoint.is_active:
            savepoint.rollback()


def revision(conn, kind: str, entity: str) -> str:
    conn.execute(sa.text("SET LOCAL TIME ZONE 'UTC'"))
    return conn.execute(sa.text(REVISION.format(table=TABELLEN[kind])), {"id": entity}).scalar_one()


def cmd(conn, kind: str, entity: str, key: str = "key-1", version: str | None = None):
    return service.HrDeleteCommand(kind=kind, entity_id=entity, idempotency_key=key,
                                   expected_revision=version or revision(conn, kind, entity))


def sichtbar(conn, kind: str, entity: str) -> int:
    return conn.execute(sa.text(f"SELECT count(*) FROM {TABELLEN[kind]} WHERE id = :id"), {"id": entity}).scalar_one()


def nebenwirkungen(conn, entity: str) -> tuple[int, int, int]:
    audit = conn.execute(sa.text("SELECT count(*) FROM domain_crm.crm_action_audit_log WHERE entity_id = :e"),
                         {"e": entity}).scalar_one()
    outbox = conn.execute(sa.text("SELECT count(*) FROM outbox_events WHERE aggregate_id = :e"),
                          {"e": entity}).scalar_one()
    replay = conn.execute(sa.text("SELECT count(*) FROM public.mcp_tool_executions WHERE result->>'entity_id' = :e"),
                          {"e": entity}).scalar_one()
    return audit, outbox, replay


@pytest.mark.parametrize("kind", sorted(TABELLEN))
def test_loeschen_wiederholen_und_schluessel_mit_anderem_inhalt(db, kind):
    session, conn, rows = db
    own, foreign = rows[kind][A], rows[kind][B]
    first = cmd(conn, kind, own)
    result = service.delete_hr_row(session, first, tenant=A)
    session.commit()
    assert sichtbar(conn, kind, own) == 0
    assert support.as_owner(conn, f"SELECT tenant_id FROM {TABELLEN[kind]} WHERE id = :id", {"id": foreign}) == [(B,)]
    assert nebenwirkungen(conn, own) == (1, 1, 1)
    # Wiederholung mit demselben Schluessel liefert das gespeicherte Ergebnis, ohne neue Nebenwirkung.
    replay = service.delete_hr_row(session, first, tenant=A)
    assert replay == {**result, "replayed": True}
    assert nebenwirkungen(conn, own) == (1, 1, 1)
    # Derselbe Schluessel mit anderem Inhalt ist ein Konflikt.
    with pytest.raises(HTTPException) as conflict:
        service.delete_hr_row(session, cmd(conn, kind, own, version="0" * 64), tenant=A)
    assert conflict.value.status_code == 409


@pytest.mark.parametrize("kind", sorted(TABELLEN))
def test_fremde_zeile_ist_nicht_zu_finden(db, kind):
    session, conn, rows = db
    foreign = rows[kind][B]
    assert sichtbar(conn, kind, foreign) == 0  # RLS: valeo_app sieht die Zeile des anderen Mandanten nicht
    with pytest.raises(HTTPException) as missing:
        service.delete_hr_row(session, cmd(conn, kind, foreign, key="fremd", version="a" * 64), tenant=A)
    assert missing.value.status_code == 404
    session.rollback()
    assert support.as_owner(conn, f"SELECT count(*) FROM {TABELLEN[kind]} WHERE id = :id", {"id": foreign}) == [(1,)]


@pytest.mark.parametrize("kind", sorted(TABELLEN))
def test_geaenderte_zeile_verlangt_neu_laden(db, kind):
    session, conn, rows = db
    own = rows[kind][A]
    stale = revision(conn, kind, own)
    conn.execute(sa.text(f"UPDATE {TABELLEN[kind]} SET updated_at = updated_at + interval '1 second' WHERE id = :id"),
                 {"id": own})
    assert revision(conn, kind, own) != stale  # die echte Revision haengt am Zeileninhalt
    with pytest.raises(HTTPException) as changed:
        service.delete_hr_row(session, cmd(conn, kind, own, key="alt", version=stale), tenant=A)
    assert changed.value.status_code == 409
    session.rollback()
    assert sichtbar(conn, kind, own) == 1


@pytest.mark.parametrize("failure", ["audit", "outbox", "replay"])
def test_fehler_rollt_loeschung_und_alle_nebenwirkungen_zurueck(db, failure):
    session, conn, rows = db
    own = rows["qualification"][A]
    name = {"audit": "_write_audit", "outbox": "_write_outbox", "replay": "store_execution"}[failure]
    original = getattr(service, name)

    def fail(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("synthetic failure")

    with patch.object(service, name, side_effect=fail):
        with pytest.raises(RuntimeError):
            service.delete_hr_row(session, cmd(conn, "qualification", own), tenant=A)
        session.rollback()
    assert sichtbar(conn, "qualification", own) == 1
    assert nebenwirkungen(conn, own) == (0, 0, 0)
