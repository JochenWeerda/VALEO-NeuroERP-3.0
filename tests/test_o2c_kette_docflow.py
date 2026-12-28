"""Die Order-to-Cash-Kette liest DocFlow (BELEG-052, Schnitt S2).

Bis 15.11.2026 las der Dienst den Lieferschein-Altspeicher ``domain_sales.delivery_notes``, in den seit Phase 1b
niemand mehr schreibt: Jeder Auftrag stand ohne Lieferschein und ohne Rechnung da. Gegen echtes Schema, zurueckgerollt.
"""
from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


@pytest.fixture
def k(require_db, monkeypatch):
    from stammsaetze import lege_kunden_an
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool, connect_args={
        "connect_timeout": 5, "application_name": "agent:codex-o2c",
    })
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)  # Kommandos committen - hier bleibt alles in der Testtransaktion
    t = f"o2c-{uuid.uuid4().hex[:8]}"
    try:
        s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        customer = str(uuid.uuid4())
        lege_kunden_an(s, t, customer)
        yield {"db": s, "t": t, "customer": customer}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _svc(k):
    from app.services.docflow_service import DocflowService

    return DocflowService(k["db"], k["t"], "verkauf-1")


def _nummer(k, kennung: str) -> str:
    return k["db"].execute(sa.text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                           {"id": kennung}).scalar()


def _auftrag(k, *, freigeben: bool = True) -> tuple[str, str]:
    """Freigegebener Auftrag; die Belegnummer vergibt die Freigabe."""
    from app.api.v1.schemas.docflow_schemas import (
        DocflowCreateRequest,
        DocflowLineInput,
    )

    svc = _svc(k)
    kennung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"ENTWURF-{uuid.uuid4().hex[:6]}", "customer_id": k["customer"],
        "items": [DocflowLineInput(article_number="WEI-1", quantity=10, unit="dt", unit_price=20).model_dump()]}))
    if freigeben:
        svc.release(kennung, f"rel-{uuid.uuid4().hex}", None, None)
    return kennung, _nummer(k, kennung)


def _wandle(k, quelle: str, ziel: str, *, mengen: dict[str, float] | None = None) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest

    ergebnis = _svc(k).convert(quelle, DocflowConvertRequest(
        target_doc_type=ziel, idempotency_key=f"conv-{uuid.uuid4().hex}", quantities_by_source_item_id=mengen or {},
    ))
    return str(ergebnis["target_doc_id"])


def test_kette_zeigt_lieferschein_und_rechnung_aus_docflow(k):
    from app.services.o2c_chain_service import O2CChainService

    auftrag, auftragsnummer = _auftrag(k)
    dienst = O2CChainService(k["db"], k["t"])
    nur_auftrag = dienst.trace(auftragsnummer)
    assert nur_auftrag["found"] and nur_auftrag["summary"]["status"] == "auftrag"
    assert [luecke["stufe"] for luecke in nur_auftrag["luecken"]] == ["angebot", "lieferschein"]

    lieferschein = _wandle(k, auftrag, "sales_delivery")
    geliefert = dienst.trace(auftrag)
    assert geliefert["summary"] == {**geliefert["summary"], "lieferscheine": 1, "rechnungen": 0, "status": "geliefert"}
    assert "Lieferung(en) ohne Rechnung." in [luecke["text"] for luecke in geliefert["luecken"]]

    rechnung = _wandle(k, lieferschein, "sales_invoice")
    nummer = _nummer(k, rechnung)
    berechnet = dienst.trace(auftragsnummer)
    assert berechnet["summary"]["status"] == "berechnet" and berechnet["summary"]["vollstaendig"] is True
    assert [n["stage"] for n in berechnet["kette"]] == ["auftrag", "lieferschein", "rechnung"]
    assert berechnet["kette"][1]["rechnung"] == nummer and berechnet["kette"][2]["ref"] == nummer
    assert berechnet["kunde"]

    zeile = next(z for z in dienst.list_orders() if z["order_number"] == auftragsnummer)
    assert (zeile["hat_lieferschein"], zeile["hat_rechnung"], zeile["vollstaendig"]) == (True, True, True)


