"""KS-01 gegen den gemeinsamen Pruefstand: Auswahl im eigenen Mandanten, Anlage ueber POST /kontrakte.

Mini-App mit den echten Routern; Mandant fest, Datenbank in einer zurueckgerollten Transaktion.
"""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.v1.endpoints import kontrakte, kontrakte_auswahl
from app.core.database import get_db
from test_crm360_kunde_wird_gefunden import _BP_FLAGS
from testgrenze import ersetze_mandant, ersetze_nutzer, pruefstand_erlaubt

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")


@pytest.fixture()
def db():
    if not DB_URL:
        pytest.fail("TEST_DATABASE_URL fehlt (gemeinsamer Pruefstand)")
    assert pruefstand_erlaubt(make_url(DB_URL)), "nur gegen den Pruefstand"
    engine = create_engine(DB_URL, connect_args={"connect_timeout": 5})
    with engine.connect() as verbindung:
        transaktion = verbindung.begin()
        try:
            with Session(bind=verbindung, join_transaction_mode="create_savepoint") as session:
                yield session
        finally:
            transaktion.rollback()
    engine.dispose()


def _mandant(db: Session) -> str:
    mandant = f"ks-{uuid.uuid4().hex[:8]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name) VALUES (:id, :id)"), {"id": mandant})
    return mandant


def _partner(db: Session, mandant: str, name: str) -> str:
    partner_id = str(uuid.uuid4())
    flags = [f for f in _BP_FLAGS if f != "is_supplier"]
    db.execute(
        text("INSERT INTO domain_crm.business_partners "
             f"(partner_id, tenant_id, partner_number, name_1, status, city, is_supplier, {', '.join(flags)}) "
             f"VALUES (:pid, :tid, :pn, :name, 'active', 'Leer', TRUE, {', '.join('FALSE' for _ in flags)})"),
        {"pid": partner_id, "tid": mandant, "pn": f"L-{uuid.uuid4().hex[:6]}", "name": name},
    )
    return partner_id


def _artikel(db: Session, mandant: str, name: str) -> str:
    artikel_id = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name) "
                    "VALUES (:id, :tid, :nr, :name)"),
               {"id": artikel_id, "tid": mandant, "nr": f"A-{uuid.uuid4().hex[:6]}", "name": name})
    return artikel_id


def _client(db: Session, mandant: str) -> TestClient:
    app = FastAPI()
    app.include_router(kontrakte_auswahl.router, prefix="/api/v1")
    app.include_router(kontrakte.router, prefix="/api/v1")
    ersetze_nutzer(app, "KONTRAKT_BEARBEITEN")
    ersetze_mandant(app, mandant)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_auswahl_zeigt_nur_den_eigenen_mandanten(db: Session):
    eigen, fremd = _mandant(db), _mandant(db)
    marke = uuid.uuid4().hex[:8]
    partner = _partner(db, eigen, f"Muehle {marke}")
    _partner(db, fremd, f"Muehle {marke} fremd")
    artikel = _artikel(db, eigen, f"Weizen {marke}")
    _artikel(db, fremd, f"Weizen {marke} fremd")
    client = _client(db, eigen)

    partner_treffer = client.get("/api/v1/kontrakte/auswahl/partner", params={"q": marke}).json()["items"]
    assert [t["value"] for t in partner_treffer] == [partner]
    assert "Lieferant" in partner_treffer[0]["label"]
    artikel_treffer = client.get("/api/v1/kontrakte/auswahl/artikel", params={"q": marke}).json()["items"]
    assert [t["value"] for t in artikel_treffer] == [artikel]


def test_anlage_vergibt_nummer_und_legt_positionen_an(db: Session):
    mandant = _mandant(db)
    partner = _partner(db, mandant, "Hof Janssen")
    artikel = _artikel(db, mandant, "Weizen B")
    client = _client(db, mandant)
    eingabe = {"contract_type": "EINKAUF", "party_id": partner, "contract_date": "2026-12-25",
               "quantity_type": "GESAMTKONTRAKT", "total_quantity": 500, "unit": "dt", "status": "OFFEN",
               "lines": [{"position_no": 1, "article_id": artikel, "qty_contract": 500, "unit_price": 21.5,
                          "price_unit": "EUR/dt"}]}
    r = client.post("/api/v1/kontrakte", json=eingabe)
    assert r.status_code == 200, r.text
    kontrakt = r.json()
    assert kontrakt["contract_id"] and kontrakt["contract_no"].startswith("EIN-")
    positionen = db.execute(text("SELECT article_id, qty_contract FROM domain_ops.kon_contract_line "
                                 "WHERE contract_id = :id AND tenant_id = :tid"),
                            {"id": kontrakt["contract_id"], "tid": mandant}).fetchall()
    assert [(p[0], float(p[1])) for p in positionen] == [(artikel, 500.0)]


def test_auswahl_verlangt_die_anlagerolle(db: Session):
    mandant = _mandant(db)
    app = FastAPI()
    app.include_router(kontrakte_auswahl.router, prefix="/api/v1")
    ersetze_nutzer(app, "KONTRAKT_LESEN")
    ersetze_mandant(app, mandant)
    app.dependency_overrides[get_db] = lambda: db
    assert TestClient(app).get("/api/v1/kontrakte/auswahl/partner").status_code == 403
