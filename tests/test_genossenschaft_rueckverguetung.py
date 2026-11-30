"""Genossenschaftliche Rückvergütung - Rechenkern und Lauf gegen die echte Datenbank (M3, ADR-087, Schnitt 5)."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.finance.rueckverguetung import Sparte, Umsatz, berechne, hoechstbetrag, pruefe_sparten

BEZUG = Sparte(name="Bezug Betriebsmittel", art="BEZUG", konten=("8400", "8300"), satz=D("0.02"))
ABSATZ = Sparte(name="Absatz Getreide", art="ABSATZ", konten=("3300",), satz=D("0.01"))


@pytest.mark.unit
def test_rechenkern_je_mitglied_sparte_und_steuersatz():
    rv = berechne([BEZUG, ABSATZ], [
        Umsatz("A", "8400", D("10000"), D("19")),
        Umsatz("A", "8300", D("5000"), D("7")),
        Umsatz("B", "3300", D("20000"), D("7")),
        Umsatz(None, "8400", D("5000"), D("19")),     # Nichtmitglied: zaehlt nur zum Gesamtumsatz
        Umsatz("C", "8400", D("-100"), D("19")),     # mehr Gutschrift als Umsatz: keine Rückvergütung
        Umsatz("A", "4120", D("999"), D("19")),      # keine Sparte
    ])
    werte = {(p.mitglied, p.steuersatz): (p.netto, p.steuer) for p in rv.positionen}
    assert werte == {("A", D("19")): (D("200.00"), D("38.00")), ("A", D("7")): (D("100.00"), D("7.00")),
                     ("B", D("7")): (D("200.00"), D("14.00"))}
    assert rv.netto == D("500.00") and rv.brutto == D("559.00")
    assert rv.je_mitglied() == {"A": D("345.00"), "B": D("214.00")}
    assert rv.umsaetze["Bezug Betriebsmittel"] == (D("14900"), D("19900"))
    grenze = hoechstbetrag(D("1000"), rv)
    assert grenze.hoechstbetrag == (D("1000") * D("34900") / D("39900")).quantize(D("0.01"))
    assert grenze.nicht_abziehbar == D("0.00")
    eng = hoechstbetrag(D("100"), rv)
    assert eng.abziehbar == eng.hoechstbetrag and eng.nicht_abziehbar == D("500.00") - eng.hoechstbetrag


@pytest.mark.unit
def test_ein_konto_nur_in_einer_sparte():
    with pytest.raises(ValueError, match="8400"):
        pruefe_sparten([BEZUG, Sparte(name="Doppelt", art="BEZUG", konten=("8400",), satz=D("0.01"))])
    with pytest.raises(ValueError, match="Art"):
        Sparte(name="x", art="DIENST", konten=("1",), satz=D("0"))


# --- gegen die Datenbank ------------------------------------------------------------------------------------------

JAHR = 2025
NULL = D("0.00")


@pytest.fixture
def mandant():
    from app.core.database import SessionLocal
    from app.finance.satzungsprofil import referenzprofil_daten
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services import genossenschaft_satzung_service as satzung

    kennung = f"grv-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kat in (("1200", "Bank", "asset", "current_assets"),
                                       ("1400", "Forderungen", "asset", "current_assets"),
                                       ("0846", "Gesetzliche Rücklage", "equity", "equity"),
                                       ("0851", "Andere Ergebnisrücklagen", "equity", "equity"),
                                       ("0855", "Ergebnisverwendung", "equity", "equity"),
                                       ("0861", "Gewinnvortrag", "equity", "equity"),
                                       ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"),
                                       ("1747", "Verbindlichkeit Rückvergütung", "liability", "current_liabilities"),
                                       ("8710", "Erlösschmälerung Rückvergütung", "revenue", "revenue"),
                                       ("8200", "Sonstige Erlöse", "revenue", "revenue"),
                                       ("3990", "Rückvergütung Absatz", "expense", "cost_of_goods_sold")):
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :n, :a, :k, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "n": name, "a": art, "k": kat})
        db.execute(text(
            "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
            "datum_ende, status) VALUES (:id, :t, :j, 'GJ', :von, :bis, 'offen')"),
            {"id": uuid.uuid4().hex, "t": kennung, "j": JAHR, "von": date(JAHR, 7, 1), "bis": date(JAHR + 1, 6, 30)})
        for partner, nr, debitor, kreditor in (("bp-a", "P-A", "10001", "70001"), ("bp-b", "P-B", "10002", "70002"),
                                               ("bp-n", "P-N", "10009", "70009")):
            db.execute(text(
                "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, is_customer, "
                "is_supplier, debtor_account, creditor_account) VALUES (:p, :t, :nr, :nr, true, true, :d, :k)"),
                {"p": f"{kennung}-{partner}", "t": kennung, "nr": f"{kennung}-{nr}", "d": debitor, "k": kreditor})
        for mitglied, partner, eintritt in (("m-a", "bp-a", date(2010, 1, 1)), ("m-b", "bp-b", date(JAHR, 10, 1))):
            db.execute(text(
                "INSERT INTO domain_shared.genossenschaft_mitglieder (id, tenant_id, mitglieds_nr, name, adresse, "
                "eintrittsdatum, anteilswert_eur, status, iban, bank_name, business_partner_id) "
                "VALUES (:id, :t, :nr, :nr, 'Hof', :e, 1000, 'AKTIV', 'DE00', 'Bank', :bp)"),
                {"id": f"{kennung}-{mitglied}", "t": kennung, "nr": f"{kennung}-{mitglied}", "e": eintritt,
                 "bp": f"{kennung}-{partner}"})
        db.commit()
        satzung.lege_profil_an(db, kennung, referenzprofil_daten(), gueltig_ab=date(JAHR, 7, 1), quelle="Satzung",
                               akteur="vorstand")
        for rolle, nummer in (("gesetzliche_ruecklage", "0846"), ("andere_ergebnisruecklagen", "0851"),
                              ("ergebnisverwendung", "0855"), ("gewinnvortrag_vor_verwendung", "0860"),
                              ("gewinnvortrag", "0861"), ("dividende_verbindlichkeit", "1745"),
                              ("rueckverguetung_verbindlichkeit", "1747"),
                              ("erloesschmaelerung_rueckverguetung", "8710"), ("wareneinsatz_rueckverguetung", "3990")):
            satzung.setze_kontenrolle(db, kennung, rolle, nummer, akteur="vorstand")
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_shared.geno_ergebnisverwendungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_kontenrollen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_satzungsprofile WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.genossenschaft_mitglieder WHERE tenant_id = :t",
                        "DELETE FROM domain_crm.business_partners WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                        "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                        "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.system_properties WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": kennung})
            db.commit()


def _buche(mandant: str, tag: date, zeilen: list[tuple[str, str, str | None]]) -> None:
    """(Konto, Soll minus Haben, Personenkonto)"""
    from app.core.database import SessionLocal
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        eintrag = dienst.create(f"GRV-{uuid.uuid4().hex[:8]}", "Beleg", datetime.combine(tag, datetime.min.time()), [
            {"account_id": dienst.account_id_for_number(nr), "debit_amount": str(max(D(b), NULL)),
             "credit_amount": str(max(-D(b), NULL)), **({"partner_konto": pk} if pk else {})}
            for nr, b, pk in zeilen], reference=f"B-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)


def test_rueckverguetung_aus_dem_hauptbuch_bis_zur_buchung(mandant):
    from app.core.database import SessionLocal
    from app.core.exceptions import ConflictError
    from app.finance.jahresabschluss import guv, kontensalden
    from app.services import genossenschaft_ergebnisverwendung_service as ev

    # Mitglied A kauft 19 % und 7 %, bekommt eine Gutschrift; Nichtmitglied N kauft; Mitglied B liefert Getreide
    # (Durchschnittssatz-Landwirt, hier 7 %) - aber erst ab Eintritt 01.10.2025.
    _buche(mandant, date(JAHR, 8, 1), [("1400", "11900", "10001"), ("8400", "-10000", None), ("1776", "-1900", None)])
    _buche(mandant, date(JAHR, 9, 1), [("1400", "5350", "10001"), ("8300", "-5000", None), ("1771", "-350", None)])
    _buche(mandant, date(JAHR, 11, 1), [("8400", "1000", None), ("1776", "190", None), ("1400", "-1190", "10001")])
    _buche(mandant, date(JAHR, 8, 1), [("1400", "5950", "10009"), ("8400", "-5000", None), ("1776", "-950", None)])
    _buche(mandant, date(JAHR, 9, 15), [("3300", "3000", None), ("1571", "210", None), ("1600", "-3210", "70002")])
    _buche(mandant, date(JAHR + 1, 2, 1), [("3300", "20000", None), ("1571", "1400", None),
                                           ("1600", "-21400", "70002")])
    _buche(mandant, date(JAHR, 12, 1), [("1200", "30000", None), ("8200", "-30000", None)])  # ausserhalb der Sparten
    sparten = [{"name": "Bezug", "art": "BEZUG", "konten": ["8400", "8300"], "satz": "0.02"},
               {"name": "Absatz", "art": "ABSATZ", "konten": ["3300"], "satz": "0.01"}]
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        ev.berechne(db, mandant, JAHR, akteur="buchhaltung", rueckverguetung="500", dividendensatz="0.01",
                    dividendenbasis="1000")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        lauf = ev.beschliesse_rueckverguetung(db, mandant, JAHR, akteur="vorstand",
                                              beschluss_datum=date(JAHR + 1, 6, 20), sparten=sparten)
        jue_vorher = guv(db, mandant, f"{JAHR}-07", f"{JAHR + 1}-06").ergebnis
    rv = lauf["eingaben"]["rueckverguetung_beschluss"]["berechnung"]
    # A: Bezug 19 %: (10000 - 1000) * 2 % = 180 (+34,20 USt); 7 %: 5000 * 2 % = 100 (+7,00)
    # B: Absatz nur ab Eintritt: 20000 * 1 % = 200 (+14,00 Vorsteuer); die Lieferung vom 15.09. zaehlt nicht.
    assert D(rv["netto"]) == D("480.00") and D(rv["steuer"]) == D("55.20")
    assert D(lauf["eingaben"]["rueckverguetung"]) == D("480.00")
    assert rv["umsaetze"]["Bezug"] == {"mitglieder": "14000.00", "gesamt": "19000.00"}

    with SessionLocal() as db:
        gebucht = ev.buche_rueckverguetung(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="steht auf RV_GEBUCHT"):
            ev.buche_rueckverguetung(db, mandant, JAHR, akteur="vorstand")
        salden = {k.nummer: k.saldo for k in kontensalden(db, mandant, f"{JAHR}-07", f"{JAHR + 1}-06")}
        jue_nachher = guv(db, mandant, f"{JAHR}-07", f"{JAHR + 1}-06").ergebnis
        aufgestellt = ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
        verbindlichkeiten = db.execute(text(
            "SELECT jel.partner_konto, jel.credit_amount FROM domain_erp.journal_entry_lines jel "
            "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id WHERE je.id = :id "
            "AND jel.credit_amount > 0 ORDER BY jel.partner_konto"), {"id": gebucht["rueckverguetung_journal_id"]}).all()
    assert gebucht["status"] == "RV_GEBUCHT"
    assert salden["8710"] == D("280.00") and salden["3990"] == D("200.00")
    assert salden["1776"] == D("-2660.00") + D("34.20")      # Umsatzsteuer um 34,20 gemindert
    assert salden["1771"] == D("-350.00") + D("7.00")
    assert salden["1571"] == D("1610.00") + D("14.00")       # zusaetzliche Vorsteuer Absatz
    assert salden["1747"] == D("-535.20")
    assert jue_vorher - jue_nachher == D("480.00")
    assert [(pk, D(str(b))) for pk, b in verbindlichkeiten] == [("70001", D("321.20")), ("70002", D("214.00"))]
    # 5 % der beschlossenen Rückvergütung gehen in die anderen Ergebnisruecklagen (Satzung § 39).
    basis = D(aufgestellt["vorschlag"]["basis"])
    assert D(aufgestellt["vorschlag"]["andere_mindest"]) == (basis * D("0.25")).quantize(
        D("0.01"), rounding="ROUND_UP") + D("24.00")


def test_konto_ohne_eindeutigen_steuersatz_bricht_ab(mandant):
    from app.core.database import SessionLocal
    from app.core.exceptions import ConflictError
    from app.services import genossenschaft_ergebnisverwendung_service as ev

    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        _buche(mandant, date(JAHR, 8, 1), [("1400", "1000", "10001"), ("8400", "-1000", None)])
        ev.berechne(db, mandant, JAHR, akteur="buchhaltung", rueckverguetung="10")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        with pytest.raises(ConflictError, match="Steuerschluessel"):
            ev.beschliesse_rueckverguetung(db, mandant, JAHR, akteur="vorstand", beschluss_datum=date(JAHR + 1, 6, 1),
                                           sparten=[{"name": "Dienst", "art": "BEZUG", "konten": ["1200"],
                                                     "satz": "0.02"}])