def test_stornierter_lieferschein_zaehlt_nicht_und_fremder_mandant_sieht_nichts(k):
    from app.api.v1.schemas.docflow_schemas import DocflowReverseRequest
    from app.services.o2c_chain_service import O2CChainService

    auftrag, auftragsnummer = _auftrag(k)
    lieferschein = _wandle(k, auftrag, "sales_delivery")
    _svc(k).reverse_document(lieferschein, DocflowReverseRequest(idempotency_key=f"rev-{uuid.uuid4().hex}",
                                                                 reason="Falsch erfasst"))
    dienst = O2CChainService(k["db"], k["t"])
    assert dienst.trace(auftragsnummer)["summary"]["lieferscheine"] == 0
    zeile = next(z for z in dienst.list_orders() if z["order_number"] == auftragsnummer)
    assert zeile["hat_lieferschein"] is False

    assert O2CChainService(k["db"], "anderer-mandant").trace(auftragsnummer) == {
        "found": False, "detail": "Auftrag nicht auflösbar."}
    assert O2CChainService(k["db"], "anderer-mandant").list_orders() == []


def test_positionsabgleich_und_abrechnungsstand_folgen_der_teilumwandlung(k):
    """Geliefert ist die umgewandelte Menge je Position; die Abrechnungsuebersicht zeigt Lieferschein und Rechnung."""
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.services.sales_credit_service import SalesCreditService
    from app.services.sales_match_service import SalesMatchService

    auftrag, auftragsnummer = _auftrag(k)
    position = k["db"].execute(sa.text("SELECT id FROM domain_docflow.document_items WHERE header_id = :id"),
                               {"id": auftrag}).scalar()
    abgleich = SalesMatchService(k["db"], k["t"])
    offen = abgleich.match(auftragsnummer)
    assert offen["positionen"][0]["status"] == "offen" and offen["summary"]["lieferscheine"] == 0

    teil = _svc(k).convert(auftrag, DocflowConvertRequest(
        target_doc_type="sales_delivery", idempotency_key=f"conv-{uuid.uuid4().hex}",
        quantities_by_source_item_id={str(position): 4}))["target_doc_id"]
    stand = abgleich.match(auftrag)
    zeile = stand["positionen"][0]
    assert (zeile["status"], float(zeile["geliefert"]), float(zeile["offen"])) == ("teilgeliefert", 4.0, 6.0)
    assert zeile["wert_offen"] == 120.0  # 6 dt zu 20 EUR
    assert [ls["lieferschein"] for ls in stand["lieferscheine"]] == [_nummer(k, teil)]
    assert next(z for z in abgleich.list_orders() if z["order_number"] == auftragsnummer)["hat_lieferschein"] is True

    kredit = SalesCreditService(k["db"], k["t"])
    assert kredit._billing(auftrag) == [{"lieferschein": _nummer(k, teil), "rechnung": None,
                                         "billing_status": "offen", "datum": kredit._billing(auftrag)[0]["datum"]}]
    rechnung = _wandle(k, teil, "sales_invoice")
    assert kredit._billing(auftrag)[0]["rechnung"] == _nummer(k, rechnung)
    assert kredit._billing(auftrag)[0]["billing_status"] == "berechnet"


