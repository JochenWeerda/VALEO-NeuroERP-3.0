"""ERS ueber Docflow aus der Ernteannahme (Nutzerentscheidung 10.12.2026).

Echte Erntefreigabe auf dem Pruefstand (Regel, Messung, Berechnung, Vier-Augen-Freigabe):

* Gutschrift = Warenwert mit **einer** Warenposition (Abrechnungsmenge B in dt, Preis je t, Nachweis-Hash der
  freigegebenen Berechnung) - die Steuer der Ware nur auf den Warenwert;
* Leistungen D (Lagergeld, Fracht, Wiegegebuehr) als eigener ``sales_invoice``-Entwurf an denselben Partner, Steuer aus
  dem Leistungsartikel des Stamms (19 %), nicht aus dem Satz der Ware;
* Warenwert - Leistungen = bisheriger Gutschriftsbetrag (Saldo) - nichts geht verloren, nichts wird doppelt gezaehlt;
* Lager: genau ein Zugang mit der gewogenen Menge (A); B, C und D aendern den Bestand nicht;
* fehlt ein Leistungsartikel, bricht die Freigabe ab, bevor irgendetwas geschrieben ist.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.exceptions import ValidationFailedError
from app.infrastructure.models import Article, HarvestAcceptancePosition, StockMovement
from test_self_billing_m3_verhalten import _enable_dev_token, case, financial_ready  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]

LEISTUNGEN = {75: ("Lagergeld", Decimal("40.00")), 78: ("Frachtkosten", Decimal("150.00")),
              80: ("Wiegegebühren", Decimal("12.00"))}
ARTIKEL = {"LEISTUNG-LAGERGELD": "Lagergeld", "LEISTUNG-FRACHT": "Fracht", "LEISTUNG-WIEGEN": "Wiegegebuehr"}


def _leistungen_erfassen(c) -> None:
    for nr, (bezeichnung, betrag) in LEISTUNGEN.items():
        c.db.add(HarvestAcceptancePosition(id=str(uuid4()), tenant_id=c.tenant, harvest_acceptance_id=c.acceptance.id,
                                           position_number=nr, description=bezeichnung, amount_eur=betrag, unit="EUR"))
    c.db.commit()


def _leistungsartikel(c, *, ohne: str | None = None) -> None:
    for nummer, name in ARTIKEL.items():
        if nummer == ohne:
            continue
        c.db.add(Article(id=str(uuid4()), tenant_id=c.tenant, article_number=nummer, name=name, unit="Stk",
                         category="service", steuerschluessel_verkauf="3"))
    c.db.commit()


def _belege(c, art: str) -> list[dict]:
    return [dict(z) for z in c.db.execute(text(
        "SELECT id, total_net, total_tax, customer_id, supplier_id, status FROM domain_docflow.document_headers "
        "WHERE tenant_id = :t AND doc_type = :a AND source_ref = :r"),
        {"t": c.tenant, "a": art, "r": f"HA:{c.acceptance.id}"}).mappings().all()]


def _positionen(c, doc_id: str) -> list[dict]:
    return [dict(z) for z in c.db.execute(text(
        "SELECT article_number, quantity, unit, unit_price, price_unit_quantity, line_total_net, tax_code, tax_rate, "
        "metadata FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :d ORDER BY line_number"),
        {"t": c.tenant, "d": doc_id}).mappings().all()]


def test_gutschrift_ist_warenwert_und_leistungen_gehen_auf_eigene_rechnung(case):
    c = case
    _leistungen_erfassen(c)
    _leistungsartikel(c)
    body = financial_ready(c)
    berechnet = c.db.execute(text(
        "SELECT amount_eur FROM domain_inventory.harvest_acceptance_positions "
        "WHERE harvest_acceptance_id = :a AND position_number = 110"), {"a": c.acceptance.id}).scalar_one()
    saldo = Decimal(str(berechnet))

    c.svc.release_acceptance(c.acceptance.id, "final", True, True, c.editor["sub"], command=body)

    # Gutschrift: eine Warenposition, Netto = Warenwert = Saldo + Leistungen
    leistungen = sum(b for _, b in LEISTUNGEN.values())
    (gutschrift,) = _belege(c, "purchase_invoice")
    warenwert = Decimal(str(gutschrift["total_net"]))
    assert warenwert == saldo + leistungen
    (ware,) = _positionen(c, gutschrift["id"])
    assert ware["article_number"] == c.article.article_number and ware["unit"] == "dt"
    assert Decimal(str(ware["price_unit_quantity"])) == 10 and Decimal(str(ware["unit_price"])) == Decimal("220")
    assert Decimal(str(ware["quantity"])) * Decimal(str(ware["unit_price"])) / 10 == warenwert
    q = ware["metadata"]["qualitaet"]
    assert ware["metadata"]["kategorie"] == "B" and q["regelversion"].startswith("synthetic v")
    assert q["nachweis_hash"] == body.expected_calculation_hash and q["soll_netto"] == str(warenwert)

    # Steuer der Ware nur auf den Warenwert (7 %), gebucht ueber die Selbstfakturierung
    c.db.refresh(c.acceptance)
    assert Decimal(str(c.acceptance.total_net_amount_eur)) == warenwert
    assert Decimal(str(c.acceptance.total_vat_amount_eur)) == (warenwert * Decimal("0.07")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Leistungsrechnung: Entwurf an denselben Partner, je Leistung eine Position, 19 % aus dem Stamm
    (rechnung,) = _belege(c, "sales_invoice")
    assert rechnung["status"] == "draft" and rechnung["customer_id"] == gutschrift["supplier_id"]
    assert Decimal(str(rechnung["total_net"])) == leistungen
    assert Decimal(str(rechnung["total_tax"])) == (leistungen * Decimal("0.19")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    zeilen = _positionen(c, rechnung["id"])
    assert {z["article_number"] for z in zeilen} == set(ARTIKEL)
    assert all(z["tax_code"] == "3" and Decimal(str(z["tax_rate"])) == 19 for z in zeilen)
    assert all(z["metadata"]["kategorie"] == "D" and z["metadata"]["behandlung"] == "dienstleistung" for z in zeilen)
    assert all(z["metadata"]["nachweis_hash"] == body.expected_calculation_hash for z in zeilen)

    # Lager: ein Zugang mit der gewogenen Menge (A) - Abzuege und Leistungen wirken nicht auf den Bestand
    (zugang,) = c.db.query(StockMovement).filter_by(tenant_id=c.tenant).all()
    assert Decimal(str(zugang.quantity)) == Decimal(str(c.ticket.net_weight))

    # Wiederholung desselben Auftrags liefert das Ergebnis erneut und legt nichts doppelt an
    c.svc.release_acceptance(c.acceptance.id, "final", True, True, c.editor["sub"], command=body)
    assert len(_belege(c, "sales_invoice")) == 1 and len(_belege(c, "purchase_invoice")) == 1


def test_fehlender_leistungsartikel_bricht_vor_jedem_schreiben_ab(case):
    c = case
    _leistungen_erfassen(c)
    _leistungsartikel(c, ohne="LEISTUNG-FRACHT")
    body = financial_ready(c)

    with pytest.raises(ValidationFailedError, match="LEISTUNG-FRACHT fehlt im Artikelstamm"):
        c.svc.release_acceptance(c.acceptance.id, "final", True, True, c.editor["sub"], command=body)
    c.db.rollback()
    assert not _belege(c, "purchase_invoice") and not _belege(c, "sales_invoice")
    assert c.db.query(StockMovement).filter_by(tenant_id=c.tenant).count() == 0
