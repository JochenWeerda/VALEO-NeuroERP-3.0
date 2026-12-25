"""LO-03: Die Zielkoordinate eines Tourstopps kommt nur aus einer Kundenzeile des eigenen Mandanten.

``public.kunden_geo`` hat keinen Mandanten und haengt an ``public.kunden.kunden_nr``. Kundennummern sind je
Mandant vergeben: Fuehrt Mandant A dieselbe Nummer wie ein Kunde von Mandant B, lieferte ``_zielort_lesen``
B's Koordinate. Gegen den gemeinsamen Pruefstand in einer zurueckgerollten Transaktion.
"""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.domains.logistik.strecke import _zielort_lesen
from test_crm360_kunde_wird_gefunden import _BP_FLAGS

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture()
def db():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                yield session
        finally:
            transaktion.rollback()
    engine.dispose()


def _partner(db: Session, mandant: str, nr: str) -> str:
    partner_id = str(uuid.uuid4())
    flags = [f for f in _BP_FLAGS if f != "is_customer"]
    db.execute(
        text(
            "INSERT INTO domain_crm.business_partners "
            f"(partner_id, tenant_id, partner_number, name_1, status, is_customer, {', '.join(flags)}) "
            f"VALUES (:pid, :tid, :pn, 'Hof', 'active', TRUE, {', '.join('FALSE' for _ in flags)})"
        ),
        {"pid": partner_id, "tid": mandant, "pn": f"BP-{nr}"},
    )
    return partner_id


def _kunde(db: Session, mandant: str, nr: str, partner_id: str | None) -> str:
    kunden_id = str(uuid.uuid4())
    db.execute(
        text(
            "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
            "address, postal_code, city) VALUES (:id, :tid, :nr, 'Hof', :pid, 'Dorfstr. 1', '26789', 'Leer')"
        ),
        {"id": kunden_id, "tid": mandant, "nr": nr, "pid": partner_id},
    )
    return kunden_id


def test_fremde_koordinate_bei_gleicher_kundennummer(db) -> None:
    mandant_a, mandant_b = f"geo-a-{uuid.uuid4().hex[:6]}", f"geo-b-{uuid.uuid4().hex[:6]}"
    for mandant in (mandant_a, mandant_b):
        db.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:id, :id) ON CONFLICT (id) DO NOTHING"),
                   {"id": mandant})
    nr = f"G{uuid.uuid4().hex[:8].upper()}"
    partner_b = _partner(db, mandant_b, nr)
    db.execute(text("INSERT INTO public.kunden (kunden_nr, name1, business_partner_id) VALUES (:nr, 'Hof B', :pid)"),
               {"nr": nr, "pid": partner_b})
    db.execute(text("INSERT INTO public.kunden_geo (kunden_nr, lat, lon, precision) VALUES (:nr, 53.23, 7.45, 'address')"),
               {"nr": nr})
    kunde_b = _kunde(db, mandant_b, nr, partner_b)
    kunde_a = _kunde(db, mandant_a, nr, None)  # Mandant A fuehrt zufaellig dieselbe Nummer

    eigen = _zielort_lesen(db, mandant_b, kunde_b)
    assert (eigen["lat"], eigen["lng"]) == (53.23, 7.45)
    fremd = _zielort_lesen(db, mandant_a, kunde_a)
    assert (fremd["lat"], fremd["lng"]) == (None, None)
    assert fremd["address"] == "Dorfstr. 1, 26789, Leer"  # Adresse aus dem eigenen Stamm bleibt
