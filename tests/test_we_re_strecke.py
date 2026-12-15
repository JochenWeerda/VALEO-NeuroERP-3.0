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
EINSATZ2, WE_RE2 = "9301", "9311"  # zweite Warengruppe (Mineralfutter) mit eigenen Konten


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
            for nr, art in ((EINSATZ, "expense"), (WE_RE, "liability"), (EINSATZ2, "expense"), (WE_RE2, "liability")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            from app.services.funktionale_gruppen import KONTENFINDUNG, anlegen, zuordnen

            for gruppe in ("KAS", "OHNE-REGEL", "MINERAL"):
                anlegen(db, t, KONTENFINDUNG, gruppe)
            for nr, gruppe in (("DUENGER-1", "KAS"), ("DUENGER-2", "OHNE-REGEL"), ("MINERAL-1", "MINERAL")):
                db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                                "lagerorte, is_active) VALUES (:id, :t, :nr, :nr, 't', '[]', true)"),
                           {"id": f"{t}-{nr}", "t": t, "nr": nr})
                zuordnen(db, t, f"{t}-{nr}", KONTENFINDUNG, gruppe)
            for gruppe, sparte, einsatz, we_re in (("KAS", "duenger", EINSATZ, WE_RE),
                                                   ("MINERAL", "futtermittel", EINSATZ2, WE_RE2)):
                for rolle, nr in (("wareneinsatz", einsatz), ("we_re", we_re)):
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
    assert salden[WE_RE] == D("8000.00") and salden[EINSATZ] == D("75.00") and salden["1576"] == D("1534.25")
    assert "3400" not in salden  # Differenz auf den Wareneinsatz der Lieferung, nicht auf das Rechnungskonto
    assert db.execute(text("SELECT status, verrechnet FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).one() == ("verrechnet", D("8000.00"))


def test_niedrigerer_rechnungspreis_mindert_den_aufwand(strecke):
    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang, preis=318)))
    assert salden[WE_RE] == D("8000.00") and salden[EINSATZ] == D("-50.00")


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
    assert _salden(db, ergebnis["journal_entry_id"]) == {EINSATZ: D("3000.00"), WE_RE: D("-3000.00"),
                                                         EINSATZ2: D("2000.00"), WE_RE2: D("-2000.00")}
    salden = _salden(db, _rechnungsjournal(db, t, _rechnung(db, t, eingang)))
    assert (salden[WE_RE], salden[WE_RE2]) == (D("3000.00"), D("2000.00"))
    assert salden["1576"] == D("570.00") and salden["1571"] == D("140.00")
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
    assert salden[WE_RE] == D("8000.00") and salden[EINSATZ] == D("-200.00")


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


# ── Review 2 (PR #321, 08.12.2026) ───────────────────────────────────────────────────────────────────────────────

def _positionen(db, beleg):
    from sqlalchemy import text

    return [str(i) for i in db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id = :h "
                                            "ORDER BY line_number"), {"h": beleg}).scalars()]


def test_preisabweichungen_konten_genau_bei_gleichem_steuerschluessel(strecke):
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [
        {"article_number": "DUENGER-1", "quantity": 10, "unit": "t", "unit_price": 300, "tax_code": "9"},
        {"article_number": "MINERAL-1", "quantity": 2, "unit": "t", "unit_price": 1000, "tax_code": "9"}])
    _bestaetigen(db, t, eingang)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    duenger, mineral = _positionen(db, rechnung)
    svc = DocflowService(db, t, "einkauf")
    svc.position_korrigieren(rechnung, duenger, unit_price=D("310"), grund="laut Rechnung")   # +100
    svc.position_korrigieren(rechnung, mineral, unit_price=D("950"), grund="laut Rechnung")   # -100
    _rechnung_buchen(db, t, rechnung)
    salden = _salden(db, _rechnungsjournal(db, t, rechnung))
    # gleicher Steuerschluessel, gegenlaeufige Abweichungen: je Wareneinsatzkonto, nicht saldiert
    assert (salden[EINSATZ], salden[EINSATZ2]) == (D("100.00"), D("-100.00"))
    assert (salden[WE_RE], salden[WE_RE2]) == (D("3000.00"), D("2000.00")) and "3400" not in salden


