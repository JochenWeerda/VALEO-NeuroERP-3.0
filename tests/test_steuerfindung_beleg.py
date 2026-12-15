"""Steuerfindung am Beleg (Steuer-Wave C1): Entscheidung je Position, Abgleich, Festhalten bei Freigabe."""
from __future__ import annotations

import importlib.util
import json
import os
import uuid
from decimal import Decimal
from pathlib import Path

from datetime import date

import pytest

WURZEL = Path(__file__).resolve().parents[1]
D = Decimal


def _migration(conn, name):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    spec = importlib.util.spec_from_file_location("m", WURZEL / f"alembic/versions/{name}.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    with Operations.context(MigrationContext.configure(conn)):
        modul.upgrade()


@pytest.fixture()
def stand():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            if not conn.execute(text("SELECT 1 FROM information_schema.columns WHERE table_schema = 'domain_inventory' "
                                     "AND table_name = 'articles' AND column_name = 'urerzeugnis'")).scalar():
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                _migration(conn, "steuerfall_merkmale_20261203")
            if not conn.execute(text("SELECT to_regclass('domain_compliance.steuernachweise')")).scalar():
                _migration(conn, "steuernachweise_20261203")
            if not conn.execute(text("SELECT to_regclass('domain_erp.steuerzuordnungen')")).scalar():
                _migration(conn, "steuerzuordnungen_20261204")
            t = f"sf-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            s = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerschluessel import richte_skr03_ein

            richte_skr03_ein(s, t)
            for nr, key_vk, key_ek, ur in (("DU-1", "3", "9", False), ("FU-1", "2", "8", False),
                                            ("GE-1", "2", "8", True)):
                s.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                               "steuerschluessel_verkauf, steuerschluessel_einkauf, urerzeugnis, lagerorte, is_active) "
                               "VALUES (:id, :t, :nr, :nr, 'dt', :vk, :ek, :ur, '[]', true)"),
                          {"id": f"{t}-{nr}", "t": t, "nr": nr, "vk": key_vk, "ek": key_ek, "ur": ur})
            for bp, land, art in (("bp-de", "DE", "inland"), ("bp-nl", "NL", "eu_unternehmer")):
                s.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                               "status, country, vat_id, tax_type, created_at, updated_at) VALUES (:bp, :t, :bp, :bp, "
                               "'active', :land, :vat, :art, now(), now())"),
                          {"bp": f"{t}-{bp}", "t": t, "land": land, "art": art,
                           "vat": "NL123456789B01" if land == "NL" else None})
                s.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, "
                               "business_partner_id, is_active, created_at, updated_at) VALUES (:id, :t, :id, :id, :bp, "
                               "true, now(), now())"), {"id": f"{t}-kd-{land}", "t": t, "bp": f"{t}-{bp}"})
            s.execute(text("INSERT INTO domain_einkauf.lieferanten (id, tenant_id, lieferantennummer, firmenname, "
                           "partner_id) VALUES (gen_random_uuid(), :t, 'L-1', 'Landwirt', :bp)"), {"t": t, "bp": f"{t}-bp-de"})
            from app.finance.steuerfindung.partnerstatus import status_erfassen
            from datetime import date

            status_erfassen(s, t, f"{t}-bp-de", status="ustg24_flat_rate", gueltig_ab=date(2025, 1, 1),
                            quelle="Erklaerung", bestaetigt_am=date(2025, 1, 2), umsatzgrenze_24_bestaetigt=True)
            s.commit()
            lieferant = s.execute(text("SELECT id::text FROM domain_einkauf.lieferanten WHERE tenant_id = :t"),
                                  {"t": t}).scalar()
            yield s, t, lieferant
        finally:
            tx.rollback()


def _beleg(stand, art, partner, positionen, **mehr):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    feld = "supplier_id" if art.startswith("purchase") else "customer_id"
    neu = DocflowService(db, t, "verkauf-1").create_document(DocflowCreateRequest.model_validate({
        "doc_type": art, "doc_number": f"B-{uuid.uuid4().hex[:6]}", feld: partner,
        "document_date": "2026-12-03T10:00:00", "items": positionen, **mehr}))
    return neu["id"] if isinstance(neu, dict) else neu


def _pruefung(stand, beleg):
    from app.finance.steuerfindung.beleg import steuerpruefung
    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    svc = DocflowService(db, t, "lesen")
    return steuerpruefung(db, t, svc.fetch_header(beleg), svc.fetch_items(beleg))


def test_stimmiger_inlandsfall_ohne_hinweis(stand):
    _db, t, _l = stand
    beleg = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"},
        {"article_number": "FU-1", "quantity": 10, "unit_price": 100, "tax_code": "2"}])
    pruefung = _pruefung(stand, beleg)
    assert [(p["kategorie"], p["abweichung"]) for p in pruefung] == [
        ("DE_DOMESTIC_STANDARD", False), ("DE_DOMESTIC_REDUCED", False)]  # Duenger 19 %, Futter 7 % - keine Hinweise


def test_falscher_satz_wird_gemeldet_nicht_gesperrt(stand):
    _db, t, _l = stand
    beleg = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "FU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}])
    (p,) = _pruefung(stand, beleg)
    assert p["abweichung"] and p["hinweise"][0].startswith("Steuersatz 19 % - Steuerfindung ergibt 7 %")


def test_getreide_vom_pauschalierer_ergibt_7_8(stand):
    _db, _t, lieferant = stand
    beleg = _beleg(stand, "purchase_invoice", lieferant, [
        {"article_number": "GE-1", "quantity": 10, "unit_price": 100, "tax_code": "8"}])
    (p,) = _pruefung(stand, beleg)
    assert (p["kategorie"], p["satz"]) == ("DE_AGRICULTURE_FLAT_RATE", "7.80") and p["abweichung"]


def test_eu_lieferung_meldet_steuerfreiheit_und_halte_bei_freigabe_fest(stand):
    from sqlalchemy import text

    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                    "VALUES (:t, 'NL123456789B01', 'VIES', 'VALID')"), {"t": t})
    beleg = _beleg(stand, "sales_invoice", f"{t}-kd-NL", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}],
        **{"warenbewegung__bestimmungsland": "NL"})
    (p,) = _pruefung(stand, beleg)
    assert p["kategorie"] == "EU_INTRA_COMMUNITY_SUPPLY" and p["wiedervorlage"] == "gelangensnachweis"
    assert "Kontenmapping" in p["hinweise"][0]
    assert "zm_nachweis" not in p
    DocflowService(db, t, "verkauf-1").release(beleg, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    meta = db.execute(text("SELECT metadata FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": beleg}).scalar()
    assert meta["steuerentscheidung"]["kategorie"] == "EU_INTRA_COMMUNITY_SUPPLY"
    nachweis = meta["steuerentscheidung"]["zm_nachweis"]
    assert (nachweis["ust_id"], nachweis["pruefstatus"], nachweis["meldeart"]) == (
        "NL123456789B01", "VALID", "lieferung")
    geaendert = db.execute(text("UPDATE domain_crm.business_partners SET vat_id = 'NL999999999B01' "
                    "WHERE tenant_id = :t AND partner_id = :p"), {"t": t, "p": f"{t}-bp-nl"})
    assert geaendert.rowcount == 1
    assert db.execute(text("SELECT metadata FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": beleg}).scalar()["steuerentscheidung"]["zm_nachweis"] == nachweis
    protokoll = db.execute(text("SELECT payload FROM domain_docflow.document_command_log WHERE header_id = :h "
                                "AND command = 'steuerpruefung'"), {"h": beleg}).scalar()
    assert json.dumps(protokoll).count("EU_INTRA_COMMUNITY_SUPPLY") == 1
    assert "NL123456789B01" not in json.dumps(protokoll)


def test_belegkopf_zeigt_die_hinweise(stand):
    from app.api.v1.endpoints.belege import _steuerhinweise

    db, t, _l = stand
    beleg = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "FU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}])
    assert _steuerhinweise(db, t, beleg).startswith("Pos. 1: Steuersatz 19 %")
    stimmig = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "FU-1", "quantity": 10, "unit_price": 100, "tax_code": "2"}])
    assert _steuerhinweise(db, t, stimmig) is None


