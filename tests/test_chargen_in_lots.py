"""Chargen nur in ``inventory_lots`` (ADR artikelvarianten-katalogquellen-20261215, Schritt A3b, 16.12.2026).

``article_batches`` ist entfallen; Chargenliste und MHD-Abschreibung arbeiten auf ``inventory_lots`` - der Tabelle mit
MHD, Anfangs-/Restmenge, Saatgutwerten und Rueckverfolgung. Die Altwege ``POST /lager/einlagerung`` und
``/lager/auslagerung`` (ohne Aufrufer, auf frischem Schema nie lauffaehig, an der Bestandsbuchung vorbei) sind entfernt.
"""
from __future__ import annotations

import asyncio
from datetime import date

from sqlalchemy import text

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden


def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def _lot(conn, nummer: str) -> tuple:
    return tuple(conn.execute(text(
        "SELECT current_qty, status, received_at FROM domain_inventory.inventory_lots "
        "WHERE tenant_id = :t AND lot_number = :n"), {"t": TID, "n": nummer}).one())


def test_article_batches_ist_entfallen(verbindung):  # noqa: F811
    assert verbindung.execute(text("SELECT to_regclass('domain_inventory.article_batches')")).scalar() is None


def test_chargenliste_liest_inventory_lots(verbindung):  # noqa: F811
    from app.api.v1.endpoints.article_extensions import list_article_batches

    _bestand(verbindung)
    seite = asyncio.run(list_article_batches(article_id="art-t1", skip=0, limit=50, db=_sitzung(verbindung),
                                             tenant_id=TID))
    chargen = {c.batch_number: c for c in seite.items}
    assert set(chargen) == {"CH-SPAET", "CH-FRUEH", "CH-LEER"} and seite.total == 3
    assert (chargen["CH-FRUEH"].quantity, chargen["CH-FRUEH"].expiry_date, chargen["CH-FRUEH"].warehouse_id) == (
        5, "2027-01-15", "wh-t1")
    leer = asyncio.run(list_article_batches(article_id="art-t1", skip=0, limit=50, db=_sitzung(verbindung),
                                            tenant_id="fremder-testmandant"))
    assert leer.total == 0


def test_mhd_abschreibung_mindert_die_charge_in_inventory_lots(verbindung):  # noqa: F811
    import pytest
    from decimal import Decimal

    from fastapi import HTTPException

    from app.api.v1.endpoints.inventory_operations import MhdAbschreibungIn, create_mhd_abschreibung
    from app.domains.inventory.application.services.inventory_service import InventoryService

    _bestand(verbindung)
    abschreibung = MhdAbschreibungIn(article_id="art-t1", warehouse_id="wh-t1", menge=4, charge="CH-SPAET",
                                     mhd=date(2027, 6, 1))
    # Ohne Bestand scheitert die Korrektur - und die Charge bleibt unveraendert (eine Transaktion).
    with pytest.raises(HTTPException) as fehler:
        asyncio.run(create_mhd_abschreibung(abschreibung, tenant_id=TID, db=_sitzung(verbindung)))
    assert fehler.value.status_code == 422
    assert _lot(verbindung, "CH-SPAET")[:2] == (10, "AKTIV")

    db = _sitzung(verbindung)
    InventoryService(db).process_stock_movement("art-t1", "wh-t1", "in", Decimal("10"), unit="t", charge="CH-SPAET",
                                                booking_user="pruefer", tenant_id=TID, commit=False)
    db.flush()
    asyncio.run(create_mhd_abschreibung(abschreibung, tenant_id=TID, db=db))
    assert _lot(verbindung, "CH-SPAET")[:2] == (6, "ABGELAUFEN")
    assert _lot(verbindung, "CH-FRUEH")[:2] == (5, "AKTIV")  # andere Chargen unberuehrt


def test_altwege_ein_und_auslagerung_sind_entfernt():
    from app.api.v1.endpoints import compat

    pfade = {getattr(r, "path", "") for r in compat.router.routes}
    assert not {"/lager/einlagerung", "/lager/auslagerung"} & pfade