def test_offene_auftragspositionen_folgen_docflow_teilmengen_und_storno(k):
    from app.api.v1.endpoints.o2c_chain import (
        OpenOrderPositionsOut,
        delivery_comparison,
        list_open_positions,
    )
    from app.api.v1.schemas.docflow_schemas import DocflowReverseRequest

    def positionen(*, skip=0, limit=100, mandant=k["t"]):
        ergebnis = list_open_positions(skip=skip, limit=limit, db=k["db"], tenant_id=mandant)
        return OpenOrderPositionsOut.model_validate(ergebnis).items

    _auftrag(k, freigeben=False)
    auftrag, nummer = _auftrag(k)
    zeile, = positionen()
    assert (zeile.order_id, zeile.order_number, zeile.article_number, zeile.unit) == (auftrag, nummer, "WEI-1", "dt")
    assert (zeile.ordered_quantity, zeile.allocated_quantity, zeile.open_quantity) == (10, 0, 10)
    assert positionen(mandant="fremd") == []

    zweiter, _ = _auftrag(k)
    seite_eins = positionen(limit=1)
    seite_zwei = positionen(skip=1, limit=1)
    assert {seite_eins[0].order_id, seite_zwei[0].order_id} == {auftrag, zweiter}
    assert positionen(skip=2, limit=1) == []

    teil = _wandle(k, auftrag, "sales_delivery", mengen={zeile.id: 4})
    nach_teil = next(z for z in positionen() if z.id == zeile.id)
    assert (nach_teil.ordered_quantity, nach_teil.allocated_quantity, nach_teil.open_quantity) == (10, 4, 6)

    _wandle(k, auftrag, "sales_delivery", mengen={zeile.id: 6})
    assert {z.order_id for z in positionen()} == {zweiter}
    def vergleich(mandant):
        rows = delivery_comparison(skip=0, limit=100, db=k["db"], tenant_id=mandant)
        return {row.id: row for row in OpenOrderPositionsOut.model_validate(rows).items}

    assert vergleich("fremd") == {}
    voll = vergleich(k["t"])[zeile.id]
    assert (voll.ordered_quantity, voll.allocated_quantity, voll.open_quantity) == (10, 10, 0)
    _svc(k).reverse_document(
        teil, DocflowReverseRequest(idempotency_key=f"rev-{uuid.uuid4().hex}", reason="Falsch erfasst"),
    )
    nach_storno = next(z for z in positionen() if z.id == zeile.id)
    assert (nach_storno.allocated_quantity, nach_storno.open_quantity) == (6, 4)
    assert vergleich(k["t"])[zeile.id] == nach_storno


@pytest.mark.needs_live_db
def test_vk05_auslieferung_teilrechnung_und_mandant(k):
    from datetime import timedelta

    from app.core.business_time import business_date_at
    from app.services.o2c_chain_service import O2CChainService

    auftrag, _ = _auftrag(k)
    ls = _wandle(k, auftrag, "sales_delivery")
    svc = _svc(k)
    tag = business_date_at(svc.fetch_header(ls)["document_date"])

    def auswahl(*, mandant=k["t"], kunde=k["customer"], filiale=0, datum=tag):
        return O2CChainService(k["db"], mandant).list_invoice_candidates(
            customer_id=kunde, branch_number=filiale, start=datum, end=datum,
        )

    assert auswahl() == []  # freigegeben, aber noch nicht ausgeliefert
    svc.lieferung_abschliessen(ls, "PL-VK05")
    zeile, = auswahl()
    assert (zeile["delivery_id"], zeile["open_quantity"]) == (ls, 10)
    assert auswahl(mandant="fremd") == []
    assert auswahl(kunde="anderer-kunde") == []
    assert auswahl(filiale=10) == []
    assert auswahl(datum=tag - timedelta(days=1)) == []
    assert auswahl(datum=tag + timedelta(days=1)) == []
    _wandle(k, ls, "sales_invoice", mengen={zeile["item_id"]: 4})
    teil, = auswahl()
    assert (teil["delivered_quantity"], teil["allocated_quantity"], teil["open_quantity"]) == (10, 4, 6)
    _wandle(k, ls, "sales_invoice", mengen={zeile["item_id"]: 6})
    assert auswahl() == []