def test_folgebeleg_erbt_die_warenbewegung(stand):
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.services.docflow_service import DocflowService, _geerbte_bausteine

    db, t, _l = stand
    assert _geerbte_bausteine({"warenbewegung": {"bestimmungsland": "NL"}, "lieferung": {"versandart": "spedition"},
                               "umrechnung": {"status": "vorlaeufig"}}, "sales_invoice") == {
        "warenbewegung": {"bestimmungsland": "NL"}}  # Rechnung fuehrt keine Lieferung, nie Systembausteine
    svc = DocflowService(db, t, "verkauf-1")
    ls = _beleg(stand, "sales_delivery", f"{t}-kd-NL", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}],
        **{"warenbewegung__bestimmungsland": "NL"})
    svc.release(ls, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    neu = svc.convert(ls, DocflowConvertRequest(target_doc_type="sales_invoice", idempotency_key=f"k-{uuid.uuid4().hex}"))
    rechnung = neu.get("target_doc_id") or neu.get("payload", {}).get("target_doc_id")
    assert (svc.fetch_header(rechnung)["bausteine"] or {}).get("warenbewegung") == {"bestimmungsland": "NL"}



def test_freitextposition_im_inland_erzeugt_keinen_hinweis(stand):
    _db, t, _l = stand
    beleg = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "FREITEXT", "quantity": 1, "unit_price": 100, "tax_code": "3"}])
    assert _pruefung(stand, beleg) == []


