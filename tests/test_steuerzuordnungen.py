"""Zuordnung Steuerkategorie -> Konten/UStVA/DATEV mit Freigabe (Steuer-Wave D1, Vorgabe 03.12.2026 Abschn. 9/10)."""
from __future__ import annotations

import importlib.util
import os
import uuid
from datetime import date
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]


def test_vorlage_folgt_der_vorgabe():
    from app.finance.steuerfindung.zuordnungen import VORLAGE_SKR03, pflichtfelder

    zeilen = {(k, r): f for k, r, f, _h in VORLAGE_SKR03}
    assert zeilen[("EU_INTRA_COMMUNITY_SUPPLY", "verkauf")] == {"erloes_konto": "8125", "kz_bemessung": "41"}
    assert zeilen[("THIRD_COUNTRY_EXPORT", "verkauf")] == {"erloes_konto": "8120", "kz_bemessung": "43"}
    assert zeilen[("EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", "einkauf")]["kz_bemessung"] == "89"
    assert zeilen[("EU_INTRA_COMMUNITY_ACQUISITION_REDUCED", "einkauf")]["kz_bemessung"] == "93"
    assert zeilen[("DE_AGRICULTURE_FLAT_RATE", "einkauf")] == {"kz_vorsteuer": "66"}  # nicht 77/76/80
    assert zeilen[("THIRD_COUNTRY_IMPORT", "einkauf")] == {"kz_vorsteuer": "62"}
    assert not any("datev_bu" in f for f in zeilen.values())  # BU traegt die Kanzlei ein
    assert pflichtfelder("DE_DOMESTIC_STANDARD", "verkauf") == ("erloes_konto", "steuer_konto", "kz_bemessung",
                                                               "datev_bu")


@pytest.fixture()
def sitzung():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            if not conn.execute(text("SELECT to_regclass('domain_erp.steuerzuordnungen')")).scalar():
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/steuerzuordnungen_20261204.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            a, b = f"za-{uuid.uuid4().hex[:8]}", f"zb-{uuid.uuid4().hex[:8]}"
            for t in (a, b):
                conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"),
                             {"t": t})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), a, b
        finally:
            tx.rollback()


def _konto(db, t, nr, name, art):
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                    "account_type, is_active, posting_blocked) VALUES (gen_random_uuid()::text, :t, :nr, :name, :art, "
                    "true, false)"), {"t": t, "nr": nr, "name": name, "art": art})


