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
from app.infrastructure.models import HarvestAcceptancePosition, StockMovement
from test_self_billing_m3_verhalten import _enable_dev_token, case, financial_ready  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.needs_live_db]

LEISTUNGEN = {75: ("Lagergeld", Decimal("40.00")), 78: ("Frachtkosten", Decimal("150.00")),
              80: ("Wiegegebühren", Decimal("12.00"))}
ROLLEN = ("ernte.lagergeld", "ernte.fracht", "ernte.wiegen")


def _leistungen_erfassen(c) -> None:
    for nr, (bezeichnung, betrag) in LEISTUNGEN.items():
        c.db.add(HarvestAcceptancePosition(id=str(uuid4()), tenant_id=c.tenant, harvest_acceptance_id=c.acceptance.id,
                                           position_number=nr, description=bezeichnung, amount_eur=betrag, unit="EUR"))
    c.db.commit()


def _leistungsartikel(c, *, ohne: str | None = None) -> None:
    """Ueber die Fachaktion der Ersteinrichtung - wie im Betrieb; die Fracht mit geaenderter Nummer."""
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services.standardartikel import uebernehme

    richte_skr03_ein(c.db, c.tenant)  # Steuerschluessel - Voraussetzung der Uebernahme
    auswahl = [{"rolle": r} for r in ROLLEN if r != ohne]
    for e in auswahl:
        if e["rolle"] == "ernte.fracht":
            e.update(artikel_nr="FR-100", bezeichnung="Fracht Ernte")
    uebernehme(c.db, c.tenant, auswahl)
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
    assert {z["article_number"] for z in zeilen} == {"LEISTUNG-LAGERGELD", "FR-100", "LEISTUNG-WIEGEN"}  # Rolle, nicht Nummer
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
    _leistungsartikel(c, ohne="ernte.fracht")
    body = financial_ready(c)

    with pytest.raises(ValidationFailedError, match="ernte.fracht' fehlt im Artikelstamm"):
        c.svc.release_acceptance(c.acceptance.id, "final", True, True, c.editor["sub"], command=body)
    c.db.rollback()
    assert not _belege(c, "purchase_invoice") and not _belege(c, "sales_invoice")
    assert c.db.query(StockMovement).filter_by(tenant_id=c.tenant).count() == 0


CONTROLLER = {"sub": "controller-ers", "roles": ["controller"]}


def _mit_freigabe(c, beleg, aktion, schritt):
    from app.core.exceptions import ConflictError
    from app.services.docflow_freigabe import DocflowFreigabe

    try:
        schritt()
    except ConflictError as gesperrt:
        if "Freigabe erforderlich" not in str(gesperrt):
            raise
        c.db.rollback()
        freigabe = DocflowFreigabe(c.db, c.tenant).beantrage(beleg, aktion, "verkauf", "ERS-Test")
        DocflowFreigabe(c.db, c.tenant).entscheide(beleg, freigabe["id"], CONTROLLER, True, "geprueft")
        schritt()


def _rechnung_buchen(c, beleg):
    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.services.docflow_service import DocflowService

    DocflowService(c.db, c.tenant, "verkauf").release(beleg, f"r-{uuid4().hex}", None, "verkauf")
    _mit_freigabe(c, beleg, "post", lambda: DocflowService(c.db, c.tenant, "verkauf").post_document(
        beleg, DocflowPostRequest(idempotency_key=f"p-{uuid4().hex}", posted_by="verkauf")))


def _vorschlag(c) -> list[str]:
    import asyncio
    from datetime import date

    from app.api.v1.endpoints.payment_runs import PaymentRunPlanRequest, plan_payment_run

    antwort = asyncio.run(plan_payment_run(PaymentRunPlanRequest(execution_date=date(2026, 12, 15)),
                                           tenant_id=c.tenant, db=c.db))
    return [nr for p in antwort.suggested_payments for nr in p["invoice_numbers"]]


def _op(c, konto_typ):
    return c.db.execute(text(
        "SELECT rechnungsnr, betrag, offen, op_status FROM domain_erp.offene_posten "
        "WHERE tenant_id = :t AND konto_typ = :k"), {"t": c.tenant, "k": konto_typ}).mappings().one()