def test_eu_lieferung_legt_gelangensnachweis_an_register_bestaetigt_ihn(stand):
    from sqlalchemy import text

    from app.finance.steuerfindung.nachweise import offene, status
    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                    "VALUES (:t, 'NL123456789B01', 'VIES', 'VALID')"), {"t": t})
    svc = DocflowService(db, t, "verkauf-1")
    ls = _beleg(stand, "sales_delivery", f"{t}-kd-NL", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}],
        **{"warenbewegung__bestimmungsland": "NL"})
    svc.release(ls, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    (offen,) = offene(db, t)
    assert (offen["art"], offen["verantwortlich"], offen["ueberfaellig"]) == ("gelangensnachweis", "verkauf-1", False)
    assert status(db, t, ls, "gelangensnachweis") == "ausstehend"
    nummer = svc.fetch_header(ls)["doc_number"]
    db.execute(text(
        "INSERT INTO domain_compliance.gelangensbestaetigung (id, tenant_id, lieferschein_nr, kunde_nr, "
        "bestimmungsland_code, warenwert_eur, versanddatum, empfaenger_name, status, token, erinnerung_am, erhalten_am, "
        "created_at) VALUES (gen_random_uuid()::text, :t, :nr, 'K', 'NL', 1000, current_date, 'BV', 'ERHALTEN', "
        ":tok, current_date, now(), now())"), {"t": t, "nr": nummer, "tok": uuid.uuid4().hex})
    assert status(db, t, ls, "gelangensnachweis") == "liegt_vor" and offene(db, t) == []  # Register zaehlt


@pytest.mark.needs_live_db
def test_ausfuhr_nachweis_mit_mrn_und_ueberfaellig(stand):
    from sqlalchemy import text

    from app.finance.steuerfindung.nachweise import erfassen, offene, status
    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    svc = DocflowService(db, t, "verkauf-1")
    rg = _beleg(stand, "sales_invoice", f"{t}-kd-DE", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}],
        **{"warenbewegung__bestimmungsland": "CH"})
    svc.release(rg, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    (offen,) = offene(db, t)
    assert offen["art"] == "ausfuhrnachweis"
    db.execute(text("UPDATE domain_compliance.steuernachweise SET frist = current_date - 40 WHERE id = :id"),
               {"id": offen["id"]})
    assert status(db, t, rg, "ausfuhrnachweis") == "fehlt" and offene(db, t)[0]["eskalation"] is True
    (p,) = _pruefung(stand, rg)
    assert any("Ausfuhrnachweis (Ausgangsvermerk/MRN) fehlt" in h for h in p["hinweise"])
    from app.core.exceptions import ValidationFailedError

    with pytest.raises(ValidationFailedError, match="Belegreferenz"):
        erfassen(db, t, offen["id"], None)
    assert status(db, t, rg, "ausfuhrnachweis") == "fehlt"
    erfassen(db, t, offen["id"], " 26DE123456789012A1 ")
    with pytest.raises(ValidationFailedError, match="Belegreferenz"):
        erfassen(db, t, offen["id"], " ")
    assert status(db, t, rg, "ausfuhrnachweis") == "liegt_vor"
    ref = db.execute(text("SELECT referenz FROM domain_compliance.steuernachweise WHERE tenant_id = :t AND id = :id"),
                     {"t": t, "id": offen["id"]}).scalar_one()
    assert ref == "26DE123456789012A1"


def test_rechnung_aus_lieferschein_nutzt_dessen_nachweis(stand):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.finance.steuerfindung.nachweise import erfassen, offene, status
    from app.services.docflow_service import DocflowService

    db, t, _l = stand
    svc = DocflowService(db, t, "verkauf-1")
    ls = _beleg(stand, "sales_delivery", f"{t}-kd-DE", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}],
        **{"warenbewegung__bestimmungsland": "CH"})
    svc.release(ls, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    erfassen(db, t, offene(db, t)[0]["id"], "MRN-1")
    neu = svc.convert(ls, DocflowConvertRequest(target_doc_type="sales_invoice", idempotency_key=f"k-{uuid.uuid4().hex}"))
    rechnung = neu.get("target_doc_id") or neu.get("payload", {}).get("target_doc_id")
    assert status(db, t, rechnung, "ausfuhrnachweis") == "liegt_vor"
    assert db.execute(text("SELECT count(*) FROM domain_compliance.steuernachweise WHERE tenant_id = :t"),
                      {"t": t}).scalar() == 1


def test_nachweis_endpunkte(monkeypatch):
    from app.api.v1.endpoints import steuernachweise
    from app.finance.steuerfindung import nachweise

    class Sitzung:
        committed = False

        def commit(self):
            Sitzung.committed = True

    monkeypatch.setattr(nachweise, "offene", lambda db, t: [{"id": "n1"}])
    monkeypatch.setattr(nachweise, "erfassen", lambda db, t, nid, ref, am: {"id": nid, "status": "liegt_vor", "ref": ref})
    assert steuernachweise.offene_nachweise(tenant_id="t", db=None) == {"items": [{"id": "n1"}]}
    antwort = steuernachweise.nachweis_erfassen("n1", steuernachweise._Erfassung(referenz="MRN"), tenant_id="t",
                                                db=Sitzung())
    assert antwort["ref"] == "MRN" and Sitzung.committed


@pytest.mark.parametrize("payload", [{}, {"referenz": None}, {"referenz": ""}, {"referenz": " \t "}])
def test_nachweis_api_verlangt_nichtleere_referenz(payload):
    from unittest.mock import Mock

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import steuernachweise
    from app.core.exceptions import register_domain_exception_handlers

    db = Mock()
    api = FastAPI()
    register_domain_exception_handlers(api)
    api.include_router(steuernachweise.router)
    api.dependency_overrides[steuernachweise.get_db] = lambda: db
    api.dependency_overrides[steuernachweise.get_tenant_id] = lambda: "t"
    api.dependency_overrides[steuernachweise.finance_write] = lambda: None
    with TestClient(api) as client:
        response = client.post("/steuernachweise/n1/erfassen", json=payload)
    assert response.status_code == 422
    assert "Belegreferenz" in response.json()["detail"]
    db.execute.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize("referenz", [None, "", " \t ", "X" * 65])
def test_nachweis_ohne_gueltige_referenz_schreibt_nicht(referenz):
    from unittest.mock import Mock

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung.nachweise import erfassen

    db = Mock()
    with pytest.raises(ValidationFailedError, match="Belegreferenz"):
        erfassen(db, "t", "n1", referenz)
    db.execute.assert_not_called()


@pytest.mark.needs_live_db
def test_reverse_charge_auswahl_allein_reicht_am_beleg_nicht(stand):
    from app.core.exceptions import ValidationFailedError

    _db, _t, lieferant = stand
    mit = _beleg(stand, "purchase_invoice", lieferant, [
        {"article_number": "DU-1", "quantity": 1, "unit_price": 100, "tax_code": "9", "rc_tatbestand": "13b_abs2_nr4"},
        {"article_number": "DU-1", "quantity": 1, "unit_price": 100, "tax_code": "9"}])
    rc, normal = _pruefung(stand, mit)
    assert rc["kategorie"] == "TAX_REVIEW_REQUIRED" and rc["abweichung"]
    assert normal["kategorie"] == "DE_DOMESTIC_STANDARD"  # ohne Tatbestand kein Reverse Charge
    with pytest.raises(ValidationFailedError, match="Tatbestand"):
        _beleg(stand, "purchase_invoice", lieferant, [
            {"article_number": "DU-1", "quantity": 1, "unit_price": 100, "tax_code": "9", "rc_tatbestand": "getreide"}])


@pytest.mark.needs_live_db
def test_freitext_mit_reverse_charge_auswahl_bleibt_nicht_ungeprueft(stand):
    _db, _t, lieferant = stand
    beleg = _beleg(stand, "purchase_invoice", lieferant, [
        {"article_number": "FREITEXT", "quantity": 1, "unit_price": 100, "tax_code": "9",
         "rc_tatbestand": "13b_abs2_nr4"}])
    (position,) = _pruefung(stand, beleg)
    assert position["kategorie"] == "TAX_REVIEW_REQUIRED" and position["abweichung"]


def test_einfuhr_mit_zollbeleg(stand):
    _db, _t, lieferant = stand
    ohne = _beleg(stand, "purchase_invoice", lieferant, [
        {"article_number": "DU-1", "quantity": 1, "unit_price": 100, "tax_code": "9"}],
        **{"warenbewegung__abgangsland": "UA"})
    (p,) = _pruefung(stand, ohne)
    assert p["kategorie"] == "THIRD_COUNTRY_IMPORT" and any("Zollbeleg erfassen" in h for h in p["hinweise"])
    mit = _beleg(stand, "purchase_invoice", lieferant, [
        {"article_number": "DU-1", "quantity": 1, "unit_price": 100, "tax_code": "9"}],
        **{"warenbewegung__abgangsland": "UA", "einfuhr__zoll_mrn": "26DE123456789012A1", "einfuhr__eust_betrag": 19,
           "einfuhr__eust_abziehbar": True})
    (p,) = _pruefung(stand, mit)
    assert not any("Zollbeleg erfassen" in h for h in p["hinweise"])

def test_zm_bestaetigt_nur_gebuchte_eigene_position_und_gruppiert(stand):
    from datetime import date
    from types import SimpleNamespace
    from sqlalchemy import text

    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.core.exceptions import ConflictError, EntityNotFoundError
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t, _ = stand
    doc_id = _beleg(stand, "sales_invoice", f"{t}-kd-NL", [
        {"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"},
    ])
    item = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE tenant_id=:t AND header_id=:h"),
                      {"t": t, "h": doc_id}).scalar_one()
    daten = zm.ZmBestaetigung(position_id=item, meldeart="lieferung", ausgefuehrt_am=date(2026, 1, 15),
                             ust_id="nl 123456789B01", begruendung="Synthetische Prüfung")
    with pytest.raises(EntityNotFoundError):
        zm.bestaetigen(db, t, daten, "test")
    journal = str(uuid.uuid4())
    db.execute(text("""
        INSERT INTO domain_erp.journal_entries
            (id, tenant_id, entry_number, entry_date, posting_date, status, period)
        VALUES (:j,:t,'ZM-TEST',DATE '2026-03-01',DATE '2026-03-01','posted','2026-03')
    """), {"j": journal, "t": t})
    db.execute(text("""
        INSERT INTO domain_docflow.document_postings
            (id, tenant_id, header_id, posting_type, journal_entry_id, amount, currency)
        VALUES (:id,:t,:h,'post',:j,1000,'EUR')
    """), {"id": str(uuid.uuid4()), "t": t, "h": doc_id, "j": journal})
    db.execute(text("UPDATE domain_docflow.document_headers SET status='posted', document_date=DATE '2026-03-01' "
                    "WHERE tenant_id=:t AND id=:h"), {"t": t, "h": doc_id})
    with pytest.raises(EntityNotFoundError):
        zm.bestaetigen(db, "fremder-testmandant", daten, "test")

    from app.core.exceptions import ValidationFailedError

    with pytest.raises(ValidationFailedError, match="Umsatzsteuer"):
        zm.bestaetigen(db, t, daten, "test")
    db.execute(text("UPDATE domain_docflow.document_items SET line_total_tax=0, line_total_gross=line_total_net "
                    "WHERE tenant_id=:t AND id=:i"), {"t": t, "i": item})
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "buchhaltung-test"}))
    assert api.bestaetigen(daten, request, t, db).meldemonat == "2026-02"
    with pytest.raises(ConflictError):
        zm.bestaetigen(db, t, daten, "test")
    assert api.vorschau("2026-03", t, db).zeilen == []
    zeile, = api.vorschau("2026-Q1", t, db).zeilen
    assert (zeile.ust_id, zeile.meldeart, zeile.bemessungsgrundlage, zeile.positionen) == (
        "NL123456789B01", "lieferung", Decimal("1000.00"), 1)
    assert api.vorschau("2026-Q1", "fremder-testmandant", db).zeilen == []
    erst = api.meldestand_festhalten(
        zm.ZmMeldestandIn(zeitraum="2026-Q1", begruendung="Synthetische Freigabe"), request, t, db)
    assert erst.version == 1 and erst.zeilen[0].bemessungsgrundlage == Decimal("1000.00")
    with pytest.raises(ConflictError):
        api.meldestand_festhalten(
            zm.ZmMeldestandIn(zeitraum="2026-02", begruendung="Überlappende Auswahl"), request, t, db)
    korrektur = zm.ZmBelegberichtigung(
        ust_id="NL999999999B01", meldeart="lieferung", meldemonat="2026-02",
        bemessungsgrundlage=Decimal("950.00"), nachweisreferenz="Test-Korrektur-1",
        begruendung="Geprüfte Ersatzangaben", erkannt_am=date(2026, 4, 2))
    assert api.beleg_berichtigen(item, korrektur, request, t, db).version == 1
    folge = api.meldestand_festhalten(zm.ZmMeldestandIn(
        zeitraum="2026-Q1", vorversion_id=erst.id, begruendung="Berichtigung zum ursprünglichen Quartal"), request, t, db)
    assert folge.version == 2 and folge.vorversion_id == erst.id
    assert {z.ust_id: (z.bisher, z.neu) for z in folge.aenderungen} == {
        "NL123456789B01": (Decimal("1000.00"), Decimal(0)),
        "NL999999999B01": (Decimal(0), Decimal("950.00")),
    }
    assert api.meldestand_lesen(erst.id, t, db) == erst
    with pytest.raises(EntityNotFoundError):
        api.meldestand_lesen(erst.id, "fremder-testmandant", db)


@pytest.mark.parametrize("art,monat", [("lieferung", "2027-01"), ("leistung", "2026-12"), ("dreieck", "2026-12")])
def test_zm_monatszuordnung_am_jahreswechsel(art, monat):
    from datetime import date
    from app.finance.steuerfindung.zusammenfassende_meldung import meldemonat

    assert meldemonat(art, date(2026, 12, 10), date(2027, 2, 1)) == monat


# Fachliche Entscheidung 06.12.2026 zu D3c: Regressionstests Monats-/Jahreswechsel und verspaetete Rechnung.
@pytest.mark.parametrize("art,ausgefuehrt,rechnung,monat", [
    ("dreieck", date(2026, 11, 28), date(2026, 12, 4), "2026-11"),
    ("dreieck", date(2026, 12, 29), date(2027, 1, 4), "2026-12"),
    ("dreieck", date(2026, 11, 28), date(2027, 1, 15), "2026-11"),
    ("lieferung", date(2026, 11, 28), date(2026, 12, 4), "2026-12"),
    ("lieferung", date(2026, 11, 28), date(2027, 1, 15), "2026-12"),  # spaetestens Folgemonat
    ("lieferung", date(2026, 11, 28), date(2026, 11, 30), "2026-11"),
    ("leistung", date(2026, 11, 28), date(2027, 1, 15), "2026-11"),
])
def test_zm_meldemonat_dreieck_strikt_vom_ausfuehrungsmonat(art, ausgefuehrt, rechnung, monat):
    from app.finance.steuerfindung.zusammenfassende_meldung import meldemonat

    assert meldemonat(art, ausgefuehrt, rechnung) == monat