@pytest.mark.needs_live_db
def test_vk05_storno_und_direktrechnung(k):
    """Synthetische Altbezüge prüfen, ohne eine Buchung oder einen Storno auszulösen."""
    from app.core.business_time import business_date_at
    from app.services.o2c_chain_service import O2CChainService

    auftrag, _ = _auftrag(k)
    ls = _wandle(k, auftrag, "sales_delivery")
    svc = _svc(k)
    svc.lieferung_abschliessen(ls, "PL-VK05")
    tag = business_date_at(svc.fetch_header(ls)["document_date"])
    db = k["db"]

    def auswahl():
        return O2CChainService(db, k["t"]).list_invoice_candidates(
            customer_id=k["customer"], branch_number=0, start=tag, end=tag,
        )

    for status in ("reversed", "cancelled", "open"):
        rechnung = str(uuid.uuid4())
        db.execute(sa.text("""
            INSERT INTO domain_docflow.document_headers
            (id, tenant_id, doc_type, doc_number, status, source_system, customer_id, currency,
             total_net, total_tax, total_gross, document_date, version, created_at, updated_at)
            VALUES (:id, :t, 'sales_invoice', :nr, :status, 'test', :kunde, 'EUR',
                    200, 0, 200, NOW(), 1, NOW(), NOW())
        """), {"id": rechnung, "t": k["t"], "nr": f"VK05-{status}", "status": status, "kunde": k["customer"]})
        if status != "open":
            db.execute(sa.text("""
                INSERT INTO domain_docflow.document_links
                (id, tenant_id, from_header_id, to_header_id, relation_type, from_item_id, quantity_linked, created_at)
                VALUES (:id, :t, :ls, :nr, 'delivery_to_invoice', :pos, 10, NOW())
            """), {"id": str(uuid.uuid4()), "t": k["t"], "ls": ls, "nr": rechnung, "pos": svc.fetch_items(ls)[0]["id"]})
            assert auswahl()[0]["open_quantity"] == 10
        else:
            db.execute(sa.text("""
                INSERT INTO domain_docflow.document_header_links
                (id, tenant_id, from_header_id, to_header_id, relation_type, created_at)
                VALUES (:id, :t, :auftrag, :nr, 'order_to_invoice', NOW())
            """), {"id": str(uuid.uuid4()), "t": k["t"], "auftrag": auftrag, "nr": rechnung})
            assert auswahl() == []


def test_sammelfakturierung_nimmt_gebuchte_und_abgeschlossene_lieferscheine(k):
    """VK-05 Browserabnahme 26.12.2026: ein gebuchter Lieferschein (Warenausgang, Status posted) fehlte im
    Sammellauf - die Auswahl nahm nur 'completed' (Abschluss ueber die Pickliste). Offene bleiben draussen."""
    from app.core.business_time import business_today

    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.services.o2c_chain_service import O2CChainService

    def vorschau():
        heute = business_today()  # Geschaeftsdatum wie der Dienst; date.today() ist auf dem Runner UTC
        return O2CChainService(k["db"], k["t"]).invoice_preview(
            user={"roles": ["SALES_BEARBEITEN"]}, customer_id=k["customer"], branch_number=0,
            start=heute.replace(day=1), end=heute)

    auftrag, _ = _auftrag(k)
    lieferschein = _wandle(k, auftrag, "sales_delivery")
    assert vorschau() == []  # angelegt (offen), aber nicht geliefert

    _svc(k).post_document(lieferschein, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}"))
    [gruppe] = vorschau()
    [zeile] = gruppe["items"]
    assert (zeile["delivery_id"], str(zeile["open_quantity"])) == (lieferschein, "10.000")

    _wandle(k, lieferschein, "sales_invoice")
    assert vorschau() == []  # berechnet: nichts mehr offen