def test_zwei_rechnungspositionen_auf_dieselbe_lieferung_reservieren_im_plan(strecke):
    from sqlalchemy import text

    from app.core.exceptions import ConflictError
    from app.finance.we_re import verrechnung_planen

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    # zweite Position mit demselben Lieferbezug (z. B. per Import): der Plan darf die Lieferung nicht zweimal verrechnen
    db.execute(text("""
        INSERT INTO domain_docflow.document_items (id, tenant_id, header_id, line_number, source_line_id, article_number,
            quantity, unit, unit_price, tax_code, tax_rate, line_total_net, line_total_tax, line_total_gross,
            created_at, updated_at)
        SELECT gen_random_uuid()::text, tenant_id, header_id, 2, source_line_id, article_number, quantity, unit,
               unit_price, tax_code, tax_rate, line_total_net, line_total_tax, line_total_gross, now(), now()
        FROM domain_docflow.document_items WHERE header_id = :r AND line_number = 1
    """), {"r": rechnung})
    with pytest.raises(ConflictError, match="bereits vollstaendig berechnet"):
        verrechnung_planen(db, t, rechnung)


def test_ueberberechnete_menge_ist_eine_abweichung(strecke):
    from app.core.exceptions import ConflictError
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    DocflowService(db, t, "einkauf").position_korrigieren(rechnung, _positionen(db, rechnung)[0], quantity=D("26"),
                                                          grund="laut Rechnung")
    with pytest.raises(ConflictError, match="ueber der gelieferten Menge"):
        _rechnung_buchen(db, t, rechnung)


def test_klaerung_bleibt_bei_teilrechnung_sichtbar(strecke):
    from sqlalchemy import text

    from app.finance.we_re import offene_positionen

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant, artikel="DUENGER-2")  # Klaerung (Kontierung fehlt)
    gr_pos = _positionen(db, eingang)[0]
    _rechnung(db, t, eingang, menge={gr_pos: 10})
    assert [z["status"] for z in offene_positionen(db, t)] == ["klaerung"]
    _rechnung(db, t, eingang, menge={gr_pos: 15})
    assert offene_positionen(db, t) == []
    assert db.execute(text("SELECT status FROM domain_erp.we_re_positionen WHERE tenant_id = :t"),
                      {"t": t}).scalar() == "erledigt"


def test_abstimmung_je_konto_deckt_gegenlaeufige_fehler_auf(strecke):
    from app.finance.we_re import abstimmung
    from app.services.finance_transaction_service import FinanceTransactionService

    db, t, lieferant = strecke
    _strecke_mit_rechnung(db, t, lieferant)
    assert abstimmung(db, t)["abgestimmt"] is True
    fin = FinanceTransactionService(db, t, commit_on_success=False)
    fehler = fin.create(entry_number="FEHLBUCHUNG-1", description="Fehlbuchung", entry_date=date(2026, 11, 26),
                        lines=[{"account_id": fin.account_id_for_number(WE_RE), "debit_amount": D("100"),
                                "credit_amount": D(0), "description": "x"},
                               {"account_id": fin.account_id_for_number(WE_RE2), "debit_amount": D(0),
                                "credit_amount": D("100"), "description": "y"}],
                        reference="FEHLBUCHUNG-1", source="manual", document_type="MANUAL", period="2026-11")
    fin.post(str(fehler.id), "test")
    stand = abstimmung(db, t)
    assert stand["differenz"] == 0  # im Gesamtsaldo heben sich die Fehler auf ...
    assert stand["abgestimmt"] is False  # ... je Konto und Lieferant nicht
    assert {z["schluessel"]: z["differenz"] for z in stand["je_konto"]} == {WE_RE: D("-100.00"), WE_RE2: D("100.00")}
    assert "nicht zugeordnet" in {z["schluessel"] for z in stand["je_lieferant"]}