def test_zm_ohne_ausfuehrungsdatum_und_vorausrechnung_sind_klaerungen():
    from pydantic import ValidationError

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung.zusammenfassende_meldung import ZmBestaetigung, meldemonat

    with pytest.raises(ValidationError):  # kein Rueckfall auf das Rechnungsdatum
        ZmBestaetigung(position_id="p1", meldeart="dreieck", ust_id="DK12345678", begruendung="Dreieck geprueft")
    with pytest.raises(ValidationFailedError, match="klären"):
        meldemonat("lieferung", date(2026, 12, 2), date(2026, 11, 20))
    # Beim Dreiecksgeschaeft zaehlt nur die Ausfuehrung - auch bei frueher Rechnung.
    assert meldemonat("dreieck", date(2026, 12, 2), date(2026, 11, 20)) == "2026-12"


def test_zm_quartal_fasst_die_monate_zusammen():
    from app.finance.steuerfindung.zusammenfassende_meldung import _monate

    assert _monate("2026-Q4") == ["2026-10", "2026-11", "2026-12"]
def test_dreieck_belegkette_rechnungsfreigabe_und_zm(stand):
    """§ 25b (Vorgabe 06.12.2026): Gegenbeleg, Rechnungssperre ohne Pflichtangaben, ZM-Meldeart aus der Entscheidung."""
    from types import SimpleNamespace

    from sqlalchemy import text

    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung import zusammenfassende_meldung as zm
    from app.finance.steuerfindung.dreieck import HINWEIS_DREIECK, HINWEIS_STEUERSCHULDNER
    from app.services.docflow_service import DocflowService

    db, t, lieferant = stand
    a, b, c = "NL123456789B01", "DE123456789", "DK12345678"
    for nummer in (a, c):  # VIES-Bestaetigung der auslaendischen Beteiligten (synthetisch)
        db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                        "VALUES (:t, :nr, 'VIES', 'VALID')"), {"t": t, "nr": nummer})
    bewegung = {"warenbewegung__abgangsland": "NL", "warenbewegung__bestimmungsland": "DK"}
    dreieck = {"rolle": "erster_abnehmer", "ust_id_erster_lieferer": a, "ust_id_erster_abnehmer": b,
               "ust_id_letzter_abnehmer": c, "transport_durch": "erster_lieferer", "unmittelbarer_warenfluss": "ja",
               "ansaessig_im_bestimmungsland": "nein"}
    flach = {f"dreiecksgeschaeft__{k}": v for k, v in dreieck.items()}
    ek = _beleg(stand, "purchase_invoice", lieferant, [{"article_number": "DU-1", "quantity": 10, "unit_price": 90}],
                **bewegung, **flach, dreiecksgeschaeft__gegenbeleg="VK-folgt")
    ek_nr = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"), {"h": ek}).scalar()
    position = [{"article_number": "DU-1", "quantity": 10, "unit_price": 100}]

    ohne_gegenbeleg = _beleg(stand, "sales_invoice", f"{t}-kd-NL", position, **bewegung, **flach,
                             dreiecksgeschaeft__gegenbeleg="GIBT-ES-NICHT")
    (p,) = _pruefung(stand, ohne_gegenbeleg)
    assert p["kategorie"] == "TAX_REVIEW_REQUIRED" and "nicht gefunden" in p["begruendung"]

    vk = _beleg(stand, "sales_invoice", f"{t}-kd-NL", position, **bewegung, **flach, dreiecksgeschaeft__gegenbeleg=ek_nr,
                texte__fusstext=f"{HINWEIS_DREIECK}. USt-IdNr. {b} / {c}")
    (p,) = _pruefung(stand, vk)
    assert p["kategorie"] == "EU_TRIANGULAR_INTERMEDIARY_SALE" and not p["abweichung"]
    svc = DocflowService(db, t, "verkauf-1")
    with pytest.raises(ValidationFailedError, match="Steuerschuldnerschaft"):
        with db.begin_nested():
            svc.release(vk, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    db.execute(text("UPDATE domain_docflow.document_headers SET bausteine = jsonb_set(bausteine, '{texte,fusstext}', "
                    "to_jsonb(CAST(:f AS text))) WHERE id = :h"),
               {"h": vk, "f": f"{HINWEIS_DREIECK}. {HINWEIS_STEUERSCHULDNER}. USt-IdNr. {b} / {c}"})
    # Einkauf des ersten Abnehmers: vor der freigegebenen Ausgangsrechnung nur vorlaeufig - Freigabe gesperrt.
    db.execute(text("UPDATE domain_docflow.document_headers SET bausteine = jsonb_set(bausteine, "
                    "'{dreiecksgeschaeft,gegenbeleg}', to_jsonb(CAST(:nr AS text))) WHERE id = :h"),
               {"h": ek, "nr": db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"),
                                          {"h": vk}).scalar()})
    (p,) = _pruefung(stand, ek)
    assert p["kategorie"] == "TAX_REVIEW_REQUIRED" and "vorlaeufig" in p["begruendung"]
    with pytest.raises(ValidationFailedError, match="braucht steuerliche Klaerung"):
        with db.begin_nested():
            DocflowService(db, t, "einkauf-1").release(ek, f"r-{uuid.uuid4().hex}", None, "einkauf-1")
    svc.release(vk, f"r-{uuid.uuid4().hex}", None, "verkauf-1")
    db.execute(text("UPDATE domain_docflow.document_headers SET bausteine = jsonb_set(bausteine, "
                    "'{dreiecksgeschaeft,gegenbeleg}', to_jsonb(CAST(:nr AS text))) WHERE id = :h"),
               {"h": ek, "nr": db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"),
                                          {"h": vk}).scalar()})
    (p,) = _pruefung(stand, ek)
    assert p["kategorie"] == "EU_TRIANGULAR_INTERMEDIARY_PURCHASE", p["begruendung"]
    # Ein zweiter Verkauf ueber dieselbe Ware mit fremdem Rueckverweis ist keine Kette mehr.
    fremd = _beleg(stand, "sales_invoice", f"{t}-kd-NL", position, **bewegung, **flach,
                   dreiecksgeschaeft__gegenbeleg=ek_nr)
    (p,) = _pruefung(stand, fremd)
    assert p["kategorie"] == "TAX_REVIEW_REQUIRED" and "anderen Einkauf/Verkauf" in p["begruendung"]
    item, meta = db.execute(text("SELECT id, metadata FROM domain_docflow.document_items WHERE header_id = :h"),
                            {"h": vk}).one()
    assert meta["steuerentscheidung"]["zm_nachweis"]["meldeart"] == "dreieck"
    # Die tragenden USt-IdNr.-Pruefungen sind mit der Entscheidung festgehalten (Pruef-ID, Zeitpunkt, Status).
    nachweise = {n["ust_id"]: n for n in meta["steuerentscheidung"]["ust_id_nachweise"]}
    assert set(nachweise) == {a, c} and all(n["status"] == "VALID" and n["pruefung_id"] for n in nachweise.values())
    assert meta["steuerentscheidung"]["zm_nachweis"]["ust_id"] == c

    journal = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "status, period) VALUES (:j,:t,'ZM-DR',DATE '2026-12-04',DATE '2026-12-04','posted','2026-12')"),
               {"j": journal, "t": t})
    db.execute(text("INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, "
                    "journal_entry_id, amount, currency) VALUES (:id,:t,:h,'post',:j,1000,'EUR')"),
               {"id": str(uuid.uuid4()), "t": t, "h": vk, "j": journal})
    db.execute(text("UPDATE domain_docflow.document_headers SET status='posted', document_date=DATE '2026-12-04' "
                    "WHERE id=:h"), {"h": vk})
    als_lieferung = zm.ZmBestaetigung(position_id=item, meldeart="lieferung", ausgefuehrt_am=date(2026, 11, 28),
                                      ust_id=c, begruendung="Synthetische Pruefung")
    with pytest.raises(ValidationFailedError, match="§ 25b"):
        zm.bestaetigen(db, t, als_lieferung, "test")
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "buchhaltung-test"}))
    dr = als_lieferung.model_copy(update={"meldeart": "dreieck"})
    assert api.bestaetigen(dr, request, t, db).meldemonat == "2026-11"  # Ausfuehrung Nov., Rechnung Dez.
    zeilen = api.vorschau("2026-11", t, db).zeilen
    assert [(z.ust_id, z.meldeart, z.bemessungsgrundlage) for z in zeilen] == [(c, "dreieck", Decimal("1000.00"))]