def test_gebuchte_leistungsrechnung_wird_gegen_die_gutschrift_aufgerechnet(case):
    from app.api.v1.schemas.docflow_schemas import DocflowReverseRequest
    from app.core.exceptions import ValidationFailedError as Abgelehnt
    from app.finance.aufrechnung import pruefe_zahlbar
    from app.services.docflow_service import DocflowService

    c = case
    _leistungen_erfassen(c)
    _leistungsartikel(c)
    body = financial_ready(c)
    # Forderungskonto des Testmandanten (richte_skr03_ein legt nur die Steuerkonten an)
    c.db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                      "account_type, is_active) VALUES (:id, :t, '1400', 'Forderungen', 'asset', true)"),
                 {"id": f"{c.tenant}-1400", "t": c.tenant})
    # Der Landwirt ist auch Kunde: Debitorenkonto am Geschaeftspartner (eigene Nummer je Partner)
    c.db.execute(text("UPDATE domain_crm.business_partners SET debtor_account = '12345' WHERE tenant_id = :t"),
                 {"t": c.tenant})
    c.svc.release_acceptance(c.acceptance.id, "final", True, True, c.editor["sub"], command=body)
    gutschrift = _op(c, "kreditoren")
    (rechnung,) = _belege(c, "sales_invoice")

    # Vor der Buchung der Leistungsrechnung zahlt der Zahlungslauf die Gutschrift nicht
    with pytest.raises(Abgelehnt, match="erst bezahlt"):
        pruefe_zahlbar(c.db, c.tenant, op_ids=[], rechnungsnummern=[gutschrift["rechnungsnr"]])
    assert gutschrift["rechnungsnr"] not in _vorschlag(c)

    _rechnung_buchen(c, rechnung["id"])
    forderung = _op(c, "debitoren")
    brutto_rechnung = Decimal(str(forderung["betrag"]))
    assert forderung["op_status"] == "ausgeziffert" and Decimal(str(forderung["offen"])) == 0
    verbindlichkeit = _op(c, "kreditoren")
    assert Decimal(str(verbindlichkeit["offen"])) == Decimal(str(gutschrift["betrag"])) - brutto_rechnung
    assert verbindlichkeit["op_status"] == "teilweise"
    journal = c.db.execute(text(
        "SELECT e.id, sum(l.debit_amount) AS soll, sum(l.credit_amount) AS haben, count(l.partner_konto) AS personen "
        "FROM domain_erp.journal_entries e JOIN domain_erp.journal_entry_lines l ON l.journal_entry_id = e.id "
        "WHERE e.tenant_id = :t AND e.source = 'aufrechnung' AND e.status = 'posted' GROUP BY e.id"),
        {"t": c.tenant}).mappings().one()
    assert Decimal(str(journal["soll"])) == Decimal(str(journal["haben"])) == brutto_rechnung
    assert journal["personen"] == 2
    pruefe_zahlbar(c.db, c.tenant, op_ids=[], rechnungsnummern=[gutschrift["rechnungsnr"]])  # jetzt zahlbar (Saldo)
    assert gutschrift["rechnungsnr"] in _vorschlag(c)

    # Storno der Leistungsrechnung: Aufrechnung gegengebucht, Gutschrift wieder voll offen
    _mit_freigabe(c, rechnung["id"], "reverse", lambda: DocflowService(c.db, c.tenant, "verkauf").reverse_document(
        rechnung["id"], DocflowReverseRequest(idempotency_key=f"s-{uuid4().hex}", reason="Test-Storno")))
    verbindlichkeit = _op(c, "kreditoren")
    assert Decimal(str(verbindlichkeit["offen"])) == Decimal(str(gutschrift["betrag"]))
    assert verbindlichkeit["op_status"] == "offen"
    assert _op(c, "debitoren")["op_status"] == "storniert"
    assert c.db.execute(text(
        "SELECT count(*) FROM domain_shared.op_auszifferungen WHERE tenant_id = :t AND zahlungsart = 'aufrechnung' "
        "AND NOT storniert"), {"t": c.tenant}).scalar_one() == 0
