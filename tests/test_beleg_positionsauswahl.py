"""Felder der Belegposition als Auswahl (Nutzervorgabe 03.12.2026), gegen den Pruefstand."""
from __future__ import annotations

import os
import uuid

import pytest

TID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            yield Session(bind=conn, join_transaction_mode="create_savepoint")
        finally:
            tx.rollback()


def _stamm(db) -> None:
    from sqlalchemy import text

    db.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, chargenpflicht, lagerorte, "
        "is_active) VALUES ('art-pa', :t, 'PA-1', 'Legemehl', 'dt', TRUE, '[]', TRUE)"), {"t": TID})
    db.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name, is_active) VALUES "
                    "('wh-pa', :t, 'PA-HL', 'Halle PA', true), ('wh-px', :t, 'PA-ALT', 'Alt', false)"), {"t": TID})
    db.execute(text(
        "INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, mhd, "
        "initial_qty, current_qty, unit, status) VALUES "
        "('lot-pa1', :t, 'art-pa', 'wh-pa', 'PA-SPAET', '2027-06-01', 10, 10, 'dt', 'AKTIV'),"
        "('lot-pa2', :t, 'art-pa', 'wh-pa', 'PA-FRUEH', '2027-01-15', 5, 5, 'dt', 'AKTIV'),"
        "('lot-pa3', :t, 'art-pa', 'wh-pa', 'PA-LEER', '2026-12-31', 5, 0, 'dt', 'AKTIV')"), {"t": TID})
    for kuerzel, name in (("dt", "Doppelzentner"), ("kg", "Kilogramm"), ("Stk", "Stueck")):
        db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheiten (id, tenant_id, einheit_kuerzel, bezeichnung, "
                        "aktiv) VALUES (:id, :t, :k, :n, true)"), {"id": f"me-pa-{kuerzel}", "t": TID, "k": kuerzel, "n": name})
    db.execute(text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, created_at, "
        "updated_at) VALUES ('bp-pa', :t, 'GP-PA', 'Hof Pa', 'active', now(), now())"), {"t": TID})
    db.execute(text(
        "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, is_active, "
        "created_at, updated_at) VALUES ('kd-pa', :t, 'PA-K', 'Hof Pa', 'bp-pa', true, now(), now())"), {"t": TID})
    for nr, status in (("KPA-1", "OFFEN"), ("KPA-2", "ERLEDIGT")):
        db.execute(text(
            "INSERT INTO domain_ops.kon_contract (contract_id, contract_no, contract_type, quantity_type, party_id, total_quantity, "
            "unit, status, tenant_id) VALUES (:id, :nr, 'VK', 'FEST', 'bp-pa', 100, 'dt', :s, :t)"),
            {"id": str(uuid.uuid4()), "nr": nr, "s": status, "t": TID})


def test_chargen_einheiten_kontrakte_und_lager_zur_zeile(sitzung):
    from app.services.beleg_positionsauswahl import positionsauswahl

    _stamm(sitzung)
    chargen = positionsauswahl(sitzung, TID, "sales_delivery", "charge", artikel="PA-1")
    assert [c["value"] for c in chargen] == ["PA-FRUEH", "PA-SPAET"]  # FEFO, ohne leere Charge
    assert chargen[0]["label"] == "PA-FRUEH · MHD 15.01.2027 · 5 dt"
    assert positionsauswahl(sitzung, TID, "sales_delivery", "charge", "spaet", artikel="PA-1")[0]["value"] == "PA-SPAET"
    assert positionsauswahl(sitzung, TID, "sales_delivery", "charge") == []
    einheiten = positionsauswahl(sitzung, TID, "sales_delivery", "einheit", artikel="PA-1")
    assert einheiten[0] == {"value": "dt", "label": "dt · Doppelzentner"}  # Einheit des Artikels zuerst
    kontrakte = positionsauswahl(sitzung, TID, "sales_delivery", "kontrakt", partner="kd-pa")
    assert [k["value"] for k in kontrakte] == ["KPA-1"] and kontrakte[0]["label"].startswith("KPA-1 · VK · 100 dt")
    assert positionsauswahl(sitzung, TID, "sales_delivery", "kontrakt") == []
    lager = [z["value"] for z in positionsauswahl(sitzung, TID, "sales_delivery", "lagerplatz", "pa-")]
    assert lager == ["PA-HL"]
    assert positionsauswahl(sitzung, TID, "sales_delivery", "gibt_es_nicht") == []


