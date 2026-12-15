"""Lieferadresse und Abladestelle im Beleg (Nutzervorgabe 02.12.2026), gegen den Pruefstand."""
from __future__ import annotations

import json
import os
from datetime import date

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


def _bestand(db) -> None:
    from sqlalchemy import text

    db.execute(text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, matchcode, status, "
        "created_at, updated_at) VALUES ('bp-abl', :t, 'GP-ABL', 'Hof Abel', 'Abel Hof', 'active', now(), now())"),
        {"t": TID})
    db.execute(text(
        "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
        "is_active, created_at, updated_at) VALUES ('kd-abl', :t, 'ABL-1', 'Hof Abel', 'bp-abl', true, now(), now())"),
        {"t": TID})
    for nr, (typ, name, ort, standard) in enumerate([("customer", "Hof Abel", "Aurich", True),
                                                    ("shipping", "Stall Nord", "Wiesmoor", False),
                                                    ("shipping", "Silo Sued", "Ihlow", False)]):
        db.execute(text(
            "INSERT INTO domain_crm.business_partner_addresses (id, partner_id, tenant_id, address_type, name_1, "
            "street, house_number, postal_code, city, country, is_default, created_at, updated_at) VALUES "
            "(:id, 'bp-abl', :t, :typ, :name, 'Weg', :hnr, '26600', :ort, 'DE', :std, now(), now())"),
            {"id": f"adr-{nr}", "t": TID, "typ": typ, "name": name, "hnr": str(nr + 1), "ort": ort, "std": standard})
    # Zuletzt: "Silo Sued" allgemein (23.11.), "Stall Nord" fuer Artikel BA-1 (10.11.).
    for nr, (adresse, tag, artikel) in enumerate([("adr-1", "2026-11-10", "BA-1"), ("adr-2", "2026-11-23", "BA-2")]):
        db.execute(text(
            "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, customer_id, "
            "document_date, bausteine) VALUES (:id, :t, 'sales_delivery', :nr, 'open', 'kd-abl', :tag, CAST(:b AS jsonb))"),
            {"id": f"h-abl{nr}", "t": TID, "nr": f"LS-ABL{nr}", "tag": date.fromisoformat(tag),
             "b": json.dumps({"lieferung": {"abladestelle": adresse}})})
        db.execute(text(
            "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, article_number, quantity) "
            "VALUES (:id, :t, :h, 1, :a, 1)"), {"id": f"i-abl{nr}", "t": TID, "h": f"h-abl{nr}", "a": artikel})


def test_zuletzt_benutzte_abladestelle_steht_oben(sitzung):
    from app.services.beleg_abladestellen import abladestellen

    _bestand(sitzung)
    allgemein = abladestellen(sitzung, TID, "sales_offer", "kd-abl")
    assert [z["value"] for z in allgemein] == ["adr-2", "adr-1", "adr-0"]  # zuletzt, dann frueher, dann Standard
    assert allgemein[0]["label"] == "Silo Sued, Weg 3, 26600 Ihlow · zuletzt 23.11.2026"
    assert allgemein[0]["text"] == "Silo Sued\nWeg 3\n26600 Ihlow"
    fuer_artikel = abladestellen(sitzung, TID, "sales_offer", "kd-abl", artikel="BA-1")
    assert fuer_artikel[0]["value"] == "adr-1" and fuer_artikel[0]["label"].endswith("zuletzt fuer diesen Artikel")
    assert [z["value"] for z in abladestellen(sitzung, TID, "sales_offer", "kd-abl", "wiesm")] == ["adr-1"]
    assert abladestellen(sitzung, TID, "sales_offer", "kd-fremd") == []
    assert abladestellen(sitzung, TID, "sales_offer", None) == []


