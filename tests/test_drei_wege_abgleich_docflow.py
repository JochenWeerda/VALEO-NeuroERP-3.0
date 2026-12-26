"""Drei-Wege-Abgleich Bestellung - Wareneingang - Eingangsrechnung aus DocFlow (BELEG-052, Schnitt S3).

Referenzkette des Fahrplans (ERPNext als Massstab): Menge je Position aus der Umwandlung, Wert der Rechnung gegen den
gelieferten Wert, Abweichung sperrt. Bis 16.11.2026 las der Abgleich den Altspeicher der Bestellungen und einen
Wareneingangsspeicher, in den die Belegmaske nie schrieb: Jede DocFlow-Bestellung war "nicht aufloesbar".
Gegen echtes Schema, zurueckgerollt.
"""
from __future__ import annotations

import re
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


@pytest.fixture
def e(require_db, monkeypatch):
    from app.core.database import engine
    from testgrenze import pruefstand_erlaubt

    assert pruefstand_erlaubt(engine.url)
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)  # Kommandos committen - hier bleibt alles in der Testtransaktion
    t = f"dwa-{uuid.uuid4().hex[:8]}"
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    try:
        yield {"db": s, "t": t}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _svc(e):
    from app.services.docflow_service import DocflowService

    return DocflowService(e["db"], e["t"], "einkauf-1")


def _nummer(e, kennung: str) -> str:
    return e["db"].execute(sa.text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                           {"id": kennung}).scalar()


def _bestellung(e) -> tuple[str, str, str]:
    """Freigegebene Bestellung ueber 10 dt zu 30 EUR; liefert Kennung, Nummer und Kennung der Position."""
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput

    svc = _svc(e)
    kennung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_order", "doc_number": f"ENTWURF-{uuid.uuid4().hex[:6]}", "supplier_id": "L-1",
        "items": [DocflowLineInput(article_number="DUE-1", quantity=10, unit="dt", unit_price=30).model_dump()]}))
    svc.release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    position = e["db"].execute(sa.text("SELECT id FROM domain_docflow.document_items WHERE header_id = :id"),
                               {"id": kennung}).scalar()
    return kennung, _nummer(e, kennung), str(position)


def _wandle(e, quelle: str, ziel: str, mengen: dict | None = None) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest

    return str(_svc(e).convert(quelle, DocflowConvertRequest(
        target_doc_type=ziel, idempotency_key=f"conv-{uuid.uuid4().hex}",
        quantities_by_source_item_id=mengen or {}))["target_doc_id"])


