"""VK-05: Sperren bei Sammelübernahme und Umwandlung eines Lieferscheins."""

import os
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from time import monotonic, sleep
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.api.v1.endpoints import docflow as docflow_endpoint
from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowQuelleUebernehmen
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.services.docflow_service import DocflowService


def _auftrag():
    return DocflowConvertRequest(
        target_doc_type="sales_invoice", expected_version=1, idempotency_key="vk05-convert", dry_run=True,
    )


@pytest.mark.unit
def test_convert_prueft_den_stand_nach_der_sperre():
    svc = DocflowService(MagicMock(), "t")
    kopf = {"version": 1, "doc_type": "sales_delivery"}
    svc.bootstrap_doc = MagicMock(side_effect=lambda _: kopf.copy())
    svc._sperre = MagicMock(side_effect=lambda _: kopf.update(version=2))
    svc.umgewandelte_mengen = MagicMock(return_value={})
    with pytest.raises(ConflictError, match="Version conflict"):
        svc.convert("ls", _auftrag())
    svc.umgewandelte_mengen.assert_not_called()


@pytest.mark.unit
def test_wiederholung_behaelt_die_urspruengliche_nummer_im_anfragehash():
    svc = DocflowService(MagicMock(), "t")
    svc._sperre = MagicMock()
    svc.load_idempotent_response = MagicMock(return_value={"source_doc_id": "ls"})
    result = svc.quelle_uebernehmen("ziel", "LS-1", None, "vk05-replay")
    assert result == {"source_doc_id": "ls", "idempotent_hit": True}
    svc._sperre.assert_called_once_with("ziel")
    svc.load_idempotent_response.assert_called_once_with(
        "quelle_uebernehmen", "ziel", "vk05-replay", {"quelle": "LS-1", "mengen": {}},
    )
    svc.db.execute.assert_not_called()
    svc.db.rollback.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_http_vertrag_reicht_expected_version_bis_zum_dienst(monkeypatch):
    svc = MagicMock()
    svc.fetch_header.return_value = {"doc_type": "sales_invoice"}
    svc.quelle_uebernehmen.return_value = {
        "command": "quelle_uebernehmen", "source_doc_id": "ls", "target_doc_id": "ziel", "status": "ok",
    }
    monkeypatch.setattr(docflow_endpoint, "_svc", lambda *_args: svc)
    monkeypatch.setattr(docflow_endpoint, "verlange", lambda *_args: None)
    payload = DocflowQuelleUebernehmen(
        quelle="LS-1", idempotency_key="vk05-http-version", expected_version=7,
    )
    result = await docflow_endpoint.quelle_uebernehmen("ziel", payload, "t", MagicMock(), {"sub": "u"})
    assert result.status == "ok"
    svc.quelle_uebernehmen.assert_called_once_with(
        "ziel", "LS-1", None, "vk05-http-version", expected_version=7,
    )


@pytest.mark.unit
def test_sammeluebernahme_lehnt_veraltete_zielversion_vor_der_quellabfrage_ab():
    svc = DocflowService(MagicMock(), "t")
    svc._sperre = MagicMock()
    svc.load_idempotent_response = MagicMock(return_value=None)
    svc.fetch_header = MagicMock(return_value={"id": "ziel", "doc_type": "sales_invoice", "version": 3})
    svc.fetch_items = MagicMock()
    with pytest.raises(ConflictError, match="Version conflict"):
        svc.quelle_uebernehmen("ziel", "LS-1", None, "vk05-version", expected_version=2)
    svc._sperre.assert_called_once_with("ziel")
    svc.fetch_items.assert_not_called()
    svc.db.execute.assert_not_called()
    svc.db.commit.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize("treffer, fehler", [
    ([], EntityNotFoundError),
    ([{"id": "a"}, {"id": "b"}], ConflictError),
])
def test_unbekannte_oder_mehrdeutige_nummer_stoppt_vor_positionen(treffer, fehler):
    svc = DocflowService(MagicMock(), "t")
    svc.load_idempotent_response = MagicMock(return_value=None)
    svc.fetch_header = MagicMock(return_value={"id": "ziel", "doc_type": "sales_invoice"})
    svc.db.execute.return_value.mappings.return_value.all.return_value = treffer
    svc.fetch_items = MagicMock()
    with pytest.raises(fehler):
        svc.quelle_uebernehmen("ziel", "LS-1", None, "vk05-nummer")
    svc.fetch_items.assert_not_called()
    svc.db.commit.assert_not_called()