def test_zm_dreieck_ohne_steuerentscheidung_abgelehnt(stand):
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t, _l = stand
    doc_id = _beleg(stand, "sales_invoice", f"{t}-kd-NL", [{"article_number": "DU-1", "quantity": 1, "unit_price": 50}])
    item = db.execute(text("SELECT id FROM domain_docflow.document_items WHERE header_id=:h"), {"h": doc_id}).scalar()
    journal = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "status, period) VALUES (:j,:t,'ZM-X',DATE '2026-12-04',DATE '2026-12-04','posted','2026-12')"),
               {"j": journal, "t": t})
    db.execute(text("INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, "
                    "journal_entry_id, amount, currency) VALUES (:id,:t,:h,'post',:j,50,'EUR')"),
               {"id": str(uuid.uuid4()), "t": t, "h": doc_id, "j": journal})
    db.execute(text("UPDATE domain_docflow.document_headers SET status='posted' WHERE id=:h"), {"h": doc_id})
    db.execute(text("UPDATE domain_docflow.document_items SET line_total_tax=0 WHERE id=:i"), {"i": item})
    with pytest.raises(ValidationFailedError, match="§ 25b"):
        zm.bestaetigen(db, t, zm.ZmBestaetigung(position_id=item, meldeart="dreieck", ausgefuehrt_am=date(2026, 12, 1),
                                                ust_id="DK12345678", begruendung="nur ausgewaehlt"), "test")


def _gebucht(db, t, beleg, datum, steuerfrei=True):
    from sqlalchemy import text

    journal = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "status, period) VALUES (:j, :t, :nr, :d, :d, 'posted', :p)"),
               {"j": journal, "t": t, "nr": f"ZM-{journal[:8]}", "d": datum, "p": datum.isoformat()[:7]})
    db.execute(text("INSERT INTO domain_docflow.document_postings (id, tenant_id, header_id, posting_type, "
                    "journal_entry_id, amount, currency) VALUES (:id, :t, :h, 'post', :j, 0, 'EUR')"),
               {"id": str(uuid.uuid4()), "t": t, "h": beleg, "j": journal})
    db.execute(text("UPDATE domain_docflow.document_headers SET status = 'posted', document_date = :d "
                    "WHERE tenant_id = :t AND id = :h"), {"t": t, "h": beleg, "d": datum})
    if steuerfrei:
        db.execute(text("UPDATE domain_docflow.document_items SET line_total_tax = 0, "
                        "line_total_gross = line_total_net WHERE tenant_id = :t AND header_id = :h"),
                   {"t": t, "h": beleg})
    return db.execute(text("SELECT id FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :h "
                           "ORDER BY line_number"), {"t": t, "h": beleg}).scalars().all()


def _gutschrift(stand, rechnung, rechnung_pos, betrag, datum, verknuepft=True):
    from sqlalchemy import text

    db, t, _ = stand
    beleg = _beleg(stand, "sales_credit_memo", f"{t}-kd-NL",
                   [{"article_number": "DU-1", "quantity": 1, "unit_price": betrag, "tax_code": "3"}])
    pos, = _gebucht(db, t, beleg, datum)
    if verknuepft:
        db.execute(text("INSERT INTO domain_docflow.document_links (id, tenant_id, from_header_id, to_header_id, "
                        "relation_type, from_item_id, to_item_id, quantity_linked, created_at) VALUES "
                        "(:id, :t, :f, :z, 'invoice_to_credit_memo', :fi, :zi, 1, now())"),
                   {"id": str(uuid.uuid4()), "t": t, "f": rechnung, "z": beleg, "fi": rechnung_pos, "zi": pos})
    return pos


def test_zm_entgeltaenderung_im_zeitraum_der_aenderung_und_berichtigung_im_ursprung(stand):
    """Fälle 13-15 (Vorgabe 06.12.): Bonus im Folgejahr, ursprünglich falsche Bemessungsgrundlage, negative Summe."""
    from types import SimpleNamespace

    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t, _ = stand
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "buchhaltung-test"}))
    rechnung = _beleg(stand, "sales_invoice", f"{t}-kd-NL",
                      [{"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}])
    pos, = _gebucht(db, t, rechnung, date(2026, 11, 30))
    assert api.bestaetigen(zm.ZmBestaetigung(position_id=pos, meldeart="lieferung", ausgefuehrt_am=date(2026, 11, 20),
                                             ust_id="NL123456789B01", begruendung="Synthetische Lieferung"),
                           request, t, db).meldemonat == "2026-11"
    q4 = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-Q4", begruendung="Erstmeldung Q4"), request, t, db)
    assert [(z.ust_id, z.bemessungsgrundlage) for z in q4.zeilen] == [("NL123456789B01", D("1000.00"))]

    # Fall 13: Bonus im Folgejahr - Meldung im Monat der Änderung, als Differenz; Q4 bleibt unberührt.
    bonus = _gutschrift(stand, rechnung, pos, 50, date(2027, 2, 10))
    aenderung = api.entgeltaenderung_erfassen(zm.ZmEntgeltaenderungIn(
        gutschrift_position_id=bonus, begruendung="Jahresbonus 2026"), request, t, db)
    assert (aenderung.meldemonat, aenderung.differenz, aenderung.meldeart, aenderung.ust_id) == (
        "2027-02", D("-50.00"), "lieferung", "NL123456789B01")
    assert [z.bemessungsgrundlage for z in api.vorschau("2026-Q4", t, db).zeilen] == [D("1000.00")]
    with pytest.raises(ConflictError, match="bereits dem letzten Meldestand"):
        api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-Q4", vorversion_id=q4.id,
                                                    begruendung="Keine Änderung im Ursprung"), request, t, db)
    with pytest.raises(ConflictError, match="bereits als Entgeltänderung"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(gutschrift_position_id=bonus,
                                                                    begruendung="doppelt erfasst"), "test")

    # Fall 15: nur die Minderung im Zeitraum - negative Summe je USt-IdNr. und Meldeart, als Meldestand festhaltbar.
    zeile, = api.vorschau("2027-02", t, db).zeilen
    assert (zeile.ust_id, zeile.meldeart, zeile.bemessungsgrundlage, zeile.positionen) == (
        "NL123456789B01", "lieferung", D("-50.00"), 1)
    feb = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2027-02", begruendung="Bonusmonat"), request, t, db)
    assert feb.zeilen[0].bemessungsgrundlage == D("-50.00")
    assert feb.bestaetigte_positionen == [{"position_id": bonus, "version": 0, "art": "entgeltaenderung"}]

    # Keine Minderung über das gemeldete Entgelt hinaus, keine Entgeltänderung ohne Bezug zur Lieferung.
    with pytest.raises(ValidationFailedError, match="übersteigen"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
            gutschrift_position_id=_gutschrift(stand, rechnung, pos, 960, date(2027, 3, 1)),
            begruendung="zu hohe Gutschrift"), "test")
    with pytest.raises(ValidationFailedError, match="keiner Rechnungsposition"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
            gutschrift_position_id=_gutschrift(stand, rechnung, pos, 10, date(2027, 3, 1), verknuepft=False),
            begruendung="ohne Bezug"), "test")

    # Fall 14: ursprünglich falsche Bemessungsgrundlage - Berichtigung im ursprünglichen Zeitraum, versioniert,
    # Monatsfrist ab Erkennen.
    berichtigt = zm.beleg_berichtigen(db, t, pos, zm.ZmBelegberichtigung(
        ust_id="NL123456789B01", meldeart="lieferung", meldemonat="2026-11", bemessungsgrundlage=D("1100.00"),
        nachweisreferenz="Rechnungskorrektur-1", begruendung="Menge falsch erfasst", erkannt_am=date(2027, 1, 31)),
        "test", heute=date(2027, 3, 2))
    # 28.02.2027 ist ein Sonntag: Fristende nach § 108 Abs. 3 AO am Montag, 01.03.2027.
    assert (berichtigt.version, berichtigt.frist_bis, berichtigt.frist_versaeumt) == (1, date(2027, 3, 1), True)
    q4_neu = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-Q4", vorversion_id=q4.id,
                                                         begruendung="Berichtigung Q4"), request, t, db)
    assert [(a.bisher, a.neu) for a in q4_neu.aenderungen] == [(D("1000.00"), D("1100.00"))]
    assert [z.bemessungsgrundlage for z in api.vorschau("2027-02", t, db).zeilen] == [D("-50.00")]


