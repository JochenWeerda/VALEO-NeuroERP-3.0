"""Zwischenstaende der LangGraph-Workflows in PostgreSQL (statt SQLite-Dateien).

Auf dem frischen Pruefstand, als ``valeo_app`` unter RLS:
- ein vor der Freigabe angehaltener Graph uebersteht einen neuen Speicher (= Neustart/anderer Worker),
  die Freigabe wird in den Stand geschrieben und der Graph laeuft bis zum Ende;
- ein anderer Mandant sieht den Vorgang nicht, ohne Mandant verweigert der Speicher.
"""

from __future__ import annotations

import asyncio
import operator
import uuid
from typing import Annotated, TypedDict

import pytest
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents.workflows.zwischenstand import TABELLE, PostgresZwischenstandSaver
from app.core.tenant_context import TenantContextMissing, tenant_scope
from rls_domain_support import A, B, as_app, probe

pytestmark = pytest.mark.integration


class Zustand(TypedDict, total=False):
    schritte: Annotated[list[str], operator.add]
    freigegeben: bool
    auftrag: str | None


def _graph(saver):
    g = StateGraph(Zustand)
    g.add_node("vorschlag", lambda s: {"schritte": ["vorschlag"]})
    g.add_node("freigabe", lambda s: {"schritte": ["freigabe"]})
    g.add_node("auftrag", lambda s: {"schritte": ["auftrag"], "auftrag": "B-1"})
    g.set_entry_point("vorschlag")
    g.add_edge("vorschlag", "freigabe")
    g.add_conditional_edges("freigabe", lambda s: "auftrag" if s.get("freigegeben") else END, {"auftrag": "auftrag", END: END})
    g.add_edge("auftrag", END)
    return g.compile(checkpointer=saver, interrupt_before=["freigabe"])


def _saver(conn):
    return PostgresZwischenstandSaver(
        "test", session_factory=lambda: Session(bind=conn, join_transaction_mode="create_savepoint")
    )


def test_angehaltener_vorgang_uebersteht_neustart_und_laeuft_nach_freigabe_zu_ende():
    with probe((TABELLE,)) as conn:
        as_app(conn)
        config = {"configurable": {"thread_id": f"bv-{uuid.uuid4()}"}}

        async def ablauf():
            with tenant_scope(A, "test"):
                await _graph(_saver(conn)).ainvoke({"schritte": [], "freigegeben": False}, config)
                # neuer Speicher ohne Prozessgedaechtnis
                graph = _graph(_saver(conn))
                stand = await graph.aget_state(config)
                assert stand.values["schritte"] == ["vorschlag"]
                assert stand.next == ("freigabe",)
                await graph.aupdate_state(config, {"freigegeben": True})
                return await _graph(_saver(conn)).ainvoke(None, config)

        ergebnis = asyncio.run(ablauf())
        assert ergebnis["schritte"] == ["vorschlag", "freigabe", "auftrag"]
        assert ergebnis["auftrag"] == "B-1"


def test_fremder_mandant_sieht_den_vorgang_nicht_und_ohne_mandant_wird_verweigert():
    with probe((TABELLE,)) as conn:
        as_app(conn)
        config = {"configurable": {"thread_id": f"bv-{uuid.uuid4()}"}}

        async def ablauf():
            with tenant_scope(A, "test"):
                await _graph(_saver(conn)).ainvoke({"schritte": [], "freigegeben": False}, config)
            with tenant_scope(B, "test"):
                fremd = await _graph(_saver(conn)).aget_state(config)
            return fremd

        fremd = asyncio.run(ablauf())
        assert fremd.values == {}
        assert fremd.next == ()

        saver = _saver(conn)
        with pytest.raises(TenantContextMissing):
            saver.get_tuple(config)


def test_verlauf_und_loeschen_eines_vorgangs():
    with probe((TABELLE,)) as conn:
        as_app(conn)
        config = {"configurable": {"thread_id": f"bv-{uuid.uuid4()}"}}

        async def ablauf():
            with tenant_scope(A, "test"):
                graph = _graph(_saver(conn))
                await graph.ainvoke({"schritte": [], "freigegeben": False}, config)
                verlauf = [eintrag async for eintrag in graph.aget_state_history(config)]
                letzter = verlauf[0].config
                historie = _saver(conn).get_delta_channel_history(config=letzter, channels=["schritte"])
                assert "schritte" in historie
                await _saver(conn).adelete_thread(config["configurable"]["thread_id"])
                nachher = await _graph(_saver(conn)).aget_state(config)
                return verlauf, nachher

        verlauf, nachher = asyncio.run(ablauf())
        assert len(verlauf) >= 2
        assert verlauf[0].values["schritte"] == ["vorschlag"]
        assert nachher.values == {}


def test_auflisten_ohne_vorgang_wird_abgewiesen():
    saver = PostgresZwischenstandSaver("test", session_factory=lambda: None)
    with pytest.raises(ValueError):
        list(saver.list(None))
