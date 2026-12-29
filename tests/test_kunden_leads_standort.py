"""Register "Leads und Standort" der Kundenakte (M4 CRM-Paritaet, 24.12.2026).

Leads gehoeren zum Kunden ueber ihre Qualifizierung als Opportunity dieses Kunden; Lead und Opportunity im Mandanten.
Standort: Anschrift aus dem Profil, Koordinaten aus kunden_geo; ohne Geokodierung "nicht geokodiert".
"""
import os
import uuid
from datetime import datetime, timezone

import pytest

from app.services import kunden_leads_standort as ls

DB_URL = os.environ.get("DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_neuro_erp")


def test_lead_zeile_uebersetzt_status_und_betrag():
    zeile = ls.lead_zeile({"id": "L1", "company": "Hof Nord", "contact_person": None, "source": "Messe",
                           "potential": "12500.5", "status": "QUALIFIED", "stage": "QUALIFIZIERT",
                           "opportunity": "Hof Nord", "created_at": datetime(2026, 12, 1, 9, tzinfo=timezone.utc)})
    assert zeile == {"id": "L1", "firma": "Hof Nord", "ansprechpartner": "", "quelle": "Messe",
                     "potenzial": "12.500,50 EUR", "status": "Qualifiziert", "opportunity": "Hof Nord",
                     "phase": "QUALIFIZIERT", "angelegt": "2026-12-01"}


def test_standort_mit_und_ohne_koordinaten():
    profil = {"address": "Deichweg 3", "postal_code": "26789", "city": "Leer"}
    ohne = ls.standort_zeile(profil, None)
    assert (ohne["anschrift"], ohne["genauigkeit"], ohne["breite"], ohne["karte"]) == (
        "Deichweg 3, 26789 Leer", "nicht geokodiert", "", "")
    mit = ls.standort_zeile(profil, {"lat": 53.2311, "lon": 7.4612, "precision": "address", "source": "nominatim_address",
                                     "geocoded_at": datetime(2026, 6, 4, tzinfo=timezone.utc)})
    assert (mit["breite"], mit["laenge"], mit["genauigkeit"], mit["stand"]) == (
        "53.231100", "7.461200", "Adresse", "2026-06-04")
    assert mit["karte"].startswith("https://www.openstreetmap.org/?mlat=53.231100&mlon=7.461200")
    unsinn = ls.standort_zeile(profil, {"lat": 123.0, "lon": 7.0, "precision": "place"})
    assert unsinn["genauigkeit"] == "nicht geokodiert"


def test_akte_hat_register_leads_und_standort():
    from app.core.screen_definitions import build_crm_customer_360_screen_definition

    definition = build_crm_customer_360_screen_definition()
    tab = next(t for t in definition["tabs"] if t["key"] == "leads_standort")
    assert [t["label"] for t in tab["tables"]] == ["Leads", "Standort"] and tab["lazy"]
    assert tab["tables"][0]["rowRouteTemplate"] == "/crm/lead/{id}"
    assert tab["tables"][1]["map"] == {"latField": "breite", "lonField": "laenge", "labelField": "anschrift"}
    quellen = {q["key"]: q["endpoint"] for q in definition["dataSources"]}
    assert quellen["leads"] == "/api/v1/crm/customers/{entity_id}/leads"
    assert quellen["standort"] == "/api/v1/crm/customers/{entity_id}/standort"


@pytest.fixture()
def db():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    try:
        engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
        verbindung = engine.connect()
        verbindung.execute(text("SELECT 1"))
        verbindung.rollback()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    transaktion = verbindung.begin()
    sitzung = Session(bind=verbindung)
    try:
        yield sitzung
    finally:
        sitzung.close()
        transaktion.rollback()
        verbindung.close()