def test_speichern_schreibt_den_adresstext_und_lehnt_fremde_anschrift_ab(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.services.beleg_abladestellen import abladestelle_aufloesen

    _bestand(sitzung)
    ergebnis = abladestelle_aufloesen(sitzung, TID, "sales_offer", "kd-abl",
                                      {"lieferung": {"abladestelle": "adr-1", "lieferadresse": "alt"}})
    assert ergebnis["lieferung"] == {"abladestelle": "adr-1", "lieferadresse": "Stall Nord\nWeg 2\n26600 Wiesmoor"}
    assert abladestelle_aufloesen(sitzung, TID, "sales_offer", "kd-abl", {"texte": {"betreff": "x"}}) == {
        "texte": {"betreff": "x"}}
    with pytest.raises(ValidationFailedError):
        abladestelle_aufloesen(sitzung, TID, "sales_offer", "kd-anderer", {"lieferung": {"abladestelle": "adr-1"}})


def test_neue_abladestelle_wird_lieferanschrift_am_geschaeftspartner(sitzung):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.services.beleg_abladestellen import abladestelle_anlegen, abladestellen

    _bestand(sitzung)
    neu = abladestelle_anlegen(sitzung, TID, "sales_offer", "kd-abl",
                               {"name_1": "Weide West", "street": "Deich", "house_number": "9", "postal_code": "26632",
                                "city": "Ihlow"})
    assert neu["label"] == "Weide West, Deich 9, 26632 Ihlow"
    typ = sitzung.execute(text("SELECT address_type FROM domain_crm.business_partner_addresses WHERE id = :id"),
                          {"id": neu["value"]}).scalar()
    assert typ == "shipping"
    assert neu["value"] in [z["value"] for z in abladestellen(sitzung, TID, "sales_offer", "kd-abl")]
    with pytest.raises(ValidationFailedError):
        abladestelle_anlegen(sitzung, TID, "sales_offer", "kd-fremd", {"name_1": "x"})


def test_abladestelle_ist_im_belegkopf_eine_auswahl_mit_schnellanlage():
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent("sales_delivery", business_purpose="T", example_prompts=["T"], test_id="t")
    bearbeiten = next(a for a in definition["actions"] if a["key"] == "bearbeiten")
    feld = next(f for f in bearbeiten["inputFields"] if f["key"] == "lieferung__abladestelle")
    assert feld["type"] == "lookup" and feld["minSearchChars"] == 1 and feld["suggestOnFocus"] is True
    assert feld["lookupEndpoint"] == "/api/v1/belege/sales_delivery/abladestellen?partner={partner}"
    assert feld["createEndpoint"] == feld["lookupEndpoint"]
    assert [f["key"] for f in feld["createFields"] if f.get("required")] == ["name_1", "street", "postal_code", "city"]


def test_endpunkte_pruefen_belegart_und_recht(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import belege
    from app.services import beleg_abladestellen

    rechte = []
    monkeypatch.setattr(belege, "verlange", lambda nutzer, recht, art: rechte.append((recht, art)))
    monkeypatch.setattr(beleg_abladestellen, "abladestellen", lambda db, t, art, p, q, a, limit: [{"value": p, "q": q}])
    monkeypatch.setattr(beleg_abladestellen, "abladestelle_anlegen", lambda db, t, art, p, daten: {"value": "neu", **daten})
    assert belege.beleg_abladestellen("sales_offer", partner="kd-1", q="nord", artikel=None, limit=5, tenant_id="t",
                                      db=None, nutzer=object()) == {"items": [{"value": "kd-1", "q": "nord"}]}
    daten = belege._NeueAbladestelle(name_1="Stall", street="Weg", postal_code="26600", city="Aurich")
    neu = belege.beleg_abladestelle_anlegen("sales_offer", daten, partner="kd-1", tenant_id="t", db=None,
                                            nutzer=object())
    assert neu == {"value": "neu", "name_1": "Stall", "street": "Weg", "postal_code": "26600", "city": "Aurich"}
    assert rechte == [("bearbeiten", "sales_offer"), ("bearbeiten", "sales_offer")]
    for aufruf in (lambda: belege.beleg_abladestellen("gibt_es_nicht", partner=None, q="", artikel=None, limit=5,
                                                      tenant_id="t", db=None, nutzer=object()),
                   lambda: belege.beleg_abladestelle_anlegen("gibt_es_nicht", daten, partner="p", tenant_id="t",
                                                             db=None, nutzer=object())):
        with pytest.raises(HTTPException):
            aufruf()
