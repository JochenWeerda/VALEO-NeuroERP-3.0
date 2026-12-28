"""Lead-Umwandlung legt den Kunden im Kundenstamm an (Nutzerentscheidung 28.12.2026).

Vorher schrieb "Lead in Kunden umwandeln" (Lead-Generierung) nach ``public.kunden`` - den Lead-Bestand mit
Geodaten. Der Kunde tauchte in keiner Kundenmaske, Preisvereinbarung oder Belegkette auf.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]


def _pfad(lead_id: str) -> str:
    return f"/api/v1/crm/lead-generierung/leads/{lead_id}/convert"


def _mandant_mit_lead(kennung: str) -> str:
    lead_id = str(uuid.uuid4())
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, domain, is_active) VALUES (:i, :i, :i, TRUE)"),
                   {"i": kennung})
        db.execute(text(
            "INSERT INTO domain_crm.crm_leads (id, company, contact_person, email, phone, source, potential, priority, "
            "status, notes, created_at, updated_at, tenant_id) VALUES (:id, 'Hof Janssen GbR', 'Gerd Janssen', "
            "'hof@example.org', '0491 1234', 'GAP', 0, 'MEDIUM', 'NEW', '26789 Leer — GAP: 0.97', now(), now(), :t)"),
            {"id": lead_id, "t": kennung})
        db.commit()
    return lead_id


_BELEGE_RAEUMEN = (
    "DELETE FROM domain_docflow.document_status_history WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_command_log WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.command_idempotency_keys WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.create_request_idempotency WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_items WHERE tenant_id = :t",
    "DELETE FROM domain_docflow.document_headers WHERE tenant_id = :t",
)


def _aufraeumen(kennung: str) -> None:
    with SessionLocal() as db:
        # Wartungsschalter von DocFlow (wie tests/docflow_testbelege.entferne_belege) - nur fuer Testbelege.
        db.execute(text("SELECT set_config('valeo.docflow_wartung', 'loeschen', true)"))
        for sql in _BELEGE_RAEUMEN:
            db.execute(text(sql), {"t": kennung})
        for sql in ("DELETE FROM domain_crm.customers WHERE tenant_id = :t",
                    "DELETE FROM domain_crm.business_partners WHERE tenant_id = :t",
                    "DELETE FROM domain_crm.crm_leads WHERE tenant_id = :t"):
            db.execute(text(sql), {"t": kennung})
        db.commit()


@pytest.fixture
def welt():
    a, b = f"lead-{uuid.uuid4().hex[:8]}", f"lead-{uuid.uuid4().hex[:8]}"
    lead_a = _mandant_mit_lead(a)
    _mandant_mit_lead(b)
    from app.main import app

    def kopf(t: str) -> dict[str, str]:
        return {"Authorization": "Bearer dev-token", "X-Tenant-ID": t, "Content-Type": "application/json"}

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, kopf, a, b, lead_a
    for kennung in (a, b):
        _aufraeumen(kennung)


def _kunden(kennung: str) -> list[dict]:
    with SessionLocal() as db:
        return [dict(z) for z in db.execute(text(
            "SELECT c.customer_number, c.company_name, c.contact_person, c.postal_code, c.city, c.business_partner_id, "
            "p.is_customer, p.name_1 FROM domain_crm.customers c "
            "LEFT JOIN domain_crm.business_partners p ON p.partner_id::text = c.business_partner_id::text "
            "WHERE c.tenant_id = :t"), {"t": kennung}).mappings().all()]


def test_umwandlung_legt_kunde_mit_geschaeftspartner_an(welt):
    client, kopf, a, _b, lead_a = welt
    antwort = client.post(_pfad(lead_a), headers=kopf(a))
    assert antwort.status_code == 200, antwort.text
    nummer = antwort.json()["kunden_nr"]

    kunden = _kunden(a)
    assert len(kunden) == 1
    kunde = kunden[0]
    assert kunde["customer_number"] == nummer
    assert (kunde["company_name"], kunde["contact_person"]) == ("Hof Janssen GbR", "Gerd Janssen")
    assert (kunde["postal_code"], kunde["city"]) == ("26789", "Leer")
    assert kunde["business_partner_id"] and kunde["is_customer"] is True and kunde["name_1"] == "Hof Janssen GbR"

    with SessionLocal() as db:
        assert db.execute(text("SELECT count(*) FROM public.kunden WHERE kunden_nr = :n"), {"n": nummer}).scalar() == 0
        assert db.execute(text("SELECT status::text FROM domain_crm.crm_leads WHERE id = :i"),
                          {"i": lead_a}).scalar() == "CONVERTED"


def test_erneutes_umwandeln_liefert_denselben_kunden(welt):
    client, kopf, a, _b, lead_a = welt
    erste = client.post(_pfad(lead_a), headers=kopf(a)).json()["kunden_nr"]
    zweite = client.post(_pfad(lead_a), headers=kopf(a))
    assert zweite.status_code == 200 and zweite.json()["kunden_nr"] == erste
    assert len(_kunden(a)) == 1


def test_fremder_lead_ist_nicht_umwandelbar(welt):
    client, kopf, _a, b, lead_a = welt
    assert client.post(_pfad(lead_a), headers=kopf(b)).status_code == 404
    assert _kunden(b) == []


def test_lead_nur_mit_namen_ist_im_angebot_waehlbar(welt):
    """Nutzervorgabe 28.12.2026: auch mit unvollstaendigen Stammdaten darf ein Lead ein Angebot bekommen. Die Umwandlung
    verlangt nur den Namen, und die Partnerauswahl des Angebots findet den neuen Kunden (die Empfaengeradresse kann
    beim Versenden angegeben werden)."""
    from app.services.docflow_creation_context import search_partners

    client, kopf, a, _b, _lead_a = welt
    lead_id = str(uuid.uuid4())
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_crm.crm_leads (id, company, source, potential, priority, status, created_at, updated_at, "
            "tenant_id) VALUES (:id, 'Moorhof Ahlers', 'MANUAL', 0, 'LOW', 'NEW', now(), now(), :t)"),
            {"id": lead_id, "t": a})
        db.commit()
    antwort = client.post(_pfad(lead_id), headers=kopf(a))
    assert antwort.status_code == 200, antwort.text
    with SessionLocal() as db:
        treffer = search_partners(db, a, "sales_offer", "Moorhof", 10)
    assert [t["nummer"] for t in treffer] == [antwort.json()["kunden_nr"]]


def _angebot_pfad(lead_id: str) -> str:
    return f"/api/v1/crm/leads/{lead_id}/actions/angebot-erstellen"


def _angebote(kennung: str) -> list[dict]:
    with SessionLocal() as db:
        return [dict(z) for z in db.execute(text(
            "SELECT h.id::text AS id, h.doc_type, h.status, h.customer_id::text AS customer_id, h.source_ref, "
            "c.customer_number FROM domain_docflow.document_headers h "
            "LEFT JOIN domain_crm.customers c ON c.id::text = h.customer_id::text "
            "WHERE h.tenant_id = :t"), {"t": kennung}).mappings().all()]


def test_angebot_aus_lead_wandelt_um_und_legt_entwurf_an(welt):
    """Nutzervorgabe 28.12.2026: Aktion "Angebot erstellen" der Lead-Maske - umwandeln und Angebotsentwurf fuer
    den neuen Kunden anlegen; die Maske oeffnet den Entwurf (zweite affectedIds-Stelle)."""
    client, kopf, a, _b, lead_a = welt
    antwort = client.post(_angebot_pfad(lead_a), headers=kopf(a), json={})
    assert antwort.status_code == 200, antwort.text
    ergebnis = antwort.json()
    assert ergebnis["success"] is True, ergebnis
    kunden = _kunden(a)
    assert len(kunden) == 1
    angebote = _angebote(a)
    assert len(angebote) == 1
    angebot = angebote[0]
    assert (angebot["doc_type"], angebot["status"], angebot["source_ref"]) == ("sales_offer", "draft", lead_a)
    assert angebot["customer_number"] == kunden[0]["customer_number"]
    assert ergebnis["affectedIds"] == [lead_a, angebot["id"]]

    zweite = client.post(_angebot_pfad(lead_a), headers=kopf(a), json={}).json()
    assert zweite["success"] is True, zweite
    assert len(_kunden(a)) == 1, "ein zweites Angebot nutzt denselben Kunden"
    assert len(_angebote(a)) == 2


def test_angebot_trockenlauf_schreibt_nichts(welt):
    client, kopf, a, _b, lead_a = welt
    antwort = client.post(_angebot_pfad(lead_a), headers=kopf(a), json={"_mode": "dryRun"})
    assert antwort.status_code == 200 and antwort.json()["success"] is True, antwort.text
    assert _kunden(a) == [] and _angebote(a) == []


def test_angebot_fuer_fremden_lead_scheitert(welt):
    client, kopf, _a, b, lead_a = welt
    antwort = client.post(_angebot_pfad(lead_a), headers=kopf(b), json={})
    assert antwort.json()["success"] is False
    assert _kunden(b) == [] and _angebote(b) == []