def test_sammelrechnung_ueber_zwei_wareneingaenge(strecke):
    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.we_re import abstimmung, offene_positionen
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    erste = _strecke_mit_rechnung(db, t, lieferant, menge=10)
    zweite = _strecke_mit_rechnung(db, t, lieferant, menge=15)
    rechnung = _rechnung(db, t, erste, buchen=False)
    svc = DocflowService(db, t, "einkauf")
    svc.quelle_uebernehmen(rechnung, zweite, None, f"q-{uuid.uuid4().hex}")
    assert len(_positionen(db, rechnung)) == 2
    with pytest.raises(ConflictError):  # dieselbe Quelle nicht zweimal
        svc.quelle_uebernehmen(rechnung, zweite, None, f"q-{uuid.uuid4().hex}")
    db.rollback()
    fremd = str(uuid.uuid4())
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname) "
                    "VALUES (:id, :t, 'L-2', 'Andere')"), {"id": fremd, "t": t})
    dritte = _strecke_mit_rechnung(db, t, fremd, menge=1)
    with pytest.raises(ValidationFailedError, match="verschiedenen Partnern"):
        svc.quelle_uebernehmen(rechnung, dritte, None, f"q-{uuid.uuid4().hex}")
    db.rollback()
    _rechnung_buchen(db, t, rechnung)
    salden = _salden(db, _rechnungsjournal(db, t, rechnung))
    assert salden[WE_RE] == D("8000.00")  # 10 t + 15 t zu 320 EUR
    assert [z["lieferant_id"] for z in offene_positionen(db, t)] == [fremd]
    assert abstimmung(db, t)["abgestimmt"] is True


def test_mehrere_klaerungen_derselben_lieferung_eigene_journalnummern(strecke):
    from sqlalchemy import text

    from app.finance.we_re import klaerung_aufloesen

    db, t, lieferant = strecke
    eingang = _lieferung(db, t, lieferant, [
        {"article_number": "DUENGER-2", "quantity": 1, "unit": "t", "unit_price": 300},
        {"article_number": "DUENGER-2", "quantity": 2, "unit": "t", "unit_price": 300}])
    _bestaetigen(db, t, eingang)
    konten = dict(db.execute(text("SELECT account_number, id FROM domain_erp.chart_of_accounts WHERE tenant_id = :t "
                                  "AND account_number IN (:a, :b)"), {"t": t, "a": EINSATZ, "b": WE_RE}).all())
    for rolle, nr in (("wareneinsatz", EINSATZ), ("we_re", WE_RE)):
        _regel(db, t, "OHNE-REGEL", "duenger", rolle, konten[nr])
    ids = db.execute(text("SELECT id FROM domain_erp.we_re_positionen WHERE tenant_id = :t ORDER BY menge"),
                     {"t": t}).scalars().all()
    for pid in ids:
        klaerung_aufloesen(db, t, pid, "fibu")
    nummern = db.execute(text("SELECT entry_number FROM domain_erp.journal_entries WHERE tenant_id = :t "
                              "AND source = 'streckenlieferung' ORDER BY entry_number"), {"t": t}).scalars().all()
    assert len(nummern) == 2 and len(set(nummern)) == 2


def test_klaerungsendpunkt_bucht_nur_mit_angemeldeter_person(strecke):
    from fastapi import HTTPException

    from app.api.v1.endpoints.we_re_verpflichtungen import KlaerungAufloesen, klaerung_aufloesen, we_re_abstimmung

    db, t, _ = strecke
    with pytest.raises(HTTPException) as ohne:
        klaerung_aufloesen("egal", KlaerungAufloesen(), db=db, tenant_id=t, nutzer={"roles": ["admin"]})
    assert ohne.value.status_code == 403
    with pytest.raises(HTTPException) as fehlt:
        klaerung_aufloesen("gibt-es-nicht", KlaerungAufloesen(), db=db, tenant_id=t, nutzer={"sub": "fibu"})
    assert fehlt.value.status_code == 404
    assert we_re_abstimmung(stichtag=None, db=db, tenant_id=t).abgestimmt is True


# ── Z2d-3a: Belegmaske - Strecke bestaetigen, Sammelrechnung, Preis/Menge laut Rechnung ─────────────────────────────

