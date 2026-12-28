"""Partner-Suche zeigt nur Kunden, Lieferanten und Leads des eigenen Mandanten (Befund 25.12.2026).

``/crm/partner-suche`` holte den Mandanten aus dem Token, filterte aber keine der drei Quellen danach: Leads und
Lieferanten fremder Mandanten erschienen in der Suche. Gegen den Pruefstand, zurueckgerollt.
"""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.api.v1.endpoints.crm_partner_suche import partner_suche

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


def _lead(db: Session, mandant: str, firma: str) -> None:
    db.execute(text("INSERT INTO domain_crm.crm_leads (id, company, status, tenant_id) VALUES (:id, :f, 'new', :tid)"),
               {"id": str(uuid.uuid4()), "f": firma, "tid": mandant})


def _lieferant(db: Session, mandant: str, firma: str) -> None:
    db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname) "
                    "VALUES (:id, :tid, :nr, :f)"),
               {"id": str(uuid.uuid4()), "tid": mandant, "nr": f"L-{uuid.uuid4().hex[:8]}", "f": firma})


def test_suche_bleibt_im_eigenen_mandanten(db: Session):
    eigen, fremd = f"ps-{uuid.uuid4().hex[:8]}", f"ps-{uuid.uuid4().hex[:8]}"
    marke = uuid.uuid4().hex[:8]
    _lead(db, eigen, f"Hof Eigen {marke}")
    _lead(db, fremd, f"Hof Fremd {marke}")
    _lieferant(db, eigen, f"Muehle Eigen {marke}")
    _lieferant(db, fremd, f"Muehle Fremd {marke}")

    namen = {t["name"] for t in partner_suche(q=marke, limit=30, db=db, tenant_id=eigen)}
    assert namen == {f"Hof Eigen {marke}", f"Muehle Eigen {marke}"}
    assert {t["name"] for t in partner_suche(q=marke, limit=30, db=db, tenant_id=fremd)} == {
        f"Hof Fremd {marke}", f"Muehle Fremd {marke}"}
