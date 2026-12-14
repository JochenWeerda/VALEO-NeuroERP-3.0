"""Exercise the actual transaction, including replay, release and rollback."""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.api.v1.endpoints.docflow import cancel_number, find_draft, reserve_number
from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput, NumberReservation
from app.core.exceptions import ConflictError
from app.core.tenant_context import tenant_scope
from app.services.docflow_numbers import allocate, finish
from app.services.docflow_service import DocflowService
from test_docflow_partial_conversion_postgres import own, probe  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]
KIND = "sales_offer"


def test_reuse_only_before_save(probe):
    now = datetime.now(timezone.utc)
    with own(probe) as svc:
        first = allocate(svc, KIND, now.year, reserve=True)
        other = allocate(svc, KIND, now.year, reserve=True)
        assert other["doc_number"] != first["doc_number"]
        stranger = DocflowService(svc.db, svc.tenant_id, "someone-else")
        with pytest.raises(ConflictError):
            finish(stranger, KIND, first["doc_number"], first["number_reservation"], cancel=True)
        finish(svc, KIND, first["doc_number"], first["number_reservation"], cancel=True)
        held = allocate(svc, KIND, now.year, reserve=True)
        assert held["doc_number"] == first["doc_number"]
        assert held["number_reservation"] != first["number_reservation"]
        svc.db.commit()
        with pytest.raises(ConflictError):
            svc.create_document(DocflowCreateRequest(doc_type=KIND, **first))
        with pytest.raises(ConflictError):
            svc.create_document(DocflowCreateRequest(doc_type=KIND, doc_number=held["doc_number"]))
        assert svc.allocate_doc_number(KIND, now) not in {held["doc_number"], other["doc_number"]}


def test_draft_reopens_and_keeps_number_after_print_and_release(probe):
    now = datetime.now(timezone.utc)
    with own(probe) as svc:
        held = allocate(svc, KIND, now.year, reserve=True)
        svc.db.commit()
        payload = DocflowCreateRequest(doc_type=KIND, **held, currency="EUR", idempotency_key="reserve-test",
            items=[DocflowLineInput(article_number="TEST", quantity=1, unit_price=10)])
        doc_id = svc.create_document(payload)
        assert svc.create_document(payload) == doc_id
        number = held["doc_number"]
        user = {"sub": svc.akteur, "roles": ["admin"]}
        assert find_draft(KIND, number, svc.tenant_id, svc.db, user) == {"id": doc_id}
        with pytest.raises(ConflictError):
            finish(svc, KIND, number, held["number_reservation"], cancel=True)
        svc.record_print(doc_id, svc.akteur)
        svc.release(doc_id, "release-test", 1, svc.akteur)
        assert svc.fetch_header(doc_id)["doc_number"] == number
        with pytest.raises(HTTPException) as exc:
            find_draft(KIND, number, svc.tenant_id, svc.db, user)
        assert exc.value.status_code == 404
        assert svc.allocate_doc_number(KIND, now) != number


def test_failed_create_rolls_back_consumption(probe, monkeypatch):
    with own(probe) as svc:
        held = allocate(svc, KIND, 2026, reserve=True)
        svc.db.commit()
        def fail(*args):
            raise RuntimeError("Simulated interruption")
        monkeypatch.setattr("app.services.docflow_create_command._apply_create", fail)
        with pytest.raises(RuntimeError, match="Simulated interruption"):
            svc.create_document(DocflowCreateRequest(doc_type=KIND, **held))
        finish(svc, KIND, held["doc_number"], held["number_reservation"], cancel=True)
        assert svc.allocate_doc_number(KIND, datetime(2026, 1, 1)) == held["doc_number"]
    with tenant_scope(probe["foreign"], "isolated foreign number series"):
        other = DocflowService(probe["db"], probe["foreign"], probe["actor"])
        with pytest.raises(ConflictError):
            finish(other, KIND, held["doc_number"], held["number_reservation"], cancel=True)


def test_deleted_saved_draft_stays_locked_even_after_counter_reset(probe):
    now = datetime.now(timezone.utc)
    with own(probe) as svc:
        held = allocate(svc, KIND, now.year, reserve=True)
        svc.db.commit()
        doc_id = svc.create_document(DocflowCreateRequest(doc_type=KIND, **held, currency="EUR"))
        svc.delete_draft_document(doc_id)
        with pytest.raises(ConflictError):
            finish(svc, KIND, held["doc_number"], held["number_reservation"], cancel=True)
        svc.db.execute(text("UPDATE domain_docflow.number_series SET counter=1 "
                            "WHERE tenant_id=:t AND doc_type=:kind AND year=:year"),
                       dict(t=svc.tenant_id, kind=KIND, year=now.year))
        assert svc.allocate_doc_number(KIND, now) != held["doc_number"]


def test_invoice_endpoints_bind_reservation_to_editor(probe):
    with own(probe) as svc:
        kind = "sales_invoice"
        user = {"sub": svc.akteur, "roles": ["admin"]}
        with pytest.raises(HTTPException) as exc:
            reserve_number(kind, svc.tenant_id, svc.db, {"sub": svc.akteur, "roles": []})
        assert exc.value.status_code == 403
        held = NumberReservation(**reserve_number(kind, svc.tenant_id, svc.db, user))
        assert held.doc_number.startswith("SIV-")
        with pytest.raises(HTTPException) as exc:
            cancel_number(kind, held, svc.tenant_id, svc.db, {**user, "sub": "other"})
        assert exc.value.status_code == 409
        assert cancel_number(kind, held, svc.tenant_id, svc.db, user).status_code == 204
        again = reserve_number(kind, svc.tenant_id, svc.db, user)
        assert again["doc_number"] == held.doc_number
        assert again["number_reservation"] != held.number_reservation