def test_teillieferung_rechnung_und_preisabweichung(e):
    from app.services.procurement_match_service import ProcurementMatchService

    bestellung, nummer, position = _bestellung(e)
    abgleich = ProcurementMatchService(e["db"], e["t"])

    offen = abgleich.match_three_way(nummer)
    assert offen["found"] and offen["positionen"][0]["status"] == "offen"
    assert [a.get("code") for a in offen["ausnahmen"] if a.get("code")] == ["keine_rechnung"]
    assert offen["three_way"]["status"] == "ohne_bezug"

    wareneingang = _wandle(e, bestellung, "goods_receipt", {position: 4})
    teil = abgleich.match(bestellung)
    zeile = teil["positionen"][0]
    assert (zeile["status"], float(zeile["geliefert"]), float(zeile["offen"])) == ("teilgeliefert", 4.0, 6.0)
    assert zeile["wert_offen"] == 180.0  # 6 dt zu 30 EUR
    assert [w["gr_number"] for w in teil["wareneingaenge"]] == [_nummer(e, wareneingang)]
    assert next(z for z in abgleich.list_orders() if z["bestellnummer"] == nummer)["hat_wareneingang"] is True

    rechnung = _wandle(e, wareneingang, "purchase_invoice")
    stimmig = abgleich.match_three_way(nummer)
    assert [(r["rechnungsnummer"], r["quelle"], r["zugeordneter_lieferschein"]) for r in stimmig["rechnungen"]] == [
        (_nummer(e, rechnung), "docflow", _nummer(e, wareneingang))]
    assert stimmig["three_way"]["geliefert_wert"] == 120.0 and stimmig["three_way"]["fakturiert_netto"] == 120.0
    assert stimmig["three_way"]["status"] == "abgeglichen" and stimmig["summary"]["drei_wege_abgeglichen"] is True

    # Der Lieferant berechnet 33 statt 30 EUR: 10 % ueber dem gelieferten Wert - das sperrt.
    e["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET total_net = 132, total_gross = 132 "
                            "WHERE id = :id"), {"id": rechnung})
    abweichung = abgleich.match_three_way(nummer)
    assert abweichung["three_way"]["status"] == "wertabweichung"
    assert abweichung["three_way"]["differenz"] == 12.0 and abweichung["summary"]["drei_wege_abgeglichen"] is False
    assert [a for a in abweichung["ausnahmen"] if a.get("code") == "rechnungswert_abweichung"][0]["schwere"] == "blocker"
    assert abweichung["ers_preview"]["berechtigt"] is True and abweichung["ers_preview"]["betrag_netto"] == 12.0

    # EK-07 26.12.2026: die ERS-Gutschrift landet in der Datenbank - und ein zweiter Klick schreibt nicht doppelt gut.
    gutschrift = abgleich.create_ers_credit(bestellnummer=nummer, created_by="einkauf-1")
    assert (gutschrift["gutschrift_nummer"], gutschrift["betrag_netto"], gutschrift["status"]) == (
        f"ERS-{nummer}-001", 12.0, "entwurf")
    assert "rechnungswert_abweichung" in gutschrift["grund"] and gutschrift["created_by"] == "einkauf-1"
    nochmal = abgleich.create_ers_credit(bestellnummer=nummer, created_by="einkauf-2")
    assert (nochmal["id"], nochmal["bereits_erfasst"]) == (gutschrift["id"], True)
    assert [g["gutschrift_nummer"] for g in abgleich.list_ers_credits(nummer)] == [f"ERS-{nummer}-001"]
    # Nach Storno der Gutschrift darf dieselbe Abweichung neu gutgeschrieben werden - mit der naechsten Nummer.
    e["db"].execute(sa.text("UPDATE domain_einkauf.procurement_ers_credits SET status = 'storniert' WHERE id = :id"),
                    {"id": gutschrift["id"]})
    neu = abgleich.create_ers_credit(bestellnummer=nummer, created_by="einkauf-1")
    assert neu["gutschrift_nummer"] == f"ERS-{nummer}-002" and not neu.get("bereits_erfasst")


def test_stornierter_wareneingang_und_fremder_mandant(e):
    from app.api.v1.schemas.docflow_schemas import DocflowReverseRequest
    from app.services.procurement_match_service import ProcurementMatchService

    bestellung, nummer, position = _bestellung(e)
    wareneingang = _wandle(e, bestellung, "goods_receipt", {position: 10})
    abgleich = ProcurementMatchService(e["db"], e["t"])
    assert abgleich.match(nummer)["summary"]["vollstaendig_geliefert"] is True

    _svc(e).reverse_document(wareneingang, DocflowReverseRequest(idempotency_key=f"rev-{uuid.uuid4().hex}",
                                                                 reason="Falsche Lieferung"))
    nach_storno = abgleich.match(nummer)
    assert nach_storno["positionen"][0]["status"] == "offen" and nach_storno["wareneingaenge"] == []

    fremd = ProcurementMatchService(e["db"], "anderer-mandant")
    assert fremd.match(nummer) == {"found": False, "detail": "Bestellung nicht auflösbar."}
    assert fremd.list_orders() == []


