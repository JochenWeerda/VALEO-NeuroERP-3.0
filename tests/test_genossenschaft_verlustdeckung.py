"""Verlustdeckung einer Agrar-eG gegen die echte Datenbank (M3, ADR-087, Schnitt 7, Satzung § 44).

Geschaeftsjahr 01.07.2025 - 30.06.2026 mit 35.000 EUR Jahresfehlbetrag. Bestand: andere Ergebnisruecklagen 20.000,
gesetzliche Ruecklage 10.000, Geschaeftsguthaben 20.000 (A und B je 10 Anteile, voll eingezahlt). Die
Generalversammlung deckt: andere Ruecklagen 20.000, gesetzliche Ruecklage 10.000, Abschreibung auf die
Geschaeftsguthaben 4.000 (je 2.000 nach Anteilen), Vortrag 1.000.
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
KONTEN = (("1200", "Bank", "asset", "current_assets"), ("4120", "Aufwand", "expense", "operating_expenses"),
          ("0846", "Gesetzliche Rücklage", "equity", "equity"), ("0851", "Andere Rücklagen", "equity", "equity"),
          ("0855", "Ergebnisverwendung", "equity", "equity"), ("0861", "Gewinnvortrag", "equity", "equity"),
          ("0862", "Verlustvortrag", "equity", "equity"), ("0890", "Geschäftsguthaben", "equity", "equity"),
          ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"))
ROLLEN = {"gesetzliche_ruecklage": "0846", "andere_ergebnisruecklagen": "0851", "ergebnisverwendung": "0855",
          "gewinnvortrag_vor_verwendung": "0860", "verlustvortrag_vor_verwendung": "0868", "gewinnvortrag": "0861",
          "verlustvortrag": "0862", "dividende_verbindlichkeit": "1745", "geschaeftsguthaben": "0890"}


@pytest.fixture
def mandant():
    from app.finance.satzungsprofil import referenzprofil_daten
    from app.finance.steuerschluessel import richte_skr03_ein
    from app.services import genossenschaft_nebenbuch_service as nb
    from app.services import genossenschaft_satzung_service as satzung

    kennung = f"gvd-{uuid.uuid4().hex[:6]}"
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
        for name in ("A", "B"):
            mitglied = f"{kennung}-{name}"
            db.execute(text(
                "INSERT INTO domain_shared.genossenschaft_mitglieder (id, tenant_id, mitglieds_nr, name, adresse, "
                "eintrittsdatum, anteilswert_eur, status, iban, bank_name) "
                "VALUES (:id, :t, :id, :n, 'Hof', '2020-01-01', 1000, 'AKTIV', 'DE00', 'Bank')"),
                {"id": mitglied, "t": kennung, "n": name})
            db.execute(text(
                "INSERT INTO domain_shared.genossenschaft_anteilsbewegungen (id, tenant_id, mitglieds_id, bewegungstyp, "
                "anzahl_anteile, wert_eur, datum) VALUES (:id, :t, :m, 'ZEICHNUNG', 10, 10000, '2020-01-01')"),
                {"id": uuid.uuid4().hex, "t": kennung, "m": mitglied})
            nb.schreibe_bewegung(db, kennung, mitglied, art="EINZAHLUNG", betrag=D("10000"), datum=date(2020, 1, 1),
                                 quelle_id=uuid.uuid4().hex)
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
                        "DELETE FROM domain_shared.geno_guthabenbewegungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.genossenschaft_anteilsbewegungen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.genossenschaft_mitglieder WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_kontenrollen WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.geno_satzungsprofile WHERE tenant_id = :t",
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


def _buche(mandant: str, tag: date, zeilen: list[tuple[str, str]]) -> None:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        eintrag = dienst.create(f"GVD-{uuid.uuid4().hex[:8]}", "Beleg", datetime.combine(tag, datetime.min.time()), [
            {"account_id": dienst.account_id_for_number(nr), "debit_amount": str(max(D(b), NULL)),
             "credit_amount": str(max(-D(b), NULL))} for nr, b in zeilen], reference=f"B-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)


def _schliesse(mandant: str, periode: str) -> None:
    from app.services.finance_closing_service import FinanceClosingService

    with SessionLocal() as db:
        FinanceClosingService(db, mandant).run(periode, actor="abschluss")


def test_verlustdeckung_nach_satzung_bis_zum_abgestimmten_nebenbuch(mandant):
    from app.core.exceptions import ConflictError
    from app.finance.jahresabschluss import bilanz, kontensalden
    from app.services import genossenschaft_ergebnisverwendung_service as ev
    from app.services import genossenschaft_nebenbuch_service as nb
    from app.services.finance_saldenvortrag_service import trage_salden_vor

    _buche(mandant, date(JAHR, 7, 1), [("1200", "50000"), ("0851", "-20000"), ("0846", "-10000"), ("0890", "-20000")])
    _buche(mandant, date(JAHR, 11, 1), [("4120", "35000"), ("1200", "-35000")])
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        lauf = ev.berechne(db, mandant, JAHR, akteur="buchhaltung")
        assert D(lauf["vorschlag"]["bilanzverlust"]) == D("35000.00")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
    for periode in PERIODEN:
        _schliesse(mandant, periode)
    with SessionLocal() as db:
        trage_salden_vor(db, mandant, JAHR, actor="abschluss")
        ev.pruefe_durch_aufsichtsrat(db, mandant, JAHR, akteur="aufsichtsrat")
        ev.schlage_vor(db, mandant, JAHR, akteur="vorstand")
        ev.stelle_fest(db, mandant, JAHR, akteur="versammlung", versammlung_datum=date(JAHR + 1, 12, 10))
        tag = date(JAHR + 1, 12, 10)
        with pytest.raises(ConflictError, match="Verlustdeckung beschliessen"):
            ev.beschliesse(db, mandant, JAHR, akteur="versammlung", beschluss_datum=tag, dividendensatz="0.01")
        with pytest.raises(ConflictError, match="genau ergeben"):
            ev.beschliesse_verlustdeckung(db, mandant, JAHR, akteur="versammlung", beschluss_datum=tag,
                                          deckung={"andere_ruecklagen": "20000"})
        with pytest.raises(ConflictError, match="uebersteigt den Bestand"):
            ev.beschliesse_verlustdeckung(db, mandant, JAHR, akteur="versammlung", beschluss_datum=tag,
                                          deckung={"andere_ruecklagen": "25000", "gesetzliche_ruecklage": "10000"})
        with pytest.raises(ConflictError, match="tragen 10000.00 nicht"):
            ev.beschliesse_verlustdeckung(db, mandant, JAHR, akteur="versammlung", beschluss_datum=tag,
                                          deckung={"andere_ruecklagen": "5000", "geschaeftsguthaben": "30000"})
        beschluss = ev.beschliesse_verlustdeckung(
            db, mandant, JAHR, akteur="versammlung", beschluss_datum=tag,
            deckung={"andere_ruecklagen": "20000", "gesetzliche_ruecklage": "10000", "geschaeftsguthaben": "4000",
                     "vortrag": "1000"})
        assert beschluss["beschluss"]["verlustanteile"] == {f"{mandant}-A": "2000.00", f"{mandant}-B": "2000.00"}
        gebucht = ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="steht auf GEBUCHT"):
            ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        salden = {k.nummer: k.saldo for k in kontensalden(db, mandant, f"{JAHR + 1}-07", f"{JAHR + 1}-12")}
        stand = bilanz(db, mandant, f"{JAHR + 1}-12")
        abgleich = nb.stimme_ab(db, mandant, date(JAHR + 1, 12, 31))
        konto_a = next(k for k in nb.konten(db, mandant, date(JAHR + 1, 12, 31)) if k.mitglieds_id == f"{mandant}-A")
        archiviert = ev.archiviere(db, mandant, JAHR, akteur="vorstand")
    assert gebucht["status"] == "GEBUCHT" and gebucht["beschluss_journal_id"]
    assert salden["0868"] == NULL                     # Verlustvortrag vor Verwendung aufgeloest
    assert (salden["0851"], salden["0846"]) == (NULL, NULL)
    assert salden["0890"] == D("-16000.00")           # 20.000 - 4.000 Abschreibung
    assert salden["0862"] == D("1000.00")             # neu vorgetragen
    assert stand.ausgeglichen
    assert abgleich.abgestimmt and abgleich.nebenbuch == D("16000.00")
    assert (konto_a.guthaben, konto_a.offene_einzahlung, konto_a.verlustminderung) == (
        D("8000.00"), NULL, D("2000.00"))
    assert archiviert["status"] == "ARCHIVIERT"
