"""Mitgliederabrechnung einer Agrar-eG gegen die echte Datenbank - vom Beschluss bis zum abgestimmten Nebenbuch
(M3, ADR-087, Schnitt 6).

Geschaeftsjahr 01.07.2025 - 30.06.2026. Drei Mitglieder:

* A: 2 Anteile voll eingezahlt; Kirchensteuer 9 %, Freistellungsauftrag 100 EUR. Kauft fuer 10.000 EUR (19 %).
* B: 3 Anteile, nur 1.100 EUR eingezahlt (10 % auf weitere Anteile); kein Steuerprofil. Kauft fuer 5.000 EUR.
* C: tritt am 15.08.2025 mit einem voll eingezahlten Anteil ein; NV-Bescheinigung.

Rückvergütung Bezug 2 %, Dividende 4 % auf das Guthaben (Quartalsregel): A 2.000 -> 80, B 1.100 -> 44, C 750 -> 30.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = pytest.mark.integration
JAHR = 2025
NULL = D("0.00")
PERIODEN = [f"{JAHR}-{m:02d}" for m in range(7, 13)] + [f"{JAHR + 1}-{m:02d}" for m in range(1, 7)]
KONTEN = (("1200", "Bank", "asset", "current_assets"), ("1400", "Forderungen", "asset", "current_assets"),
          ("0846", "Gesetzliche Rücklage", "equity", "equity"), ("0851", "Andere Rücklagen", "equity", "equity"),
          ("0855", "Ergebnisverwendung", "equity", "equity"), ("0861", "Gewinnvortrag", "equity", "equity"),
          ("0890", "Geschäftsguthaben", "equity", "equity"),
          ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"),
          ("1747", "Verbindlichkeit Rückvergütung", "liability", "current_liabilities"),
          ("1741", "Kapitalertragsteuer", "liability", "current_liabilities"),
          ("1742", "Solidaritätszuschlag", "liability", "current_liabilities"),
          ("1743", "Kirchensteuer", "liability", "current_liabilities"),
          ("8710", "Erlösschmälerung Rückvergütung", "revenue", "revenue"),
          ("8200", "Sonstige Erlöse", "revenue", "revenue"))
ROLLEN = {"gesetzliche_ruecklage": "0846", "andere_ergebnisruecklagen": "0851", "ergebnisverwendung": "0855",
          "gewinnvortrag_vor_verwendung": "0860", "gewinnvortrag": "0861", "dividende_verbindlichkeit": "1745",
          "rueckverguetung_verbindlichkeit": "1747", "erloesschmaelerung_rueckverguetung": "8710",
          "geschaeftsguthaben": "0890", "kapitalertragsteuer": "1741", "solidaritaetszuschlag": "1742",
          "kirchensteuer": "1743", "bank": "1200"}


@pytest.fixture
def mandant():
    from app.finance.satzungsprofil import referenzprofil_daten
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services import genossenschaft_satzung_service as satzung

    kennung = f"gma-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kat in KONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :n, :a, :k, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "n": name, "a": art, "k": kat})
        for jahr in (JAHR, JAHR + 1):
            db.execute(text(
                "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
                "datum_ende, status) VALUES (:id, :t, :j, 'GJ', :von, :bis, 'offen')"),
                {"id": uuid.uuid4().hex, "t": kennung, "j": jahr, "von": date(jahr, 7, 1), "bis": date(jahr + 1, 6, 30)})
        for partner, debitor, kreditor in (("a", "10001", "70001"), ("b", "10002", "70002")):
            db.execute(text(
                "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, is_customer, "
                "debtor_account, creditor_account) VALUES (:p, :t, :p, :p, true, :d, :k)"),
                {"p": f"{kennung}-bp-{partner}", "t": kennung, "d": debitor, "k": kreditor})
        db.commit()
        satzung.lege_profil_an(db, kennung, referenzprofil_daten(), gueltig_ab=date(JAHR, 7, 1), quelle="Satzung",
                               akteur="vorstand")
        for rolle, nummer in ROLLEN.items():
            satzung.setze_kontenrolle(db, kennung, rolle, nummer, akteur="vorstand")
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_shared.geno_ergebnisverwendungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_steuerprofile WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_guthabenbewegungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.genossenschaft_anteilsbewegungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.genossenschaft_mitglieder WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_kontenrollen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_satzungsprofile WHERE tenant_id = :t",
                        "DELETE FROM domain_crm.business_partners WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                        "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                        "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                        "DELETE FROM public.finance_accounting_periods WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.system_properties WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": kennung})
            db.commit()


def _buche(mandant: str, tag: date, zeilen: list[tuple[str, str, str | None]]) -> None:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        eintrag = dienst.create(f"GMA-{uuid.uuid4().hex[:8]}", "Beleg", datetime.combine(tag, datetime.min.time()), [
            {"account_id": dienst.account_id_for_number(nr), "debit_amount": str(max(D(b), NULL)),
             "credit_amount": str(max(-D(b), NULL)), **({"partner_konto": pk} if pk else {})}
            for nr, b, pk in zeilen], reference=f"B-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)


def _mitglied(mandant: str, name: str, eintritt: date, anteile: int, partner: str | None,
              zahlungen: list[tuple[date, str]]) -> str:
    from app.services import genossenschaft_nebenbuch_service as nb

    mitglied = f"{mandant}-{name}"
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_shared.genossenschaft_mitglieder (id, tenant_id, mitglieds_nr, name, adresse, "
            "eintrittsdatum, anteilswert_eur, status, iban, bank_name, business_partner_id) "
            "VALUES (:id, :t, :id, :n, 'Hof', :e, 1000, 'AKTIV', 'DE00', 'Bank', :bp)"),
            {"id": mitglied, "t": mandant, "n": name, "e": eintritt, "bp": partner and f"{mandant}-bp-{partner}"})
        db.execute(text(
            "INSERT INTO domain_shared.genossenschaft_anteilsbewegungen (id, tenant_id, mitglieds_id, bewegungstyp, "
            "anzahl_anteile, wert_eur, datum) VALUES (:id, :t, :m, 'ZEICHNUNG', :a, :w, :d)"),
            {"id": uuid.uuid4().hex, "t": mandant, "m": mitglied, "a": anteile, "w": anteile * 1000, "d": eintritt})
        for tag, betrag in zahlungen:
            nb.schreibe_bewegung(db, mandant, mitglied, art="EINZAHLUNG", betrag=D(betrag), datum=tag,
                                 quelle_id=uuid.uuid4().hex)
        db.commit()
    return mitglied


def _schliesse(mandant: str, periode: str) -> None:
    from app.services.finance_closing_service import FinanceClosingService

    with SessionLocal() as db:
        FinanceClosingService(db, mandant).run(periode, actor="abschluss")


def test_mitgliederabrechnung_vom_beschluss_bis_zum_abgestimmten_nebenbuch(mandant):
    from app.core.exceptions import ConflictError
    from app.finance.jahresabschluss import kontensalden
    from app.services import genossenschaft_ergebnisverwendung_service as ev
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung
    from app.services import genossenschaft_nebenbuch_service as nb
    from app.services.finance_saldenvortrag_service import trage_salden_vor

    a = _mitglied(mandant, "A", date(2020, 1, 1), 2, "a", [(date(2020, 1, 1), "2000")])
    b = _mitglied(mandant, "B", date(2020, 1, 1), 3, "b", [(date(2020, 1, 1), "1000"), (date(2024, 3, 1), "100")])
    c = _mitglied(mandant, "C", date(JAHR, 8, 15), 1, None, [(date(JAHR, 8, 15), "1000")])
    with SessionLocal() as db:
        abrechnung.setze_steuerprofil(db, mandant, a, gueltig_ab=date(2020, 1, 1), akteur="t",
                                      kirchensteuersatz=D("0.09"), freistellungsauftrag=D("100"),
                                      kirchensteuermerkmal_abgefragt=True)
        abrechnung.setze_steuerprofil(db, mandant, c, gueltig_ab=date(JAHR, 8, 15), akteur="t",
                                      nv_bescheinigung_bis=date(JAHR + 2, 12, 31), kirchensteuermerkmal_abgefragt=True)
    # Eroeffnung des Geschaeftsguthabens zum 01.07. und die Einzahlung von C im Hauptbuch - wie im Nebenbuch.
    _buche(mandant, date(JAHR, 7, 1), [("1200", "3100", None), ("0890", "-3100", None)])
    _buche(mandant, date(JAHR, 8, 15), [("1200", "1000", None), ("0890", "-1000", None)])
    _buche(mandant, date(JAHR, 9, 1), [("1400", "11900", "10001"), ("8400", "-10000", None), ("1776", "-1900", None)])
    _buche(mandant, date(JAHR, 9, 1), [("1400", "5950", "10002"), ("8400", "-5000", None), ("1776", "-950", None)])
    _buche(mandant, date(JAHR, 12, 1), [("1200", "30000", None), ("8200", "-30000", None)])

    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        berechnet = ev.berechne(db, mandant, JAHR, akteur="buchhaltung", rueckverguetung="300", dividendensatz="0.04")
        assert berechnet["eingaben"]["dividendenbasis_quelle"] == "nebenbuch"
        assert D(berechnet["eingaben"]["dividendenbasis"]) == D("3850.00")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        ev.beschliesse_rueckverguetung(db, mandant, JAHR, akteur="vorstand", beschluss_datum=date(JAHR + 1, 6, 20),
                                       sparten=[{"name": "Bezug", "art": "BEZUG", "konten": ["8400"], "satz": "0.02"}])
        ev.buche_rueckverguetung(db, mandant, JAHR, akteur="vorstand")
        ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
    for periode in PERIODEN:
        _schliesse(mandant, periode)
    with SessionLocal() as db:
        trage_salden_vor(db, mandant, JAHR, actor="abschluss")
        ev.pruefe_durch_aufsichtsrat(db, mandant, JAHR, akteur="aufsichtsrat")
        ev.schlage_vor(db, mandant, JAHR, akteur="vorstand")
        ev.stelle_fest(db, mandant, JAHR, akteur="versammlung", versammlung_datum=date(JAHR + 1, 12, 10))
        beschluss = ev.beschliesse(db, mandant, JAHR, akteur="versammlung", beschluss_datum=date(JAHR + 1, 12, 10),
                                   dividendensatz="0.04")
        assert D(beschluss["beschluss"]["verwendung"]["dividende"]) == D("154.00")
        ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        ev.rechne_mitglieder_ab(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="vor dem Beschluss"):
            ev.zahle_aus(db, mandant, JAHR, akteur="vorstand", auszahlungsdatum=date(JAHR + 1, 12, 1))
        lauf = ev.lies(db, mandant, JAHR)
        zeilen = {(z["mitglieds_id"], z["art"]): z for z in abrechnung.abrechnungen(db, mandant, lauf["id"])}

    def werte(mitglied, art):
        z = zeilen[(mitglied, art)]
        return tuple(D(str(z[k])) for k in ("brutto", "kapitalertragsteuer", "solidaritaetszuschlag", "kirchensteuer",
                                             "zuschreibung", "auszahlung"))

    assert werte(a, "RUECKVERGUETUNG") == (D("238.00"), NULL, NULL, NULL, NULL, D("238.00"))
    assert werte(a, "DIVIDENDE") == (D("80.00"), NULL, NULL, NULL, NULL, D("80.00"))         # freigestellt
    assert D(str(zeilen[(a, "DIVIDENDE")]["freigestellt"])) == D("80.00")
    assert werte(b, "RUECKVERGUETUNG") == (D("119.00"), NULL, NULL, NULL, D("119.00"), NULL)  # bis Volleinzahlung
    assert werte(b, "DIVIDENDE") == (D("44.00"), D("11.00"), D("0.60"), NULL, D("32.40"), NULL)
    assert zeilen[(b, "DIVIDENDE")]["hinweis"].startswith("kein Steuerprofil")
    assert werte(c, "DIVIDENDE") == (D("30.00"), NULL, NULL, NULL, NULL, D("30.00"))         # NV-Bescheinigung

    with SessionLocal() as db:
        ausgezahlt = ev.zahle_aus(db, mandant, JAHR, akteur="vorstand", auszahlungsdatum=date(JAHR + 1, 12, 15))
        with pytest.raises(ConflictError, match="steht auf AUSGEZAHLT"):
            ev.zahle_aus(db, mandant, JAHR, akteur="vorstand", auszahlungsdatum=date(JAHR + 1, 12, 15))
        abgleich = nb.stimme_ab(db, mandant, date(JAHR + 1, 12, 31))
        konto_b = next(k for k in nb.konten(db, mandant, date(JAHR + 1, 12, 31)) if k.mitglieds_id == b)
        salden = {k.nummer: k.saldo for k in kontensalden(db, mandant, f"{JAHR + 1}-07", f"{JAHR + 1}-12")}
        archiviert = ev.archiviere(db, mandant, JAHR, akteur="vorstand")
    assert ausgezahlt["status"] == "AUSGEZAHLT" and archiviert["status"] == "ARCHIVIERT"
    assert abgleich.abgestimmt, (abgleich.nebenbuch, abgleich.hauptbuch)
    assert abgleich.nebenbuch == D("4251.40")
    assert (konto_b.guthaben, konto_b.offene_einzahlung) == (D("1251.40"), D("1748.60"))
    assert salden.get("1745", NULL) == NULL and salden.get("1747", NULL) == NULL  # Verbindlichkeiten aufgeloest
    assert (salden["1741"], salden["1742"]) == (D("-11.00"), D("-0.60"))