def test_auto_match_speichert_gepruefte_belege_und_token_urheber(e):
    from fastapi import HTTPException, Request

    from app.api.v1.endpoints.procurement_match import AutoMatchIn, auto_match_and_persist

    db, tenant = e["db"], e["t"]
    order, number, item = _bestellung(e)
    receipt = _wandle(e, order, "goods_receipt", {item: 6})
    invoice = _wandle(e, receipt, "purchase_invoice")
    request = Request({"type": "http", "state": {"token_claims": {"sub": "einkauf-token"}}})
    persisted = sa.text("SELECT po_id, gr_id, ap_invoice_id, matched_by, wareneingang_ids, eingangsrechnung_ids FROM "
                        "domain_procurement.procurement_match_results WHERE id = :id AND tenant_id = :tenant")

    for fields in ({"po_id": str(uuid.uuid4())}, {"gr_id": str(uuid.uuid4())},
                   {"ap_invoice_id": str(uuid.uuid4())}, {"matched_by": "fremder-akteur"}):
        with pytest.raises(HTTPException) as error:
            auto_match_and_persist(AutoMatchIn(bestellnummer=number, **fields), request, db, tenant)
        assert error.value.status_code == 422
    assert db.execute(sa.text("SELECT count(*) FROM domain_procurement.procurement_match_results "
                              "WHERE tenant_id = :tenant"), {"tenant": tenant}).scalar_one() == 0

    result = auto_match_and_persist(AutoMatchIn(bestellnummer=number), request, db, tenant)
    row = db.execute(persisted, {"id": result["match_id"], "tenant": tenant}).one()
    assert tuple(row) == (str(order), receipt, invoice, "einkauf-token", [receipt], [invoice])
    erstabgleich = result["match_id"]

    second = _wandle(e, order, "goods_receipt", {item: 4})
    second_invoice = _wandle(e, second, "purchase_invoice")
    with pytest.raises(HTTPException) as ambiguous:
        auto_match_and_persist(AutoMatchIn(bestellnummer=number, gr_id=second), request, db, tenant)
    assert ambiguous.value.status_code == 422
    result = auto_match_and_persist(AutoMatchIn(bestellnummer=number), request, db, tenant)
    assert tuple(db.execute(persisted, {"id": result["match_id"], "tenant": tenant}).one()) == (
        str(order), None, None, "einkauf-token", sorted([receipt, second]), sorted([invoice, second_invoice]),
    )
    assert result["wareneingang_ids"] == sorted([receipt, second])
    assert result["eingangsrechnung_ids"] == sorted([invoice, second_invoice])
    assert tuple(db.execute(persisted, {"id": erstabgleich, "tenant": tenant}).one()) == tuple(row)


def test_abgleichsmaske_liest_und_speichert_die_ausgewaehlte_bestellung(e):
    from fastapi import HTTPException, Request

    from app.api.v1.endpoints.procurement_match import MatchToleranceIn, list_orders, record_order_match, review_order_match
    from app.core.screen_definitions_domain_batch15 import build_einkauf_wareneingangsabgleich_screen_definition

    db, tenant = e["db"], e["t"]
    order, number, item = _bestellung(e)
    receipt = _wandle(e, order, "goods_receipt", {item: 6})
    invoice = _wandle(e, receipt, "purchase_invoice")
    (row,) = list_orders(50, 0, db, tenant)["items"]
    assert (row["id"], row["bestellnummer"]) == (str(order), number)
    assert list_orders(50, 1, db, tenant)["items"] == []

    definition = build_einkauf_wareneingangsabgleich_screen_definition()
    view, save = definition["tables"][0]["rowActions"]
    assert view["readView"]["endpoint"] == "/api/v1/procurement/match/orders/{entity_id}/review"
    assert save["commandEndpoint"] == "/api/v1/procurement/match/orders/{entity_id}/record"
    review = review_order_match(row["id"], db, tenant)
    (position,) = [entry for entry in review if entry.art == "Bestellposition"]
    assert (position.bestellt, position.geliefert, position.offen, position.einheit) == (10, 6, 4, "dt")
    assert next(entry for entry in review if entry.art == "Eingangsrechnung").bezug == _nummer(e, invoice)
    # Schwere als Wort, nicht als interner Schluessel (EK-07-Browserabnahme 26.12.2026)
    assert {entry.bezug for entry in review if entry.art == "Abweichung"} <= {"Hinweis", "Warnung", "Sperre"}
    assert any(entry.art == "Abweichung" and entry.bezug == "Warnung" for entry in review)
    # Mengen im Hinweis deutsch geschrieben (keine 6.0/10.0 aus Python-Dezimalzahlen)
    assert not any(re.search(r"\d\.\d", entry.hinweis or "") for entry in review if entry.art == "Abweichung")
    with pytest.raises(HTTPException) as foreign:
        review_order_match(row["id"], db, "fremder-mandant")
    assert foreign.value.status_code == 404

    request = Request({"type": "http", "state": {"token_claims": {"sub": "einkauf-token"}}})
    saved = record_order_match(row["id"], MatchToleranceIn(qty_tolerance_pct=5), request, db, tenant)
    assert saved.match_status == "MISMATCH"
    assert saved.tolerance_check.qty_tolerance_pct == 5
    assert db.execute(sa.text("SELECT po_id FROM domain_procurement.procurement_match_results WHERE id = :id"),
                      {"id": saved.match_id}).scalar_one() == row["id"]


