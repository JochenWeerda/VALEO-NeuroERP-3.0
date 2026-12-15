"""Suchbegriff und Suchschluessel (Nutzervorgabe 02.12.2026): eine Regel, Praefixsuche ueber den Index."""
from __future__ import annotations

import os

import pytest

from app.core.suchbegriff import bilde_suchbegriff, sql_suchschluessel, suchmuster, suchschluessel


@pytest.mark.parametrize(("wert", "schluessel"), [
    ("Müller KG", "muellerkg"), ("MUELLER kg", "muellerkg"), ("Groß & Söhne GbR", "grosssoehnegbr"),
    ("  ", ""), (None, ""), ("Hof 12", "hof12"),
])
def test_suchschluessel_normalisiert(wert, schluessel):
    assert suchschluessel(wert) == schluessel


def test_suchmuster_ist_ein_praefix():
    assert suchmuster("Mül") == "muel%"
    assert suchmuster("  -- ") is None


@pytest.mark.parametrize(("argumente", "erwartet"), [
    ({"name": "Hans Müller", "vorname": "Hans", "nachname": "Müller"}, "Müller Hans"),
    ({"name": "Müller", "rechtsform": "KG"}, "Müller KG"),
    ({"name": "Müller KG", "rechtsform": "KG"}, "Müller KG"),
    ({"name": "Agrar  Nord   eG", "rechtsform": "eG"}, "Agrar Nord eG"),
    ({"name": "Schmidt GbR", "rechtsform": "OHG"}, "Schmidt GbR"),
])
def test_vorschlag_bei_der_anlage(argumente, erwartet):
    assert bilde_suchbegriff(argumente.pop("name"), **argumente) == erwartet


def test_sql_ausdruck_entspricht_der_migration():
    from pathlib import Path

    migration = (Path(__file__).resolve().parents[1] / "alembic/versions/suchbegriff_suchschluessel_20261202.py"
                 ).read_text(encoding="utf-8")
    kompakt = " ".join(migration.split())
    assert " ".join(sql_suchschluessel("matchcode").split()).replace(", ", ",") in kompakt.replace(", ", ",")


@pytest.fixture()
def verbindung():
    from sqlalchemy import create_engine, text

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    motor = create_engine(url)
    with motor.connect() as conn:
        tx = conn.begin()
        try:
            if not conn.execute(text("SELECT 1 FROM information_schema.columns WHERE table_schema='domain_crm' "
                                     "AND table_name='business_partners' AND column_name='suchschluessel'")).first():
                pytest.skip("Migration suchbegriff_suchschluessel_20261202 nicht eingespielt")
            yield conn
        finally:
            tx.rollback()


def test_belegsuche_findet_ueber_suchbegriff_nummer_und_name(verbindung):
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.services.docflow_creation_context import search_partners

    tid = "00000000-0000-0000-0000-000000000001"
    for i, (name, suchbegriff) in enumerate([("Müller KG", None), ("Mueller GbR", "Müller Hof"), ("Schmidt AG", None)]):
        verbindung.execute(text(
            "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, matchcode, status, "
            "created_at, updated_at) VALUES (:p, :t, :n, :name, :mc, 'active', now(), now())"),
            {"p": f"bp-such-{i}", "t": tid, "n": f"GP-SUCHTEST{i}", "name": name, "mc": suchbegriff or name})
        verbindung.execute(text(
            "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
            "is_active, created_at, updated_at) VALUES (:i, :t, :n, :name, :p, true, now(), now())"),
            {"i": f"cu-such-{i}", "t": tid, "n": f"SUCHTEST{100 + i}", "name": name, "p": f"bp-such-{i}"})
    sitzung = Session(bind=verbindung)

    def labels(eingabe):
        return [z["label"] for z in search_partners(sitzung, tid, "sales_order", eingabe, 25) if "SUCHTEST" in z["label"]]

    assert labels("mül") == labels("MUELLER") == ["Müller Hof · SUCHTEST101 · Mueller GbR", "Müller KG · SUCHTEST100 · Müller KG"]
    assert labels("SUCHTEST10") == ["Müller KG · SUCHTEST100 · Müller KG", "Müller Hof · SUCHTEST101 · Mueller GbR",
                                    "Schmidt AG · SUCHTEST102 · Schmidt AG"]
    assert labels("chmid") == ["Schmidt AG · SUCHTEST102 · Schmidt AG"]  # Namensteil (Trigramm) ab 3 Zeichen