def test_belegmaske_bietet_bei_direktlieferung_bestaetigen_statt_einlagern(strecke):
    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    strecke_eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                                     "unit_price": 300}])
    lager_eingang = _lieferung(db, t, lieferant, [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t",
                                                   "unit_price": 300}], bestellfall=None)
    svc = DocflowService(db, t, "einkauf")
    assert {a.key for a in lies_beleg(svc, strecke_eingang).aktionen} >= {"strecke_bestaetigen"}
    assert "einlagern" not in {a.key for a in lies_beleg(svc, strecke_eingang).aktionen}
    assert "einlagern" in {a.key for a in lies_beleg(svc, lager_eingang).aktionen}
    with pytest.raises(ValidationFailedError, match="kein eigener Bestand"):  # auch nicht am Dialog vorbei
        svc.einlagern(strecke_eingang, "LAGER-1", f"e-{uuid.uuid4().hex}", None, "lager")


def test_rechnung_bietet_sammeln_und_korrektur_an(strecke):
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    keys = {a.key: a.erlaubt for a in lies_beleg(DocflowService(db, t, "einkauf"), rechnung).aktionen}
    assert keys.get("quelle_uebernehmen") is True and keys.get("positionen_korrigieren") is True
    _rechnung_buchen(db, t, rechnung)
    gebucht = {a.key for a in lies_beleg(DocflowService(db, t, "einkauf"), rechnung).aktionen}
    assert not {"quelle_uebernehmen", "positionen_korrigieren"} & gebucht


def test_positionen_korrigieren_als_tabelle_und_quelle_per_belegnummer(strecke):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    erste = _strecke_mit_rechnung(db, t, lieferant, menge=10)
    zweite = _strecke_mit_rechnung(db, t, lieferant, menge=15)
    rechnung = _rechnung(db, t, erste, buchen=False)
    svc = DocflowService(db, t, "einkauf")
    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": zweite}).scalar()
    svc.quelle_uebernehmen(rechnung, nummer, None, f"q-{uuid.uuid4().hex}")  # Belegnummer statt Kennung
    a, b = _positionen(db, rechnung)
    ergebnis = svc.positionen_korrigieren(rechnung, [
        {"item_id": a, "unit_price": D("323"), "quantity": D("10")},   # nur Preis geaendert
        {"item_id": b, "unit_price": D("320"), "quantity": D("15")}],  # unveraendert - wird uebergangen
        grund="laut Rechnung", idempotency_key=f"k-{uuid.uuid4().hex}")
    assert ergebnis["payload"]["geaendert"] == 1
    with pytest.raises(ValidationFailedError, match="Keine Position"):
        svc.positionen_korrigieren(rechnung, [{"item_id": b, "unit_price": D("320"), "quantity": D("15")}],
                                   grund="nichts")
    db.rollback()
    _rechnung_buchen(db, t, rechnung)
    salden = _salden(db, _rechnungsjournal(db, t, rechnung))
    assert salden[WE_RE] == D("8000.00") and salden[EINSATZ] == D("30.00")  # 10 t x 3 EUR Mehrpreis