def test_gegenlaeufige_positionspreise_sind_trotz_gleicher_summe_eine_abweichung(e):
    from fastapi import Request

    from app.api.v1.endpoints.procurement_match import MatchToleranceIn, record_order_match, review_order_match
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.procurement_match_service import ProcurementMatchService

    db, tenant = e["db"], e["t"]
    svc = _svc(e)
    order = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_order", "doc_number": f"ENTWURF-{uuid.uuid4().hex[:6]}", "supplier_id": "L-1",
        "items": [DocflowLineInput(article_number=number, quantity=10, unit="dt", unit_price=30).model_dump()
                  for number in ("DUE-1", "DUE-2")],
    }))
    svc.release(order, f"rel-{uuid.uuid4().hex}", None, None)
    receipt = _wandle(e, order, "goods_receipt")
    invoice = _wandle(e, receipt, "purchase_invoice")
    items = db.execute(sa.text("SELECT id FROM domain_docflow.document_items WHERE header_id = :invoice "
                               "ORDER BY line_number"), {"invoice": invoice}).scalars().all()
    for item, value in zip(items, (330, 270), strict=True):
        db.execute(sa.text("UPDATE domain_docflow.document_items SET line_total_net = :value WHERE id = :id"),
                   {"value": value, "id": item})
    result = ProcurementMatchService(db, tenant).match_three_way(str(order))
    assert result["three_way"]["abweichung_pct"] == 0
    assert sorted(row["abweichung_pct"] for row in result["positionswerte"]) == [-10, 10]
    assert result["summary"]["drei_wege_abgeglichen"] is False
    assert len([row for row in review_order_match(str(order), db, tenant) if row.art == "Rechnungsposition"]) == 2
    request = Request({"type": "http", "state": {"token_claims": {"sub": "einkauf-token"}}})
    saved = record_order_match(str(order), MatchToleranceIn(), request, db, tenant)
    assert saved.match_status == "MISMATCH"
    assert saved.tolerance_check.value_delta_pct == 10