def test_entwurf_wirkt_nicht_freigabe_nur_vollstaendig(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung import zuordnungen as z
    from app.finance.steuerschluessel import richte_skr03_ein

    db, a, b = sitzung
    richte_skr03_ein(db, a)  # legt die Vorlage als Entwurf mit an
    alle = z.liste(db, a)
    assert len(alle) == len(z.VORLAGE_SKR03) and {e["freigabe"] for e in alle} == {"entwurf"}
    eu = next(e for e in alle if (e["kategorie"], e["richtung"]) == ("EU_INTRA_COMMUNITY_SUPPLY", "verkauf"))
    assert eu["fehlend"] == ["datev_bu"]
    assert z.aktuell(db, a, "EU_INTRA_COMMUNITY_SUPPLY", "verkauf", date(2026, 12, 4)) is None  # Entwurf wirkt nicht
    with pytest.raises(ValidationFailedError, match="es fehlen: datev_bu"):
        z.freigeben(db, a, eu["id"], "fibu-1", "Kanzlei hat geprueft")
    z.aendern(db, a, eu["id"], {"datev_bu": "10", "fremdes_feld": "x"})
    with pytest.raises(ValidationFailedError, match="8125 steht nicht im Kontenplan"):
        z.freigeben(db, a, eu["id"], "fibu-1", "Kanzlei hat geprueft")  # Konto fehlt: keine Freigabe
    _konto(db, a, "8125", "Steuerfreie ig. Lieferungen", "revenue")
    with pytest.raises(ValidationFailedError, match="Begruendung"):
        z.freigeben(db, a, eu["id"], "fibu-1", "ok")
    z.freigeben(db, a, eu["id"], "fibu-1", "Kanzlei hat geprueft")
    wirkt = z.aktuell(db, a, "EU_INTRA_COMMUNITY_SUPPLY", "verkauf", date(2026, 12, 4))
    assert (wirkt["erloes_konto"], wirkt["kz_bemessung"], wirkt["datev_bu"], wirkt["freigegeben_von"]) == (
        "8125", "41", "10", "fibu-1")
    assert z.aktuell(db, a, "EU_INTRA_COMMUNITY_SUPPLY", "verkauf", date(2025, 12, 31)) is None  # vor Gueltigkeit
    with pytest.raises(ValidationFailedError, match="nicht geaendert"):
        z.aendern(db, a, eu["id"], {"erloes_konto": "8000"})
    with pytest.raises(ValidationFailedError, match="bereits"):
        z.freigeben(db, a, eu["id"], "fibu-1", "nochmal freigeben")
    assert z.liste(db, b) == [] and z.aktuell(db, b, "EU_INTRA_COMMUNITY_SUPPLY", "verkauf", date(2026, 12, 4)) is None
    assert z.richte_vorlage_ein(db, b, "SKR04") == 0  # keine geratene Vorlage fuer andere Rahmen


def test_endpunkte(monkeypatch):
    from app.api.v1.endpoints import steuerzuordnungen as ep
    from app.finance.steuerfindung import zuordnungen as z

    class Sitzung:
        commits = 0

        def commit(self):
            Sitzung.commits += 1

    monkeypatch.setattr(z, "liste", lambda db, t: [{"id": "z1"}])
    monkeypatch.setattr(z, "richte_vorlage_ein", lambda db, t: 17)
    monkeypatch.setattr(z, "aendern", lambda db, t, i, w: {"id": i, **w, "gueltig_von": date(2026, 1, 1)})
    monkeypatch.setattr(z, "freigeben", lambda db, t, i, wer, grund: {"id": i, "freigabe": "freigegeben", "von": wer})
    monkeypatch.setattr(ep, "akteur_aus_request", lambda request: "fibu-1")
    assert ep.zuordnungen(tenant_id="t", db=None) == {"items": [{"id": "z1"}]}
    assert ep.vorlage(tenant_id="t", db=Sitzung()) == {"angelegt": 17}
    assert ep.entwurf_pflegen("z1", ep._Entwurf(datev_bu="10"), tenant_id="t", db=Sitzung()) == {
        "id": "z1", "datev_bu": "10", "gueltig_von": "2026-01-01"}
    assert ep.freigabe("z1", ep._Freigabe(grund="Kanzlei geprueft"), request=None, tenant_id="t",
                       db=Sitzung())["von"] == "fibu-1"
    assert Sitzung.commits == 3


def test_freigabe_legt_steuerschluessel_an_und_beleg_uebernimmt_ihn(sitzung):
    from sqlalchemy import text

    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.core.exceptions import ValidationFailedError
    from app.finance.steuerfindung import zuordnungen as z
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services.docflow_service import DocflowService

    db, a, _b = sitzung
    richte_skr03_ein(db, a)
    _konto(db, a, "8125", "Steuerfreie ig. Lieferungen", "revenue")
    alle = {(e["kategorie"], e["richtung"]): e for e in z.liste(db, a)}
    # Bestehender Schluessel 3 passt zur Inlandszuordnung; mit falschem Erloeskonto widerspricht er.
    inland = alle[("DE_DOMESTIC_STANDARD", "verkauf")]
    z.aendern(db, a, inland["id"], {"datev_bu": "3", "steuerschluessel": "3", "erloes_konto": "8300"})
    with pytest.raises(ValidationFailedError, match="widerspricht"):
        z.freigeben(db, a, inland["id"], "fibu-1", "Kanzlei hat geprueft")
    eu = alle[("EU_INTRA_COMMUNITY_SUPPLY", "verkauf")]
    z.aendern(db, a, eu["id"], {"datev_bu": "10", "steuerschluessel": "10"})
    z.freigeben(db, a, eu["id"], "fibu-1", "Kanzlei hat geprueft")
    schluessel = db.execute(text("SELECT steuersatz, intracom, revenue_account, ustva_position FROM domain_erp.tax_keys "
                                 "WHERE tenant_id = :t AND code = '10'"), {"t": a}).one()
    assert (float(schluessel[0]), schluessel[1], schluessel[2], schluessel[3]) == (0.0, True, "8125", "41")
    # Beleg: EU-Lieferung ohne gewaehlten Schluessel bekommt den der freigegebenen Zuordnung.
    db.execute(text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, "
                    "steuerschluessel_verkauf, lagerorte, is_active) VALUES (:id, :t, 'DU-9', 'Duenger', 'dt', '3', "
                    "'[]', true)"), {"id": f"{a}-du", "t": a})
    db.execute(text("INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, "
                    "country, vat_id, tax_type, created_at, updated_at) VALUES (:bp, :t, :bp, 'BV', 'active', 'NL', "
                    "'NL123456789B01', 'eu_unternehmer', now(), now())"), {"bp": f"{a}-bp", "t": a})
    db.execute(text("INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, "
                    "business_partner_id, is_active, created_at, updated_at) VALUES (:kd, :t, :kd, 'BV', :bp, true, "
                    "now(), now())"), {"kd": f"{a}-kd", "bp": f"{a}-bp", "t": a})
    db.execute(text("INSERT INTO domain_crm.ust_id_pruefungen (tenant_id, geprueft_ust_id, provider, status) "
                    "VALUES (:t, 'NL123456789B01', 'VIES', 'VALID')"), {"t": a})
    db.commit()
    neu = DocflowService(db, a, "verkauf-1").create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_invoice", "doc_number": f"RE-{uuid.uuid4().hex[:6]}", "customer_id": f"{a}-kd",
        "document_date": "2026-12-04T10:00:00", "warenbewegung__bestimmungsland": "NL",
        "items": [{"article_number": "DU-9", "quantity": 10, "unit_price": 100}]}))
    beleg = neu["id"] if isinstance(neu, dict) else neu
    position = db.execute(text("SELECT tax_code, tax_rate FROM domain_docflow.document_items WHERE header_id = :h"),
                          {"h": beleg}).one()
    assert (position[0], float(position[1])) == ("10", 0.0)

    # 26.12.2026: ein mitgegebener Satz ohne Schluessel ist keine Steuerentscheidung. 0 % (leeres Feld) bekommt den
    # Schluessel der Zuordnung; 19 % fuer die ig. Lieferung widerspricht ihm - vorher ging er still durch.
    def anlegen(satz):
        return DocflowService(db, a, "verkauf-1").create_document(DocflowCreateRequest.model_validate({
            "doc_type": "sales_invoice", "doc_number": f"RE-{uuid.uuid4().hex[:6]}", "customer_id": f"{a}-kd",
            "document_date": "2026-12-04T10:00:00", "warenbewegung__bestimmungsland": "NL",
            "items": [{"article_number": "DU-9", "quantity": 10, "unit_price": 100, "tax_rate": satz}]}))

    mit_null = anlegen(0)
    mit_null = mit_null["id"] if isinstance(mit_null, dict) else mit_null
    assert db.execute(text("SELECT tax_code FROM domain_docflow.document_items WHERE header_id = :h"),
                      {"h": mit_null}).scalar() == "10"
    with pytest.raises(ValidationFailedError, match="widerspricht dem Steuerschl"):
        anlegen(19)
