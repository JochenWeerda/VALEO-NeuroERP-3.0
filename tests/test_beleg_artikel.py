"""Artikel in der Belegposition: Auswahl und Vorbelegung (Nutzervorgabe 02.12.2026), gegen den Pruefstand."""
from __future__ import annotations

import os
from datetime import date

import pytest

TID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture()
def verbindung():
    from sqlalchemy import create_engine, text

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            if not conn.execute(text("SELECT 1 FROM pg_indexes WHERE indexname = 'ix_articles_tenant_nr_praefix'")).first():
                pytest.skip("Migration beleg_artikel_indizes_20261203 nicht eingespielt")
            yield conn
        finally:
            tx.rollback()


def _bestand(conn) -> None:
    from sqlalchemy import text

    conn.execute(text(
        "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, suchbegriff, unit, sales_price, "
        "purchase_price, steuerschluessel_verkauf, chargenpflicht, lagerorte, is_active) VALUES "
        "('art-t1', :t, 'BA-4711', 'Milchleistungsfutter 18/4', 'Mueller MLF', 'dt', 32.5, 25, '1', TRUE, '[\"MAIN\"]', TRUE),"
        "('art-t2', :t, 'BA-4712', 'Mineralfutter Rind', NULL, 'kg', 1.2, 0.8, '1', FALSE, '[]', TRUE)"), {"t": TID})
    conn.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                      "VALUES ('wh-t1', :t, 'HL-T', 'Hauptlager Test')"), {"t": TID})
    conn.execute(text(
        "INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, mhd, "
        "initial_qty, current_qty, unit, status) VALUES "
        "('lot-t1', :t, 'art-t1', 'wh-t1', 'CH-SPAET', '2027-06-01', 10, 10, 'dt', 'AKTIV'),"
        "('lot-t2', :t, 'art-t1', 'wh-t1', 'CH-FRUEH', '2027-01-15', 5, 5, 'dt', 'AKTIV'),"
        "('lot-t3', :t, 'art-t1', 'wh-t1', 'CH-LEER', '2026-12-31', 5, 0, 'dt', 'AKTIV')"), {"t": TID})
    for nr, (art, preis, tag) in enumerate([("sales_invoice", 31.0, "2026-10-01"), ("sales_invoice", 30.0, "2026-11-20"),
                                            ("sales_offer", 29.5, "2026-11-25"), ("purchase_invoice", 24.0, "2026-11-01")]):
        conn.execute(text(
            "INSERT INTO domain_docflow.document_headers (id, tenant_id, doc_type, doc_number, status, customer_id, "
            "supplier_id, document_date) VALUES (:id, :t, :art, :nr, 'open', :kunde, :lief, :tag)"),
            {"id": f"h-t{nr}", "t": TID, "art": art, "nr": f"T-{nr}", "tag": date.fromisoformat(tag),
             "kunde": None if art.startswith("purchase") else "kd-t1", "lief": "lf-t1" if art.startswith("purchase") else None})
        conn.execute(text(
            "INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, article_number, "
            "quantity, unit, unit_price, discount_percent) VALUES (:id, :t, :h, 1, 'BA-4711', 1, 'dt', :p, 2)"),
            {"id": f"i-t{nr}", "t": TID, "h": f"h-t{nr}", "p": preis})


def test_artikelauswahl_nach_suchbegriff_nummer_und_name(verbindung):
    from sqlalchemy.orm import Session

    from app.services.beleg_artikel import suche_artikel

    _bestand(verbindung)
    sitzung = Session(bind=verbindung)

    def nummern(eingabe):
        return [z["value"] for z in suche_artikel(sitzung, TID, eingabe) if z["value"].startswith("BA-47")]

    assert nummern("müller") == ["BA-4711"]          # Suchbegriff, Umlaut egal
    assert nummern("BA-471") == ["BA-4711", "BA-4712"]  # Nummern-Praefix
    assert nummern("mineral") == ["BA-4712"]           # ohne Suchbegriff: Bezeichnung als Suchschluessel
    treffer = next(z for z in suche_artikel(sitzung, TID, "BA-4711"))
    assert treffer["label"] == "Mueller MLF · BA-4711 · Milchleistungsfutter 18/4" and treffer["einheit"] == "dt"


