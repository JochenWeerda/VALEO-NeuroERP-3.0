"""LG-05 (27.12.2026): gleichzeitige Bestandsbuchungen ueber verschiedene Wege buchen kein Lager negativ.

Bis dahin sperrte die Umlagerung nur ihren eigenen Beleg. Zwei Umlagerungen aus demselben Quelllager - oder eine
Umlagerung und ein Abgang ueber den Buchungsdienst - lasen denselben Saldo, bestanden beide die Pruefung und buchten
den Bestand gemeinsam negativ. Jetzt sperrt jeder Buchungsweg das Lager vor dem Lesen des Saldos
(``app/services/bestandssperre.py``).

Die Wettlaeufe sind erzwungen: ``current_stock`` wartet nach dem Lesen, beide Buchungen starten gleichzeitig.
Gegen den alten Stand schlaegt der Wettlauf Umlagerung gegen Abgang fehl (beide gebucht, Lager -2). Zwei Umlagerungen
desselben Artikels serialisierte schon die Artikelzeilensperre der Umlagerung; der Test haelt das fest, damit die
Sperre beim Umbau nicht verloren geht. Der Abgang ohne Charge zeigte zugleich, dass die Umlagerung nur den Saldo
ihrer Charge pruefte - jetzt auch den Eigenbestand des Artikels im Quelllager.
"""
import asyncio
import os
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

import app.api.v1.endpoints.warehouse_transfers as transfers
import app.services.inventory_stock_balance as saldo
from app.domains.inventory.application.services.inventory_service import InventoryService
from app.infrastructure.models import WarehouseTransfer, WarehouseTransferLine
from testgrenze import pruefstand_erlaubt

pytestmark = pytest.mark.needs_live_db
_RICHTUNG = saldo.direction_sql()


@pytest.fixture
def engine(require_db):
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(engine.url)
    yield engine
    engine.dispose()


@pytest.fixture
def lager(engine):
    """Mandant mit Quell- und Ziellager; im Quelllager 6 kg Charge C1."""
    ids = {k: str(uuid4()) for k in ("tenant", "source", "target", "article")}
    with Session(engine) as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:tenant, :tenant, true)"), ids)
        db.execute(text("INSERT INTO domain_inventory.warehouses (id, warehouse_code, name, tenant_id, is_active) "
                        "VALUES (:source, 'SRC', 'Quelle', :tenant, true), (:target, 'DST', 'Ziel', :tenant, true)"),
                   ids)
        db.execute(text("INSERT INTO domain_inventory.articles "
                        "(id, tenant_id, article_number, name, unit, current_stock, is_active) "
                        "VALUES (:article, :tenant, 'ART', 'Artikel', 'kg', 6, true)"), ids)
        db.execute(text("INSERT INTO domain_inventory.inventory_stock_movements "
                        "(id, tenant_id, warehouse_id, article_id, movement_type, quantity, unit, charge, "
                        "movement_date, previous_stock, new_stock, ownership_type) VALUES "
                        "(:m, :tenant, :source, :article, 'in', 6, 'kg', 'C1', CURRENT_DATE, 0, 6, 'owned')"),
                   {**ids, "m": str(uuid4())})
        db.commit()
    yield ids
    with engine.begin() as conn:
        for table in ("inventory_stock_movements", "warehouse_transfer_lines", "warehouse_transfers", "articles",
                      "warehouses"):
            conn.execute(text(f"DELETE FROM domain_inventory.{table} WHERE tenant_id = :tenant"),  # nosec B608
                         {"tenant": ids["tenant"]})
        conn.execute(text("DELETE FROM domain_shared.tenants WHERE id = :tenant"), {"tenant": ids["tenant"]})


@pytest.fixture
def langsamer_saldo(monkeypatch):
    """Nach dem Lesen des Saldos kurz warten: ohne Sperre lesen beide Buchungen so denselben Stand."""
    echt = saldo.current_stock

    def langsam(*args, **kwargs):
        wert = echt(*args, **kwargs)
        time.sleep(0.4)
        return wert

    monkeypatch.setattr(saldo, "current_stock", langsam)
    monkeypatch.setattr(transfers, "current_stock", langsam)


def _umlagerung(engine, ids, nummer):
    with Session(engine) as db:
        beleg = WarehouseTransfer(id=str(uuid4()), tenant_id=ids["tenant"], transfer_number=nummer,
                                  from_warehouse_id=ids["source"], to_warehouse_id=ids["target"], status="draft")
        db.add(beleg)
        db.flush()
        db.add(WarehouseTransferLine(id=str(uuid4()), tenant_id=ids["tenant"], transfer_id=beleg.id,
                                     article_id=ids["article"], quantity=4, batch_number="C1"))
        db.commit()
        return beleg.id


def _buche_umlagerung(engine, ids, beleg):
    request = Request({"type": "http", "state": {"token_claims": {"sub": "lager-person"}}})
    with Session(engine) as db:
        try:
            asyncio.run(transfers.post_transfer(beleg, request, ids["tenant"], db))
            return "gebucht"
        except HTTPException as exc:
            db.rollback()
            return f"abgelehnt {exc.status_code}"


def _buche_abgang(engine, ids):
    with Session(engine) as db:
        try:
            InventoryService(db).process_stock_movement(
                article_id=ids["article"], warehouse_id=ids["source"], movement_type="out", quantity=Decimal(4),
                unit="kg", tenant_id=ids["tenant"], booking_user="lieferschein")
            return "gebucht"
        except ValueError:
            db.rollback()
            return "abgelehnt"


def _gleichzeitig(*auftraege):
    start = Barrier(len(auftraege), timeout=10)

    def lauf(auftrag):
        start.wait()
        return auftrag()

    with ThreadPoolExecutor(max_workers=len(auftraege)) as pool:
        return list(pool.map(lauf, auftraege))


def _bestand(engine, ids):
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT COALESCE(SUM({_RICHTUNG}), 0) FROM domain_inventory.inventory_stock_movements "
                                 "WHERE tenant_id = :tenant AND warehouse_id = :source"), ids).scalar_one()  # nosec B608


def test_zwei_umlagerungen_aus_demselben_bestand(engine, lager, langsamer_saldo):
    erste, zweite = _umlagerung(engine, lager, "UML-1"), _umlagerung(engine, lager, "UML-2")
    ergebnisse = _gleichzeitig(lambda: _buche_umlagerung(engine, lager, erste),
                               lambda: _buche_umlagerung(engine, lager, zweite))
    assert sorted(ergebnisse) == ["abgelehnt 409", "gebucht"]
    assert _bestand(engine, lager) == 2


def test_umlagerung_und_abgang_ueber_den_buchungsdienst(engine, lager, langsamer_saldo):
    beleg = _umlagerung(engine, lager, "UML-3")
    ergebnisse = _gleichzeitig(lambda: _buche_umlagerung(engine, lager, beleg), lambda: _buche_abgang(engine, lager))
    assert ergebnisse.count("gebucht") == 1, ergebnisse
    assert _bestand(engine, lager) == 2