def test_e2e_strecke_mit_kontierung_und_vier_augen_freigabe(strecke):
    """Ganzer Ablauf ohne Ersatzteile: Bestellung (Direktlieferung) -> bestaetigte Lieferung (freigegebene Kontierung)
    -> Eingangsrechnung mit Preisabweichung -> Buchung gesperrt -> Funktionstrennung -> Freigabe durch den Controller
    -> Buchung, WE/RE verrechnet, Kreditoren-OP, Abstimmung je Konto und Lieferant."""
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.we_re import abstimmung, offene_positionen
    from app.services.docflow_freigabe import DocflowFreigabe
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)               # Wareneinsatz 8.000 an WE/RE (Kontierung echt)
    assert offene_positionen(db, t)[0]["preisquelle"] == "bestellpreis"
    rechnung = _rechnung(db, t, eingang, preis=323, buchen=False)  # Lieferantenrechnung 323 EUR/t
    svc = DocflowService(db, t, "einkauf")

    def buchen():
        svc.post_document(rechnung, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="einkauf"))

    with pytest.raises(ConflictError, match="Freigabe erforderlich"):
        buchen()
    db.rollback()
    freigabe = DocflowFreigabe(db, t).beantrage(rechnung, "post", "einkauf", "Preisabweichung 3 EUR/t")
    with pytest.raises(ValidationFailedError, match="Funktionstrennung"):
        DocflowFreigabe(db, t).entscheide(rechnung, freigabe["id"], {"sub": "einkauf", "roles": ["controller"]}, True)
    DocflowFreigabe(db, t).entscheide(rechnung, freigabe["id"], CONTROLLER, True, "geprueft")
    buchen()

    salden = _salden(db, _rechnungsjournal(db, t, rechnung))
    assert (salden[WE_RE], salden[EINSATZ], salden["1576"]) == (D("8000.00"), D("75.00"), D("1534.25"))
    nummer = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :id"),
                        {"id": rechnung}).scalar()
    op = db.execute(text("SELECT betrag, konto_typ FROM domain_erp.offene_posten WHERE tenant_id = :t "
                         "AND rechnungsnr = :n"), {"t": t, "n": nummer}).one()
    assert op == (D("9609.25"), "kreditoren")  # 8.075 + 1.534,25 Vorsteuer
    stand = abstimmung(db, t)
    assert stand["abgestimmt"] is True and stand["nebenbuch"] == stand["hauptbuch"] == D("0")
    assert offene_positionen(db, t) == []


# ── Z2d-4: Streckenvorgang (Auftrag -> Streckenbestellung) und Rohertrag je Vorgang ───────────────────────────────

def _kunde(db, t):
    from sqlalchemy import text

    if not db.execute(text("SELECT 1 FROM domain_erp.chart_of_accounts WHERE tenant_id = :t AND account_number = '1400'"),
                      {"t": t}).first():  # Forderungen (Debitoren-Sammelkonto) fuer die Ausgangsrechnung
        db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                        "account_type, category, is_active, posting_blocked) VALUES (:id, :t, '1400', '1400', 'asset', "
                        "'test', true, false)"), {"id": str(uuid.uuid4()), "t": t})

    db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, "
                    "country, created_at, updated_at) VALUES (:bp, :t, :bp, 'Testkunde', 'active', 'DE', now(), now())"),
               {"bp": f"{t}-bp-k", "t": t})
    db.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
                    "postal_code, city, country, is_active, created_at, updated_at) VALUES (:id, :t, 'K-1', 'Testkunde', "
                    ":bp, '26000', 'Teststadt', 'DE', true, now(), now())"), {"id": f"{t}-kd", "t": t, "bp": f"{t}-bp-k"})
    return f"{t}-kd"


