"""UStVA nach freigegebenen Steuerzuordnungen und Steuerjournal (Steuer-Wave D3, Vorgabe 03.12.2026 Abschn. 10/11).

Synthetische Konten und Betraege; die Kontonummern sind Testwerte, keine Kontierungsempfehlung.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

D = Decimal


@pytest.fixture()
def sitzung():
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
                pytest.skip("Pruefstand ohne steuerzuordnungen_20261204")
            t = f"va-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            from app.finance.steuerfindung.saetze import richte_steuersaetze_ein

            richte_steuersaetze_ein(db, t)
            konten = {}
            for nr in ("1400", "1600", "8400", "1776", "3400", "1576", "3425", "1774", "1574", "3125", "1787", "1577",
                       "8300", "1771"):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, "
                                "'asset', 'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr})
            yield db, t, konten
        finally:
            tx.rollback()


def _zuordnung(db, t, kat, richtung, von="2026-01-01", freigabe="freigegeben", **felder):
    from sqlalchemy import text

    spalten = ["tenant_id", "kontenrahmen", "kategorie", "richtung", "gueltig_von", "quelle", "freigabe", *felder]
    werte = {"tenant_id": t, "kontenrahmen": "SKR03", "kategorie": kat, "richtung": richtung,
             "gueltig_von": date.fromisoformat(von), "quelle": "test", "freigabe": freigabe, **felder}
    db.execute(text(f"INSERT INTO domain_erp.steuerzuordnungen ({', '.join(spalten)}) "
                    f"VALUES ({', '.join(':' + s for s in spalten)})"), werte)


def _buchung(db, t, konten, periode, zeilen, beleg="RE-1", status="posted"):
    from sqlalchemy import text

    je = str(uuid.uuid4())
    tag = date.fromisoformat(periode + "-15")
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "document_number, document_type, description, status, period) VALUES (:id, :t, :nr, :d, :d, "
                    ":beleg, 'rechnung', 'Test', :status, :p)"),
               {"id": je, "t": t, "nr": f"B-{uuid.uuid4().hex[:8]}", "d": tag, "beleg": beleg, "status": status,
                "p": periode})
    for i, (konto, soll, haben) in enumerate(zeilen, 1):
        db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                        "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                   {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll), "h": D(haben)})


def _standardfall(db, t, konten):
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8400", steuer_konto="1776", kz_bemessung="81")
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "einkauf", aufwand_konto="3400", vorsteuer_konto="1576",
               kz_vorsteuer="66")
    _zuordnung(db, t, "EU_INTRA_COMMUNITY_ACQUISITION_STANDARD", "einkauf", aufwand_konto="3425",
               steuer_konto="1774", vorsteuer_konto="1574", kz_bemessung="89", kz_vorsteuer="61")
    _zuordnung(db, t, "DE_REVERSE_CHARGE", "einkauf", aufwand_konto="3125", steuer_konto="1787",
               vorsteuer_konto="1577", kz_bemessung="84", kz_steuer="85", kz_vorsteuer="67")
    _buchung(db, t, konten, "2026-03", [("1400", "1190.40", "0"), ("8400", "0", "1000.40"), ("1776", "0", "190.00")])
    _buchung(db, t, konten, "2026-03", [("3400", "500", "0"), ("1576", "95", "0"), ("1600", "0", "595")])
    _buchung(db, t, konten, "2026-03", [("3425", "2000", "0"), ("1574", "380", "0"), ("1774", "0", "380"),
                                        ("1600", "0", "2000")], beleg="EU-1")
    _buchung(db, t, konten, "2026-03", [("3125", "1000", "0"), ("1577", "190", "0"), ("1787", "0", "190"),
                                        ("1600", "0", "1000")], beleg="RC-1")


def test_reverse_charge_und_erwerb_doppelt_erfasst(sitzung):
    from app.finance.steuerfindung import voranmeldung

    db, t, konten = sitzung
    _standardfall(db, t, konten)
    va = voranmeldung.berechne(db, t, "2026-03")
    kz = {z.kennzahl: z for z in va.zeilen}
    assert (kz["81"].bemessungsgrundlage, kz["81"].bemessungsgrundlage_volle_euro, kz["81"].steuer) == (
        D("1000.40"), D("1000"), D("190.00"))
    assert (kz["89"].bemessungsgrundlage, kz["89"].steuer) == (D("2000.00"), D("380.00"))
    assert (kz["84"].bemessungsgrundlage, kz["84"].steuer) == (D("1000.00"), None)
    assert (kz["85"].steuer, kz["67"].steuer, kz["61"].steuer, kz["66"].steuer) == (
        D("190.00"), D("190.00"), D("380.00"), D("95.00"))
    assert (va.umsatzsteuer, va.vorsteuer, va.zahllast) == (D("760.00"), D("665.00"), D("95.00"))
    assert va.klaerungen == [] and va.hinweise == [] and va.freigegebene_zuordnungen == 4
    assert [z.kennzahl for z in va.zeilen] == ["81", "84", "85", "89", "61", "66", "67"]  # Vorsteuer zuletzt

    journal = voranmeldung.steuerjournal(db, t, "2026-03")
    rc = [j for j in journal if j.beleg == "RC-1"]
    assert {(j.konto, tuple(j.kennzahlen)) for j in rc} == {("3125", ("84",)), ("1787", ("85",)), ("1577", ("67",))}
    assert all(j.konto != "1600" and j.konto != "1400" for j in journal)  # nur steuerrelevante Konten


def test_ohne_freigabe_keine_zahlen(sitzung):
    from app.finance.steuerfindung import voranmeldung

    db, t, konten = sitzung
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", freigabe="entwurf", erloes_konto="8400",
               steuer_konto="1776", kz_bemessung="81")
    _buchung(db, t, konten, "2026-03", [("1400", "119", "0"), ("8400", "0", "100"), ("1776", "0", "19")])
    va = voranmeldung.berechne(db, t, "2026-03")
    assert va.zeilen == [] and va.zahllast == D("0.00") and va.freigegebene_zuordnungen == 0
    assert va.hinweise and "nicht aktiv" in va.hinweise[0]
    assert voranmeldung.steuerjournal(db, t, "2026-03") == []


def test_konto_mit_zwei_zielen_ist_klaerung_und_steuer_wird_geprueft(sitzung):
    from app.finance.steuerfindung import voranmeldung

    db, t, konten = sitzung
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8400", steuer_konto="1776", kz_bemessung="81")
    _zuordnung(db, t, "DE_DOMESTIC_REDUCED", "verkauf", erloes_konto="8300", steuer_konto="1776", kz_bemessung="86")
    _buchung(db, t, konten, "2026-03", [("1400", "1180", "0"), ("8400", "0", "1000"), ("1776", "0", "180")])
    va = voranmeldung.berechne(db, t, "2026-03")
    assert any("Konto 1776" in k for k in va.klaerungen)
    assert {z.kennzahl for z in va.zeilen} == {"81"}  # 1776 nicht geraten, Bemessung bleibt

    # Zweiter Mandant: Steuer passt nicht zum Satz: 19 % von 1000 sind 190, gebucht 150.
    t3 = f"vb-{uuid.uuid4().hex[:8]}"
    from sqlalchemy import text

    db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t3})
    from app.finance.steuerfindung.saetze import richte_steuersaetze_ein

    richte_steuersaetze_ein(db, t3)
    k3 = {}
    for nr in ("1400", "8400", "1776"):
        k3[nr] = str(uuid.uuid4())
        db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                        "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, 'asset', "
                        "'test', true, false)"), {"id": k3[nr], "t": t3, "nr": nr})
    _zuordnung(db, t3, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8400", steuer_konto="1776", kz_bemessung="81")
    _buchung(db, t3, k3, "2026-03", [("1400", "1150", "0"), ("8400", "0", "1000"), ("1776", "0", "150")])
    assert any("Kennzahl 81" in k and "19 %" in k for k in voranmeldung.berechne(db, t3, "2026-03").klaerungen)


def test_quartal_nimmt_je_monat_die_gueltige_fassung(sitzung):
    from app.finance.steuerfindung import voranmeldung

    db, t, konten = sitzung
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "einkauf", aufwand_konto="3400", vorsteuer_konto="1576",
               kz_vorsteuer="66")
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8400", steuer_konto="1776", kz_bemessung="81",
               von="2026-01-01")
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8300", steuer_konto="1771", kz_bemessung="81",
               von="2026-03-01")
    _buchung(db, t, konten, "2026-01", [("1400", "119", "0"), ("8400", "0", "100"), ("1776", "0", "19")])
    _buchung(db, t, konten, "2026-03", [("1400", "238", "0"), ("8300", "0", "200"), ("1771", "0", "38")])
    _buchung(db, t, konten, "2026-02", [("3400", "10", "0"), ("1576", "1.90", "0"), ("1600", "0", "11.90")],
             status="draft")
    va = voranmeldung.berechne(db, t, "2026-Q1")
    kz = {z.kennzahl: z for z in va.zeilen}
    assert (kz["81"].bemessungsgrundlage, kz["81"].steuer, kz["81"].konten) == (
        D("300.00"), D("57.00"), ["1771", "1776", "8300", "8400"])
    assert "66" not in kz and va.offene_entwuerfe == 1  # Entwurf zaehlt nicht
    assert va.perioden == ["2026-01", "2026-02", "2026-03"]


def test_lesewege(sitzung):
    from app.api.v1.endpoints import vat_return_export as ep

    db, t, konten = sitzung
    _standardfall(db, t, konten)
    assert ep.vorberechnung_nach_zuordnungen(zeitraum="2026-03", tenant_id=t, db=db).zahllast == D("95.00")
    assert len(ep.steuerjournal(zeitraum="2026-03", limit=3, tenant_id=t, db=db)) == 3
    for weg in (lambda: ep.vorberechnung_nach_zuordnungen(zeitraum="2026-13", tenant_id=t, db=db),
                lambda: ep.steuerjournal(zeitraum="Maerz", limit=10, tenant_id=t, db=db)):
        with pytest.raises(HTTPException) as fehler:
            weg()
        assert fehler.value.status_code == 422


def test_lesefehler_ist_503_keine_null(monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.api.v1.endpoints import vat_return_export as ep

    def kaputt(*_a, **_k):
        raise OperationalError("SELECT", {}, Exception("weg"))

    class Db:
        def rollback(self):
            return None

    monkeypatch.setattr(ep.voranmeldung, "berechne", kaputt)
    monkeypatch.setattr(ep.voranmeldung, "steuerjournal", kaputt)
    for weg in (lambda: ep.vorberechnung_nach_zuordnungen(zeitraum="2026-03", tenant_id="t", db=Db()),
                lambda: ep.steuerjournal(zeitraum="2026-03", limit=10, tenant_id="t", db=Db())):
        with pytest.raises(HTTPException) as fehler:
            weg()
        assert fehler.value.status_code == 503

def test_bebuchte_konten_aus_steuerschluesseln_brauchen_freigegebene_kennzahlen(sitzung):
    from sqlalchemy import text
    from app.finance.steuerfindung import voranmeldung

    db, t, konten = sitzung
    _zuordnung(db, t, "DE_DOMESTIC_STANDARD", "verkauf", erloes_konto="8400",
               steuer_konto="1776", kz_bemessung="81")
    db.execute(text("""
        INSERT INTO domain_erp.tax_keys
            (id, tenant_id, code, bezeichnung, steuersatz, credit_account, revenue_account, gueltig_von, gueltig_bis)
        VALUES (:id, :t, '2', 'Synthetischer Altschlüssel', 7, '1771', '8300',
                DATE '2026-03-15', DATE '2026-03-31')
    """), {"id": str(uuid.uuid4()), "t": t})
    for monat in ("2026-03", "2026-04"):
        _buchung(db, t, konten, monat, [("1400", "107", "0"), ("8300", "0", "100"), ("1771", "0", "7")])

    maerz = voranmeldung.berechne(db, t, "2026-03")
    assert len(maerz.klaerungen) == 2
    assert all(any(f" {konto} " in k for k in maerz.klaerungen) for konto in ("1771", "8300"))
    assert not voranmeldung.berechne(db, t, "2026-04").klaerungen

    _zuordnung(db, t, "DE_DOMESTIC_REDUCED", "verkauf", erloes_konto="8300",
               steuer_konto="1771", kz_bemessung="86")
    geklaert = voranmeldung.berechne(db, t, "2026-03")
    assert not geklaert.klaerungen
    assert geklaert.zahllast == D("7.00")

def test_quellenfreigabe_snapshot_und_xml(sitzung):
    import asyncio
    from types import SimpleNamespace
    from xml.etree import ElementTree

    from app.api.v1.endpoints import vat_return_export as api

    db, tenant, konten = sitzung
    _standardfall(db, tenant, konten)
    request = SimpleNamespace(state=SimpleNamespace(token_claims={"sub": "finanz-test"}))
    assert api._quelle(db, tenant, "2026-03") == "steuerschluessel"
    freigabe = api.Quellenfreigabe(ab_monat="2026-03", begruendung="Synthetische Abnahme")
    assert api.quelle_freigeben(freigabe, request, tenant, db).status_code == 204
    with pytest.raises(HTTPException) as doppelt:
        api.quelle_freigeben(freigabe, request, tenant, db)
    assert doppelt.value.status_code == 409
    assert api._quelle(db, tenant, "2026-02") == "steuerschluessel"
    with pytest.raises(HTTPException) as gemischt:
        api._quelle(db, tenant, "2026-Q1")
    assert gemischt.value.status_code == 422

    snapshot = asyncio.run(api.calculate_vat_return(
        api.VATReturnCalculationRequest(period="2026-03"), request, tenant, db))
    assert snapshot.berechnungsquelle == "steuerzuordnungen"
    assert (snapshot.total_sales_net, snapshot.vat_payable) == (D("1000.40"), D("95.00"))
    pruefung = asyncio.run(api.validate_vat_return(snapshot.id, request, tenant, db))
    assert pruefung["valid"], pruefung
    frei = asyncio.run(api.approve_vat_return(snapshot.id, request, tenant, db))
    assert frei.status == "approved"
    xml = asyncio.run(api.export_elster_xml(snapshot.id, tenant, db))
    baum = ElementTree.fromstring(xml.body.decode("iso-8859-15"))
    felder = {element.tag.rsplit("}", 1)[-1]: element.text for element in baum.iter()}
    assert felder["Kz84"] == "1000" and felder["Kz85"] == "190.00" and felder["Kz67"] == "190.00"
    assert felder["Kz89"] == "2000" and felder["Kz61"] == "380.00" and felder["Kz83"] == "95.00"
