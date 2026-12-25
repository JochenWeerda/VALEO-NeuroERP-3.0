"""PM-11 gegen den gemeinsamen Pruefstand: Loeschsperre bei Bezug, Loeschspur, Vier-Augen-Grundlage.

Laeuft in einer zurueckgerollten Transaktion (Savepoint je Commit des Repositorys).
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core import chargen_freigabe
from app.domains.operations.repository import ChargeRepository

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


def _charge(db: Session, mandant: str) -> tuple[str, str]:
    charge_id, nummer = str(uuid.uuid4()), f"CH-{uuid.uuid4().hex[:10]}"
    db.execute(
        text("INSERT INTO domain_ops.ops_chargen (id, chargen_id, artikel, artikel_id, menge, lagerort, eingang, "
             "tenant_id, status, qualitaetsstatus) VALUES (:id, :nr, 'Weizen', 'A-1', 10, 'Silo 1', :e, :tid, "
             "'erfasst', 'in_pruefung')"),
        {"id": charge_id, "nr": nummer, "e": datetime.now(timezone.utc), "tid": mandant},
    )
    return charge_id, nummer


def _laborauftrag(db: Session, mandant: str, nummer: str) -> None:
    db.execute(
        text("INSERT INTO domain_ops.ops_labor_auftraege (id, chargen_id, labor, tenant_id) "
             "VALUES (:id, :nr, 'LUFA', :tid)"),
        {"id": str(uuid.uuid4()), "nr": nummer, "tid": mandant},
    )


def test_charge_mit_laborauftrag_bleibt_ohne_ihn_loeschbar_mit_spur(db: Session):
    mandant = f"t-{uuid.uuid4().hex[:8]}"
    benutzt_id, benutzt_nr = _charge(db, mandant)
    frei_id, frei_nr = _charge(db, mandant)
    _laborauftrag(db, mandant, benutzt_nr)
    _laborauftrag(db, f"fremd-{uuid.uuid4().hex[:6]}", frei_nr)  # fremder Mandant sperrt nicht

    repo = ChargeRepository(db, mandant)
    with pytest.raises(ValueError, match="Laborauftrag"):
        repo.delete(benutzt_id, akteur="qa-1", grund="Fehlerfassung")
    assert repo.delete(frei_id, akteur="qa-1", grund="Fehlerfassung") is True

    spur = db.execute(
        text("SELECT action, old_value, actor, reason FROM domain_ops.ops_chargen_audit "
             "WHERE tenant_id = :tid AND charge_id = :cid"),
        {"tid": mandant, "cid": frei_id},
    ).fetchall()
    assert [tuple(r) for r in spur] == [("delete", frei_nr, "qa-1", "Fehlerfassung")]
    assert db.execute(text("SELECT 1 FROM domain_ops.ops_chargen WHERE id = :id"), {"id": benutzt_id}).first()


def test_letzter_qualitaetsentscheider_je_charge_im_eigenen_mandanten(db: Session):
    mandant = f"t-{uuid.uuid4().hex[:8]}"
    charge_id, _ = _charge(db, mandant)
    for akteur in ("qa-1", "qa-2"):
        chargen_freigabe.schreibe_audit(db, tenant_id=mandant, charge_id=charge_id,
                                        aktion=chargen_freigabe.QUALITAETSENTSCHEID, alt="in_pruefung",
                                        neu="freigegeben", akteur=akteur, grund="Laborwerte im Rahmen")
    # now() ist der Transaktionsbeginn: die spaetere Entscheidung ausdruecklich spaeter datieren.
    db.execute(text("UPDATE domain_ops.ops_chargen_audit SET created_at = now() + interval '1 minute' "
                    "WHERE tenant_id = :tid AND actor = 'qa-2'"), {"tid": mandant})
    chargen_freigabe.schreibe_audit(db, tenant_id="anderer", charge_id=charge_id,
                                    aktion=chargen_freigabe.QUALITAETSENTSCHEID, alt=None, neu="freigegeben",
                                    akteur="fremd", grund="fremder Mandant")
    assert chargen_freigabe.qualitaetsentscheider(db, tenant_id=mandant, charge_ids=[charge_id]) == {
        charge_id: "qa-2"}
