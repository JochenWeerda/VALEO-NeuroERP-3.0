"""The live delegated runtime must persist one unit or confirm no success.

The database cases run on the shared probe (TEST_DATABASE_URL) as valeo_app under RLS and are
rolled back. Until 30.12.2026 they ran on in-memory SQLite with hand-made audit/outbox tables:
no required columns, no row-level security, and no aborted transaction after a failed statement.
"""
import asyncio
from uuid import uuid4
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import rls_domain_support as support
from app.core.tenant_context import tenant_scope
from app.services import mask_action_runtime_service as runtime
from rls_domain_support import A


def run(db, **options):
    execute = options.pop("execute_fn", lambda *_: {"summary": "saved"})
    async def delegate(session, payload, entity, tenant):
        return execute(session, payload, entity, tenant)["summary"]
    return asyncio.run(runtime.run_delegated_mask_action(
        db, action_key="save", entity_type="test", entity_id=options.pop("entity_id", "record"), tenant_id=options.pop("tenant_id", "tenant"),
        body=options.pop("body", {}), check_fn=options.pop("check_fn", AsyncMock(return_value=[])),
        delegate_fn=delegate, outbox_event_type="test.saved", **options))


@pytest.mark.parametrize("mode", ["dryrun", "EXECUTE", "", None, [], {}])
def test_invalid_mode_never_calls_executor_or_database(mode):
    db, execute = Mock(), Mock()
    result = run(db, body={"_mode": mode}, execute_fn=execute)
    assert not result.success
    assert result.validationErrors[0]["field"] == "_mode"
    execute.assert_not_called()
    assert not db.mock_calls


@pytest.mark.parametrize("failure", ["mutation", "audit", "outbox", "commit"])
def test_every_transaction_failure_returns_no_success_ids(failure, caplog):
    db = Mock()
    execute = Mock(return_value={"summary": "saved"})
    error = SQLAlchemyError("relation secret_table does not exist; applicant_email=private@example.test")
    if failure == "mutation":
        execute.side_effect = error
    elif failure == "audit":
        db.execute.side_effect = error
    elif failure == "outbox":
        db.execute.side_effect = [None, error]
    else:
        db.commit.side_effect = error
    result = run(db, execute_fn=execute)
    assert not result.success
    assert result.auditEntryId is None
    assert result.outboxEventId is None
    assert result.affectedIds is None
    assert "secret_table" not in result.error
    assert "private@example.test" not in result.error
    assert "secret_table" not in caplog.text
    assert "private@example.test" not in caplog.text
    assert db.rollback.call_count == 2
    if failure != "commit":
        db.commit.assert_not_called()


@pytest.mark.parametrize("mode", ["validate", "dryRun", "propose"])
def test_preview_modes_do_not_write(mode):
    db, execute = Mock(), Mock()
    result = run(db, body={"_mode": mode}, execute_fn=execute)
    assert result.success
    execute.assert_not_called()
    db.execute.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


@pytest.mark.parametrize("mode", ["validate", "dryRun", "propose", "execute"])
def test_every_mode_obeys_the_real_business_blocker(mode):
    db, execute = Mock(), Mock()
    errors = [{"field": "status", "message": "Endgueltiger Stand", "severity": "blocking"}]
    check = AsyncMock(return_value=errors)
    result = run(db, body={"_mode": mode, "status": "closed"}, check_fn=check, execute_fn=execute)
    assert not result.success
    assert result.validationErrors == errors
    assert result.proposedChanges is None
    check.assert_awaited_once_with(db, {"status": "closed"}, "record", "tenant")
    execute.assert_not_called()
    db.execute.assert_not_called()
    db.commit.assert_not_called()


def test_expected_business_detail_is_preserved():
    result = run(Mock(), check_fn=AsyncMock(side_effect=HTTPException(409, "Vier-Augen-Prinzip verletzt")))
    assert not result.success
    assert result.error == "Vier-Augen-Prinzip verletzt"


def test_retired_second_runtime_cannot_be_reused():
    for symbol in ("run_mask_action", "ExecuteFn", "_default_propose"):
        assert not hasattr(runtime, symbol), symbol


AUDIT, OUTBOX = "domain_crm.crm_action_audit_log", "public.outbox_events"


@pytest.fixture(scope="module")
def probe():
    with support.probe((AUDIT, OUTBOX)) as conn:
        support.ensure_tenants(conn, A)
        # Eine eigene Fachtabelle nur fuer diese Sitzung; keine DDL an echten Tabellen.
        conn.execute(text("CREATE TEMP TABLE records (id text PRIMARY KEY, value text NOT NULL)"))
        conn.execute(text("GRANT SELECT, INSERT, UPDATE ON pg_temp.records TO valeo_app"))
        support.as_app(conn)
        yield conn


