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
            "INSERT INTO public.crm_leads (id, company, contact_person, email, phone, source, potential, priority, "
            "status, notes, created_at, updated_at, tenant_id) VALUES (:id, 'Hof Janssen GbR', 'Gerd Janssen', "
            "'hof@example.org', '0491 1234', 'GAP', 0, 'MEDIUM', 'NEW', '26789 Leer — GAP: 0.97', now(), now(), :t)"),
            {"id": lead_id, "t": kennung})
        db.commit()
    return lead_id


def _aufraeumen(kennung: str) -> None:
    with SessionLocal() as db:
        for sql in ("DELETE FROM domain_crm.customers WHERE tenant_id = :t",
                    "DELETE FROM domain_crm.business_partners WHERE tenant_id = :t",
                    "DELETE FROM public.crm_leads WHERE tenant_id = :t"):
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
        assert db.execute(text("SELECT status::text FROM public.crm_leads WHERE id = :i"),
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
            "INSERT INTO public.crm_leads (id, company, source, potential, priority, status, created_at, updated_at, "
            "tenant_id) VALUES (:id, 'Moorhof Ahlers', 'MANUAL', 0, 'LOW', 'NEW', now(), now(), :t)"),
            {"id": lead_id, "t": a})
        db.commit()
    antwort = client.post(_pfad(lead_id), headers=kopf(a))
    assert antwort.status_code == 200, antwort.text
    with SessionLocal() as db:
        treffer = search_partners(db, a, "sales_offer", "Moorhof", 10)
    assert [t["nummer"] for t in treffer] == [antwort.json()["kunden_nr"]]
