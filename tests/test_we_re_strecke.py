"""Z2d: bestaetigte Streckenlieferung bucht Wareneinsatz an WE/RE (Nutzerentscheidung 08.12.2026).

Echte Dienste (DocflowService, Buchungsdienst, Kontierung) gegen PostgreSQL in einer zurueckgerollten Transaktion auf
dem Pruefstand. Nur synthetische Konten (9xxx), Partner und Betraege. Beispiel der Nutzervorgabe: 25 t Duenger zu
320 EUR/t -> Wareneinsatz 8.000 EUR an WE/RE 8.000 EUR.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

D = Decimal
EINSATZ, WE_RE = "9300", "9310"  # synthetische Testkonten, kein Mandantenkontenplan


@pytest.fixture()
def strecke():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"wr-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerschluessel import richte_skr03_ein

            richte_skr03_ein(db, t)  # Regel-Steuerschluessel (9 = Vorsteuer 19 %) fuer die Eingangsrechnung
            konten = {}
            for nr, art in ((EINSATZ, "expense"), (WE_RE, "liability")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            for nr, gruppe in (("DUENGER-1", "KAS"), ("DUENGER-2", "OHNE-REGEL"), ("MINERAL-1", "MINERAL")):
                db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                                "warengruppe, lagerorte, is_active) VALUES (:id, :t, :nr, :nr, 't', :g, '[]', true)"),
                           {"id": f"{t}-{nr}", "t": t, "nr": nr, "g": gruppe})
            for gruppe, sparte in (("KAS", "duenger"), ("MINERAL", "futtermittel")):
                for rolle, nr in (("wareneinsatz", EINSATZ), ("we_re", WE_RE)):
                    _regel(db, t, gruppe, sparte, rolle, konten[nr])
            lieferant = str(uuid.uuid4())
            db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname) "
                            "VALUES (:id, :t, 'L-1', 'Testlieferant')"), {"id": lieferant, "t": t})
            db.commit()
            yield db, t, lieferant
        finally:
            tx.rollback()


def _regel(db, t, gruppe, sparte, rolle, konto_id):
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_erp.kontierungsregeln_agrar (tenant_id, katalogversion, artikelgruppe, "
                    "belegart, rolle, sparte, konto_id, gueltig_von, gueltig_bis, freigabegrund, freigegeben_von) "
                    "VALUES (:t, 1, :g, 'streckenlieferung', :r, :s, :k, DATE '2026-01-01', DATE '2027-12-31', "
                    "'synthetischer Test', 'test')"), {"t": t, "g": gruppe, "r": rolle, "s": sparte, "k": konto_id})


def _lieferung(db, t, lieferant, positionen, bestellfall="direktlieferung", menge=None):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(db, t, "einkauf")
    mehr = {"bestellfall__bestellfall": bestellfall} if bestellfall else {}
    bestellung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_order", "doc_number": f"PO-{uuid.uuid4().hex[:6]}", "supplier_id": lieferant,
        "document_date": "2026-11-20T10:00:00", "items": positionen, **mehr}))
    svc.release(bestellung, f"r-{uuid.uuid4().hex}", None, "einkauf")
    zeilen = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h ORDER BY line_number"),
                        {"h": bestellung}).scalars().all()
    mengen = {str(z): m for z, m in zip(zeilen, menge)} if menge else {}
    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}",
        quantities_by_source_item_id=mengen))["target_doc_id"])
    if db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                  {"id": eingang}).scalar() == "draft":
        svc.release(eingang, f"r-{uuid.uuid4().hex}", None, "einkauf")
    return eingang


def _bestaetigen(db, t, eingang, tag=date(2026, 11, 25), schluessel=None):
    from app.services.docflow_service import DocflowService

    return DocflowService(db, t, "disposition").strecke_bestaetigen(
        eingang, tag, schluessel or f"s-{uuid.uuid4().hex}", None, "disposition")


def _salden(db, journal):
    from sqlalchemy import text

    return {k: D(str(v)) for k, v in db.execute(text("""
        SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l
        JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id WHERE l.journal_entry_id = :j
        GROUP BY coa.account_number"""), {"j": journal}).all()}


def test_bestaetigte_strecke_bucht_wareneinsatz_an_we_re_ohne_bestand(strecke):
    from sqlalchemy import text

    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t",
                                             "unit_price": 320}])
    ergebnis = _bestaetigen(db, t, eingang)["payload"]
    assert (ergebnis["gebucht"], ergebnis["klaerung"]) == (1, 0)
    assert _salden(db, ergebnis["journal_entry_id"]) == {EINSATZ: D("8000.00"), WE_RE: D("-8000.00")}
    zeile = offene_positionen(db, t)[0]
    assert (zeile["status"], zeile["preisquelle"], zeile["betrag"], zeile["offen"]) == \
        ("gebucht", "bestellpreis", D("8000.00"), D("8000.00"))
    assert zeile["regelversion"] == "WERE-2026.12" and zeile["preisherkunft"].startswith("Bestellung")
    assert db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                      {"id": eingang}).scalar() == "completed"
    assert db.execute(text("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 0  # kein fiktiver Bestand
    assert db.execute(text("SELECT count(*) FROM domain_erp.offene_posten WHERE tenant_id = :t"), {"t": t}).scalar() == 0


def test_bestaetigte_menge_zaehlt_nicht_die_bestellmenge(strecke):
    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t",
                                             "unit_price": 320}], menge=[24.5])
    ergebnis = _bestaetigen(db, t, eingang)["payload"]
    assert _salden(db, ergebnis["journal_entry_id"])[EINSATZ] == D("7840.00")


def test_wiederholte_bestaetigung_bucht_nicht_doppelt(strecke):
    from sqlalchemy import text

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 10, "unit": "t",
                                             "unit_price": 300}])
    _bestaetigen(db, t, eingang, schluessel="gleich-1234")
    assert _bestaetigen(db, t, eingang, schluessel="gleich-1234").get("idempotent_hit") is True
    from app.core.exceptions import ValidationFailedError

    with pytest.raises(ValidationFailedError):  # Beleg ist abgeschlossen - zweite Bestaetigung abgelehnt
        _bestaetigen(db, t, eingang)
    assert db.execute(text("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t "
                           "AND source = 'streckenlieferung'"), {"t": t}).scalar() == 1


def test_ohne_preis_oder_kontierung_bleibt_klaerung_sichtbar_und_ungebucht(strecke):
    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [
        {"article_number": "DUENGER-1", "quantity": 5, "unit": "t", "unit_price": 0},
        {"article_number": "DUENGER-2", "quantity": 5, "unit": "t", "unit_price": 310}])
    ergebnis = _bestaetigen(db, t, eingang)["payload"]
    assert (ergebnis["gebucht"], ergebnis["klaerung"], ergebnis["journal_entry_id"]) == (0, 2, None)
    gruende = {z["artikel_nr"]: z["klaerung_grund"] for z in offene_positionen(db, t, status="klaerung")}
    assert gruende["DUENGER-1"].startswith("Keine belastbare Bewertung")
    assert gruende["DUENGER-2"].startswith("Kontierung fehlt")
    assert all(z["betrag"] is None for z in offene_positionen(db, t))  # nie Nullbewertung


def test_verbindlicher_kontraktpreis_geht_dem_bestellpreis_vor(strecke):
    from sqlalchemy import text

    from app.finance.we_re import bewerten

    db, t, _ = strecke
    for nr, modell, preis in (("K-FEST", "fixed", 31.5), ("K-MATIF", "matif", 99)):
        kid = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_ops.kon_contract (contract_id, contract_no, contract_type, party_id, quantity_type, "
                        "status, unit, pricing_model, total_quantity, tenant_id) VALUES (:id, :nr, 'EINKAUF', 'L-1', "
                        "'FIX', 'OFFEN', 'dt', :m, 1000, :t)"), {"id": kid, "nr": nr, "m": modell, "t": t})
        db.execute(text("INSERT INTO domain_ops.kon_contract_line (line_id, contract_id, position_no, article_id, "
                        "unit_price, tenant_id) VALUES (:id, :k, 1, 'DUENGER-1', :p, :t)"),
                   {"id": str(uuid.uuid4()), "k": kid, "p": preis, "t": t})
    fest = bewerten(db, t, {"article_number": "DUENGER-1", "unit": "t", "contract_ref": "K-FEST", "unit_price": 300})
    assert (fest.quelle, fest.preis) == ("kontraktpreis", D("315.0"))  # 31,50 EUR/dt = 315 EUR/t
    formel = bewerten(db, t, {"article_number": "DUENGER-1", "unit": "t", "contract_ref": "K-MATIF",
                              "unit_price": 300})
    assert formel.quelle == "vorlaeufiger_abrechnungspreis"
    leer = bewerten(db, t, {"article_number": "DUENGER-1", "unit": "t", "contract_ref": "K-MATIF"})
    assert leer.quelle == "keine" and "noch nicht festgestellt" in leer.herkunft


def test_nur_direktlieferung_ist_eine_streckenlieferung(strecke):
    from app.core.exceptions import ValidationFailedError

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                             "unit_price": 300}], bestellfall=None)
    with pytest.raises(ValidationFailedError):
        _bestaetigen(db, t, eingang)


def test_gesperrte_periode_schreibt_nichts(strecke, monkeypatch):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.services.finance_transaction_service import FinanceTransactionService

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 2, "unit": "t",
                                             "unit_price": 300}])
    db.commit()

    def _gesperrt(self, periode):
        raise ValidationFailedError(f"Periode {periode} ist gesperrt")

    monkeypatch.setattr(FinanceTransactionService, "check_period_open", _gesperrt)
    with pytest.raises(ValidationFailedError):
        _bestaetigen(db, t, eingang)
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 0
    assert db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                      {"id": eingang}).scalar() == "open"


def test_liste_trennt_mandanten(strecke):
    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                             "unit_price": 300}])
    _bestaetigen(db, t, eingang)
    assert len(offene_positionen(db, t)) == 1
    assert offene_positionen(db, "fremder-mandant") == []
    assert offene_positionen(db, t, lieferant_id="anderer") == []
    assert offene_positionen(db, t, bis=date(2026, 11, 1)) == []


def test_liste_ueber_den_lesenden_endpunkt(strecke):
    from app.api.v1.endpoints.we_re_verpflichtungen import geliefert_nicht_berechnet

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t",
                                             "unit_price": 320}])
    _bestaetigen(db, t, eingang)
    zeilen = geliefert_nicht_berechnet(lieferant_id=None, bis=None, status=None, db=db, tenant_id=t)
    assert [(z.artikel_nr, z.offen, z.status) for z in zeilen] == [("DUENGER-1", D("8000.00"), "gebucht")]


def test_produktivmarke_bricht_bereinigung_ab(strecke):
    from sqlalchemy import text

    from app.core.produktivmarke import ProduktivmarkeGesetzt, verlange_keine_produktivmarke

    db, t, _ = strecke
    verlange_keine_produktivmarke(db, [t], zweck="Test")  # ohne Marke: erlaubt
    db.execute(text("INSERT INTO domain_shared.system_properties (id, tenant_id, property_key, property_value) "
                    "VALUES (:id, :t, 'produktivstart', '2027-01-01')"), {"id": str(uuid.uuid4()), "t": t})
    with pytest.raises(ProduktivmarkeGesetzt):
        verlange_keine_produktivmarke(db, [t], zweck="Test")
    verlange_keine_produktivmarke(db, ["anderer-mandant"], zweck="Test")
    with pytest.raises(ProduktivmarkeGesetzt):
        verlange_keine_produktivmarke(db, zweck="Test")


# ── Z2d-2: Eingangsrechnung verrechnet WE/RE ───────────────────────────────────────────────────────────────────

def _rechnung(db, t, quelle, preis=None, menge=None, buchen=True):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowPostRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(db, t, "einkauf")
    rechnung = str(svc.convert(quelle, DocflowConvertRequest(
        target_doc_type="purchase_invoice", idempotency_key=f"c-{uuid.uuid4().hex}",
        quantities_by_source_item_id=menge or {}))["target_doc_id"])
    if preis is not None:
        for pos in db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                              {"h": rechnung}).scalars():
            svc.position_korrigieren(rechnung, str(pos), unit_price=D(str(preis)), grund="Preis laut Rechnung")
    if buchen:
        if db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                      {"id": rechnung}).scalar() == "draft":
            svc.release(rechnung, f"r-{uuid.uuid4().hex}", None, "einkauf")
        _rechnung_buchen(db, t, rechnung)
    return rechnung


def _rechnungsjournal(db, t, rechnung):
    from sqlalchemy import text

    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": rechnung}).scalar()
    return db.execute(text("SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t AND reference = :n "
                           "AND source = 'purchase_invoice'"), {"t": t, "n": nummer}).scalar()


def _strecke_mit_rechnung(db, t, lieferant, menge=25, preis=320, artikel="DUENGER-1"):
    eingang = _lieferung(db, t, lieferant, [{"article_number": artikel, "quantity": menge, "unit": "t",
                                             "unit_price": preis, "tax_code": "9"}])
    _bestaetigen(db, t, eingang)
    return eingang


def test_rechnung_zum_lieferpreis_loest_we_re_vollstaendig_auf(strecke):
    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang)))
    assert salden[WE_RE] == D("8000.00") and salden["1576"] == D("1520.00")
    assert sum(salden.values()) == 0 and D("-9520.00") in salden.values()  # Kreditor 9.520 EUR
    assert "3400" not in salden  # kein zusaetzlicher Aufwand
    assert offene_positionen(db, t) == []


def test_preisdifferenz_der_nutzervorgabe_323_statt_320(strecke):
    from sqlalchemy import text

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang, preis=323)))
    # WE/RE 8.000 + zusaetzlicher Wareneinsatz 75 an Kreditor 8.075 (+ Vorsteuer 1.534,25)
    assert salden[WE_RE] == D("8000.00") and salden["3400"] == D("75.00") and salden["1576"] == D("1534.25")
    assert db.execute(text("SELECT status, verrechnet FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).one() == ("verrechnet", D("8000.00"))


def test_niedrigerer_rechnungspreis_mindert_den_aufwand(strecke):
    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang, preis=318)))
    assert salden[WE_RE] == D("8000.00") and salden["3400"] == D("-50.00")


def test_teilrechnung_und_restrechnung(strecke):
    from sqlalchemy import text

    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    gr_pos = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                        {"h": eingang}).scalar()
    _rechnung(db, t, eingang, menge={str(gr_pos): 10})
    zeile = offene_positionen(db, t)[0]
    assert (zeile["status"], zeile["verrechnet"], zeile["offen"]) == ("teilverrechnet", D("3200.00"), D("4800.00"))
    _rechnung(db, t, eingang, menge={str(gr_pos): 15})
    assert offene_positionen(db, t) == []


def test_doppelte_rechnung_auf_dieselbe_lieferung_wird_nicht_gebucht(strecke):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    _rechnung(db, t, eingang)
    with pytest.raises(ConflictError, match="umgewandelt"):  # Docflow: kein zweiter Folgebeleg ohne Mengenangabe
        _rechnung(db, t, eingang)
    db.rollback()
    # Auch ohne die Docflow-Sperre: eine weitere Rechnung auf dieselbe, schon berechnete Lieferung haelt die
    # WE/RE-Pruefung auf (hier dieselben Positionsbezuege noch einmal verplant).
    from app.finance.we_re import verrechnung_planen

    erste = db.execute(text("SELECT h.id FROM domain_docflow.document_headers h WHERE h.tenant_id = :t "
                            "AND h.doc_type = 'purchase_invoice'"), {"t": t}).scalar()
    with pytest.raises(ConflictError, match="bereits vollstaendig berechnet"):
        verrechnung_planen(db, t, erste)


def test_storno_der_rechnung_oeffnet_we_re_wieder(strecke):
    from app.finance.we_re import offene_positionen
    from app.services.finance_belegbuchung import storniere_eingangsrechnung
    from sqlalchemy import text

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang)
    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": rechnung}).scalar()
    storniere_eingangsrechnung(db, t, nummer=nummer, grund="Test")
    zeile = offene_positionen(db, t)[0]
    assert (zeile["status"], zeile["offen"]) == ("gebucht", D("8000.00"))


def test_rechnung_vor_lieferung_bucht_keinen_zweiten_wareneinsatz(strecke):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest, DocflowPostRequest
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    svc = DocflowService(db, t, "einkauf")
    bestellung = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_order", "doc_number": f"PO-{uuid.uuid4().hex[:6]}", "supplier_id": lieferant,
        "document_date": "2026-11-20T10:00:00", "bestellfall__bestellfall": "direktlieferung",
        "items": [{"article_number": "DUENGER-1", "quantity": 10, "unit": "t", "unit_price": 300, "tax_code": "9"}]}))
    svc.release(bestellung, f"r-{uuid.uuid4().hex}", None, "einkauf")
    rechnung = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="purchase_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    svc.post_document(rechnung, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="einkauf"))
    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    if db.execute(text("SELECT status FROM domain_docflow.document_headers WHERE id = :id"),
                  {"id": eingang}).scalar() == "draft":
        svc.release(eingang, f"r-{uuid.uuid4().hex}", None, "einkauf")
    ergebnis = _bestaetigen(db, t, eingang)["payload"]
    assert (ergebnis["gebucht"], ergebnis["journal_entry_id"]) == (0, None)
    assert db.execute(text("SELECT status FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == "erledigt"


def test_position_korrigieren_nur_vor_der_buchung_und_mit_bezug(strecke):
    from sqlalchemy import text

    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    svc = DocflowService(db, t, "einkauf")
    pos = db.execute(text("SELECT id, source_line_id FROM domain_docflow.document_items WHERE header_id = :h"),
                     {"h": rechnung}).one()
    svc.position_korrigieren(rechnung, str(pos[0]), unit_price=D("323"), quantity=D("24"), grund="laut Rechnung")
    neu = db.execute(text("SELECT source_line_id, line_total_net FROM domain_docflow.document_items WHERE id = :i"),
                     {"i": pos[0]}).one()
    assert neu == (pos[1], D("7752.00"))
    with pytest.raises(ValidationFailedError):
        svc.position_korrigieren(rechnung, str(pos[0]), grund="leer")
    with pytest.raises(EntityNotFoundError):
        svc.position_korrigieren(rechnung, "gibt-es-nicht", unit_price=D("1"), grund="x")
    with pytest.raises(ValidationFailedError):  # Wareneingang abgeschlossen
        svc.position_korrigieren(eingang, str(pos[1]), unit_price=D("1"), grund="kein Entwurf")
    _rechnung_buchen(db, t, rechnung)
    with pytest.raises(ValidationFailedError):  # gebuchte Rechnung bleibt unveraenderlich
        svc.position_korrigieren(rechnung, str(pos[0]), unit_price=D("1"), grund="gebucht")


CONTROLLER = {"sub": "carl", "name": "c.boekhoff", "roles": ["controller"]}


def _rechnung_buchen(db, t, rechnung):
    """Bucht die Eingangsrechnung; verlangt die Freigabematrix eine zweite Person (Preisabweichung, Dublette),
    gibt der Controller frei - wie in der Rechnungspruefung."""
    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.core.exceptions import ConflictError
    from app.services.docflow_freigabe import DocflowFreigabe
    from app.services.docflow_service import DocflowService

    def buchen():
        DocflowService(db, t, "einkauf").post_document(
            rechnung, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="einkauf"))

    try:
        buchen()
    except ConflictError as gesperrt:
        if "Freigabe erforderlich" not in str(gesperrt):
            raise
        db.rollback()
        freigabe = DocflowFreigabe(db, t).beantrage(rechnung, "post", "einkauf", "Rechnungspruefung")
        DocflowFreigabe(db, t).entscheide(rechnung, freigabe["id"], CONTROLLER, True, "geprueft")
        buchen()


def test_rechnung_erledigt_eine_klaerungsposition_ohne_we_re(strecke):
    from sqlalchemy import text

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant, artikel="DUENGER-2")  # ohne Kontierung -> Klaerung
    assert db.execute(text("SELECT status FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == "klaerung"
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang)))
    assert WE_RE not in salden and salden["3400"] == D("8000.00")  # nichts aus WE/RE, voller Aufwand
    assert db.execute(text("SELECT status FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == "erledigt"


# ── Review 08.12.2026: Kontraktzeile, Klaerung aufloesen, Stichtag, Abstimmung, Mehrfachfaelle ────────────────────

def test_einzeiliger_kontrakt_eines_anderen_artikels_ist_kein_preis(strecke):
    from sqlalchemy import text

    from app.finance.we_re import bewerten

    db, t, _ = strecke
    kid = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_ops.kon_contract (contract_id, contract_no, contract_type, party_id, "
                    "quantity_type, status, unit, pricing_model, total_quantity, tenant_id) VALUES (:id, 'K-ANDERS', "
                    "'EINKAUF', 'L-1', 'FIX', 'OFFEN', 't', 'fixed', 100, :t)"), {"id": kid, "t": t})
    db.execute(text("INSERT INTO domain_ops.kon_contract_line (line_id, contract_id, position_no, article_id, "
                    "unit_price, tenant_id) VALUES (:id, :k, 1, 'MINERAL-1', 999, :t)"),
               {"id": str(uuid.uuid4()), "k": kid, "t": t})
    b = bewerten(db, t, {"article_number": "DUENGER-1", "unit": "t", "contract_ref": "K-ANDERS", "unit_price": 300})
    assert (b.quelle, b.preis) == ("vorlaeufiger_abrechnungspreis", D("300"))


def test_klaerung_wird_nach_ergaenzter_kontierung_nachvollziehbar_aufgeloest(strecke):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.we_re import klaerung_aufloesen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-2", "quantity": 25, "unit": "t",
                                             "unit_price": 320}])
    _bestaetigen(db, t, eingang)
    pid = db.execute(text("SELECT id FROM domain_erp.we_re_positionen WHERE tenant_id = :t"), {"t": t}).scalar()
    with pytest.raises(ValidationFailedError):  # weiter ohne Kontierung: nichts geschrieben
        klaerung_aufloesen(db, t, pid, "fibu")
    assert db.execute(text("SELECT status, journal_entry_id FROM domain_erp.we_re_positionen WHERE id = :id"),
                      {"id": pid}).one() == ("klaerung", None)
    konten = dict(db.execute(text("SELECT account_number, id FROM domain_erp.chart_of_accounts WHERE tenant_id = :t "
                                  "AND account_number IN (:a, :b)"), {"t": t, "a": EINSATZ, "b": WE_RE}).all())
    for rolle, nr in (("wareneinsatz", EINSATZ), ("we_re", WE_RE)):
        _regel(db, t, "OHNE-REGEL", "duenger", rolle, konten[nr])
    ergebnis = klaerung_aufloesen(db, t, pid, "fibu")
    assert ergebnis["betrag"] == D("8000.00")
    assert _salden(db, ergebnis["journal_entry_id"]) == {EINSATZ: D("8000.00"), WE_RE: D("-8000.00")}
    zeile = db.execute(text("SELECT status, aufgeloest_von, frueherer_klaerungsgrund, klaerung_grund "
                            "FROM domain_erp.we_re_positionen WHERE id = :id"), {"id": pid}).one()
    assert zeile[0] == "gebucht" and zeile[1] == "fibu" and zeile[2].startswith("Kontierung fehlt") and zeile[3] is None
    with pytest.raises(ConflictError):  # zweite Aufloesung bucht nicht doppelt
        klaerung_aufloesen(db, t, pid, "fibu")


def test_stichtag_dezember_lieferung_januar_rechnung(strecke):
    from sqlalchemy import text

    from app.finance.we_re import abstimmung, offene_positionen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t",
                                             "unit_price": 320, "tax_code": "9"}])
    _bestaetigen(db, t, eingang, tag=date(2026, 12, 28))
    rechnung = _rechnung(db, t, eingang, buchen=False)
    db.execute(text("UPDATE domain_docflow.document_headers SET document_date = '2027-01-10' WHERE id = :id"),
               {"id": rechnung})
    _rechnung_buchen(db, t, rechnung)
    dezember = offene_positionen(db, t, bis=date(2026, 12, 31))
    assert [(z["status"], z["offen"]) for z in dezember] == [("gebucht", D("8000.00"))]
    assert offene_positionen(db, t, bis=date(2027, 1, 31)) == []
    for tag, erwartet in ((date(2026, 12, 31), D("8000.00")), (date(2027, 1, 31), D("0"))):
        stand = abstimmung(db, t, tag)
        assert (stand["nebenbuch"], stand["hauptbuch"], stand["abgestimmt"]) == (erwartet, erwartet, True), tag


def _docflow_storno(db, t, beleg):
    """Storno ueber Docflow (Beleg reversed, Buchung gegengebucht) - wie in der Maske; bei Bedarf mit Freigabe."""
    from app.api.v1.schemas.docflow_schemas import DocflowReverseRequest
    from app.core.exceptions import ConflictError
    from app.services.docflow_freigabe import DocflowFreigabe
    from app.services.docflow_service import DocflowService

    def storno():
        DocflowService(db, t, "einkauf").reverse_document(
            beleg, DocflowReverseRequest(idempotency_key=f"s-{uuid.uuid4().hex}", reason="Test-Storno"))

    try:
        storno()
    except ConflictError as gesperrt:
        if "Freigabe erforderlich" not in str(gesperrt):
            raise
        db.rollback()
        freigabe = DocflowFreigabe(db, t).beantrage(beleg, "reverse", "einkauf", "Storno")
        DocflowFreigabe(db, t).entscheide(beleg, freigabe["id"], CONTROLLER, True, "geprueft")
        storno()


def test_abstimmung_bei_teilrechnung_und_storno(strecke):
    from sqlalchemy import text

    from app.finance.we_re import abstimmung

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    gr_pos = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h"),
                        {"h": eingang}).scalar()
    rechnung = _rechnung(db, t, eingang, menge={str(gr_pos): 10})
    stand = abstimmung(db, t)
    assert (stand["nebenbuch"], stand["hauptbuch"], stand["abgestimmt"]) == (D("4800.00"), D("4800.00"), True)
    _docflow_storno(db, t, rechnung)
    stand = abstimmung(db, t)
    assert (stand["nebenbuch"], stand["hauptbuch"], stand["abgestimmt"]) == (D("8000.00"), D("8000.00"), True)
    _rechnung(db, t, eingang, menge={str(gr_pos): 25})  # erneute Buchung nach Storno
    stand = abstimmung(db, t)
    assert (stand["nebenbuch"], stand["hauptbuch"], stand["abgestimmt"]) == (D("0"), D("0"), True)


def test_mehrere_artikel_warengruppen_und_steuersaetze(strecke):
    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [
        {"article_number": "DUENGER-1", "quantity": 10, "unit": "t", "unit_price": 300, "tax_code": "9"},
        {"article_number": "MINERAL-1", "quantity": 2, "unit": "t", "unit_price": 1000, "tax_code": "8"}])
    ergebnis = _bestaetigen(db, t, eingang)["payload"]
    assert _salden(db, ergebnis["journal_entry_id"]) == {EINSATZ: D("5000.00"), WE_RE: D("-5000.00")}
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang)))
    assert salden[WE_RE] == D("5000.00") and salden["1576"] == D("570.00") and salden["1571"] == D("140.00")
    assert "3400" not in salden and "3300" not in salden
    assert offene_positionen(db, t) == []


def test_fremde_frachtrechnung_beruehrt_we_re_nicht(strecke):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.finance.we_re import abstimmung
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    _strecke_mit_rechnung(db, t, lieferant)
    fracht = DocflowService(db, t, "einkauf").create_document(DocflowCreateRequest.model_validate({
        "doc_type": "purchase_invoice", "doc_number": f"FR-{uuid.uuid4().hex[:6]}", "supplier_id": lieferant,
        "document_date": "2026-11-26T10:00:00",
        "items": [{"article_number": "FRACHT", "quantity": 1, "unit": "Stk", "unit_price": 450, "tax_code": "9"}]}))
    DocflowService(db, t, "einkauf").release(fracht, f"r-{uuid.uuid4().hex}", None, "einkauf")
    _rechnung_buchen(db, t, fracht)
    salden = _salden(db, _rechnungsjournal(db, t, fracht))
    assert WE_RE not in salden and salden["3400"] == D("450.00")
    stand = abstimmung(db, t)
    assert (stand["nebenbuch"], stand["abgestimmt"]) == (D("8000.00"), True)


def test_qualitaetsabschlag_als_preisminderung(strecke):
    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang, preis=312)))  # 8 EUR/t Feuchteabzug
    assert salden[WE_RE] == D("8000.00") and salden["3400"] == D("-200.00")


def test_widerspruechliche_bestellverknuepfung_wird_nicht_aufgeloest(strecke):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                             "unit_price": 300}])
    zweite = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                            "unit_price": 300}])
    fremd = db.execute(text("SELECT from_header_id FROM domain_docflow.document_links WHERE to_header_id = :e"),
                       {"e": zweite}).scalar()
    db.execute(text("INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, "
                    "relation_type, created_at) VALUES (:id, :t, :f, :e, 'order_to_receipt', now())"),
               {"id": str(uuid.uuid4()), "t": t, "f": fremd, "e": eingang})
    with pytest.raises(ValidationFailedError, match="mehreren Bestellungen"):
        _bestaetigen(db, t, eingang)