def test_streckenvorgang_und_rohertrag_der_nutzervorgabe(strecke):
    """25 t Duenger: EK vorlaeufig 320, VK 345, EK endgueltig 323 EUR/t -> erwartet 625, vorlaeufig 625, endgueltig 550."""
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest, DocflowPostRequest
    from app.finance.rohertrag_vorgang import gruppiert, positionen
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    kunde = _kunde(db, t)
    db.execute(text("UPDATE domain_inventory.articles SET purchase_price = 320, steuerschluessel_einkauf = '9' "
                    "WHERE tenant_id = :t AND article_number = 'DUENGER-1'"), {"t": t})
    svc = DocflowService(db, t, "verkauf")
    auftrag = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"SO-{uuid.uuid4().hex[:6]}", "customer_id": kunde,
        "document_date": "2026-11-18T10:00:00",
        "items": [{"article_number": "DUENGER-1", "quantity": 25, "unit": "t", "unit_price": 345, "tax_code": "3"}]}))
    svc.release(auftrag, f"r-{uuid.uuid4().hex}", None, "verkauf")

    bestellung = str(svc.convert(auftrag, DocflowConvertRequest(
        target_doc_type="purchase_order", idempotency_key=f"c-{uuid.uuid4().hex}", supplier_id=lieferant))["target_doc_id"])
    kopf = db.execute(text("SELECT supplier_id, customer_id, bausteine FROM domain_docflow.document_headers "
                           "WHERE id = :id"), {"id": bestellung}).mappings().one()
    assert kopf["supplier_id"] == lieferant and kopf["customer_id"] is None
    assert kopf["bausteine"]["bestellfall"]["bestellfall"] == "direktlieferung"
    pos = db.execute(text("SELECT unit_price, tax_code, contract_ref FROM domain_docflow.document_items "
                          "WHERE header_id = :h"), {"h": bestellung}).one()
    assert pos == (D("320"), "9", None)  # Einkaufsseite, nicht der Verkaufspreis
    stand = positionen(db, t)[0]
    assert (stand["stand"], stand["erwartet"]) == ("erwartet", D("625.00"))

    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    bestaetigt = _bestaetigen(db, t, eingang)                       # Wareneinsatz 8.000 an WE/RE
    lieferschein = bestaetigt["target_doc_id"]                      # Kundenseite: Lieferschein aus dem Auftrag
    kopf = db.execute(text("SELECT doc_type, status, bausteine FROM domain_docflow.document_headers WHERE id = :id"),
                      {"id": lieferschein}).mappings().one()
    assert (kopf["doc_type"], kopf["bausteine"]["lieferung"]["versandart"]) == ("sales_delivery", "direkt")
    assert db.execute(text("SELECT sum(quantity) FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": lieferschein}).scalar() == D("25")
    assert db.execute(text("SELECT count(*) FROM domain_inventory.inventory_stock_movements WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 0  # kein Lagerabgang
    rechnung_vk = str(svc.convert(lieferschein, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    svc.post_document(rechnung_vk, DocflowPostRequest(idempotency_key=f"p-{uuid.uuid4().hex}", posted_by="verkauf"))
    stand = positionen(db, t)[0]
    assert (stand["stand"], stand["vorlaeufig"], stand["vk_fakturiert"]) == ("vorlaeufig", D("625.00"), D("8625.00"))

    _rechnung(db, t, eingang, preis=323)                            # Lieferantenrechnung 323 EUR/t, mit Freigabe
    stand = positionen(db, t)[0]
    assert (stand["stand"], stand["endgueltig"], stand["ek_fakturiert"]) == ("endgueltig", D("550.00"), D("8075.00"))
    for gruppe, schluessel in (("artikel", "DUENGER-1"), ("kunde", kunde), ("lieferant", lieferant)):
        zeile = gruppiert(db, t, gruppe)[0]
        assert (zeile["schluessel"], zeile["endgueltig"], zeile["offene_staende"]) == (schluessel, D("550.00"), 0)


def test_streckenbestellung_verlangt_lieferanten(strecke):
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest
    from app.core.exceptions import ValidationFailedError
    from app.services.docflow_service import DocflowService

    db, t, _ = strecke
    svc = DocflowService(db, t, "verkauf")
    auftrag = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"SO-{uuid.uuid4().hex[:6]}", "customer_id": _kunde(db, t),
        "items": [{"article_number": "DUENGER-1", "quantity": 1, "unit": "t", "unit_price": 345, "tax_code": "3"}]}))
    svc.release(auftrag, f"r-{uuid.uuid4().hex}", None, "verkauf")
    with pytest.raises(ValidationFailedError, match="Lieferanten"):
        svc.convert(auftrag, DocflowConvertRequest(target_doc_type="purchase_order",
                                                   idempotency_key=f"c-{uuid.uuid4().hex}", supplier_id="fremd"))


def test_direkt_berechneter_auftrag_bekommt_keinen_zweiten_lieferschein(strecke):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest, DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    svc = DocflowService(db, t, "verkauf")
    auftrag = svc.create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"SO-{uuid.uuid4().hex[:6]}", "customer_id": _kunde(db, t),
        "items": [{"article_number": "DUENGER-1", "quantity": 2, "unit": "t", "unit_price": 345, "tax_code": "3"}]}))
    svc.release(auftrag, f"r-{uuid.uuid4().hex}", None, "verkauf")
    db.execute(text("UPDATE domain_inventory.articles SET purchase_price = 300 WHERE tenant_id = :t "
                    "AND article_number = 'DUENGER-1'"), {"t": t})
    bestellung = str(svc.convert(auftrag, DocflowConvertRequest(
        target_doc_type="purchase_order", idempotency_key=f"c-{uuid.uuid4().hex}", supplier_id=lieferant))["target_doc_id"])
    svc.convert(auftrag, DocflowConvertRequest(target_doc_type="sales_invoice", idempotency_key=f"c-{uuid.uuid4().hex}"))
    eingang = str(svc.convert(bestellung, DocflowConvertRequest(
        target_doc_type="goods_receipt", idempotency_key=f"c-{uuid.uuid4().hex}"))["target_doc_id"])
    ergebnis = _bestaetigen(db, t, eingang)
    assert ergebnis["target_doc_id"] is None and "direkt berechnet" in ergebnis["payload"]["kundenlieferung"]


