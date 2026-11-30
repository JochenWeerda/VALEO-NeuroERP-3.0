"""Musterjahr einer Agrar-eG ueber drei Geschaeftsjahre gegen die echte Datenbank (M3, ADR-087, Schnitt 9).

Geschaeftsjahr jeweils 01.07. - 30.06., Referenzprofil RWG Niedersachsen Mitte. Zwei Mitglieder mit je 10 voll
eingezahlten Anteilen (A ohne Steuerprofil: 25 % KapESt + Soli; B mit NV-Bescheinigung). Bestand 01.07.2025:
Geschaeftsguthaben 20.000, gesetzliche Ruecklage 10.000, andere Ergebnisruecklagen 30.000.

1. **2025/26 Gewinn** - Erloese 115.000 (davon A 10.000 und B 5.000 Bezug), Rückvergütung Bezug 2 % = 300 netto
   (A 238, B 119 brutto). Jahresueberschuss 114.700 -> gesetzliche Ruecklage 57.350, andere 28.690 (25 % + 5 % der
   Rückvergütung), Dividende 4 % = 800, Gewinnvortrag 27.860. A: 400 - 100 KapESt - 5,50 Soli = 294,50 ausgezahlt.
2. **2026/27 Verlust** - Aufwand 150.000, mit dem Gewinnvortrag Bilanzverlust 122.140. Gedeckt aus anderen Ruecklagen
   58.690, gesetzlicher Ruecklage 60.000 und Abschreibung auf die Geschaeftsguthaben 3.450 (je 1.725).
3. **2027/28 Erholung** - Erloese 50.000 -> gesetzliche 25.000, andere 12.500, Dividende 800, Vortrag 11.700. Die
   Dividende fuellt die abgeschriebenen Guthaben wieder auf (A netto 294,50, B 400), ausgezahlt wird nichts.

Dazu: Ruecklagen- und Mitgliederkapitalspiegel je Jahr, Bilanz und GuV, Abstimmung Haupt-/Nebenbuch, KapESt-
Verbindlichkeit, DATEV-Stapel mit Konto/Gegenkonto, Periodensperre, Wiederanlauf, paralleler Buchungsversuch und
Mandantentrennung.
"""
from __future__ import annotations

import csv
import io
import threading
import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal

pytestmark = pytest.mark.integration
NULL = D("0.00")
JAHRE = (2025, 2026, 2027)
KONTEN = (("1200", "Bank", "asset", "current_assets"), ("1400", "Forderungen", "asset", "current_assets"),
          ("4120", "Aufwand", "expense", "operating_expenses"),
          ("0846", "Gesetzliche Rücklage", "equity", "equity"), ("0851", "Andere Rücklagen", "equity", "equity"),
          ("0855", "Ergebnisverwendung", "equity", "equity"), ("0861", "Gewinnvortrag", "equity", "equity"),
          ("0862", "Verlustvortrag", "equity", "equity"), ("0890", "Geschäftsguthaben", "equity", "equity"),
          ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"),
          ("1747", "Verbindlichkeit Rückvergütung", "liability", "current_liabilities"),
          ("1741", "Kapitalertragsteuer", "liability", "current_liabilities"),
          ("1742", "Solidaritätszuschlag", "liability", "current_liabilities"),
          ("1743", "Kirchensteuer", "liability", "current_liabilities"),
          ("8710", "Erlösschmälerung Rückvergütung", "revenue", "revenue"),
          ("8200", "Sonstige Erlöse", "revenue", "revenue"))
ROLLEN = {"gesetzliche_ruecklage": "0846", "andere_ergebnisruecklagen": "0851", "ergebnisverwendung": "0855",
          "gewinnvortrag_vor_verwendung": "0860", "verlustvortrag_vor_verwendung": "0868", "gewinnvortrag": "0861",
          "verlustvortrag": "0862", "dividende_verbindlichkeit": "1745", "rueckverguetung_verbindlichkeit": "1747",
          "erloesschmaelerung_rueckverguetung": "8710", "geschaeftsguthaben": "0890", "kapitalertragsteuer": "1741",
          "solidaritaetszuschlag": "1742", "kirchensteuer": "1743", "bank": "1200"}


def _perioden(jahr: int) -> list[str]:
    return [f"{jahr}-{m:02d}" for m in range(7, 13)] + [f"{jahr + 1}-{m:02d}" for m in range(1, 7)]