def test_sammellauf_erzeugt_eine_rechnung_und_ist_idempotent(k):
    """VK-05 Sammellauf (26.12.2026): zwei gebuchte Teillieferungen -> eine ungebuchte Rechnung; derselbe Schluessel
    liefert dieselbe Rechnung, eine veraltete Auswahl wird abgelehnt."""
    from app.core.business_time import business_today

    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.core.exceptions import ConflictError
    from app.services.o2c_chain_service import O2CChainService

    nutzer = {"roles": ["SALES_BEARBEITEN"]}
    heute = business_today()  # Geschaeftsdatum wie der Dienst; date.today() ist auf dem Runner UTC
    filter_ = {"customer_id": k["customer"], "branch_number": 0, "start": heute.replace(day=1), "end": heute}
    dienst = O2CChainService(k["db"], k["t"])

    auftrag, _ = _auftrag(k)
    zeile = k["db"].execute(sa.text("SELECT id FROM domain_docflow.document_items WHERE header_id = :id"),
                            {"id": auftrag}).scalar()
    teile = [_wandle(k, auftrag, "sales_delivery", mengen={str(zeile): menge}) for menge in (4, 6)]
    for ls in teile:
        _svc(k).post_document(ls, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}"))
    [gruppe] = dienst.invoice_preview(user=nutzer, **filter_)
    versionen = {i["delivery_id"]: i["version"] for i in gruppe["items"]}
    auswahl = [{"delivery_id": d, "expected_version": versionen[d]} for d in teile]

    # veraltete Version: abgelehnt, nichts erzeugt
    with pytest.raises(ConflictError):
        dienst.invoice_run(user=nutzer, akteur="verkauf-1", idempotency_key="lauf-alt-0001",
                           deliveries=[{**auswahl[0], "expected_version": auswahl[0]["expected_version"] + 1}, auswahl[1]],
                           **filter_)

    lauf = dienst.invoice_run(user=nutzer, akteur="verkauf-1", idempotency_key="lauf-0001", deliveries=auswahl, **filter_)
    assert lauf["idempotent_hit"] is False and lauf["deliveries"] == teile
    menge = k["db"].execute(sa.text("SELECT SUM(quantity) FROM domain_docflow.document_items WHERE header_id = :id"),
                            {"id": lauf["invoice_id"]}).scalar()
    assert float(menge) == 10.0
    quellen = k["db"].execute(sa.text(
        "SELECT count(*) FROM domain_docflow.document_header_links WHERE tenant_id = :t AND to_header_id = :r "
        "AND relation_type = 'delivery_to_invoice'"), {"t": k["t"], "r": lauf["invoice_id"]}).scalar()
    assert quellen == 2
    assert dienst.invoice_preview(user=nutzer, **filter_) == []  # alles berechnet

    wieder = dienst.invoice_run(user=nutzer, akteur="verkauf-1", idempotency_key="lauf-0001", deliveries=auswahl,
                                **filter_)
    assert (wieder["invoice_id"], wieder["idempotent_hit"]) == (lauf["invoice_id"], True)
    rechnungen = k["db"].execute(sa.text(
        "SELECT count(*) FROM domain_docflow.document_headers WHERE tenant_id = :t AND doc_type = 'sales_invoice' "
        "AND deleted_at IS NULL"), {"t": k["t"]}).scalar()
    assert rechnungen == 1


