"""Bestellvorschlag: Mandantenpruefung beim Start und Freigabe im Zwischenstand (ohne Datenbank)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.agents import langgraph_server
from app.agents.workflows import bestellvorschlag
from app.core.tenant_context import tenant_scope


def test_start_fuer_fremden_mandanten_wird_abgewiesen(monkeypatch):
    monkeypatch.setattr(bestellvorschlag, "build_bestellvorschlag_workflow", Mock())
    with tenant_scope("mandant-a", "test"):
        with pytest.raises(ValueError, match="mandant-b"):
            asyncio.run(bestellvorschlag.run_bestellvorschlag_workflow("mandant-b", "korr-1"))


def test_start_ohne_request_mandant_laeuft_im_mandanten_des_vorschlags(monkeypatch):
    gesehen = {}

    async def ainvoke(state, config):
        from app.core.tenant_context import current_tenant_or_none

        gesehen["mandant"] = current_tenant_or_none()
        return state

    monkeypatch.setattr(bestellvorschlag, "build_bestellvorschlag_workflow", Mock(return_value=SimpleNamespace(ainvoke=ainvoke)))
    asyncio.run(bestellvorschlag.run_bestellvorschlag_workflow("mandant-b", "korr-2"))
    assert gesehen["mandant"] == "mandant-b"


def test_freigabe_wird_vor_dem_fortsetzen_in_den_stand_geschrieben(monkeypatch):
    graph = SimpleNamespace(
        aget_state=AsyncMock(return_value=SimpleNamespace(values={"tenant_id": "mandant-a", "approved": False})),
        aupdate_state=AsyncMock(),
        ainvoke=AsyncMock(return_value={"order_id": "B-1"}),
    )
    monkeypatch.setattr(langgraph_server, "get_bestellvorschlag_workflow", lambda: graph)

    ergebnis = asyncio.run(langgraph_server.resume_bestellvorschlag("wf-1", True))

    config = {"configurable": {"thread_id": "wf-1"}}
    graph.aupdate_state.assert_awaited_once()
    assert graph.aupdate_state.await_args.args[0] == config
    assert graph.aupdate_state.await_args.args[1]["approved"] is True
    graph.ainvoke.assert_awaited_once_with(None, config)
    assert ergebnis == {"order_id": "B-1"}


def test_fortsetzen_eines_unbekannten_vorgangs_wird_abgewiesen(monkeypatch):
    graph = SimpleNamespace(aget_state=AsyncMock(return_value=SimpleNamespace(values={})))
    monkeypatch.setattr(langgraph_server, "get_bestellvorschlag_workflow", lambda: graph)
    with pytest.raises(ValueError, match="not found"):
        asyncio.run(langgraph_server.resume_bestellvorschlag("wf-x", True))


def test_bestellvorschlag_haelt_im_postgres_zwischenstand():
    from app.agents.workflows.zwischenstand import PostgresZwischenstandSaver

    graph = bestellvorschlag.build_bestellvorschlag_workflow()
    assert isinstance(graph.checkpointer, PostgresZwischenstandSaver)
    assert graph.checkpointer.workflow == "bestellvorschlag"
