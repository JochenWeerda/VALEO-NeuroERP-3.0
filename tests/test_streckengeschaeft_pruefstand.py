"""KS-14/KS-17: Streckenakte mit Nummer ueber die ganze Kette, Angaben der Strecke und Margenueberwachung.

Echte Dienste gegen PostgreSQL in einer zurueckgerollten Transaktion auf dem Pruefstand (Fixture aus
``test_we_re_strecke.py``). Beispiel der Nutzervorgabe: 25 t Duenger, EK 320 (endgueltig 323), VK 345 EUR/t.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from test_we_re_strecke import _bestaetigen, _kunde, _rechnung, strecke  # noqa: F401 - Fixture

D = Decimal


def _auftrag(db, t, menge=25, preis=345, datum="2026-11-18T10:00:00", kunde=None):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    db.execute(text("UPDATE domain_inventory.articles SET purchase_price = 320, steuerschluessel_einkauf = '9' "
                    "WHERE tenant_id = :t AND article_number = 'DUENGER-1'"), {"t": t})
    svc = DocflowService(db, t, "verkauf")
    auftrag = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"SO-{uuid.uuid4().hex[:6]}", "customer_id": kunde or _kunde(db, t),
        "document_date": datum,
        "items": [{"article_number": "DUENGER-1", "quantity": menge, "unit": "t", "unit_price": preis,
                   "tax_code": "3"}]}))
    svc.release(auftrag, f"r-{uuid.uuid4().hex}", None, "verkauf")
    return svc, auftrag


def _streckenbestellung(svc, auftrag, lieferant, mengen=None):
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest

    return str(svc.convert(auftrag, DocflowConvertRequest(
        target_doc_type="purchase_order", idempotency_key=f"c-{uuid.uuid4().hex}", supplier_id=lieferant,
        quantities_by_source_item_id=mengen or {}))["target_doc_id"])


def test_strecke_traegt_eine_nummer_ueber_die_ganze_kette_und_ueberwacht_die_marge(strecke):  # noqa: F811
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowPostRequest
    from app.services import streckengeschaeft as dienst

    db, t, lieferant = strecke
    svc, auftrag = _auftrag(db, t)
    assert dienst.liste(db, t) == []
    bestellung = _streckenbestellung(svc, auftrag, lieferant)
    [akte] = dienst.liste(db, t)
    assert akte["nummer"] == "STR-2026-0001" and akte["auftrag_id"] == auftrag
    assert (akte["stand"], akte["deckungsbeitrag"], akte["rest_menge"], akte["rest_wert"]) == (
        "erwartet", D("625.00"), D("25"), D("8625.00"))
    assert akte["lieferant"] == lieferant and akte["warnungen"] == []

    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    lieferschein = _bestaetigen(db, t, eingang)["target_doc_id"]
    rechnung_vk = str(svc.convert(lieferschein, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    svc.post_document(rechnung_vk, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="verkauf"))
    rechnung_ek = _rechnung(db, t, eingang, preis=323)

    # Eine Nummer ueber Auftrag, Streckenbestellung, Liefernachweis, Kundenlieferschein und beide Rechnungen
    kette = {auftrag, bestellung, eingang, lieferschein, rechnung_vk, str(rechnung_ek)}
    for beleg in kette:
        assert [s["nummer"] for s in dienst.zu_beleg(db, t, beleg)] == ["STR-2026-0001"], beleg
    voll = dienst.akte(db, t, akte["id"])
    assert {b["id"] for b in voll["belege"]} >= kette
    assert [b["doc_type"] for b in voll["belege"]][:2] == ["sales_order", "purchase_order"]
    assert (voll["stand"], voll["deckungsbeitrag"], voll["vk_betrag"], voll["ek_betrag"], voll["rest_menge"]) == (
        "endgueltig", D("550.00"), D("8625.00"), D("8075.00"), D("0"))
    # Suche ueber jede Belegnummer der Kette
    nummer_ek = next(b["doc_number"] for b in voll["belege"] if b["doc_type"] == "purchase_invoice")
    assert [z["nummer"] for z in dienst.liste(db, t, suche=nummer_ek)] == ["STR-2026-0001"]
    assert dienst.liste(db, t, stand="offen") == []

    # Kundenseite der Strecke: Be-/Entladestelle, Spedition, Fracht Soll - und Warnung, wenn die Fracht die Marge frisst
    neu = dienst.festlegen(db, t, akte["id"], {"beladestelle": "Hafen Emden, Kai 3", "entladestelle": "Hof Janssen",
                                               "spedition": "L-1", "fracht_soll_eur": 600}, wer="disposition")
    assert (neu["beladestelle"], neu["entladestelle"], neu["spedition"]) == ("Hafen Emden, Kai 3", "Hof Janssen", "L-1")
    assert (neu["fracht_soll_eur"], neu["deckungsbeitrag_nach_fracht"], neu["negativ"]) == (
        D("600.00"), D("-50.00"), True)
    assert any("Negativer Deckungsbeitrag" in w for w in neu["warnungen"])
    assert [z["nummer"] for z in dienst.liste(db, t, nur_negativ=True)] == ["STR-2026-0001"]
    # nur uebergebene Felder aendern sich
    assert dienst.festlegen(db, t, akte["id"], {"fracht_soll_eur": 500}, wer=None)["beladestelle"] == "Hafen Emden, Kai 3"


def test_zweite_streckenbestellung_bleibt_in_derselben_akte_neuer_auftrag_neue_nummer(strecke):  # noqa: F811
    from sqlalchemy import text

    from app.services import streckengeschaeft as dienst

    db, t, lieferant = strecke
    svc, auftrag = _auftrag(db, t, menge=10)
    position = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                          {"h": auftrag}).scalar()
    _streckenbestellung(svc, auftrag, lieferant, {str(position): 4})
    _streckenbestellung(svc, auftrag, lieferant, {str(position): 6})
    kunde = db.execute(text("SELECT customer_id FROM domain_docflow.document_headers WHERE id = :id"),
                       {"id": auftrag}).scalar()
    svc2, auftrag2 = _auftrag(db, t, menge=3, kunde=kunde)
    _streckenbestellung(svc2, auftrag2, lieferant)
    assert sorted(z["nummer"] for z in dienst.liste(db, t)) == ["STR-2026-0001", "STR-2026-0002"]
    assert db.execute(text("SELECT count(*) FROM domain_logistics.streckengeschaefte WHERE tenant_id = :t "
                           "AND auftrag_id = :a"), {"t": t, "a": auftrag}).scalar() == 1


def test_fracht_ist_aus_den_spediteur_belegen_der_tour(strecke):  # noqa: F811
    from sqlalchemy import text

    from app.services import streckengeschaeft as dienst
    from rls_domain_support import seed_row

    db, t, lieferant = strecke
    svc, auftrag = _auftrag(db, t)
    _streckenbestellung(svc, auftrag, lieferant)
    [akte] = dienst.liste(db, t)
    tour = str(seed_row(db.connection(), "domain_logistics.tours", t)["id"])
    seed_row(db.connection(), "domain_logistics.carrier_invoices", t, tour_id=tour, carrier_id="L-1",
             net_amount_eur=700, status="offen")
    seed_row(db.connection(), "domain_logistics.carrier_invoices", t, tour_id=tour, carrier_id="L-1",
             net_amount_eur=999, status="storniert")
    stand = dienst.festlegen(db, t, akte["id"], {"tour_id": tour, "fracht_soll_eur": 650}, wer=None)
    assert (stand["fracht_ist_eur"], stand["deckungsbeitrag_nach_fracht"]) == (D("700.00"), D("-75.00"))
    assert any("ueber Soll" in w for w in stand["warnungen"])
    assert db.execute(text("SELECT tour_id FROM domain_logistics.streckengeschaefte WHERE id = :id"),
                      {"id": akte["id"]}).scalar() == tour


def test_falsche_angaben_und_fremder_mandant(strecke):  # noqa: F811
    from sqlalchemy import text

    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services import streckengeschaeft as dienst

    db, t, lieferant = strecke
    svc, auftrag = _auftrag(db, t)
    _streckenbestellung(svc, auftrag, lieferant)
    [akte] = dienst.liste(db, t)
    with pytest.raises(ValidationFailedError, match="Lieferant"):
        dienst.festlegen(db, t, akte["id"], {"spedition": "GIBT-ES-NICHT"}, wer=None)
    with pytest.raises(ValidationFailedError, match="Tour"):
        dienst.festlegen(db, t, akte["id"], {"tour_id": "fremde-tour"}, wer=None)
    with pytest.raises(ValidationFailedError, match="Keine Angabe"):
        dienst.festlegen(db, t, akte["id"], {"unbekannt": 1}, wer=None)
    fremd = f"wr-f-{uuid.uuid4().hex[:6]}"
    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": fremd})
    assert dienst.liste(db, fremd) == []
    with pytest.raises(EntityNotFoundError):
        dienst.akte(db, fremd, akte["id"])
    with pytest.raises(EntityNotFoundError):
        dienst.festlegen(db, fremd, akte["id"], {"bemerkung": "x"}, wer=None)
    assert dienst.zu_beleg(db, fremd, auftrag) == []


def test_wege_sind_registriert():
    from app.main import app

    pfade = {r.path for r in app.routes}
    for pfad in ("/api/v1/strecke/geschaefte", "/api/v1/strecke/geschaefte/zu-beleg/{beleg_id}",
                 "/api/v1/strecke/geschaefte/{akte_id}", "/api/v1/strecke/geschaefte/{akte_id}/festlegen"):
        assert pfad in pfade, pfad