@pytest.fixture
def belegpaar(require_db):
    """Zwei Verbindungen brauchen sichtbare Köpfe. Nur eigene Testdaten entfernen."""
    from testgrenze import pruefstand_erlaubt

    url = make_url(os.environ["TEST_DATABASE_URL"])
    assert url.get_backend_name() == "postgresql" and pruefstand_erlaubt(url)
    tenant, quelle, ziel = (str(uuid4()) for _ in range(3))
    # Jede NullPool-Verbindung benoetigt den Testmandanten, auch beim Aufraeumen.
    engine = create_engine(url, poolclass=NullPool, connect_args={
        "application_name": "agent:codex-vk05", "connect_timeout": 5,
        "options": f"-c app.tenant_id={tenant} -c lock_timeout=10000 -c statement_timeout=15000",
    })
    nummer = f"LS-{uuid4().hex}"
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"),
                         {"t": tenant})
            conn.execute(text("""
                INSERT INTO domain_docflow.document_headers
                    (id, tenant_id, doc_type, doc_number, status, currency, document_date, version)
                VALUES (:q, :t, 'sales_delivery', :nr, 'draft', 'EUR', NOW(), 1),
                       (:z, :t, 'sales_invoice', :z, 'draft', 'EUR', NOW(), 1)
            """), {"t": tenant, "q": quelle, "z": ziel, "nr": nummer})
        yield engine, tenant, quelle, nummer, ziel
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM domain_docflow.document_headers WHERE tenant_id=:t AND id IN (:q, :z)"),
                         {"t": tenant, "q": quelle, "z": ziel})
            conn.execute(text("DELETE FROM domain_shared.tenants WHERE id=:t"), {"t": tenant})
        engine.dispose()


@pytest.mark.integration
@pytest.mark.parametrize("weg", ["nummer", "kennung", "convert"])
def test_wartet_auf_den_lieferschein_und_sieht_die_aenderung(belegpaar, weg):
    engine, tenant, quelle, nummer, ziel = belegpaar
    pid = Queue()

    def zweiter_zugriff():
        with Session(engine) as db:
            pid.put(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
            svc = DocflowService(db, tenant, "vk05")
            if weg == "convert":
                with pytest.raises(ConflictError, match="Version conflict"):
                    svc.convert(quelle, _auftrag())
            else:
                with pytest.raises(ValidationFailedError, match="Waehrungen"):
                    svc.quelle_uebernehmen(
                        ziel, nummer if weg == "nummer" else quelle, None, "vk05-sammeln", expected_version=1,
                    )

    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.begin() as conn:
            assert conn.execute(text("""
                UPDATE domain_docflow.document_headers SET version=2, currency='USD'
                WHERE tenant_id=:t AND id=:q
            """), {"t": tenant, "q": quelle}).rowcount == 1
            zweiter = pool.submit(zweiter_zugriff)
            wartender = pid.get(timeout=5)
            # Erst freigeben, wenn PostgreSQL genau diese Blockierung bestätigt.
            frist = monotonic() + 5
            while not conn.execute(text("SELECT pg_backend_pid() = ANY(pg_blocking_pids(:pid))"),
                                   {"pid": wartender}).scalar_one():
                if zweiter.done():
                    zweiter.result()
                    pytest.fail("Der zweite Zugriff hat nicht auf den Lieferschein gewartet.")
                assert monotonic() < frist, "Keine Sperre auf dem Lieferschein beobachtet"
                sleep(0.02)
        zweiter.result(timeout=15)