@pytest.fixture
def db(probe):
    """Session joined to the probe transaction; its commit only releases a savepoint."""
    entity = f"record-{uuid4().hex[:8]}"
    savepoint = probe.begin_nested()
    probe.execute(text("INSERT INTO records VALUES (:id, 'before')"), {"id": entity})
    session = Session(bind=probe, join_transaction_mode="create_savepoint")
    try:
        with tenant_scope(A, "test"):
            yield session, entity
    finally:
        session.close()
        if savepoint.is_active:
            savepoint.rollback()


def run_real(db, execute_fn):
    session, entity = db
    return run(session, execute_fn=execute_fn, entity_id=entity, tenant_id=A)


def value(session, entity):
    return session.execute(text("SELECT value FROM records WHERE id = :id"), {"id": entity}).scalar_one()


def audits(session, entity):
    return session.execute(text(f"SELECT count(*) FROM {AUDIT} WHERE entity_id = :e"), {"e": entity}).scalar_one()


def events(session, entity):
    return session.execute(text(f"SELECT count(*) FROM {OUTBOX} WHERE aggregate_id = :e"), {"e": entity}).scalar_one()


def mutate(session, payload, entity, tenant):
    session.execute(text("UPDATE records SET value='after' WHERE id=:id"), {"id": entity})
    return {"summary": "saved"}


@pytest.mark.parametrize("missing", ["audit", "outbox"])
def test_failed_persistence_statement_leaves_everything_unchanged(db, monkeypatch, missing):
    """Ein echter Postgres-Fehler bricht die Transaktion ab; nichts darf danach als Erfolg gelten."""
    session, entity = db

    def missing_table(target):
        def write(db, **kwargs):
            db.execute(text(f"INSERT INTO {target}_fehlt (id) VALUES ('x')"))
        return write

    name = "_write_audit" if missing == "audit" else "_write_outbox"
    monkeypatch.setattr(runtime, name, missing_table(name))
    result = run_real(db, mutate)
    assert not result.success
    assert "_fehlt" not in result.error
    assert value(session, entity) == "before"
    assert audits(session, entity) == 0
    assert events(session, entity) == 0


def test_actual_mutation_failure_rolls_back_audit_and_outbox(db):
    session, entity = db

    def failing_mutation(delegate, payload, record, tenant):
        mutate(delegate, payload, record, tenant)
        raise HTTPException(409, "Fachweg lehnt ab")

    result = run_real(db, failing_mutation)
    assert not result.success
    assert result.error == "Fachweg lehnt ab"
    assert value(session, entity) == "before"
    assert audits(session, entity) == 0
    assert events(session, entity) == 0


@pytest.mark.parametrize("inner_commit", [False, True])
def test_actual_commit_persists_mutation_and_returned_audit_and_event_ids(db, inner_commit):
    session, entity = db

    def successful_mutation(delegate, *args):
        result = mutate(delegate, *args)
        if inner_commit:
            delegate.commit()
        return result

    result = run_real(db, successful_mutation)
    assert result.success
    assert value(session, entity) == "after"
    audit = session.execute(text(f"SELECT id, tenant_id FROM {AUDIT} WHERE entity_id = :e"), {"e": entity}).one()
    event = session.execute(text(f"SELECT id, tenant_id FROM {OUTBOX} WHERE aggregate_id = :e"), {"e": entity}).one()
    assert audit.id == result.auditEntryId
    assert event.id == result.outboxEventId
    assert audit.tenant_id == event.tenant_id == A
    assert result.affectedIds == [entity]


def test_delegate_commit_cannot_escape_outer_rollback_when_later_rejected(db):
    session, entity = db

    def commit_then_reject(delegate, payload, record, tenant):
        mutate(delegate, payload, record, tenant)
        delegate.commit()
        raise HTTPException(409, "Fachweg nach innerem Commit abgelehnt")

    result = run_real(db, commit_then_reject)
    assert not result.success
    assert value(session, entity) == "before"
    assert audits(session, entity) == 0
    assert events(session, entity) == 0


@pytest.mark.parametrize("status", [500, 503])
def test_wrapped_storage_errors_do_not_leak_through_http_exception(status, caplog):
    error = HTTPException(status, "SQL: secret_table; applicant_email=private@example.test")
    result = run(Mock(), execute_fn=Mock(side_effect=error))
    assert not result.success
    assert "secret_table" not in result.error
    assert "private@example.test" not in result.error
    assert "secret_table" not in caplog.text
    assert "private@example.test" not in caplog.text