def _anlegen(kennung: str, mitglieder: bool = True) -> None:
    from app.finance.satzungsprofil import referenzprofil_daten
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services import genossenschaft_nebenbuch_service as nb
    from app.services import genossenschaft_satzung_service as satzung

    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kat in KONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :n, :a, :k, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "n": name, "a": art, "k": kat})
        for jahr in (*JAHRE, JAHRE[-1] + 1):
            db.execute(text(
                "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
                "datum_ende, status) VALUES (:id, :t, :j, 'GJ', :von, :bis, 'offen')"),
                {"id": uuid.uuid4().hex, "t": kennung, "j": jahr, "von": date(jahr, 7, 1), "bis": date(jahr + 1, 6, 30)})
        if mitglieder:
            for name, debitor, kreditor in (("A", "10001", "70001"), ("B", "10002", "70002")):
                partner = f"{kennung}-bp-{name}"
                db.execute(text(
                    "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, "
                    "is_customer, debtor_account, creditor_account) VALUES (:p, :t, :p, :n, true, :d, :k)"),
                    {"p": partner, "t": kennung, "n": name, "d": debitor, "k": kreditor})
                mitglied = f"{kennung}-{name}"
                db.execute(text(
                    "INSERT INTO domain_shared.genossenschaft_mitglieder (id, tenant_id, mitglieds_nr, name, adresse, "
                    "eintrittsdatum, anteilswert_eur, status, iban, bank_name, business_partner_id) "
                    "VALUES (:id, :t, :id, :n, 'Hof', '2020-01-01', 1000, 'AKTIV', 'DE00', 'Bank', :bp)"),
                    {"id": mitglied, "t": kennung, "n": name, "bp": partner})
                db.execute(text(
                    "INSERT INTO domain_shared.genossenschaft_anteilsbewegungen (id, tenant_id, mitglieds_id, "
                    "bewegungstyp, anzahl_anteile, wert_eur, datum) VALUES (:id, :t, :m, 'ZEICHNUNG', 10, 10000, "
                    "'2020-01-01')"), {"id": uuid.uuid4().hex, "t": kennung, "m": mitglied})
                nb.schreibe_bewegung(db, kennung, mitglied, art="EINZAHLUNG", betrag=D("10000"),
                                     datum=date(2020, 1, 1), quelle_id=uuid.uuid4().hex)
        db.commit()
        satzung.lege_profil_an(db, kennung, referenzprofil_daten(), gueltig_ab=date(JAHRE[0], 7, 1),
                               quelle="Satzung §§ 37-44", akteur="vorstand")
        for rolle, nummer in ROLLEN.items():
            satzung.setze_kontenrolle(db, kennung, rolle, nummer, akteur="vorstand")