def test_zm_randfaelle_nachberechnung_aenderungszeitpunkt_und_berichtigte_ust_id(stand):
    """Review 07.12.2026: positive Entgeltänderung, Änderungszeitpunkt != Belegdatum, Berichtigung wirkt auf
    bereits erfasste Entgeltänderungen, Erkennungsdatum Pflicht."""
    from types import SimpleNamespace

    from pydantic import ValidationError

    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t, _ = stand
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "buchhaltung-test"}))
    rechnung = _beleg(stand, "sales_invoice", f"{t}-kd-NL",
                      [{"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}])
    pos, = _gebucht(db, t, rechnung, date(2026, 6, 30))
    api.bestaetigen(zm.ZmBestaetigung(position_id=pos, meldeart="lieferung", ausgefuehrt_am=date(2026, 6, 20),
                                      ust_id="NL123456789B01", begruendung="Synthetische Lieferung"), request, t, db)

    # Nachberechnung (Preisaufschlag) als positive Differenz im Monat der Änderung; ohne Bezug keine Zuordnung.
    nach = _beleg(stand, "sales_invoice", f"{t}-kd-NL",
                  [{"article_number": "DU-1", "quantity": 1, "unit_price": 30, "tax_code": "3"}])
    nach_pos, = _gebucht(db, t, nach, date(2026, 9, 15))
    with pytest.raises(ValidationFailedError, match="bezug_position_id"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(beleg_position_id=nach_pos,
                                                                    begruendung="Preisaufschlag"), "test")
    plus = api.entgeltaenderung_erfassen(zm.ZmEntgeltaenderungIn(
        beleg_position_id=nach_pos, bezug_position_id=pos, begruendung="Preisaufschlag Qualität"), request, t, db)
    assert (plus.meldemonat, plus.differenz) == ("2026-09", D("30.00"))
    with pytest.raises(ConflictError, match="Nachberechnung"):  # nie zugleich als Lieferung
        zm.bestaetigen(db, t, zm.ZmBestaetigung(position_id=nach_pos, meldeart="lieferung",
                                                ausgefuehrt_am=date(2026, 9, 1), ust_id="NL123456789B01",
                                                begruendung="doppelt"), "test")

    # Skonto: Zahlung im Oktober, Gutschrift erst im November - gemeldet wird der Oktober.
    skonto = _gutschrift(stand, rechnung, pos, 20, date(2026, 11, 3))
    minus = zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
        gutschrift_position_id=skonto, geaendert_am=date(2026, 10, 28), begruendung="Skonto bei Zahlung"), "test")
    assert (minus.meldemonat, minus.geaendert_am, minus.differenz) == ("2026-10", date(2026, 10, 28), D("-20.00"))
    spaeter = _gutschrift(stand, rechnung, pos, 5, date(2026, 11, 3))
    with pytest.raises(ValidationFailedError, match="Zukunft"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
            beleg_position_id=spaeter, geaendert_am=date(2026, 12, 1), begruendung="Skonto erwartet"), "test",
            heute=date(2026, 11, 20))
    with pytest.raises(ValidationFailedError, match="vor dem ursprünglichen"):
        zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(
            beleg_position_id=spaeter, geaendert_am=date(2026, 5, 1), begruendung="zu frueh"), "test")

    # Ohne Erkennungsdatum keine Berichtigung - ausser mit begründeter Ausnahme.
    with pytest.raises(ValidationError, match="erkannt_am"):
        zm.ZmBelegberichtigung(ust_id="NL123456789B01", meldeart="lieferung", meldemonat="2026-06",
                               bemessungsgrundlage=D("1000"), nachweisreferenz="X", begruendung="ohne Datum")
    zm.ZmBelegberichtigung(ust_id="NL123456789B01", meldeart="lieferung", meldemonat="2026-06",
                           bemessungsgrundlage=D("1000"), nachweisreferenz="X", begruendung="Altfall",
                           frist_ausnahme="Fehler aus Altdatenübernahme, Zeitpunkt nicht feststellbar")

    # Berichtigung der USt-IdNr.: die Entgeltänderungen folgen; Folgezeiträume werden benannt.
    sept = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-09", begruendung="September"), request, t, db)
    berichtigt = zm.beleg_berichtigen(db, t, pos, zm.ZmBelegberichtigung(
        ust_id="NL999999999B01", meldeart="lieferung", meldemonat="2026-06", bemessungsgrundlage=D("1000.00"),
        nachweisreferenz="Kundenangabe-2", begruendung="Falsche USt-IdNr. gemeldet", erkannt_am=date(2026, 11, 2)),
        "test")
    assert berichtigt.folgezeitraeume == ["2026-09", "2026-10"]
    assert [(z.ust_id, z.bemessungsgrundlage) for z in api.vorschau("2026-09", t, db).zeilen] == [
        ("NL999999999B01", D("30.00"))]
    assert api.meldestand_lesen(sept.id, t, db).zeilen[0].ust_id == "NL123456789B01"  # Historie unverändert
    folge = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-09", vorversion_id=sept.id,
                                                        begruendung="Berichtigung Folgezeitraum"), request, t, db)
    assert {(a.ust_id, a.bisher, a.neu) for a in folge.aenderungen} == {
        ("NL123456789B01", D("30.00"), D(0)), ("NL999999999B01", D(0), D("30.00"))}
    zm.entgeltaenderung_erfassen(db, t, zm.ZmEntgeltaenderungIn(  # Saldo der Änderungen jetzt -40
        beleg_position_id=_gutschrift(stand, rechnung, pos, 50, date(2026, 11, 5)), begruendung="Bonus"), "test")
    with pytest.raises(ValidationFailedError, match="unter den bereits gemeldeten"):
        zm.beleg_berichtigen(db, t, pos, zm.ZmBelegberichtigung(
            ust_id="NL999999999B01", meldeart="lieferung", meldemonat="2026-06", bemessungsgrundlage=D("10.00"),
            nachweisreferenz="X-3", begruendung="zu niedrig", erkannt_am=date(2026, 11, 2)), "test")


@pytest.mark.parametrize("erkannt,ende", [
    (date(2027, 1, 31), date(2027, 3, 1)),   # 28.02. Sonntag -> Montag
    (date(2026, 11, 3), date(2026, 12, 3)),  # Donnerstag, Werktag
    (date(2026, 11, 25), date(2026, 12, 28)),  # 25.12./26.12. Feiertage, 27.12. Sonntag
    (date(2027, 4, 1), date(2027, 5, 3)),    # 01.05. Feiertag und Samstag, 02.05. Sonntag
    (date(2027, 4, 27), date(2027, 5, 27)),  # Fronleichnam ist kein bundesweiter Feiertag (Standard konservativ)
])
def test_fristende_nach_108_ao(erkannt, ende):
    from app.core.fristen import monatsfrist_ende

    assert monatsfrist_ende(erkannt) == ende
    # Regionale Feiertage nur ausdruecklich (mit freigegebener Kalenderzuordnung).
    assert monatsfrist_ende(date(2027, 4, 27), "NW") == date(2027, 5, 28)


