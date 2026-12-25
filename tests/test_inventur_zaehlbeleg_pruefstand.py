"""LG-07: Inventur anlegen und zaehlen ueber die Maske - gegen die echte DB.

Bis 25.12.2026 liess sich eine Inventur gar nicht anlegen (``counted_by`` ist Pflicht und wurde nie gesetzt), und eine
Zaehlzeile trug den Sollbestand, den der Client mitschickte (Vorgabe 0). Jetzt: Zaehler aus dem Token, Soll vom
Buchbestand im Lager der Inventur, Nachzaehlen ersetzt die Menge, das Verbuchen bucht die Differenz.
"""
from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal as D

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = pytest.mark.integration


@pytest.fixture
def lager():
    t, fremd = (f"zb-{uuid.uuid4().hex[:6]}" for _ in range(2))
    artikel, lager_id, nutzer = (str(uuid.uuid4()) for _ in range(3))
    sub = f"sub-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        for m in (t, fremd):
            db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"), {"id": m})
        db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit) "
                        "VALUES (:id, :t, 'WEIZEN-ZB', 'Weizen', 't')"), {"id": artikel, "t": t})
        db.execute(text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                        "VALUES (:id, :t, 'ZB1', 'Lager ZB1')"), {"id": lager_id, "t": t})
        db.execute(text(  # Buchbestand vor der Inventur: 20 t
            "INSERT INTO domain_inventory.inventory_stock_movements (id, tenant_id, article_id, warehouse_id, "
            "movement_type, quantity, unit, previous_stock, new_stock, movement_date, ownership_type, "
            "storage_fee_relevant) VALUES (:id, :t, :a, :w, 'in', 20, 't', 0, 20, CURRENT_DATE, 'owned', false)"),
            {"id": str(uuid.uuid4()), "t": t, "a": artikel, "w": lager_id})
        db.execute(text("INSERT INTO domain_shared.users (id, keycloak_id, username, email, tenant_id, is_active) "
                        "VALUES (:id, :sub, :id, :mail, :t, true)"),
                   {"id": nutzer, "sub": sub, "mail": f"{nutzer}@test.invalid", "t": t})
        db.commit()
    try:
        yield {"t": t, "fremd": fremd, "artikel": artikel, "lager": lager_id, "nutzer": nutzer, "sub": sub}
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_inventory.inventory_count_lines WHERE tenant_id = :t",
                        "DELETE FROM domain_inventory.inventory_counts WHERE tenant_id = :t",
                        "DELETE FROM domain_inventory.bestandsbuchung_schluessel WHERE tenant_id = :t",
                        "DELETE FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t",
                        "DELETE FROM domain_inventory.warehouses WHERE tenant_id = :t",
                        "DELETE FROM domain_inventory.articles WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": t})
            db.execute(text("DELETE FROM domain_shared.users WHERE id = :u"), {"u": nutzer})
            db.execute(text("DELETE FROM domain_shared.tenants WHERE id IN (:a, :b)"), {"a": t, "b": fremd})
            db.commit()


def _anlegen(lager) -> str:
    from app.core.inventur_zaehlzeile import lege_inventur_an

    with SessionLocal() as db:
        inventur = lege_inventur_an(db, lager["t"], "ZB1", lager["sub"])  # Lager ueber seinen Code
        db.commit()
        assert inventur.counted_by == lager["nutzer"] and inventur.warehouse_id == lager["lager"]
        return str(inventur.id)


def test_zaehlen_rechnet_das_soll_vom_buchbestand_und_verbucht_die_differenz(lager):
    from app.api.v1.endpoints.inventory_counts import post_inventory_count
    from app.core.inventur_zaehlzeile import erfasse_zaehlzeile

    count_id = _anlegen(lager)
    with SessionLocal() as db:
        zeile = erfasse_zaehlzeile(db, lager["t"], count_id, "WEIZEN-ZB", D("18"), lagerfach="F-01")
        db.commit()
        assert (zeile.expected_qty, zeile.counted_qty, zeile.difference) == (20.0, 18.0, -2.0)
    with SessionLocal() as db:  # Nachzaehlen ersetzt die Menge, keine zweite Zeile
        zeile = erfasse_zaehlzeile(db, lager["t"], count_id, lager["artikel"], D("17"))
        db.commit()
        assert zeile.difference == -3.0
        assert db.execute(text("SELECT count(*), max(total_items) FROM domain_inventory.inventory_count_lines l "
                               "JOIN domain_inventory.inventory_counts c ON c.id = l.inventory_count_id "
                               "WHERE l.inventory_count_id = :c"), {"c": count_id}).one() == (1, 1)
    with SessionLocal() as db:
        ergebnis = asyncio.run(post_inventory_count(count_id, tenant_id=lager["t"], db=db))
    assert ergebnis.total_adjustments == 1 and ergebnis.status == "posted"
    with SessionLocal() as db:
        bestand = db.execute(text(
            "SELECT new_stock FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t "
            "AND movement_type = 'adjustment'"), {"t": lager["t"]}).scalar()
        assert D(str(bestand)) == D("17")
        with pytest.raises(HTTPException) as fehler:  # verbucht: keine Zaehlung mehr
            erfasse_zaehlzeile(db, lager["t"], count_id, "WEIZEN-ZB", D("1"))
        assert fehler.value.status_code == 409


def test_fremde_inventur_artikel_und_unbekannter_zaehler_werden_abgewiesen(lager):
    from app.core.inventur_zaehlzeile import erfasse_zaehlzeile, lege_inventur_an

    count_id = _anlegen(lager)
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as fehler:
            erfasse_zaehlzeile(db, lager["fremd"], count_id, "WEIZEN-ZB", D("1"))
        assert fehler.value.status_code == 404
        with pytest.raises(HTTPException) as fehler:
            erfasse_zaehlzeile(db, lager["t"], count_id, "GIBT-ES-NICHT", D("1"))
        assert fehler.value.status_code == 422
        with pytest.raises(HTTPException) as fehler:
            erfasse_zaehlzeile(db, lager["t"], count_id, "WEIZEN-ZB", D("-1"))
        assert fehler.value.status_code == 422
        with pytest.raises(HTTPException) as fehler:  # Lager des anderen Mandanten
            lege_inventur_an(db, lager["fremd"], "ZB1", lager["sub"])
        assert fehler.value.status_code == 422
        with pytest.raises(HTTPException) as fehler:  # Zaehler ohne lokales Profil
            lege_inventur_an(db, lager["t"], "ZB1", "unbekannt")
        assert fehler.value.status_code == 403


def test_inventurmaske_erfasst_zaehlt_und_verbucht():
    from app.core.screen_definitions import get_screen_definition

    maske = get_screen_definition("lager/inventur-liste")
    zeile = {a["key"]: a for a in maske["tables"][0]["rowActions"]}
    assert maske["dataSources"][0]["endpoint"] == "/api/v1/inventory/counts/"
    assert [a["key"] for a in maske["actions"]][0] == "anlegen"
    assert zeile["zaehlen"]["commandEndpoint"].endswith("/{entity_id}/zaehlen")
    assert {f["key"] for f in zeile["zaehlen"]["inputFields"]} == {
        "article_id", "counted_qty", "batch_number", "bin_location_id"}
    assert zeile["verbuchen"]["requiresConfirmation"] is True