def _entfernen(kennung: str) -> None:
    with SessionLocal() as db:
        for sql in ("DELETE FROM domain_shared.geno_mitgliederabrechnungen WHERE tenant_id = :t",
                    "DELETE FROM domain_shared.geno_ergebnisverwendungen WHERE tenant_id = :t",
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


@pytest.fixture
def mandanten():
    eigen, fremd = f"gmj-{uuid.uuid4().hex[:6]}", f"gmj-{uuid.uuid4().hex[:6]}"
    _anlegen(eigen)
    _anlegen(fremd, mitglieder=False)
    try:
        yield eigen, fremd
    finally:
        _entfernen(eigen)
        _entfernen(fremd)


def _buche(mandant: str, tag: date, zeilen: list[tuple[str, str, str | None]]) -> str:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        eintrag = dienst.create(f"GMJ-{uuid.uuid4().hex[:8]}", "Beleg", datetime.combine(tag, datetime.min.time()), [
            {"account_id": dienst.account_id_for_number(nr), "debit_amount": str(max(D(b), NULL)),
             "credit_amount": str(max(-D(b), NULL)), **({"partner_konto": pk} if pk else {})}
            for nr, b, pk in zeilen], reference=f"B-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)
        return str(eintrag.id)


def _schliesse_jahr(mandant: str, jahr: int) -> None:
    from app.services.finance_closing_service import FinanceClosingService
    from app.services.finance_saldenvortrag_service import trage_salden_vor

    with SessionLocal() as db:
        for periode in _perioden(jahr):
            FinanceClosingService(db, mandant).run(periode, actor="abschluss")
        trage_salden_vor(db, mandant, jahr, actor="abschluss")


def _bis_zur_aufstellung(mandant: str, jahr: int, **berechnung) -> dict:
    from app.services import genossenschaft_ergebnisverwendung_service as ev

    with SessionLocal() as db:
        ev.lege_an(db, mandant, jahr, akteur="buchhaltung")
        lauf = ev.berechne(db, mandant, jahr, akteur="buchhaltung", **berechnung)
        ev.pruefe(db, mandant, jahr, akteur="pruefung")
        return lauf


def _vor_den_beschluss(mandant: str, jahr: int) -> None:
    from app.services import genossenschaft_ergebnisverwendung_service as ev

    with SessionLocal() as db:
        ev.pruefe_durch_aufsichtsrat(db, mandant, jahr, akteur="aufsichtsrat")
        ev.schlage_vor(db, mandant, jahr, akteur="vorstand")
        ev.stelle_fest(db, mandant, jahr, akteur="versammlung", versammlung_datum=date(jahr + 1, 12, 10))


def _ruecklagen(mandant: str, jahr: int) -> dict[str, dict]:
    from app.services.genossenschaft_spiegel_service import ruecklagenspiegel

    with SessionLocal() as db:
        zeilen = ruecklagenspiegel(db, mandant, jahr)
    assert all(z.stimmt for z in zeilen)
    return {z.rolle: {**{k: v for k, v in z.werte.items() if v != NULL}, "ende": z.ende} for z in zeilen}


def _bilanz_und_guv(mandant: str, jahr: int) -> tuple[D, bool]:
    from app.finance.jahresabschluss import bilanz, guv

    with SessionLocal() as db:
        return guv(db, mandant, f"{jahr}-07", f"{jahr + 1}-06").ergebnis, bilanz(db, mandant, f"{jahr + 1}-06").ausgeglichen


def _abrechnung(mandant: str, jahr: int) -> dict[tuple[str, str], tuple]:
    from app.services import genossenschaft_ergebnisverwendung_service as ev
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung

    with SessionLocal() as db:
        lauf = ev.lies(db, mandant, jahr)
        return {(z["mitglieds_id"].rsplit("-", 1)[-1], z["art"]): tuple(
            D(str(z[k])) for k in ("brutto", "kapitalertragsteuer", "solidaritaetszuschlag", "zuschreibung",
                                   "auszahlung"))
            for z in abrechnung.abrechnungen(db, mandant, lauf["id"])}


def _datev_haben(mandant: str, jahr: int) -> tuple[dict[str, D], list[list[str]], dict]:
    from app.services.finance_datev_service import FinanceDatevService

    perioden = _perioden(jahr)
    with SessionLocal() as db:
        export = FinanceDatevService(db, mandant).export_journal(perioden[0], perioden[-1])
    zeilen = list(csv.reader(io.StringIO(export["csv"]), delimiter=";"))[1:]
    haben: dict[str, D] = {}
    for umsatz, sh, konto, gegenkonto, *_ in zeilen:
        betrag = D(umsatz.replace(",", "."))
        assert sh == "S"
        haben[konto] = haben.get(konto, NULL) - betrag
        haben[gegenkonto] = haben.get(gegenkonto, NULL) + betrag
    return haben, zeilen, export


def test_drei_geschaeftsjahre_gewinn_verlust_erholung(mandanten):
    from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
    from app.finance.jahresabschluss import kontensalden
    from app.services import genossenschaft_ergebnisverwendung_service as ev
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung
    from app.services import genossenschaft_nebenbuch_service as nb
    from app.services.genossenschaft_spiegel_service import mitgliederkapitalspiegel

    m, fremd = mandanten
    a, b = f"{m}-A", f"{m}-B"
    with SessionLocal() as db:
        abrechnung.setze_steuerprofil(db, m, b, gueltig_ab=date(2020, 1, 1), akteur="t",
                                      nv_bescheinigung_bis=date(2030, 12, 31), kirchensteuermerkmal_abgefragt=True)

    # --- 2025/26: Gewinn mit Rückvergütung und Dividende -------------------------------------------------------
    _buche(m, date(2025, 7, 1), [("1200", "60000", None), ("0890", "-20000", None), ("0846", "-10000", None),
                                 ("0851", "-30000", None)])
    _buche(m, date(2025, 9, 1), [("1400", "11900", "10001"), ("8400", "-10000", None), ("1776", "-1900", None)])
    _buche(m, date(2025, 9, 1), [("1400", "5950", "10002"), ("8400", "-5000", None), ("1776", "-950", None)])
    _buche(m, date(2025, 12, 1), [("1200", "100000", None), ("8200", "-100000", None)])
    lauf = _bis_zur_aufstellung(m, 2025, rueckverguetung="300", dividendensatz="0.04")
    v = lauf["vorschlag"]
    assert (D(v["jahresergebnis"]), D(v["gesetzliche"]), D(v["andere"]), D(v["dividende"]),
            D(v["gewinnvortrag_neu"])) == (D("114700.00"), D("57350.00"), D("28690.00"), D("800.00"), D("27860.00"))
    with SessionLocal() as db:
        ev.beschliesse_rueckverguetung(db, m, 2025, akteur="vorstand", beschluss_datum=date(2026, 6, 20),
                                       sparten=[{"name": "Bezug", "art": "BEZUG", "konten": ["8400"], "satz": "0.02"}])
        ev.buche_rueckverguetung(db, m, 2025, akteur="vorstand")
        ev.stelle_auf(db, m, 2025, akteur="vorstand")
    _schliesse_jahr(m, 2025)
    # Periodensperre: Nach dem Abschluss nimmt das Jahr keine Buchung mehr an - auch keinen zweiten Saldenvortrag.
    with pytest.raises(ValidationFailedError, match="gesperrt"):
        _buche(m, date(2026, 3, 1), [("1200", "1", None), ("8200", "-1", None)])
    assert _bilanz_und_guv(m, 2025) == (D("114700.00"), True)
    _vor_den_beschluss(m, 2025)
    with SessionLocal() as db:
        ev.beschliesse(db, m, 2025, akteur="versammlung", beschluss_datum=date(2026, 12, 10), dividendensatz="0.04")
        ev.buche_verwendung(db, m, 2025, akteur="vorstand")
        ev.rechne_mitglieder_ab(db, m, 2025, akteur="vorstand")
        ev.zahle_aus(db, m, 2025, akteur="vorstand", auszahlungsdatum=date(2026, 12, 15))
        # Wiederanlauf: Ein zweiter Auszahlungslauf wird abgewiesen, gebucht ist genau einmal.
        with pytest.raises(ConflictError, match="steht auf AUSGEZAHLT"):
            ev.zahle_aus(db, m, 2025, akteur="vorstand", auszahlungsdatum=date(2026, 12, 15))
        ev.archiviere(db, m, 2025, akteur="vorstand")
        auszahlungen = db.execute(text("SELECT COUNT(*) FROM domain_erp.journal_entries WHERE tenant_id = :t AND "
                                       "reference = 'EV-2025-AUSZAHLUNG'"), {"t": m}).scalar()
        salden = {k.nummer: k.saldo for k in kontensalden(db, m, "2026-07", "2026-12")}
    assert auszahlungen == 1
    abgerechnet = _abrechnung(m, 2025)
    assert abgerechnet[("A", "DIVIDENDE")] == (D("400.00"), D("100.00"), D("5.50"), NULL, D("294.50"))
    assert abgerechnet[("B", "DIVIDENDE")] == (D("400.00"), NULL, NULL, NULL, D("400.00"))
    assert abgerechnet[("A", "RUECKVERGUETUNG")] == (D("238.00"), NULL, NULL, NULL, D("238.00"))
    assert abgerechnet[("B", "RUECKVERGUETUNG")] == (D("119.00"), NULL, NULL, NULL, D("119.00"))
    # Die Kapitalertragsteuer ist einbehalten und noch abzufuehren (Anmeldung: Schnitt 13).
    assert (salden["1741"], salden["1742"]) == (D("-100.00"), D("-5.50"))
    assert salden.get("1745", NULL) == NULL and salden.get("1747", NULL) == NULL
    assert _ruecklagen(m, 2025)["gesetzliche_ruecklage"] == {"sonstige": D("10000.00"),
                                                            "vorwegzuweisung": D("57350.00"), "ende": D("67350.00")}
    assert _ruecklagen(m, 2025)["andere_ergebnisruecklagen"] == {"sonstige": D("30000.00"),
                                                                "vorwegzuweisung": D("28690.00"),
                                                                "ende": D("58690.00")}

    # --- 2026/27: Verlust, gedeckt aus Ruecklagen und Geschaeftsguthaben ---------------------------------------
    _buche(m, date(2027, 3, 1), [("4120", "150000", None), ("1200", "-150000", None)])
    lauf = _bis_zur_aufstellung(m, 2026)
    assert D(lauf["vorschlag"]["bilanzverlust"]) == D("122140.00")  # 150.000 abzueglich Gewinnvortrag 27.860
    with SessionLocal() as db:
        ev.stelle_auf(db, m, 2026, akteur="vorstand")
    _schliesse_jahr(m, 2026)
    assert _bilanz_und_guv(m, 2026) == (D("-150000.00"), True)
    _vor_den_beschluss(m, 2026)
    with SessionLocal() as db:
        ev.beschliesse_verlustdeckung(db, m, 2026, akteur="versammlung", beschluss_datum=date(2027, 12, 10),
                                      deckung={"andere_ruecklagen": "58690", "gesetzliche_ruecklage": "60000",
                                               "geschaeftsguthaben": "3450"})
        ev.buche_verwendung(db, m, 2026, akteur="vorstand")
        ev.archiviere(db, m, 2026, akteur="vorstand")
        nach_verlust = {k.mitglieds_id: k for k in nb.konten(db, m, date(2027, 12, 31))}
    assert (nach_verlust[a].guthaben, nach_verlust[a].verlustminderung) == (D("8275.00"), D("1725.00"))
    assert (nach_verlust[b].guthaben, nach_verlust[b].verlustminderung) == (D("8275.00"), D("1725.00"))
    assert _ruecklagen(m, 2026)["gewinnvortrag"] == {"verwendung_vorjahr": D("27860.00"), "ende": D("27860.00")}

    # --- 2027/28: Erholung, Dividende fuellt die Guthaben wieder auf -------------------------------------------
    _buche(m, date(2028, 2, 1), [("1200", "50000", None), ("8200", "-50000", None)])
    lauf = _bis_zur_aufstellung(m, 2027, dividendensatz="0.04")
    v = lauf["vorschlag"]
    assert (D(v["basis"]), D(v["gesetzliche"]), D(v["andere"]), D(v["dividende"]), D(v["gewinnvortrag_neu"])) == (
        D("50000.00"), D("25000.00"), D("12500.00"), D("800.00"), D("11700.00"))
    with SessionLocal() as db:
        ev.stelle_auf(db, m, 2027, akteur="vorstand")
    _schliesse_jahr(m, 2027)
    assert _bilanz_und_guv(m, 2027) == (D("50000.00"), True)
    _vor_den_beschluss(m, 2027)
    with SessionLocal() as db:
        ev.beschliesse(db, m, 2027, akteur="versammlung", beschluss_datum=date(2028, 12, 10), dividendensatz="0.04")

    # Parallel: Zwei Sachbearbeiter buchen die Verwendung zugleich - einer bucht, der andere wird abgewiesen.
    start, ergebnisse = threading.Barrier(2), []

    def buchen() -> None:
        with SessionLocal() as db:
            start.wait()
            try:
                ev.buche_verwendung(db, m, 2027, akteur="vorstand")
                ergebnisse.append("gebucht")
            except ConflictError as exc:
                ergebnisse.append(str(exc))

    faeden = [threading.Thread(target=buchen) for _ in range(2)]
    for faden in faeden:
        faden.start()
    for faden in faeden:
        faden.join(timeout=60)
    assert len(ergebnisse) == 2 and ergebnisse.count("gebucht") == 1, ergebnisse
    abgewiesen = next(e for e in ergebnisse if e != "gebucht")
    assert "steht auf GEBUCHT" in abgewiesen or "besteht bereits" in abgewiesen, ergebnisse
    with SessionLocal() as db:
        assert db.execute(text("SELECT COUNT(*) FROM domain_erp.journal_entries WHERE tenant_id = :t AND reference = "
                               "'EV-2027-BESCHLUSS'"), {"t": m}).scalar() == 1
        ev.rechne_mitglieder_ab(db, m, 2027, akteur="vorstand")
        ev.zahle_aus(db, m, 2027, akteur="vorstand", auszahlungsdatum=date(2028, 12, 15))
        nach_erholung = {k.mitglieds_id: k for k in nb.konten(db, m, date(2028, 12, 31))}
    abgerechnet = _abrechnung(m, 2027)
    assert abgerechnet[("A", "DIVIDENDE")] == (D("400.00"), D("100.00"), D("5.50"), D("294.50"), NULL)
    assert abgerechnet[("B", "DIVIDENDE")] == (D("400.00"), NULL, NULL, D("400.00"), NULL)
    assert (nach_erholung[a].guthaben, nach_erholung[a].verlustminderung) == (D("8569.50"), D("1430.50"))
    assert (nach_erholung[b].guthaben, nach_erholung[b].verlustminderung) == (D("8675.00"), D("1325.00"))

    # --- Spiegel ueber die drei Jahre --------------------------------------------------------------------------
    spiegel = _ruecklagen(m, 2027)
    assert spiegel["gesetzliche_ruecklage"] == {"anfang": D("67350.00"), "verlustdeckung": D("-60000.00"),
                                                "vorwegzuweisung": D("25000.00"), "ende": D("32350.00")}
    assert spiegel["andere_ergebnisruecklagen"] == {"anfang": D("58690.00"), "verlustdeckung": D("-58690.00"),
                                                    "vorwegzuweisung": D("12500.00"), "ende": D("12500.00")}
    assert spiegel["gewinnvortrag"] == {"anfang": D("27860.00"), "verlustdeckung": D("-27860.00"), "ende": NULL}
    with SessionLocal() as db:
        kapital = {jahr: mitgliederkapitalspiegel(db, m, jahr) for jahr in (*JAHRE, 2028)}
    assert all(s.abgestimmt for s in kapital.values()), {j: (s.guthaben_ende, s.hauptbuch_ende)
                                                          for j, s in kapital.items()}
    assert (kapital[2025].mitglieder_anfang, kapital[2025].mitglieder_ende, kapital[2025].anteile_ende) == (2, 2, 20)
    assert (kapital[2025].guthaben_anfang, kapital[2025].bewegungen, kapital[2025].guthaben_ende) == (
        D("20000.00"), {}, D("20000.00"))
    assert kapital[2027].bewegungen == {"VERLUSTABSCHREIBUNG": D("-3450.00")}
    assert kapital[2027].guthaben_ende == D("16550.00")
    assert kapital[2028].bewegungen == {"DIVIDENDE_ZUSCHREIBUNG": D("694.50")}
    assert kapital[2028].guthaben_ende == D("17244.50")

    # --- DATEV: jeder Satz mit Konto und Gegenkonto, je Konto dieselbe Bewegung wie im Hauptbuch -----------------
    haben, zeilen, export = _datev_haben(m, 2027)
    assert zeilen and all(z[2].isdigit() and z[3].isdigit() and z[2] != z[3] for z in zeilen)
    assert export["summe_debit"] == float(sum(D(z[0].replace(",", ".")) for z in zeilen))
    with SessionLocal() as db:
        hauptbuch = {k.nummer: -k.saldo for k in kontensalden(db, m, "2027-07", "2028-06")}
    for konto in ("0846", "0851", "0890", "0861", "1200", "8200"):
        assert haben.get(konto, NULL) == hauptbuch.get(konto, NULL), konto
    assert haben["0846"] == D("32350.00")

    # --- Mandantentrennung: Der fremde Mandant sieht nichts davon ------------------------------------------------
    with SessionLocal() as db:
        with pytest.raises(EntityNotFoundError):
            ev.lies(db, fremd, 2025)
        assert nb.konten(db, fremd, date(2028, 12, 31)) == []
        from app.services.finance_datev_service import FinanceDatevService
        from app.services.genossenschaft_spiegel_service import ruecklagenspiegel

        assert FinanceDatevService(db, fremd).export_journal("2025-07", "2029-06")["zeilen"] == 0
        assert all(z.ende == NULL for z in ruecklagenspiegel(db, fremd, 2027))


@pytest.mark.unit
def test_spiegelspalte_folgt_quelle_und_belegreferenz():
    from app.services.genossenschaft_spiegel_service import spalte

    assert spalte("saldenvortrag", "SV-2025") == "anfang"
    assert spalte("geno_ergebnisverwendung", "EV-2025-VORWEG") == "vorwegzuweisung"
    assert spalte("geno_ergebnisverwendung", "EV-2024-BESCHLUSS") == "verwendung_vorjahr"
    assert spalte("geno_ergebnisverwendung", "EV-2026-VERLUST") == "verlustdeckung"
    assert spalte("geno_ergebnisverwendung", "EV-2025-AUSZAHLUNG") == "sonstige"
    assert spalte("manual", "EV-2025-VORWEG") == "sonstige"  # nur der Lauf selbst zaehlt als Verwendung
    assert spalte(None, None) == "sonstige"