def test_fakturierungslauf_ueber_alle_kunden_einer_niederlassung(k, monkeypatch):
    """VK-05 Fakturierungslauf (L3 F8, 26.12.2026): aufbereiten ueber alle Kunden, je Kunde eine ungebuchte Rechnung;
    ein abgelehnter Kunde haelt die anderen nicht auf, derselbe Laufschluessel erzeugt nichts doppelt."""
    from app.core.business_time import business_today

    from stammsaetze import lege_kunden_an

    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.services.o2c_chain_service import O2CChainService

    # Abgelehnte Gruppen rollen im Betrieb nur ihre eigene, noch offene Arbeit zurueck; hier bliebe sonst die ganze
    # Testtransaktion auf der Strecke (commit ist flush). Die Ablehnung faellt vor jedem Schreiben.
    monkeypatch.setattr(k["db"], "rollback", lambda: None)
    nutzer = {"roles": ["SALES_BEARBEITEN"]}
    heute = business_today()  # Geschaeftsdatum wie der Dienst; date.today() ist auf dem Runner UTC
    zeitraum = {"branch_number": 0, "start": heute.replace(day=1), "end": heute}
    dienst = O2CChainService(k["db"], k["t"])
    zweiter = str(uuid.uuid4())
    lege_kunden_an(k["db"], k["t"], zweiter)
    for kunde in (k["customer"], zweiter):
        auftrag, _ = _auftrag({**k, "customer": kunde})
        ls = _wandle(k, auftrag, "sales_delivery")
        _svc(k).post_document(ls, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}"))

    uebersicht = dienst.invoice_run_overview(user=nutzer, **zeitraum)
    assert {g["customer_id"] for g in uebersicht} == {k["customer"], zweiter}
    assert all(len(g["deliveries"]) == 1 and g["positions"] == 1 for g in uebersicht)
    erste = next(g for g in uebersicht if g["customer_id"] == k["customer"])
    veraltet = next(g for g in uebersicht if g["customer_id"] == zweiter)
    veraltet = {**veraltet, "deliveries": [{**veraltet["deliveries"][0],
                                            "expected_version": veraltet["deliveries"][0]["expected_version"] + 1}]}

    with pytest.raises(ValueError, match="doppelte Kundengruppe"):
        dienst.invoice_run_all(user=nutzer, akteur="verkauf-1", idempotency_key="fl-lauf-0002",
                               groups=[erste, erste], **zeitraum)
    assert k["db"].execute(sa.text(
        "SELECT count(*) FROM domain_docflow.document_headers WHERE tenant_id = :t "
        "AND doc_type = 'sales_invoice'"
    ), {"t": k["t"]}).scalar_one() == 0
    assert dienst.invoice_run_overview(user=nutzer, **zeitraum) == uebersicht

    lauf = dienst.invoice_run_all(user=nutzer, akteur="verkauf-1", idempotency_key="fl-lauf-0001",
                                  groups=[erste, veraltet], **zeitraum)
    assert (lauf["erzeugt"], lauf["abgelehnt"]) == (1, 1)
    abgelehnt = next(e for e in lauf["ergebnisse"] if e["status"] == "abgelehnt")
    assert (abgelehnt["customer_id"], abgelehnt["grund"]) == (zweiter, "Auswahl ist nicht mehr aktuell")
    rechnung = next(e for e in lauf["ergebnisse"] if e["status"] == "erzeugt")["invoice_id"]

    # Neu aufbereiten: nur noch der zweite Kunde ist offen. Derselbe Schluessel liefert fuer den ersten dieselbe Rechnung.
    [rest] = dienst.invoice_run_overview(user=nutzer, **zeitraum)
    assert rest["customer_id"] == zweiter
    wieder = dienst.invoice_run_all(user=nutzer, akteur="verkauf-1", idempotency_key="fl-lauf-0001",
                                    groups=[erste, rest], **zeitraum)
    assert (wieder["erzeugt"], wieder["abgelehnt"]) == (2, 0)
    assert next(e for e in wieder["ergebnisse"] if e["customer_id"] == k["customer"])["invoice_id"] == rechnung
    rechnungen = k["db"].execute(sa.text(
        "SELECT customer_id FROM domain_docflow.document_headers WHERE tenant_id = :t AND doc_type = 'sales_invoice' "
        "AND deleted_at IS NULL"), {"t": k["t"]}).scalars().all()
    assert sorted(rechnungen) == sorted([k["customer"], zweiter])
    assert dienst.invoice_run_overview(user=nutzer, **zeitraum) == []
