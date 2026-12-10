"""Physischer Schwund als eigene Warenbewegung (Abrechnungsmodell A-D, 08.12.2026) - gegen die echte Datenbank.

Kaufmaennische Mengenabzuege aendern den Bestand nie (WE/RE-Tests: Schlussabrechnung ohne Lagerbewegung); tatsaechlicher
Trocknungs-, Reinigungs- oder Lagerschwund ist eine eigene, begruendete, idempotente Abgangsbuchung.
"""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.services.inventory_schwund import buche_schwund
from app.services.warehouse_service import WarehouseService
from test_bestandsbuchung_idempotent import _bestand, _bewegungen, haus  # noqa: F401 - Fixture

pytestmark = pytest.mark.integration


def test_trocknungsschwund_ist_eigene_abgangsbuchung_und_idempotent(haus):  # noqa: F811
    with SessionLocal() as db:
        WarehouseService(db, haus["t"]).book_stock_movement(haus["platz"], haus["artikel"], None, None, D("30000"),
                                                            None, "einlagerung", buchungsschluessel="we:1")
        for _ in range(2):  # Wiederholung mit demselben Bezug bucht nicht doppelt
            buche_schwund(db, haus["t"], lagerplatz_id=haus["platz"], artikel_id=haus["artikel"], menge_kg=D("1200"),
                          art="trocknung", bezug="TROCKNUNG-P1", grund="Feuchte 18,5 % -> 14,5 % gemessen", commit=True)
    assert _bestand(haus) == (D("28800"), D("28800"))
    assert [b for b in _bewegungen(haus) if b[0].startswith("schwund")] == [("schwund_trocknung", D("1200"))]


@pytest.mark.parametrize(("art", "menge", "bezug", "grund", "meldung"), [
    ("verdunstung", "1", "B", "G", "unbekannt"), ("lager", "0", "B", "G", "positiv"),
    ("lager", "5", "", "G", "Bezug und Grund"), ("reinigung", "5", "B", " ", "Bezug und Grund")])
def test_schwund_verlangt_art_menge_bezug_und_grund(haus, art, menge, bezug, grund, meldung):  # noqa: F811
    with SessionLocal() as db, pytest.raises(ValueError, match=meldung):
        buche_schwund(db, haus["t"], lagerplatz_id=haus["platz"], artikel_id=haus["artikel"], menge_kg=D(menge),
                      art=art, bezug=bezug, grund=grund)


def test_schwundarten_stehen_im_bestandsregister():
    from app.services.inventory_movement_direction import MOVEMENT_DIRECTION

    with SessionLocal() as db:
        register = dict(db.execute(text("SELECT movement_type, direction FROM domain_inventory.inventory_movement_types "
                                        "WHERE movement_type LIKE 'schwund%'")).all())
    assert register == {"schwund_trocknung": -1, "schwund_reinigung": -1, "schwund_lager": -1}
    assert all(MOVEMENT_DIRECTION[art] == -1 for art in register)
