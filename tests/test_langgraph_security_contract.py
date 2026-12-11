"""Herstellerfix-Vertraege ohne externen Dienst oder Datenbank.

Die SQLite-Vertraege (SqliteStore/SqliteSaver) sind entfallen: langgraph-checkpoint-sqlite ist nicht mehr
Abhaengigkeit, die Zwischenstaende liegen in PostgreSQL (tests/test_agent_workflow_zwischenstand.py)."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langgraph.graph import END, StateGraph
from langgraph_sdk._async.stream import AsyncThreadStream, _AgentModule
from langgraph_sdk._sync.stream import SyncThreadStream, _SyncAgentModule


def test_sdk_sync_paths_encode_identifiers():
    http = SimpleNamespace(get=Mock(return_value={}))
    owner = SimpleNamespace(_closed=False, _headers={}, assistant_id='agent/blue?view=1', thread_id='thread/blue?view=1', _http=http)
    _SyncAgentModule(owner).get_tree()
    SyncThreadStream._fetch_state(owner)
    assert [call.args[0] for call in http.get.call_args_list] == [
        '/assistants/agent%2Fblue%3Fview%3D1/graph', '/threads/thread%2Fblue%3Fview%3D1/state']


def test_sdk_async_paths_encode_identifiers():
    http = SimpleNamespace(get=AsyncMock(return_value={}))
    owner = SimpleNamespace(_closed=False, _headers={}, assistant_id='agent/blue?view=1', thread_id='thread/blue?view=1', _http=http)
    async def exercise():
        await _AgentModule(owner).get_tree()
        await AsyncThreadStream._fetch_state(owner)
    asyncio.run(exercise())
    assert [call.args[0] for call in http.get.call_args_list] == [
        '/assistants/agent%2Fblue%3Fview%3D1/graph', '/threads/thread%2Fblue%3Fview%3D1/state']


def test_graph_compiles_with_postgres_zwischenstand_without_database_io():
    """Der Produktivspeicher (statt SqliteSaver) laesst sich ohne Datenbankzugriff einbinden."""
    from app.agents.workflows.zwischenstand import PostgresZwischenstandSaver

    saver = PostgresZwischenstandSaver('test', session_factory=Mock(side_effect=AssertionError('kein I/O')))
    graph = StateGraph(dict)
    graph.add_node('example', lambda state: state)
    graph.set_entry_point('example')
    graph.add_edge('example', END)
    assert graph.compile(checkpointer=saver).checkpointer is saver