def test_zm_fristregel_standard_bundesweit_regional_nur_mit_freigabe_und_export(stand):
    """Entscheidung 07.12.2026: konservativer Fristenstandard, historisierte Kalenderfreigabe, Nullsummen intern
    erhalten, Erstmeldung/Berichtigung im Export unterschieden (falsche USt-IdNr. mit 0 berichtigt)."""
    from types import SimpleNamespace

    from sqlalchemy import text

    from app.api.v1.endpoints import zusammenfassende_meldung as api
    from app.finance.steuerfindung import zusammenfassende_meldung as zm

    db, t, _ = stand
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "buchhaltung-test"}))
    rechnung = _beleg(stand, "sales_invoice", f"{t}-kd-NL",
                      [{"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "3"}])
    pos, = _gebucht(db, t, rechnung, date(2026, 4, 30))
    api.bestaetigen(zm.ZmBestaetigung(position_id=pos, meldeart="lieferung", ausgefuehrt_am=date(2026, 4, 20),
                                      ust_id="NL123456789B01", begruendung="Synthetische Lieferung"), request, t, db)
    erst = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-04", begruendung="April"), request, t, db)
    export = api.meldestand_export(erst.id, t, db)
    assert export.meldungsart == "erstmeldung" and [(z.ust_id, z.bemessungsgrundlage) for z in export.zeilen] == [
        ("NL123456789B01", D("1000.00"))]

    def berichtigung(erkannt):
        return zm.ZmBelegberichtigung(ust_id="NL999999999B01", meldeart="lieferung", meldemonat="2026-04",
                                      bemessungsgrundlage=D("1000.00"), nachweisreferenz="Kunde-1",
                                      begruendung="Falsche USt-IdNr.", erkannt_am=erkannt)

    ohne = api.beleg_berichtigen(pos, berichtigung(date(2027, 4, 27)), request, t, db)
    assert (ohne.frist_bis, ohne.wiedervorlage_am, ohne.fristregel["land"]) == (
        date(2027, 5, 27), date(2027, 5, 20), None)
    api.kalender_freigeben(zm.ZmKalenderfreigabeIn(land="NW", wiedervorlage_tage=10, gueltig_ab=date(2027, 1, 1),
                                                   begruendung="Zuständigkeit durch Kanzlei bestätigt"), request, t, db)
    mit = api.beleg_berichtigen(pos, berichtigung(date(2027, 4, 27)), request, t, db)
    assert (mit.frist_bis, mit.wiedervorlage_am, mit.fristregel["land"]) == (date(2027, 5, 28), date(2027, 5, 18), "NW")
    vorher = api.beleg_berichtigen(pos, berichtigung(date(2026, 12, 1)), request, t, db)
    assert vorher.fristregel["land"] is None  # Freigabe gilt erst ab gueltig_ab
    gespeichert = db.execute(text("SELECT frist_bis, fristregel FROM domain_erp.zm_belegberichtigungen "
                                  "WHERE tenant_id = :t AND position_id = :p AND version = 2"),
                             {"t": t, "p": pos}).one()
    assert gespeichert[0] == date(2027, 5, 28) and gespeichert[1]["regelversion"]

    folge = api.meldestand_festhalten(zm.ZmMeldestandIn(zeitraum="2026-04", vorversion_id=erst.id,
                                                        begruendung="Berichtigung USt-IdNr."), request, t, db)
    export = api.meldestand_export(folge.id, t, db)
    assert export.meldungsart == "berichtigung"
    assert [(z.ust_id, z.bemessungsgrundlage) for z in export.zeilen] == [
        ("NL123456789B01", D(0)), ("NL999999999B01", D("1000.00"))]


def test_feiertage_bund_und_land():
    from app.core.fristen import feiertage, ostersonntag

    assert ostersonntag(2027) == date(2027, 3, 28) and ostersonntag(2026) == date(2026, 4, 5)
    assert date(2027, 5, 27) in feiertage(2027, "NW") and date(2027, 5, 27) not in feiertage(2027, "NI")
    assert date(2026, 10, 31) in feiertage(2026, "NI") and date(2026, 10, 31) not in feiertage(2026)
    assert date(2026, 11, 18) in feiertage(2026, "SN")  # Buss- und Bettag
def test_ust_id_nachweis_zum_stichtag(stand):
    from sqlalchemy import text

    from app.finance.steuerfindung.ust_id_pruefung import nachweis_am

    db, t, _ = stand
    db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status, "
                    "geprueft_am, naechste_pruefung) VALUES (:t, 'DK12345678', 'VIES', 'VALID', "
                    "TIMESTAMPTZ '2026-01-10 10:00+00', DATE '2026-04-10')"), {"t": t})
    assert nachweis_am(db, t, "DK12345678", date(2026, 3, 1))["status"] == "VALID"
    abgelaufen = nachweis_am(db, t, "dk 1234 5678", date(2026, 6, 1))
    assert abgelaufen["status"] == "ABGELAUFEN" and abgelaufen["geprueft_am"].startswith("2026-01-10")
    assert nachweis_am(db, t, "DK99999999", date(2026, 6, 1)) == {"ust_id": "DK99999999", "status": "NOT_CHECKED"}


def test_anzahlung_kz41_und_zm_erst_mit_der_ausfuehrung(stand):
    """Fall 19 (Vorgabe 07.12.2026): Anzahlung ohne Kz 41/42 und ZM ueber den freigegebenen Anzahlungsschluessel (das
    System schlaegt ihn vor), Schlussrechnung mit Gesamtentgelt (synthetische Konten)."""
    from sqlalchemy import text

    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung import voranmeldung
    from app.finance.steuerfindung import zusammenfassende_meldung as zm
    from app.finance.steuerfindung.anzahlung import ustva_klaerungen

    db, t, _l = stand
    db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                    "VALUES (:t, 'NL123456789B01', 'VIES', 'VALID')"), {"t": t})
    for code, erloes in (("Z0", "8125"), ("Z1", "1719")):
        db.execute(text("INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, gueltig_von, "
                        "revenue_account, intracom, active, country) VALUES (gen_random_uuid(), :t, :c, :c, 0, "
                        "DATE '2026-01-01', :k, true, true, 'DE')"), {"t": t, "c": code, "k": erloes})
    zuordnung = {"tenant_id": t, "kontenrahmen": "SKR03", "kategorie": "EU_INTRA_COMMUNITY_SUPPLY",
                 "richtung": "verkauf", "gueltig_von": date(2026, 1, 2), "quelle": "test", "freigabe": "freigegeben",
                 "erloes_konto": "8125", "kz_bemessung": "41", "steuerschluessel": "Z0"}
    db.execute(text(f"INSERT INTO domain_erp.steuerzuordnungen ({', '.join(zuordnung)}) "
                    f"VALUES ({', '.join(':' + k for k in zuordnung)})"), zuordnung)
    bewegung = {"warenbewegung__abgangsland": "DE", "warenbewegung__bestimmungsland": "NL"}

    def rechnung(positionen, **mehr):
        return _beleg(stand, "sales_invoice", f"{t}-kd-NL", positionen, **bewegung, **mehr)

    anz = rechnung([{"article_number": "DU-1", "quantity": 1, "unit_price": 300, "tax_code": "Z1"}],
                   abrechnung__rechnungsart="anzahlungsrechnung")
    (p,) = _pruefung(stand, anz)
    assert p["kategorie"] == "EU_INTRA_COMMUNITY_SUPPLY" and p["anzahlung"] is True
    assert any("Anzahlungsschluessel in der Zuordnung noch nicht freigegeben" in h for h in p["hinweise"])
    db.execute(text("UPDATE domain_erp.steuerzuordnungen SET anzahlung_steuerschluessel = 'Z1' WHERE tenant_id = :t"),
               {"t": t})
    (p,) = _pruefung(stand, anz)
    assert (p["anzahlung"], p["abweichung"], p["steuerschluessel"]) == (True, False, "Z1"), p["hinweise"]
    assert "zm_nachweis" not in p and any("Anzahlungskonto 1719" in h for h in p["hinweise"])
    falsch = rechnung([{"article_number": "DU-1", "quantity": 1, "unit_price": 300, "tax_code": "Z0"}],
                      abrechnung__rechnungsart="anzahlungsrechnung")
    (p,) = _pruefung(stand, falsch)
    assert p["abweichung"] and any("statt des freigegebenen Anzahlungsschluessels Z1" in h for h in p["hinweise"])

    anz_nr = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"), {"h": anz}).scalar()
    schluss = rechnung([{"article_number": "DU-1", "quantity": 10, "unit_price": 100, "tax_code": "Z0"}],
                       abrechnung__rechnungsart="schlussrechnung", abrechnung__anzahlungsrechnungen=anz_nr)
    (voll,) = _pruefung(stand, schluss)
    assert not voll.get("anzahlung") and not voll["abweichung"], voll["hinweise"]
    assert any("Gesamtentgelt 1000.00 in Kz 41/42 und ZM; verrechnete Anzahlungen 300.00, Restforderung 700.00" in h
               for h in voll["hinweise"])
    zu_viel = rechnung([{"article_number": "DU-1", "quantity": 2, "unit_price": 100, "tax_code": "Z0"}],
                       abrechnung__rechnungsart="schlussrechnung", abrechnung__anzahlungsrechnungen=f"{anz_nr}, X-9")
    (p,) = _pruefung(stand, zu_viel)
    assert p["abweichung"] and any("nicht gefunden" in h and "X-9" in h and "uebersteigen" in h for h in p["hinweise"])

    # ZM: Anzahlungszeilen nie; das Gesamtentgelt der Schlussrechnung ja.
    anz_pos, = _gebucht(db, t, anz, date(2026, 10, 15))
    db.execute(text("UPDATE domain_docflow.document_items SET metadata = jsonb_build_object('steuerentscheidung', "
                    "jsonb_build_object('kategorie', 'EU_INTRA_COMMUNITY_SUPPLY', 'anzahlung', true)) WHERE id = :i"),
               {"i": anz_pos})
    with pytest.raises(ValidationFailedError, match="Anzahlungszeilen"):
        zm.bestaetigen(db, t, zm.ZmBestaetigung(position_id=anz_pos, meldeart="lieferung",
                                                ausgefuehrt_am=date(2026, 10, 15), ust_id="NL123456789B01",
                                                begruendung="Anzahlung"), "test")

    # UStVA: eine Anzahlungsrechnung auf dem Kz-41-Erloeskonto ist eine Klaerung.
    konten = {}
    for nr, art in (("1400", "asset"), ("8125", "revenue")):
        konten[nr] = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                        "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, 'test', "
                        "true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
    je = db.execute(text("SELECT journal_entry_id FROM domain_docflow.document_postings WHERE header_id = :h"),
                    {"h": anz}).scalar()
    for i, (konto, soll, haben) in enumerate((("1400", 300, 0), ("8125", 0, 300)), 1):
        db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                        "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                   {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": soll, "h": haben})
    assert ustva_klaerungen(db, t, ["2026-10"], {"8125"}) == [
        f"2026-10: Anzahlungsrechnung {anz_nr} ist auf Erloeskonto 8125 (Kz 41/42) gebucht - Anzahlungen erst mit "
        "der Ausfuehrung melden (Anzahlungskonto verwenden)."]
    va = voranmeldung.berechne(db, t, "2026-10")
    assert any(anz_nr in k for k in va.klaerungen)