def test_praefixsuche_nutzt_den_index(verbindung):
    from sqlalchemy import text

    # Ohne Statistik schaetzt der Planer eine Zeile und nimmt irgendeinen tenant-Index. Mit Bestand und ANALYZE
    # (in der Transaktion, wird zurueckgerollt; sperrt weder Lesen noch Schreiben) muss er den Praefix-Index nehmen.
    tid = "00000000-0000-0000-0000-000000000001"
    verbindung.execute(text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, matchcode, status, "
        "created_at, updated_at) SELECT 'bp-plan-' || g, :t, 'GP-PLAN' || g, 'Name ' || g, md5(g::text), 'active', "
        "now(), now() FROM generate_series(1, 2000) g"), {"t": tid})
    verbindung.execute(text("ANALYZE domain_crm.business_partners"))
    plan = "\n".join(verbindung.execute(text(
        "EXPLAIN SELECT partner_id FROM domain_crm.business_partners WHERE tenant_id = :t "
        "AND suchschluessel LIKE 'muel%' LIMIT 25"), {"t": tid}).scalars())
    assert "ix_business_partners_tenant_suchschluessel" in plan
    assert "~>=~ 'muel'" in plan  # Bereich im Index, kein Filter ueber alle Zeilen des Mandanten


def test_belegsuche_auch_nach_plz_ort_und_vertreter(verbindung):
    """Vorgabe 14.12.2026 (Belegeinstieg wie L3): Kunde suchen auch nach Vertreter, PLZ und Ort."""
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.services.docflow_creation_context import search_partners

    tid = "00000000-0000-0000-0000-000000000001"
    verbindung.execute(text(
        "INSERT INTO domain_shared.crm_vertreter (id, tenant_id, vertreter_nr, name, kuerzel, aktiv, created_at, "
        "updated_at) VALUES ('vt-such', :t, 'V-SUCH7', 'Suchvertreterin', 'SVX', true, now(), now())"), {"t": tid})
    for i, (name, plz, ort, vertreter) in enumerate([("Hof Ahrens", "26759", "Hinte-Suchdorf", "V-SUCH7"),
                                                       ("Hof Behrends", "26760", "Suchdorf", None),
                                                       ("Hof Cassens", "49000", "Anderort", "V-SUCH7")]):
        verbindung.execute(text(
            "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, matchcode, status, "
            "postal_code, city, vertreter_nr, created_at, updated_at) VALUES (:p, :t, :n, :name, :name, 'active', "
            ":plz, :ort, :v, now(), now())"),
            {"p": f"bp-ort-{i}", "t": tid, "n": f"GP-ORTTEST{i}", "name": name, "plz": plz, "ort": ort, "v": vertreter})
        verbindung.execute(text(
            "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
            "is_active, created_at, updated_at) VALUES (:i, :t, :n, :name, :p, true, now(), now())"),
            {"i": f"cu-ort-{i}", "t": tid, "n": f"ORTTEST{100 + i}", "name": name, "p": f"bp-ort-{i}"})
    sitzung = Session(bind=verbindung)

    def labels(eingabe):
        return [z["label"] for z in search_partners(sitzung, tid, "sales_order", eingabe, 25) if "ORTTEST" in z["label"]]

    assert labels("2675") == ["Hof Ahrens · ORTTEST100 · Hof Ahrens · 26759 Hinte-Suchdorf"]  # PLZ-Anfang
    assert labels("suchdorf") == ["Hof Behrends · ORTTEST101 · Hof Behrends · 26760 Suchdorf"]  # Ortsanfang
    vertreter = ["Hof Ahrens · ORTTEST100 · Hof Ahrens · 26759 Hinte-Suchdorf · Vertreter Suchvertreterin",
                 "Hof Cassens · ORTTEST102 · Hof Cassens · 49000 Anderort · Vertreter Suchvertreterin"]
    assert labels("V-SUCH7") == labels("svx") == labels("Suchvertr") == vertreter  # Nummer, Kuerzel, Name
    treffer = search_partners(sitzung, tid, "sales_order", "26760", 25)
    assert [(z["plz"], z["ort"]) for z in treffer if z["nummer"] == "ORTTEST101"] == [("26760", "Suchdorf")]