def test_abgleich_nimmt_die_toleranz_des_lieferanten(e):
    """EK-07 26.12.2026: ohne Eingabe gilt die Vorgabe des Lieferanten, sonst der Standard; eine Eingabe gewinnt."""
    from fastapi import HTTPException, Request
    from stammsaetze import lege_lieferanten_an

    from app.api.v1.endpoints.procurement_match import (
        LieferantenToleranzIn,
        MatchToleranceIn,
        get_supplier_tolerance,
        put_supplier_tolerance,
        record_order_match,
    )

    db, tenant = e["db"], e["t"]
    lege_lieferanten_an(db, tenant, "L-1")
    order, _, item = _bestellung(e)
    receipt = _wandle(e, order, "goods_receipt", {item: 6})
    _wandle(e, receipt, "purchase_invoice")
    request = Request({"type": "http", "state": {"token_claims": {"sub": "einkauf-token"}}})

    standard = record_order_match(str(order), MatchToleranceIn(), request, db, tenant)
    assert (standard.match_status, standard.tolerance_check.qty_tolerance_pct,
            standard.tolerance_check.tolerance_source) == ("MISMATCH", 2.0, "standard")

    with pytest.raises(HTTPException) as kein_lieferant:
        put_supplier_tolerance("L-unbekannt", LieferantenToleranzIn(menge_pct=5, wert_pct=1, begruendung="Probe ohne"),
                               request, db, tenant)
    assert kein_lieferant.value.status_code == 404
    vorgabe = put_supplier_tolerance("L-1", LieferantenToleranzIn(
        menge_pct=45, wert_pct=1.5, begruendung="Teillieferungen ueblich (Abrufkontrakt)"), request, db, tenant)
    assert (vorgabe["quelle"], vorgabe["menge_pct"], vorgabe["geaendert_von"]) == ("lieferant", 45.0, "einkauf-token")
    assert get_supplier_tolerance("L-1", db, tenant)["wert_pct"] == 1.5
    assert get_supplier_tolerance("L-1", db, "fremder-mandant")["quelle"] == "standard"

    lieferant = record_order_match(str(order), MatchToleranceIn(), request, db, tenant)
    assert (lieferant.match_status, lieferant.tolerance_check.qty_tolerance_pct,
            lieferant.tolerance_check.tolerance_source) == ("MATCH_OK", 45.0, "lieferant")
    gespeichert = db.execute(sa.text("SELECT qty_tolerance_pct, price_tolerance_pct FROM "
                                     "domain_procurement.procurement_match_results WHERE id = :id"),
                             {"id": lieferant.match_id}).one()
    assert (float(gespeichert[0]), float(gespeichert[1])) == (45.0, 1.5)

    eingabe = record_order_match(str(order), MatchToleranceIn(qty_tolerance_pct=2), request, db, tenant)
    assert (eingabe.match_status, eingabe.tolerance_check.tolerance_source) == ("MISMATCH", "eingabe")


def test_lieferantenliste_liest_den_partnerstamm_des_mandanten(e):
    """crm/lieferanten-liste (26.12.2026): las eine nie angelegte Tabelle ohne Mandantenfilter und war stets leer."""
    import asyncio

    from stammsaetze import lege_kunden_an, lege_lieferanten_an

    from app.api.v1.endpoints.compat import crm_suppliers
    from app.core.screen_definitions_listen import build_crm_lieferanten_liste

    db, tenant = e["db"], e["t"]
    lieferant = f"L-{uuid.uuid4().hex[:8]}"
    lege_lieferanten_an(db, tenant, lieferant)
    lege_kunden_an(db, tenant, f"K-{uuid.uuid4().hex[:8]}")
    db.execute(sa.text("UPDATE domain_crm.business_partners SET city = 'Aurich', postal_code = '26603', "
                       "payment_target_days = 30, cash_discount_percent = 2, cash_discount_days = 10 "
                       "WHERE partner_id = :p"), {"p": lieferant})

    def liste(mandant, **filter_):
        return asyncio.run(crm_suppliers(search=filter_.get("search"), is_active=filter_.get("is_active"), limit=100,
                                         skip=0, tenant_id=mandant, db=db))

    ergebnis = liste(tenant)
    assert ergebnis["total"] == 1
    (zeile,) = ergebnis["items"]
    spalten = {c["key"] for c in build_crm_lieferanten_liste()["tables"][0]["columns"]}
    assert spalten <= set(zeile)  # jede Spalte der Liste hat ihren Wert
    assert (zeile["id"], zeile["ort"], zeile["plz"], zeile["status"]) == (lieferant, "Aurich", "26603", "active")
    assert zeile["zahlungsbedingungen"] == "30 Tage netto, 2.00 % Skonto in 10 Tagen"
    assert liste(tenant, search="Aurich")["total"] == 1 and liste(tenant, search="Leer")["total"] == 0
    assert liste(tenant, is_active=False)["total"] == 0
    assert liste("fremder-mandant")["items"] == []
