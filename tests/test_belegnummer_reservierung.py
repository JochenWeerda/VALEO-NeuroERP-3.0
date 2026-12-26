"""Belegnummer beim Einstieg reserviert, lueckenlos (Nutzervorgabe 02.12.2026).

Gegen den Pruefstand, zurueckgerollt. Ein frischer Mandant beginnt jeden Nummernkreis bei 1, daher sind die
erwarteten Nummern exakt.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration



@pytest.fixture
def k(require_db, monkeypatch):
    from stammsaetze import lege_kunden_an
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)
    t = f"nr-{uuid.uuid4().hex[:8]}"
    try:
        s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde = str(uuid.uuid4())
        lege_kunden_an(s, t, kunde)
        yield {"db": s, "t": t, "kunde": kunde}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _nr(art_prefix: str, n: int) -> str:
    from app.core.business_time import business_today

    return f"{art_prefix}-{business_today().year}-{n:06d}"


def _anlegen(k, akteur: str, doc_type: str = "sales_offer", **mehr) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    return DocflowService(k["db"], k["t"], akteur).create_document(DocflowCreateRequest.model_validate({
        "doc_type": doc_type, "customer_id": k["kunde"],
        "items": [{"article_number": "WEI-1", "quantity": 10, "unit": "dt", "unit_price": 20}], **mehr}))


def _kopf(k, kennung: str) -> dict:
    return dict(k["db"].execute(sa.text(
        "SELECT doc_number, status FROM domain_docflow.document_headers WHERE id = :id"), {"id": kennung}).mappings().one())


def _zustand(k) -> list[tuple]:
    return [tuple(z) for z in k["db"].execute(sa.text(
        "SELECT number, reserved_by, header_id IS NOT NULL, vergeben_am IS NOT NULL FROM domain_docflow.number_reservations "
        "WHERE tenant_id = :t AND doc_type = 'sales_offer' ORDER BY number"), {"t": k["t"]}).all()]


def test_dieselbe_person_bekommt_dieselbe_nummer_eine_andere_die_naechste(k):
    from app.services.beleg_nummernreservierung import reservieren

    a1 = reservieren(k["db"], k["t"], "sales_offer", "anna")
    a2 = reservieren(k["db"], k["t"], "sales_offer", "anna")
    b = reservieren(k["db"], k["t"], "sales_offer", "bernd")
    assert a1["doc_number"] == a2["doc_number"] == _nr("SOF", 1)
    assert b["doc_number"] == _nr("SOF", 2)


def test_anlage_bindet_die_reservierung_und_die_freigabe_behaelt_sie(k):
    from app.services.beleg_nummernreservierung import reservieren
    from app.services.docflow_service import DocflowService

    gezeigt = reservieren(k["db"], k["t"], "sales_offer", "anna")["doc_number"]
    kennung = _anlegen(k, "anna")
    assert _kopf(k, kennung)["doc_number"] == gezeigt
    DocflowService(k["db"], k["t"], "anna").release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    assert _kopf(k, kennung) == {"doc_number": gezeigt, "status": "open"}
    assert _zustand(k) == [(1, None, True, True)]
    # Ohne Reservierung zieht die Anlage selbst die naechste Nummer.
    assert _kopf(k, _anlegen(k, "bernd"))["doc_number"] == _nr("SOF", 2)


def test_geloeschter_entwurf_und_abgelaufene_reservierung_gehen_in_den_pool(k):
    from app.services.beleg_nummernreservierung import reservieren
    from app.services.docflow_service import DocflowService

    erster = _anlegen(k, "anna")  # 1
    reservieren(k["db"], k["t"], "sales_offer", "bernd")  # 2, laeuft ab
    DocflowService(k["db"], k["t"], "anna").delete_draft_document(erster)
    assert _zustand(k)[0] == (1, None, False, False)  # frei
    # Ein anderer Bearbeiter bekommt zuerst die freie 1, dann - nach Ablauf - die 2.
    assert reservieren(k["db"], k["t"], "sales_offer", "carla")["doc_number"] == _nr("SOF", 1)
    # Nach 25 h sind beide Reservierungen abgelaufen: die kleinste freie Nummer zuerst, dann die naechste.
    spaeter = datetime.now(timezone.utc) + timedelta(hours=25)
    assert reservieren(k["db"], k["t"], "sales_offer", "dora", spaeter)["doc_number"] == _nr("SOF", 1)
    assert reservieren(k["db"], k["t"], "sales_offer", "emil", spaeter)["doc_number"] == _nr("SOF", 2)
    assert [z[0] for z in _zustand(k)] == [1, 2]  # lueckenlos, kein neuer Zaehlerstand


def test_nummer_eines_geloeschten_entwurfs_ist_wieder_anlegbar(k):
    """EK-07-Browserabnahme 26.12.2026: der geloeschte Kopf hielt seine Nummer unter uq_docflow_header_number fest;
    die naechste Anlage bekam sie aus dem Pool und scheiterte mit 500."""
    from app.services.docflow_service import DocflowService

    erster = _anlegen(k, "anna")
    nummer = _kopf(k, erster)["doc_number"]
    DocflowService(k["db"], k["t"], "anna").delete_draft_document(erster)
    zweiter = _anlegen(k, "bernd")
    assert _kopf(k, zweiter)["doc_number"] == nummer
    assert _kopf(k, erster)["doc_number"] == f"GELOESCHT-{erster}"
    protokoll = k["db"].execute(sa.text(
        "SELECT payload->>'doc_number' FROM domain_docflow.document_command_log WHERE tenant_id = :t "
        "AND header_id = :d AND command = 'delete_draft'"), {"t": k["t"], "d": erster}).scalar()
    assert protokoll == nummer  # die alte Nummer bleibt nachvollziehbar


def test_umwandlung_vergibt_die_nummer_des_folgebelegs_aus_dem_pool(k):
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.services.beleg_nummernreservierung import reservieren
    from app.services.docflow_service import DocflowService

    svc = DocflowService(k["db"], k["t"], "anna")
    reservieren(k["db"], k["t"], "sales_order", "bernd")  # SOR 1, laeuft ab -> Pool
    spaeter = datetime.now(timezone.utc) + timedelta(hours=25)
    from app.services.beleg_nummernreservierung import _abgelaufene_freigeben

    _abgelaufene_freigeben(k["db"], k["t"], "sales_order", spaeter)
    angebot = _anlegen(k, "anna")
    svc.release(angebot, f"rel-{uuid.uuid4().hex}", None, None)
    auftrag = str(svc.convert(angebot, DocflowConvertRequest(
        target_doc_type="sales_order", idempotency_key=f"conv-{uuid.uuid4().hex}", quantities_by_source_item_id={},
    ))["target_doc_id"])
    assert _kopf(k, auftrag) == {"doc_number": _nr("SOR", 1), "status": "open"}  # die freie 1, kein neuer Zaehlerstand
    zaehler = k["db"].execute(sa.text(
        "SELECT counter FROM domain_docflow.number_series WHERE tenant_id = :t AND doc_type = 'sales_order'"),
        {"t": k["t"]}).scalar()
    assert zaehler == 2
    assert k["db"].execute(sa.text(
        "SELECT vergeben_am IS NOT NULL FROM domain_docflow.number_reservations WHERE header_id = :h"),
        {"h": auftrag}).scalar() is True


def test_fremdbezeichnung_bleibt_und_die_freigabe_nummeriert(k):
    from app.services.docflow_service import DocflowService

    kennung = _anlegen(k, "anna", doc_number="IMPORT-4711")
    assert _kopf(k, kennung)["doc_number"] == "IMPORT-4711"
    DocflowService(k["db"], k["t"], "anna").release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    assert _kopf(k, kennung)["doc_number"] == _nr("SOF", 1)
    assert _zustand(k) == [(1, None, True, True)]


def test_reservierungsweg_ist_ein_schreibweg_mit_bearbeitungsrecht():
    from app.api.v1.endpoints import belege

    route = next(r for r in belege.router.routes if getattr(r, "path", "") == "/{belegart}/nummer-reservieren")
    assert route.methods == {"POST"} and route.dependencies


def test_entwurf_oeffnen_findet_den_entwurf_ueber_seine_nummer(k):
    from fastapi import HTTPException
    from app.api.v1.endpoints.belege import beleg_entwurf_nach_nummer
    from app.services.docflow_service import DocflowService

    nutzer = {"sub": "anna", "roles": ["admin"]}
    kennung = _anlegen(k, "anna")
    nummer = _kopf(k, kennung)["doc_number"]

    treffer = beleg_entwurf_nach_nummer("sales_offer", f"  {nummer} ", k["t"], k["db"], nutzer)
    assert treffer == {"id": kennung, "doc_number": nummer}

    # Andere Belegart, anderer Mandant, unbekannte Nummer: nicht gefunden.
    for art, mandant, nr in (("sales_order", k["t"], nummer), ("sales_offer", "fremd", nummer),
                             ("sales_offer", k["t"], "SOF-0000-999999")):
        with pytest.raises(HTTPException) as fehler:
            beleg_entwurf_nach_nummer(art, nr, mandant, k["db"], nutzer)
        assert fehler.value.status_code == 404

    # Freigegeben ist kein Entwurf mehr - der Beleg steht in der Liste.
    DocflowService(k["db"], k["t"], "anna").release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    with pytest.raises(HTTPException) as fehler:
        beleg_entwurf_nach_nummer("sales_offer", nummer, k["t"], k["db"], nutzer)
    assert fehler.value.status_code == 404


def test_entwurf_oeffnen_verlangt_das_bearbeitungsrecht():
    from fastapi import HTTPException
    from app.api.v1.endpoints.belege import beleg_entwurf_nach_nummer

    with pytest.raises(HTTPException) as fehler:
        beleg_entwurf_nach_nummer("sales_offer", "SOF-1", "t", None, {"sub": "x", "roles": ["CRM_LESEN"]})
    assert fehler.value.status_code == 403