def test_plz_und_ortssuche_nutzen_den_index(verbindung):
    from sqlalchemy import text

    tid = "00000000-0000-0000-0000-000000000001"
    verbindung.execute(text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, postal_code, "
        "city, created_at, updated_at) SELECT 'bp-po-' || g, :t, 'GP-PO' || g, 'Name ' || g, 'active', "
        "lpad((g * 37 % 99999)::text, 5, '0'), 'Ort ' || md5(g::text), now(), now() FROM generate_series(1, 2000) g"),
        {"t": tid})
    verbindung.execute(text("ANALYZE domain_crm.business_partners"))

    def plan(bedingung: str) -> str:
        return "\n".join(verbindung.execute(text(
            "EXPLAIN SELECT partner_id FROM domain_crm.business_partners WHERE tenant_id = :t AND " + bedingung +
            " LIMIT 25"), {"t": tid}).scalars())

    assert "ix_business_partners_tenant_plz" in plan("postal_code LIKE '267%'")
    assert "ix_business_partners_tenant_ort" in plan("lower(city) LIKE 'ort a%'")


@pytest.mark.parametrize(("belegart", "route"), [("sales_offer", "/crm/kunden/neu"),
                                                  ("purchase_order", "/einkauf/lieferanten/neu")])
def test_belegsuche_bietet_die_neuanlage_mit_ruecksprung(belegart, route):
    from app.core.beleg_maske_parent import build_beleg_maske_parent

    definition = build_beleg_maske_parent(belegart, business_purpose="Test", example_prompts=["Test"], test_id="t")
    quelle = definition["creation"]["dataSources"][0]
    assert quelle["key"] == "partner" and quelle["createRoute"] == route and quelle["createLabel"]


def test_anlagemasken_fuehren_den_suchbegriff():
    from app.core.screen_definitions import build_crm_customer_360_screen_definition, get_screen_definition

    kunde = build_crm_customer_360_screen_definition()["creation"]["fields"]
    lieferant = get_screen_definition("einkauf/supplier")["creation"]["fields"]
    for felder in (kunde, lieferant):
        assert any(f["key"] == "suchbegriff" and not f.get("required") for f in felder)


def test_lieferantenanlage_gibt_den_suchbegriff_dem_geschaeftspartner(monkeypatch):
    from unittest.mock import MagicMock

    from app.services import business_partner_service, procurement_service

    gesehen: dict = {}

    def partner_fuer_rolle(self, rolle, **kwargs):
        gesehen.update(rolle=rolle, **kwargs)
        return "bp-1"

    monkeypatch.setattr(business_partner_service.BusinessPartnerService, "partner_fuer_rolle", partner_fuer_rolle)
    zeilen: list = []
    modell = MagicMock(side_effect=lambda **spalten: zeilen.append(spalten) or MagicMock(
        id="lf-1", lieferantennummer="L-1", firmenname="Agrar Nord eG"))
    monkeypatch.setattr(procurement_service, "EinkaufLieferant", modell)
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    procurement_service.ProcurementService(db, "t1").create_lieferant(
        {"lieferantennummer": "L-1", "firmenname": "Agrar Nord eG", "suchbegriff": "  Agrar Nord Hof  "})
    assert gesehen["rolle"] == "lieferant" and gesehen["suchbegriff"] == "Agrar Nord Hof"
    assert "suchbegriff" not in zeilen[0]  # gehoert dem Geschaeftspartner, nicht der Lieferantenzeile
