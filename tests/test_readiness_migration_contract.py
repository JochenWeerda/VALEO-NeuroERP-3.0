"""Readiness uses Alembic's real version table and fails on unmigrated databases.

Runs against the version table of the shared probe (TEST_DATABASE_URL); the empty case deletes
its row inside a savepoint that is rolled back. Until 30.12.2026 this was a hand-made SQLite table.
"""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

import rls_domain_support as support
from app.core import health


@pytest.fixture(scope="module")
def probe():
    with support.probe(("public.alembic_version",)) as conn:
        yield conn


@pytest.mark.parametrize("migrated", [True, False])
def test_readiness_against_alembic_version_table(monkeypatch, probe, migrated):
    head = probe.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
    savepoint = probe.begin_nested()
    try:
        if not migrated:
            probe.execute(sa.text("DELETE FROM alembic_version"))

        @contextmanager
        def connect():
            yield probe

        monkeypatch.setattr(health, "engine", SimpleNamespace(connect=connect))
        ok, message = health._check_postgresql_sync()
        assert ok is migrated
        assert (head if migrated else "No alembic migrations") in message
    finally:
        savepoint.rollback()