def test_anzahlungsverrechnung_bei_der_schlussrechnung_ohne_doppelbuchung(stand):
    """Auftrag 07.12.2026 Punkt 3: Anzahlungskonto an Forderung in der Buchung der Schlussrechnung, offener Posten =
    Restforderung, jede Anzahlung nur einmal verrechenbar; Erloes in voller Hoehe (Kz 41) nur aus der Schlussrechnung."""
    from sqlalchemy import text

    from app.core.exceptions import ConflictError, ValidationFailedError
    from app.finance.steuerfindung.anzahlung import verrechnung
    from app.finance.steuerschluessel import Steuergruppe
    from app.services.docflow_service import DocflowService
    from app.services.sales_posting_service import SalesPostingService

    db, t, _l = stand
    for code, erloes in (("Z0", "8125"), ("Z1", "1719")):
        db.execute(text("INSERT INTO domain_erp.tax_keys (id, tenant_id, code, bezeichnung, steuersatz, gueltig_von, "
                        "revenue_account, intracom, active, country) VALUES (gen_random_uuid(), :t, :c, :c, 0, "
                        "DATE '2026-01-01', :k, true, true, 'DE')"), {"t": t, "c": code, "k": erloes})
    konten = {}
    for nr, art in (("1400", "asset"), ("8125", "revenue"), ("1719", "liability")):
        konten[nr] = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                        "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, 'test', "
                        "true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
    kunde = f"{t}-kd-NL"
    anz = _beleg(stand, "sales_invoice", kunde, [{"article_number": "DU-1", "quantity": 1, "unit_price": 300,
                                                  "tax_code": "Z1"}], abrechnung__rechnungsart="anzahlungsrechnung")
    _gebucht(db, t, anz, date(2026, 10, 15))
    db.execute(text("UPDATE domain_docflow.document_headers SET total_tax = 0, total_gross = total_net WHERE id = :h"),
               {"h": anz})
    anz_nr = db.execute(text("SELECT doc_number FROM domain_docflow.document_headers WHERE id = :h"), {"h": anz}).scalar()
    schluss = _beleg(stand, "sales_invoice", kunde, [{"article_number": "DU-1", "quantity": 10, "unit_price": 100,
                                                      "tax_code": "Z0"}],
                     abrechnung__rechnungsart="schlussrechnung", abrechnung__anzahlungsrechnungen=anz_nr)
    db.execute(text("UPDATE domain_docflow.document_items SET line_total_tax = 0, line_total_gross = line_total_net "
                    "WHERE header_id = :h"), {"h": schluss})
    db.execute(text("UPDATE domain_docflow.document_headers SET total_tax = 0, total_gross = total_net WHERE id = :h"),
               {"h": schluss})
    kopf = DocflowService(db, t, "lesen").fetch_header(schluss)
    (posten,) = verrechnung(db, t, kopf)
    assert (posten["nummer"], posten["konto"], posten["betrag"]) == (anz_nr, "1719", D("300.00"))

    nummer = str(kopf["doc_number"])
    ergebnis = SalesPostingService(db, t, commit=False).post_ausgangsrechnung_with_op(
        invoice_number=nummer, invoice_date=date(2026, 11, 30), customer_id=kunde, net_amount=D("1000"),
        tax_amount=D("0"), gross_amount=D("1000"), steuergruppen=[Steuergruppe(
            tax_code="Z0", satz=D("0"), netto=D("1000"), steuer=D("0"), erloeskonto="8125")], verrechnung=[posten])
    salden = dict(db.execute(text("""
        SELECT coa.account_number, SUM(l.debit_amount - l.credit_amount) FROM domain_erp.journal_entry_lines l
        JOIN domain_erp.chart_of_accounts coa ON coa.id = l.account_id WHERE l.journal_entry_id = :j
        GROUP BY coa.account_number"""), {"j": ergebnis["journal_entry_id"]}).all())
    assert {k: D(str(v)) for k, v in salden.items()} == {"1400": D("700.00"), "8125": D("-1000.00"),
                                                         "1719": D("300.00")}
    assert db.execute(text("SELECT betrag FROM domain_erp.offene_posten WHERE id = :id"),
                      {"id": ergebnis["open_item_id"]}).scalar() == D("700.00")

    # Keine Doppelbuchung: dieselbe Anzahlung in einer zweiten gebuchten Schlussrechnung ist ein Konflikt.
    db.execute(text("UPDATE domain_docflow.document_headers SET status = 'posted' WHERE id = :h"), {"h": schluss})
    zweite = _beleg(stand, "sales_invoice", kunde, [{"article_number": "DU-1", "quantity": 1, "unit_price": 500,
                                                     "tax_code": "Z0"}],
                    abrechnung__rechnungsart="schlussrechnung", abrechnung__anzahlungsrechnungen=anz_nr)
    with pytest.raises(ConflictError, match="schon mit Schlussrechnung"):
        verrechnung(db, t, DocflowService(db, t, "lesen").fetch_header(zweite))
    # Steuerpflichtige Anzahlung: Klaerung statt Verrechnung.
    db.execute(text("UPDATE domain_docflow.document_headers SET total_tax = 57, status = 'posted' WHERE id = :h"),
               {"h": anz})
    db.execute(text("UPDATE domain_docflow.document_headers SET status = 'open' WHERE id = :h"), {"h": schluss})
    with pytest.raises(ValidationFailedError, match="Umsatzsteuer"):
        verrechnung(db, t, DocflowService(db, t, "lesen").fetch_header(zweite))