def test_steuerschluessel_aus_dem_mandanten(sitzung):
    from sqlalchemy import text

    from app.services.beleg_positionsauswahl import positionsauswahl

    mandant = f"pa-{uuid.uuid4().hex[:8]}"
    sitzung.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": mandant})
    from app.finance.steuerschluessel import richte_skr03_ein

    richte_skr03_ein(sitzung, mandant)
    alle = positionsauswahl(sitzung, mandant, "sales_offer", "steuerschluessel")
    assert alle and all(" · " in z["label"] and z["label"].endswith("%") for z in alle)


def test_lagerplatz_wird_geprueft_gespeichert_und_gelesen(sitzung):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService

    _stamm(sitzung)
    svc = DocflowService(sitzung, TID, "verkauf-1")

    def anlegen(lagerplatz):
        return svc.create_document(DocflowCreateRequest.model_validate({
            "doc_type": "sales_delivery", "doc_number": f"LS-{uuid.uuid4().hex[:6]}", "customer_id": "kd-pa",
            "items": [{"article_number": "PA-1", "quantity": 2, "unit": "dt", "lagerplatz": lagerplatz}]}))

    beleg = anlegen("PA-HL")
    beleg_id = beleg["id"] if isinstance(beleg, dict) else beleg
    meta = sitzung.execute(text("SELECT metadata FROM domain_docflow.document_items WHERE header_id = :h"),
                           {"h": beleg_id}).scalar()
    assert meta == {"lagerplatz": "PA-HL"}
    assert lies_beleg(svc, beleg_id).positionen[0].lagerplatz == "PA-HL"
    for falsch in ("PA-ALT", "NIRGENDS"):
        with pytest.raises(ValidationFailedError, match="Position 1: Lager"):
            anlegen(falsch)


def test_positionsfelder_sind_auswahl_mit_zeilenbezug():
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent("sales_delivery", business_purpose="T", example_prompts=["T"], test_id="t")
    tabelle = next(f for f in next(a for a in definition["actions"] if a["key"] == "bearbeiten")["inputFields"]
                   if f["key"] == "items")
    spalten = {f["key"]: f for f in tabelle["rowFields"]}
    weg = "/api/v1/belege/sales_delivery/positionsauswahl/"
    assert spalten["charge"]["lookupEndpoint"] == weg + "charge?artikel={article_number}"
    assert spalten["unit"]["lookupEndpoint"] == weg + "einheit?artikel={article_number}"
    assert spalten["contract_ref"]["lookupEndpoint"] == weg + "kontrakt?partner={partner}"
    assert spalten["lagerplatz"]["lookupEndpoint"] == weg + "lagerplatz"
    assert all(spalten[k]["type"] == "lookup" and spalten[k]["suggestOnFocus"] for k in
               ("charge", "unit", "contract_ref", "lagerplatz"))


def test_endpunkt_prueft_belegart_feld_und_recht(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import belege
    from app.services import beleg_positionsauswahl

    rechte = []
    monkeypatch.setattr(belege, "verlange", lambda nutzer, recht, art: rechte.append((recht, art)))
    monkeypatch.setattr(beleg_positionsauswahl, "positionsauswahl",
                        lambda db, t, art, feld, q, artikel, partner, limit: [{"value": feld, "artikel": artikel}])
    assert belege.beleg_positionsauswahl("sales_offer", "charge", q="", artikel="A", partner=None, limit=5,
                                         tenant_id="t", db=None, nutzer=object()) == {
        "items": [{"value": "charge", "artikel": "A"}]}
    assert rechte == [("bearbeiten", "sales_offer")]
    for art, feld in (("gibt_es_nicht", "charge"), ("sales_offer", "preis")):
        with pytest.raises(HTTPException):
            belege.beleg_positionsauswahl(art, feld, q="", artikel=None, partner=None, limit=5, tenant_id="t", db=None,
                                          nutzer=object())
