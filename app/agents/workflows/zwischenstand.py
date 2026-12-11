"""Zwischenstaende der LangGraph-Workflows in PostgreSQL (statt SQLite-Dateien unter ``data/``).

Ein angehaltener Workflow (z. B. Bestellvorschlag vor der Freigabe) muss einen Neustart und einen
anderen Worker ueberstehen und gehoert einem Mandanten. Die SQLite-Dateien lagen ausserhalb von
Sicherung, Mandantenisolation und Pruefstand.

Die Ablagelogik ist die von LangGraphs ``InMemorySaver`` (vom Hersteller getestet, inkl.
Delta-Kanaele und Schreibreihenfolge). Dieser Speicher haelt sie nicht im Prozess, sondern laedt den
Stand eines Vorgangs (``thread_id``) vor jedem Zugriff aus ``domain_shared.agent_workflow_zwischenstaende``
und schreibt ihn nach jeder Aenderung zurueck (ein Vorgang laeuft immer nacheinander). Gespeichert werden nur die vom Serialisierer gelieferten Bytes (Base64 in
JSONB), kein ``pickle``.

Mandant: aus dem Kontext (``current_tenant_or_none``); ohne Mandant verweigert der Speicher (RLS
wuerde ohnehin nichts liefern).
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import ChannelVersions, Checkpoint, CheckpointMetadata, CheckpointTuple
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import text

from app.core.tenant_context import TenantContextMissing, current_tenant_or_none

TABELLE = "domain_shared.agent_workflow_zwischenstaende"

_LESEN = text("SELECT zustand FROM domain_shared.agent_workflow_zwischenstaende WHERE workflow = :w AND thread_id = :t")
_SCHREIBEN = text(
    "INSERT INTO domain_shared.agent_workflow_zwischenstaende (tenant_id, workflow, thread_id, zustand, aktualisiert_am) "
    "VALUES (:m, :w, :t, CAST(:z AS jsonb), now()) "
    "ON CONFLICT (tenant_id, workflow, thread_id) DO UPDATE SET zustand = EXCLUDED.zustand, aktualisiert_am = now()"
)
_LOESCHEN = text("DELETE FROM domain_shared.agent_workflow_zwischenstaende WHERE workflow = :w AND thread_id = :t")


def _b(typed: tuple[str, bytes]) -> list[str]:
    return [typed[0], base64.b64encode(typed[1]).decode("ascii")]


def _ub(wert: list[str]) -> tuple[str, bytes]:
    return (wert[0], base64.b64decode(wert[1]))


def _session():
    from app.core.database import SessionLocal

    return SessionLocal()


class PostgresZwischenstandSaver(InMemorySaver):
    """``InMemorySaver`` mit dauerhafter Ablage je Vorgang in PostgreSQL."""

    def __init__(self, workflow: str, *, session_factory=None) -> None:
        super().__init__()
        self.workflow = workflow
        self._session_factory = session_factory or _session

    # -- Abbild eines Vorgangs <-> JSON --------------------------------------------------------

    def _abbild(self, thread_id: str) -> dict[str, Any]:
        return {
            "storage": {
                ns: {cid: [_b(c), _b(m), parent] for cid, (c, m, parent) in eintraege.items()}
                for ns, eintraege in self.storage.get(thread_id, {}).items()
            },
            "writes": [
                [ns, cid, [[task_id, idx, [w_task, kanal, _b(wert), pfad]] for (task_id, idx), (w_task, kanal, wert, pfad) in inner.items()]]
                for (t, ns, cid), inner in self.writes.items()
                if t == thread_id
            ],
            "blobs": [[ns, kanal, version, _b(wert)] for (t, ns, kanal, version), wert in self.blobs.items() if t == thread_id],
        }

    def _vergessen(self, thread_id: str) -> None:
        self.storage.pop(thread_id, None)
        for schluessel in [k for k in self.writes if k[0] == thread_id]:
            del self.writes[schluessel]
        for schluessel in [k for k in self.blobs if k[0] == thread_id]:
            del self.blobs[schluessel]

    def _einlesen(self, thread_id: str, abbild: dict[str, Any]) -> None:
        for ns, eintraege in abbild.get("storage", {}).items():
            for cid, (c, m, parent) in eintraege.items():
                self.storage[thread_id][ns][cid] = (_ub(c), _ub(m), parent)
        for ns, cid, inner in abbild.get("writes", []):
            for task_id, idx, (w_task, kanal, wert, pfad) in inner:
                self.writes[(thread_id, ns, cid)][(task_id, idx)] = (w_task, kanal, _ub(wert), pfad)
        for ns, kanal, version, wert in abbild.get("blobs", []):
            self.blobs[(thread_id, ns, kanal, version)] = _ub(wert)

    # -- Datenbank -----------------------------------------------------------------------------

    @staticmethod
    def _mandant() -> str:
        mandant = current_tenant_or_none()
        if not mandant:
            raise TenantContextMissing("Workflow-Zwischenstand ohne Mandantenkontext")
        return mandant

    def _laden(self, thread_id: str) -> None:
        self._mandant()
        self._vergessen(thread_id)
        with self._session_factory() as db:
            zustand = db.execute(_LESEN, {"w": self.workflow, "t": thread_id}).scalar()
        if zustand:
            self._einlesen(thread_id, zustand if isinstance(zustand, dict) else json.loads(zustand))

    def _speichern(self, thread_id: str) -> None:
        mandant = self._mandant()
        with self._session_factory() as db:
            db.execute(_SCHREIBEN, {"m": mandant, "w": self.workflow, "t": thread_id, "z": json.dumps(self._abbild(thread_id))})
            db.commit()

    # -- Schnittstelle (synchron; die async-Varianten des InMemorySaver rufen diese auf) --------

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id = config["configurable"]["thread_id"]
        self._laden(thread_id)
        try:
            return super().get_tuple(config)
        finally:
            self._vergessen(thread_id)

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        if not config:
            raise ValueError("Zwischenstaende werden nur je Vorgang (thread_id) aufgelistet")
        thread_id = config["configurable"]["thread_id"]
        self._laden(thread_id)
        try:
            ergebnis = list(super().list(config, filter=filter, before=before, limit=limit))
        finally:
            self._vergessen(thread_id)
        yield from ergebnis

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        self._laden(thread_id)
        try:
            ergebnis = super().put(config, checkpoint, metadata, new_versions)
            self._speichern(thread_id)
            return ergebnis
        finally:
            self._vergessen(thread_id)

    def put_writes(self, config: RunnableConfig, writes: Sequence[tuple[str, Any]], task_id: str, task_path: str = "") -> None:
        thread_id = config["configurable"]["thread_id"]
        self._laden(thread_id)
        try:
            super().put_writes(config, writes, task_id, task_path)
            self._speichern(thread_id)
        finally:
            self._vergessen(thread_id)

    def delete_thread(self, thread_id: str) -> None:
        self._mandant()
        with self._session_factory() as db:
            db.execute(_LOESCHEN, {"w": self.workflow, "t": thread_id})
            db.commit()
        self._vergessen(thread_id)

    def get_delta_channel_history(self, *, config: RunnableConfig, channels: Sequence[str]):
        thread_id = config["configurable"]["thread_id"]
        self._laden(thread_id)
        try:
            return super().get_delta_channel_history(config=config, channels=channels)
        finally:
            self._vergessen(thread_id)


__all__ = ["PostgresZwischenstandSaver", "TABELLE"]
