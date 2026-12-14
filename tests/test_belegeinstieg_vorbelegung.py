"""Belegeinstieg wie L3: der Kopf ist vorbelegt (Vorgabe 14.12.2026).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Daten. Ein neuer Lieferschein nur mit Kunde bekommt:
Entwurfsname vom System, Niederlassung 0, Vertreter aus dem Kundenstamm, Bediener aus der Anmeldung, die
Standard-Lieferanschrift als Abladestelle und das Geschaeftsdatum als Liefertermin.
"""
from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")


@pytest.fixture
def k(monkeypatch):
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)
    t = f"be-{uuid.uuid4().hex[:8]}"
    kunde, bp = f"kunde-{uuid.uuid4().hex[:6]}", str(uuid.uuid4())
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    s.execute(sa.text("INSERT INTO domain_shared.crm_vertreter (id, tenant_id, vertreter_nr, name, vorname, kuerzel, "
                      "aktiv) VALUES (:id, :t, '7', 'Muster', 'Jan', 'JM', true)"), {"id": str(uuid.uuid4()), "t": t})
    s.execute(sa.text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                      "is_customer, vertreter_nr) VALUES (:bp, :t, :nr, 'Hof Muster', true, '7')"),
              {"bp": bp, "t": t, "nr": f"{t}-1"})
    s.execute(sa.text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, is_active, "
                      "business_partner_id) VALUES (:id, :t, :nr, 'Hof Muster', true, :bp)"),
              {"id": kunde, "t": t, "nr": f"{t}-K1", "bp": bp})
    adressen = {}
    for art, standard, ort in (("invoice", True, "Rechnungsort"), ("shipping", False, "Weide"),
                               ("shipping", True, "Hofstelle")):
        adressen[ort] = str(uuid.uuid4())
        s.execute(sa.text("INSERT INTO domain_crm.business_partner_addresses (id, partner_id, tenant_id, address_type, "
                          "name_1, street, house_number, postal_code, city, is_default) "
                          "VALUES (:id, :bp, :t, :a, 'Hof Muster', 'Weg', '1', '26725', :o, :d)"),
                  {"id": adressen[ort], "bp": bp, "t": t, "a": art, "o": ort, "d": standard})
    try:
        yield {"db": s, "t": t, "kunde": kunde, "bp": bp, "adressen": adressen}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _neuer_lieferschein(k, **mehr):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(k["db"], k["t"], "sub-uuid-1")
    svc.bediener = "JW"
    kennung = svc.create_document(DocflowCreateRequest.model_validate(
        {"doc_type": "sales_delivery", "customer_id": k["kunde"], **mehr}))
    return svc, kennung, svc.fetch_header(kennung)


def test_neuer_lieferschein_nur_mit_kunde_hat_den_kopf_vorbelegt(k):
    from app.core.business_time import business_today

    _svc, _kennung, kopf = _neuer_lieferschein(k)
    assert kopf["doc_number"].startswith("ENTWURF-")
    b = kopf["bausteine"]
    assert b["organisation"] == {"niederlassung": "0", "vertreter": "7", "bediener": "JW"}
    assert b["lieferung"]["abladestelle"] == k["adressen"]["Hofstelle"]  # Lieferanschrift mit Standardkennzeichen
    assert "Hofstelle" in b["lieferung"]["lieferadresse"]
    assert b["lieferung"]["liefertermin"] == business_today().isoformat()


def test_angaben_gehen_vor_und_bediener_bleibt(k):
    from app.api.v1.schemas.docflow_schemas import DocflowUpdateRequest

    svc, kennung, kopf = _neuer_lieferschein(k, bausteine={
        "lieferung": {"lieferadresse": "Abweichend: Feldrand 3"},
        "organisation": {"bediener": "XX"}})
    assert "abladestelle" not in kopf["bausteine"]["lieferung"]  # abweichende Adresse bleibt, keine Vorbelegung
    assert kopf["bausteine"]["organisation"]["bediener"] == "JW"  # Systemfeld, nie Eingabe

    svc.update_document(kennung, DocflowUpdateRequest.model_validate({
        "expected_version": kopf["version"], "idempotency_key": uuid.uuid4().hex, "bausteine": {"organisation": {"kommission": "Ernte", "bediener": "XX"}}}))
    organisation = svc.fetch_header(kennung)["bausteine"]["organisation"]
    assert organisation["bediener"] == "JW" and organisation["kommission"] == "Ernte"


def test_ohne_vertreter_im_stamm_bleibt_das_feld_leer(k):
    k["db"].execute(sa.text("UPDATE domain_crm.business_partners SET vertreter_nr = NULL WHERE partner_id = :bp"),
                    {"bp": k["bp"]})
    _svc, _kennung, kopf = _neuer_lieferschein(k)
    assert "vertreter" not in kopf["bausteine"]["organisation"]


def test_vertreter_im_kundenstamm_nur_aus_dem_vertreterstamm(k):
    from app.services.customer_master_profile_service import _pruefe_vertreter

    aenderung = {"vertreter_nr": "jm"}  # Kuerzel wird zur Vertreternummer
    _pruefe_vertreter(k["db"], k["t"], aenderung)
    assert aenderung == {"vertreter_nr": "7"}
    with pytest.raises(ValueError, match="Vertreterstamm"):
        _pruefe_vertreter(k["db"], k["t"], {"vertreter_nr": "99"})
    leer = {"vertreter_nr": "  "}
    _pruefe_vertreter(k["db"], k["t"], leer)
    assert leer == {"vertreter_nr": None}


@pytest.mark.parametrize(("nutzer", "kuerzel"), [
    ({"name": "jweerda", "raw": {"given_name": "Jochen", "family_name": "Weerda"}}, "JW"),
    ({"name": "x", "raw": {"kuerzel": "jw2", "given_name": "A", "family_name": "B"}}, "JW2"),
    ({"name": "lager1", "raw": {}}, "lager1"),
    ({}, None),
])
def test_bediener_kuerzel_aus_der_anmeldung(nutzer, kuerzel):
    from app.auth.deps import bediener_kuerzel

    assert bediener_kuerzel(nutzer) == kuerzel