def test_vorbelegung_fuellt_aus_stamm_chargen_und_letzten_preisen(verbindung):
    from sqlalchemy.orm import Session

    from app.services.beleg_artikel import vorbelegung

    _bestand(verbindung)
    daten = vorbelegung(Session(bind=verbindung), TID, "sales_delivery", "BA-4711", "kd-t1")
    assert daten["description"] == "Milchleistungsfutter 18/4" and daten["unit"] == "dt" and daten["tax_code"] == "1"
    assert daten["chargenpflicht"] is True
    assert [c["charge"] for c in daten["chargen"]] == ["CH-FRUEH", "CH-SPAET"]  # FEFO, leere Charge nicht
    assert daten["charge"] == "CH-FRUEH" and daten["lagerplatz"] == "HL-T"
    assert daten["letzter_preis_erhalten"]["preis"] == 30.0 and daten["letzter_preis_erhalten"]["beleg_nr"] == "T-1"
    assert daten["letzter_preis_angeboten"]["preis"] == 29.5


def test_vorbelegung_einkauf_und_ohne_charge(verbindung):
    from sqlalchemy.orm import Session

    from app.services.beleg_artikel import vorbelegung

    _bestand(verbindung)
    sitzung = Session(bind=verbindung)
    einkauf = vorbelegung(sitzung, TID, "purchase_order", "BA-4711", "lf-t1")
    assert einkauf["letzter_preis_erhalten"]["preis"] == 24.0 and einkauf["letzter_preis_angeboten"] is None
    ohne = vorbelegung(sitzung, TID, "sales_offer", "BA-4712", "kd-fremd")
    assert ohne["chargen"] == [] and ohne["charge"] is None and ohne["letzter_preis_erhalten"] is None
    assert vorbelegung(sitzung, TID, "sales_offer", "GIBT-ES-NICHT", None) is None


def test_artikelfeld_der_position_ist_eine_auswahl_mit_vorbelegung():
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent("sales_offer", business_purpose="T", example_prompts=["T"], test_id="t")
    bearbeiten = next(a for a in definition["actions"] if a["key"] == "bearbeiten")
    zeile = next(f for f in bearbeiten["inputFields"] if f["key"] == "items")["rowFields"]
    artikel = next(f for f in zeile if f["key"] == "article_number")
    assert artikel["type"] == "lookup"
    # Mit Partner: seine Artikel zuerst (Belegeinstieg wie L3, Vorgabe 14.12.2026).
    assert artikel["lookupEndpoint"] == "/api/v1/belege/sales_offer/artikel-auswahl?partner={partner}"
    assert artikel["fillEndpoint"] == "/api/v1/belege/sales_offer/artikel-vorbelegung"


def _endpunkt_umgebung(monkeypatch, *, preisrecht: bool, daten: dict | None):
    from app.api.v1.endpoints import belege
    from app.services import beleg_artikel

    monkeypatch.setattr(belege, "verlange", lambda nutzer, recht, art: None)
    monkeypatch.setattr(belege, "darf", lambda nutzer, recht, art: preisrecht if recht == "preise" else True)
    monkeypatch.setattr(beleg_artikel, "vorbelegung", lambda *a, **k: None if daten is None else dict(daten))
    return belege


_DATEN = {"artikel_id": "art-1", "article_number": "A-1", "stammpreis": 25.0, "mit_preisen": True,
          "letzter_preis_erhalten": {"preis": 24.0, "rabatt_prozent": 1.0}, "letzter_preis_angeboten": None}


@pytest.mark.asyncio
async def test_vorbelegung_ohne_preisrecht_nennt_keine_preise(monkeypatch):
    belege = _endpunkt_umgebung(monkeypatch, preisrecht=False, daten=_DATEN)
    antwort = await belege.beleg_artikel_vorbelegung("sales_offer", artikel="A-1", partner="kd-1", menge=1, waehrung=None,
                                                     tenant_id="t", db=None, nutzer=object())
    assert antwort["preis"] is None and antwort["stammpreis"] is None and antwort["letzter_preis_erhalten"] is None