@pytest.mark.integration
def test_leads_nur_ueber_opportunity_des_kunden_und_im_mandanten(db):
    from sqlalchemy import text

    mandant, fremd = str(uuid.uuid4()), str(uuid.uuid4())
    kunde, anderer = str(uuid.uuid4()), str(uuid.uuid4())

    def opportunity(tid, kunden_id):
        oid = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_crm.crm_opportunities (id, tenant_id, customer_id, title, stage, status) "
                        "VALUES (:id, :tid, :k, 'Saatgut 2027', 'QUALIFIZIERT', 'aktiv')"),
                   {"id": oid, "tid": tid, "k": kunden_id})
        return oid

    def lead(tid, firma, opp):
        db.execute(text("INSERT INTO domain_crm.crm_leads (id, tenant_id, company, status, potential, "
                        "qualified_opportunity_id, created_at, updated_at) "
                        "VALUES (:id, :tid, :f, 'QUALIFIED', 1000, :o, now(), now())"),
                   {"id": str(uuid.uuid4()), "tid": tid, "f": firma, "o": opp})

    lead(mandant, "Hof Nord", opportunity(mandant, kunde))
    lead(mandant, "Hof Sued", opportunity(mandant, anderer))
    lead(fremd, "Fremdhof", opportunity(fremd, kunde))
    lead(mandant, "Ohne Opportunity", None)
    # Lead im Mandanten, Opportunity im fremden Mandanten mit gleicher Kunden-ID: gehoert nicht dazu.
    lead(mandant, "Querverweis", opportunity(fremd, kunde))
    assert [z["firma"] for z in ls.leads(db, mandant, kunde)] == ["Hof Nord"]


class _Ergebnis:
    def __init__(self, zeilen):
        self._zeilen = zeilen

    def mappings(self):
        return self

    def all(self):
        return self._zeilen

    def first(self):
        return self._zeilen[0] if self._zeilen else None


class _FakeDb:
    def __init__(self, zeilen):
        self.zeilen = zeilen
        self.parameter = []

    def execute(self, _sql, parameter):
        self.parameter.append(parameter)
        return _Ergebnis(self.zeilen)


def test_betrag_leer_bleibt_leer():
    assert ls._betrag(None) == "" and ls._betrag("") == ""


def test_standort_liest_geo_nur_mit_kundennummer():
    profil = {"address": "Deichweg 3", "postal_code": "26789", "city": "Leer"}
    db = _FakeDb([{"lat": 53.2, "lon": 7.4, "precision": "place", "source": "x", "geocoded_at": None}])
    assert ls.standort(db, profil, "K-1")[0]["breite"] == "53.200000"
    assert db.parameter == [{"nr": "K-1"}]
    leer = _FakeDb([])
    assert ls.standort(leer, profil, "K-2")[0]["genauigkeit"] == "nicht geokodiert"
    ohne_nr = _FakeDb([])
    assert ls.standort(ohne_nr, profil, None)[0]["genauigkeit"] == "nicht geokodiert"
    assert ohne_nr.parameter == []


def test_endpunkte_leads_und_standort(monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import crm_360_sql
    from app.api.v1.endpoints import customer_master_profile as ep

    monkeypatch.setattr(crm_360_sql, "_kunde_finden",
                        lambda _db, cid, _tid: {"id": "u-1", "kunden_nr": "K-1"} if cid == "da" else None)
    monkeypatch.setattr(ep, "read_profile", lambda _db, _tid, _cid: {"address": "Weg 1", "city": "Leer"})
    db = _FakeDb([{"id": "L1", "company": "Hof", "status": "NEW"}])
    assert ep.customer_leads("da", db=db, tenant_id="t1")[0]["firma"] == "Hof"
    assert db.parameter == [{"tid": "t1", "kunde": "u-1"}]
    with pytest.raises(HTTPException) as fehler:
        ep.customer_leads("weg", db=_FakeDb([]), tenant_id="t1")
    assert fehler.value.status_code == 404
    zeile = ep.customer_standort("weg", db=_FakeDb([]), tenant_id="t1")[0]
    assert (zeile["anschrift"], zeile["genauigkeit"]) == ("Weg 1, Leer", "nicht geokodiert")
