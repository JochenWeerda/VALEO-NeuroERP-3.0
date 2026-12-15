"""Fibu-Integrationstest (06.12.2026): eine durchgehende Kette ueber die echten Buchungs- und Berichtswege.

Branchenvorlage -> Uebernahme -> Freigabe -> Steuerzuordnung -> Buchungen ueber den zentralen Buchungsdienst ->
Bilanzausweis und Jahresabschluss (deckungsgleich, ausgeglichen) -> BWA mit SuSa-Abstimmung -> UStVA mit
Steuerjournal -> Periodensperre. Nur synthetische Konten und Betraege, alles in einer zurueckgerollten Transaktion.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

D = Decimal

#: Neutrale Testvorlage (kein betrieblicher Kontenplan): Aktiva 1xxxx, Passiva 2xxxx, GuV 3xxxx.
VORLAGE = (
    "Sachkonto;Bilanz-Aktiva;Bilanz-Passiva;Bezeichnung Sachkonto\n"
    "1000;12301;;Testkasse\n"
    "1200;12302;23201;Testbank\n"
    "1400;12205;23430;Testforderungen\n"
    "1576;12202;23410;Testvorsteuer\n"
    "1600;;23101;Testverbindlichkeiten\n"
    "1776;;23410;Testumsatzsteuer\n"
    "0800;;21101;Testkapital\n"
    "8400;31101;;Testerloese\n"
    "3400;35102;;Testwareneingang\n"
    "4120;36101;;Testgehaelter\n"
)


@pytest.fixture()
def kette():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            for tabelle in ("kontenrahmen_vorlagen", "berichtsschemata", "steuerzuordnungen"):
                if not conn.execute(text(f"SELECT to_regclass('domain_erp.{tabelle}')")).scalar():
                    pytest.skip(f"Pruefstand ohne domain_erp.{tabelle}")
            t = f"fi-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) VALUES "
                              "(:t, :t, true, '{\"testmandant\": true}'::jsonb)"), {"t": t})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), t
        finally:
            tx.rollback()


def _einrichten(db, t):
    from sqlalchemy import text

    from app.finance import kontenplan_vorlage as kv

    zeilen = kv.zeilen_lesen(kv.tabellenzeilen("vorlage.csv", VORLAGE.encode()))
    vorlage = kv.importieren(db, zeilen, schluessel=f"test-{t}", name="Testvorlage", kontenrahmen="SKR03",
                             quelle="vorlage.csv", summe=kv.pruefsumme((VORLAGE + t).encode()))
    uebernahme = kv.uebernehmen(db, t, vorlage["vorlage_id"], [z.konto for z in zeilen], date(2026, 1, 1), "test")
    assert len(uebernahme["konten_angelegt"]) == 10 and uebernahme["uebersprungen"] == []
    # Forderungen als Sammelkonto brutto je Personenkonto, dann fachlich freigeben.
    db.execute(text("UPDATE domain_erp.konto_berichtszuordnungen SET ausweis = 'personenkonten' "
                    "WHERE tenant_id = :t AND konto = '1400'"), {"t": t})
    assert kv.freigeben(db, t, [z["id"] for z in kv.zuordnungen(db, t, "entwurf")], "test", "Integrationstest") == 10
    for kat, richtung, felder in (("DE_DOMESTIC_STANDARD", "verkauf",
                                   {"erloes_konto": "8400", "steuer_konto": "1776", "kz_bemessung": "81"}),
                                  ("DE_DOMESTIC_STANDARD", "einkauf",
                                   {"aufwand_konto": "3400", "vorsteuer_konto": "1576", "kz_vorsteuer": "66"})):
        spalten = ["tenant_id", "kontenrahmen", "kategorie", "richtung", "gueltig_von", "quelle", "freigabe", *felder]
        db.execute(text(f"INSERT INTO domain_erp.steuerzuordnungen ({', '.join(spalten)}) VALUES "
                        f"({', '.join(':' + s for s in spalten)})"),
                   {"tenant_id": t, "kontenrahmen": "SKR03", "kategorie": kat, "richtung": richtung,
                    "gueltig_von": date(2026, 1, 1), "quelle": "test", "freigabe": "freigegeben", **felder})


def _buche(db, t, nummer, tag, zeilen):
    from app.services.finance_transaction_service import FinanceTransactionService

    fin = FinanceTransactionService(db, t, commit_on_success=False)
    linien = [{"account_id": fin.account_id_for_number(konto), "debit_amount": float(soll),
               "credit_amount": float(haben), "description": nummer, **({"partner_konto": pk} if pk else {})}
              for konto, soll, haben, pk in zeilen]
    eintrag = fin.create(entry_number=nummer, description=nummer, entry_date=tag, lines=linien, reference=nummer,
                         source="integrationstest", document_type="TEST", period=tag.strftime("%Y-%m"))
    fin.post(str(eintrag.id), "test")


def _buchungen(db, t):
    _buche(db, t, "IT-EB", date(2026, 1, 2), [("1000", 5000, 0, None), ("1200", 10000, 0, None),
                                              ("0800", 0, 15000, None)])
    _buche(db, t, "IT-AR1", date(2026, 2, 10), [("1400", 1190, 0, "D1"), ("8400", 0, 1000, None),
                                                ("1776", 0, 190, None)])
    _buche(db, t, "IT-ER1", date(2026, 2, 12), [("3400", 600, 0, None), ("1576", 114, 0, None),
                                                ("1600", 0, 714, None)])
    _buche(db, t, "IT-UEB", date(2026, 3, 5), [("1200", 100, 0, None), ("1400", 0, 100, "D2")])
    _buche(db, t, "IT-GEH", date(2026, 3, 28), [("4120", 300, 0, None), ("1200", 0, 300, None)])


def test_fibu_kette_von_der_vorlage_bis_zu_ustva_und_periodensperre(kette):
    from app.finance import berichtsengine as be
    from app.finance.bilanzausweis import AKTIVA, PASSIVA, bilanzausweis
    from app.finance.jahresabschluss import bilanz, kontensalden
    from app.finance.steuerfindung import voranmeldung

    db, t = kette
    _einrichten(db, t)
    _buchungen(db, t)

    # Summen- und Saldenliste: Soll = Haben ueber alle Konten.
    susa = kontensalden(db, t, "2026-01", "2026-03")
    assert sum((k.soll for k in susa), D(0)) == sum((k.haben for k in susa), D(0)) == D("17304.00")

    # Bilanzausweis nach Berichtszuordnung = Jahresabschluss nach Kontoart, beide ausgeglichen.
    ausweis = bilanzausweis(db, t, "2026-03")
    pos = {(p.seite, p.code): p.betrag for p in ausweis.positionen.values()}
    assert pos[(AKTIVA, "12205")] == D("1190.00") and pos[(PASSIVA, "23430")] == D("100.00")  # brutto je Debitor
    assert pos[(AKTIVA, "12302")] == D("9800.00") and pos[(AKTIVA, "12202")] == D("114.00")
    assert ausweis.abschlussfaehig and ausweis.summe_aktiva == ausweis.summe_passiva == D("16104.00")
    klassisch = bilanz(db, t, "2026-03")
    assert klassisch.ausgeglichen and ausweis.jahresergebnis == klassisch.jahresergebnis == D("100.00")
    # Ohne Bruttoausweis wuerde 1400 netto 1090 zeigen - die Bilanzsumme waere um 100 kleiner.
    assert ausweis.summe_aktiva - klassisch.summe_aktiva == D("100.00")

    # BWA ueber die Berichts-Engine: Rohertrag, Betriebsergebnis, Abstimmung mit der SuSa.
    schema = be.schema_anlegen(db, t, be.BWA_AGRAR_ENTWURF, date(2026, 1, 1))
    bwa = be.berechne(db, t, schema, "2026-01", "2026-03")
    w = {z["zeile"]: z["wert"] for z in bwa["zeilen"]}
    assert (w["U"], w["WE"], w["RE"], w["PK"], w["BE"]) == ("1000.00", "600.00", "400.00", "300.00", "100.00")
    assert bwa["klaerungen"] == [] and bwa["abstimmung"]["nicht_zugeordnet"] == "0.00"
    assert D(w["BE"]) == ausweis.jahresergebnis  # BWA und Bilanz kennen dasselbe Ergebnis

    # UStVA nach freigegebenen Steuerzuordnungen und das Steuerjournal dahinter.
    va = voranmeldung.berechne(db, t, "2026-Q1")
    kz = {z.kennzahl: z for z in va.zeilen}
    assert (kz["81"].bemessungsgrundlage, kz["81"].steuer, kz["66"].steuer) == (D("1000.00"), D("190.00"),
                                                                                  D("114.00"))
    assert va.zahllast == D("76.00") and va.klaerungen == []
    assert {j.beleg for j in voranmeldung.steuerjournal(db, t, "2026-Q1")} == {"IT-AR1", "IT-ER1"}


def test_gesperrte_periode_nimmt_keine_buchung_an(kette):
    from app.core.exceptions import DomainError
    from app.services.finance_period_service import FinancePeriodService

    db, t = kette
    _einrichten(db, t)
    _buchungen(db, t)
    FinancePeriodService(db, t).close_period("2026-01", bediener="test")
    with pytest.raises(DomainError):
        _buche(db, t, "IT-SPAET", date(2026, 1, 20), [("4120", 10, 0, None), ("1000", 0, 10, None)])