@pytest.mark.asyncio
async def test_vorbelegung_verkauf_nutzt_die_preiskaskade(monkeypatch):
    from decimal import Decimal
    from types import SimpleNamespace

    from app.api.v1.endpoints import pricing

    belege = _endpunkt_umgebung(monkeypatch, preisrecht=True, daten=_DATEN)
    aufrufe = []

    async def kaskade(**kwargs):
        aufrufe.append(kwargs)
        return SimpleNamespace(list_price=Decimal("32.50"), discount=Decimal("3"), source="price_list")

    monkeypatch.setattr(pricing, "calculate_price", kaskade)
    antwort = await belege.beleg_artikel_vorbelegung("sales_offer", artikel="A-1", partner="kd-1", menge=4, waehrung=None,
                                                     tenant_id="t", db=None, nutzer=object())
    assert antwort["preis"] == {"unit_price": 32.5, "discount_percent": 3.0, "quelle": "price_list"}
    assert aufrufe[0]["article_id"] == "art-1" and aufrufe[0]["customer_id"] == "kd-1"
    assert aufrufe[0]["quantity"] == Decimal("4")


@pytest.mark.asyncio
async def test_vorbelegung_nennt_keinen_preis_wenn_die_kaskade_scheitert(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import pricing

    belege = _endpunkt_umgebung(monkeypatch, preisrecht=True, daten=_DATEN)

    async def kaskade(**kwargs):
        raise HTTPException(503, "Preisliste nicht lesbar")

    monkeypatch.setattr(pricing, "calculate_price", kaskade)
    antwort = await belege.beleg_artikel_vorbelegung("sales_offer", artikel="A-1", partner=None, menge=1, waehrung=None,
                                                     tenant_id="t", db=None, nutzer=object())
    assert antwort["preis"]["unit_price"] is None and antwort["preis"]["fehler"] == "Preisliste nicht lesbar"


@pytest.mark.asyncio
async def test_vorbelegung_einkauf_letzter_einkaufspreis_sonst_stamm(monkeypatch):
    belege = _endpunkt_umgebung(monkeypatch, preisrecht=True, daten=_DATEN)
    antwort = await belege.beleg_artikel_vorbelegung("purchase_order", artikel="A-1", partner="lf-1", menge=1, waehrung=None,
                                                     tenant_id="t", db=None, nutzer=object())
    assert antwort["preis"] == {"unit_price": 24.0, "discount_percent": 1.0, "quelle": "letzter_einkauf"}
    belege = _endpunkt_umgebung(monkeypatch, preisrecht=True, daten={**_DATEN, "letzter_preis_erhalten": None})
    antwort = await belege.beleg_artikel_vorbelegung("purchase_order", artikel="A-1", partner="lf-1", menge=1, waehrung=None,
                                                     tenant_id="t", db=None, nutzer=object())
    assert antwort["preis"] == {"unit_price": 25.0, "discount_percent": 0, "quelle": "stamm"}


@pytest.mark.asyncio
async def test_vorbelegung_unbekannter_artikel_und_belegart(monkeypatch):
    from fastapi import HTTPException

    belege = _endpunkt_umgebung(monkeypatch, preisrecht=True, daten=None)
    for art in ("sales_offer", "gibt_es_nicht"):
        with pytest.raises(HTTPException) as fehler:
            await belege.beleg_artikel_vorbelegung(art, artikel="X", partner=None, menge=1, waehrung=None, tenant_id="t", db=None,
                                                   nutzer=object())
        assert fehler.value.status_code == 404


def test_artikelauswahl_endpunkt(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import belege
    from app.services import beleg_artikel

    monkeypatch.setattr(belege, "verlange", lambda nutzer, recht, art: None)
    monkeypatch.setattr(beleg_artikel, "suche_artikel", lambda db, t, q, limit, **bezug: [
        {"value": q, "limit": limit, **bezug}])
    assert belege.beleg_artikel_auswahl("sales_offer", q="mlf", limit=5, partner=" kunde-1 ", tenant_id="t", db=None,
                                        nutzer=object()) == {"items": [{"value": "mlf", "limit": 5,
                                                                        "partner_spalte": "customer_id",
                                                                        "partner": "kunde-1"}]}
    with pytest.raises(HTTPException):
        belege.beleg_artikel_auswahl("gibt_es_nicht", q="", limit=5, partner=None, tenant_id="t", db=None,
                                     nutzer=object())