# ── Z2c: Mengenabzug mit Schlussabrechnung ──────────────────────────────────────────────────────────────────────

def _schlussabrechnung(db, t, rechnung, grund):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowUpdateRequest
    from app.services.docflow_service import DocflowService

    version = db.execute(text("SELECT version FROM domain_docflow.document_headers WHERE id = :id"),
                         {"id": rechnung}).scalar()
    werte = {"lieferabschluss__schlussabrechnung": "ja"}
    if grund:
        werte["lieferabschluss__abzugsgrund"] = grund
    DocflowService(db, t, "einkauf").update_document(rechnung, DocflowUpdateRequest.model_validate({
        "expected_version": version, "idempotency_key": f"u-{uuid.uuid4().hex}", **werte}))


def test_schlussabrechnung_schliesst_die_restmenge_als_abzug_ab(strecke):
    from sqlalchemy import text

    from app.finance.we_re import abstimmung, offene_positionen
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)                    # 25 t x 320 = 8.000 WE/RE
    rechnung = _rechnung(db, t, eingang, buchen=False)
    DocflowService(db, t, "einkauf").position_korrigieren(rechnung, _positionen(db, rechnung)[0], quantity=D("24.5"),
                                                          grund="Feuchte 2 %")
    _schlussabrechnung(db, t, rechnung, "Feuchteabzug 2 % laut Wiegeschein")
    _rechnung_buchen(db, t, rechnung)
    salden = _salden(db, _rechnungsjournal(db, t, rechnung))
    assert salden[WE_RE] == D("8000.00") and salden[EINSATZ] == D("-160.00")  # 0,5 t x 320 Mengenabzug
    abzug = db.execute(text("SELECT art, menge, betrag, abzugsgrund FROM domain_erp.we_re_verrechnungen "
                            "WHERE tenant_id = :t AND art = 'abzug'"), {"t": t}).one()
    assert (abzug[0], abzug[1], abzug[2]) == ("abzug", D("0.5"), D("160.00")) and abzug[3].startswith("Feuchte")
    assert offene_positionen(db, t) == [] and abstimmung(db, t)["abgestimmt"] is True


def test_schlussabrechnung_ohne_grund_wird_nicht_gebucht(strecke):
    from app.core.exceptions import ConflictError
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    DocflowService(db, t, "einkauf").position_korrigieren(rechnung, _positionen(db, rechnung)[0], quantity=D("24"),
                                                          grund="Gewicht")
    _schlussabrechnung(db, t, rechnung, None)
    with pytest.raises(ConflictError, match="braucht einen Grund"):
        _rechnung_buchen(db, t, rechnung)


def test_ohne_schlussabrechnung_bleibt_die_restmenge_offen(strecke):
    from app.finance.we_re import offene_positionen
    from app.services.docflow_service import DocflowService

    db, t, lieferant = strecke
    eingang = _strecke_mit_rechnung(db, t, lieferant)
    rechnung = _rechnung(db, t, eingang, buchen=False)
    DocflowService(db, t, "einkauf").position_korrigieren(rechnung, _positionen(db, rechnung)[0], quantity=D("24.5"),
                                                          grund="Teilrechnung")
    _rechnung_buchen(db, t, rechnung)
    zeile = offene_positionen(db, t)[0]
    assert (zeile["status"], zeile["offen"]) == ("teilverrechnet", D("160.00"))
