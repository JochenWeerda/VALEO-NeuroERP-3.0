"""Musterjahr: zwei Geschaeftsjahre mit Monats- und Jahresabschluss gegen die echte Datenbank (M3-Abnahme, 29.11.2026).

Abnahmekriterium aus ``docs/roadmap/fahrplan-verkaufsprodukt.md`` (M3): "ein Musterjahr mit Monats- und
Jahresabschluss laeuft durch; Summen- und Saldenliste stimmt mit dem Journal ueberein".

Jeder Monat bucht Verkauf, Einkauf, Gehalt und die Zahlungen ueber den kanonischen Buchungsdienst und wird danach mit
dem echten Monatsabschluss gesperrt. Nach jedem Monat gilt: Summen- und Saldenliste ausgeglichen und gleich dem
Journal, Bilanz ausgeglichen, laufendes Ergebnis gleich der GuV seit Jahresbeginn, UStVA-Zahllast gleich Umsatzsteuer
minus Vorsteuer. Der Saldenvortrag traegt das erste Jahr vor; der zweite Vortrag darf den ersten nicht noch einmal
mitzaehlen (bis 29.11.2026 las er alle Jahre).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.finance.jahresabschluss import bilanz, guv, kontensalden

pytestmark = pytest.mark.integration
JAHR = 2024
NULL = Decimal("0.00")
#: Konten, die richte_skr03_ein nicht anlegt: (Nummer, Name, Kontoart, Kategorie)
ZUSATZKONTEN = (
    ("0800", "Gezeichnetes Kapital", "equity", "equity"),
    ("1200", "Bank", "asset", "current_assets"),
    ("1400", "Forderungen aus Lieferungen und Leistungen", "asset", "current_assets"),
    ("4120", "Gehälter", "expense", "operating_expenses"),
)


@pytest.fixture
def mandant():
    from app.finance.steuerschluessel import richte_skr03_ein

    kennung = f"mj-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kategorie in ZUSATZKONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :name, :art, :kat, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "name": name, "art": art, "kat": kategorie})
        db.commit()
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_erp.journal_entry_lines WHERE journal_entry_id IN "
                        "(SELECT id FROM domain_erp.journal_entries WHERE tenant_id = :t)",
                        "DELETE FROM domain_erp.journal_entries WHERE tenant_id = :t",
                        "DELETE FROM public.finance_accounting_periods WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.tax_keys WHERE tenant_id = :t",
                        "DELETE FROM domain_erp.chart_of_accounts WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.fibu_geschaeftsjahre WHERE tenant_id = :t",
                        "DELETE FROM domain_shared.system_properties WHERE tenant_id = :t"):
                db.execute(text(sql), {"t": kennung})
            db.commit()


def _buche(mandant: str, tag: datetime, text_: str, zeilen: list[tuple[str, Decimal, Decimal]]) -> None:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        konto = dienst.account_id_for_number
        eintrag = dienst.create(f"MJ-{uuid.uuid4().hex[:8]}", text_, tag, [
            {"account_id": konto(nr), "debit_amount": str(soll), "credit_amount": str(haben)}
            for nr, soll, haben in zeilen
        ], reference=f"BELEG-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)


def _monat(mandant: str, jahr: int, monat: int) -> tuple[Decimal, Decimal]:
    """Bucht einen Geschaeftsmonat; liefert (Umsatzsteuer, Vorsteuer) des Monats."""
    netto = Decimal("1000.00") + monat * 10
    ust = (netto * Decimal("0.19")).quantize(Decimal("0.01"))
    einkauf = Decimal("500.00") + monat * 5
    vst = (einkauf * Decimal("0.19")).quantize(Decimal("0.01"))
    gehalt = Decimal("300.00")
    tag = datetime(jahr, monat, 15)
    _buche(mandant, tag, "Ausgangsrechnung", [("1400", netto + ust, NULL), ("8400", NULL, netto), ("1776", NULL, ust)])
    _buche(mandant, tag, "Eingangsrechnung", [("3400", einkauf, NULL), ("1576", vst, NULL),
                                              ("1600", NULL, einkauf + vst)])
    _buche(mandant, tag, "Gehalt", [("4120", gehalt, NULL), ("1200", NULL, gehalt)])
    _buche(mandant, datetime(jahr, monat, 25), "Zahlungseingang", [("1200", netto + ust, NULL),
                                                                   ("1400", NULL, netto + ust)])
    _buche(mandant, datetime(jahr, monat, 26), "Zahlung Lieferant", [("1600", einkauf + vst, NULL),
                                                                     ("1200", NULL, einkauf + vst)])
    return ust, vst


def _monatsabschluss(mandant: str, periode: str) -> None:
    from app.services.finance_closing_service import FinanceClosingService

    with SessionLocal() as db:
        FinanceClosingService(db, mandant).run(periode, actor="musterjahr")


def _journal_summen(mandant: str, von: str, bis: str) -> dict[str, tuple[Decimal, Decimal]]:
    """Soll und Haben je Konto direkt aus den Journalzeilen - unabhaengig vom Berichtsmodul gelesen."""
    with SessionLocal() as db:
        zeilen = db.execute(text(
            "SELECT coa.account_number, SUM(jel.debit_amount), SUM(jel.credit_amount) "
            "FROM domain_erp.journal_entries je JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id "
            "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id "
            "WHERE je.tenant_id = :t AND je.status = 'posted' AND je.period BETWEEN :von AND :bis "
            "GROUP BY coa.account_number"), {"t": mandant, "von": von, "bis": bis}).fetchall()
    return {nr: (Decimal(str(s)), Decimal(str(h))) for nr, s, h in zeilen}


def _pruefe_monat(mandant: str, jahr: int, monat: int, ust: Decimal, vst: Decimal) -> None:
    from app.finance.ustva import berechne

    periode = f"{jahr}-{monat:02d}"
    with SessionLocal() as db:
        susa = kontensalden(db, mandant, f"{jahr}-01", periode)
        stand = bilanz(db, mandant, periode)
        ergebnis = guv(db, mandant, f"{jahr}-01", periode)
        voranmeldung = berechne(db, mandant, periode)

    assert sum((k.soll for k in susa), NULL) == sum((k.haben for k in susa), NULL), periode
    assert {k.nummer: (k.soll, k.haben) for k in susa} == _journal_summen(mandant, f"{jahr}-01", periode), periode
    assert stand.ausgeglichen, (periode, stand.summe_aktiva, stand.summe_passiva)
    assert stand.jahresergebnis == ergebnis.ergebnis, periode
    assert voranmeldung.zahllast == ust - vst, periode


def _saldenvortrag(mandant: str, jahr: int):
    from app.services.finance_saldenvortrag_service import trage_salden_vor

    with SessionLocal() as db:
        return trage_salden_vor(db, mandant, jahr, actor=None)


def _eroeffnung(mandant: str, jahr: int) -> dict[str, Decimal]:
    """Soll minus Haben je Konto in der Eroeffnungsbuchung des Jahres ``jahr`` (ohne Saldenvortragskonto 9000)."""
    with SessionLocal() as db:
        zeilen = db.execute(text(
            "SELECT coa.account_number, SUM(jel.debit_amount - jel.credit_amount) "
            "FROM domain_erp.journal_entry_lines jel "
            "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id "
            "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id "
            "WHERE je.tenant_id = :t AND je.source = 'saldenvortrag' AND je.period = :p AND je.status = 'posted' "
            "GROUP BY coa.account_number"), {"t": mandant, "p": f"{jahr}-01"}).fetchall()
    return {nr: Decimal(str(s)) for nr, s in zeilen if Decimal(str(s)) != NULL and nr != "9000"}


def _bestand_zum_jahresende(mandant: str, jahr: int) -> dict[str, Decimal]:
    """Soll minus Haben der Bestandskonten laut Bilanz zum 31.12. - ohne das Saldenvortragskonto 9000."""
    with SessionLocal() as db:
        stand = bilanz(db, mandant, f"{jahr}-12")
    konten = [*stand.aktiva, *stand.fremdkapital, *stand.eigenkapital]
    return {k.nummer: k.saldo for k in konten if k.nummer != "9000"}


def test_zwei_geschaeftsjahre_mit_monats_und_jahresabschluss(mandant):
    _buche(mandant, datetime(JAHR, 1, 2), "Bareinlage", [("1200", Decimal("10000.00"), NULL),
                                                        ("0800", NULL, Decimal("10000.00"))])
    for monat in range(1, 13):
        ust, vst = _monat(mandant, JAHR, monat)
        _pruefe_monat(mandant, JAHR, monat, ust, vst)
        _monatsabschluss(mandant, f"{JAHR}-{monat:02d}")

    with SessionLocal() as db:
        jahr_eins = guv(db, mandant, f"{JAHR}-01", f"{JAHR}-12")
    erstes = _saldenvortrag(mandant, JAHR)
    assert erstes.jahresergebnis == jahr_eins.ergebnis > NULL

    bestand_eins = _bestand_zum_jahresende(mandant, JAHR)
    eroeffnung_eins = _eroeffnung(mandant, JAHR + 1)
    assert eroeffnung_eins == {**bestand_eins, "0860": -jahr_eins.ergebnis}

    # Die Eroeffnungsbilanz des Folgejahres ist die Schlussbilanz, das Ergebnis steht jetzt im Gewinnvortrag.
    with SessionLocal() as db:
        eroeffnet = bilanz(db, mandant, f"{JAHR + 1}-01")
    assert eroeffnet.jahresergebnis == NULL
    assert eroeffnet.ausgeglichen

    for monat in range(1, 13):
        ust, vst = _monat(mandant, JAHR + 1, monat)
        _pruefe_monat(mandant, JAHR + 1, monat, ust, vst)
        _monatsabschluss(mandant, f"{JAHR + 1}-{monat:02d}")

    with SessionLocal() as db:
        jahr_zwei = guv(db, mandant, f"{JAHR + 1}-01", f"{JAHR + 1}-12")
    zweites = _saldenvortrag(mandant, JAHR + 1)
    # Nur das zweite Jahr - nicht zusaetzlich das erste, das schon im Gewinnvortrag steht.
    assert zweites.jahresergebnis == jahr_zwei.ergebnis

    bestand_zwei = _bestand_zum_jahresende(mandant, JAHR + 1)
    eroeffnung_zwei = _eroeffnung(mandant, JAHR + 2)
    assert eroeffnung_zwei["1200"] == bestand_zwei["1200"]
    assert eroeffnung_zwei["0800"] == Decimal("-10000.00")
    assert eroeffnung_zwei["0860"] == -(jahr_eins.ergebnis + jahr_zwei.ergebnis)
    assert eroeffnung_zwei == {**bestand_zwei, "0860": eroeffnung_zwei["0860"]}


def _lege_geschaeftsjahr_an(mandant: str, jahr: int, beginn: str, ende: str) -> None:
    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
            "datum_ende, status) VALUES (:id, :t, :j, :b, CAST(:von AS date), CAST(:bis AS date), 'offen')"),
            {"id": uuid.uuid4().hex, "t": mandant, "j": jahr, "b": f"GJ {jahr}/{jahr + 1}", "von": beginn,
             "bis": ende})
        db.commit()


def test_abweichendes_geschaeftsjahr_juli_bis_juni(mandant):
    """Agrar-eG (Satzung: 01.07.-30.06.): Bilanz, GuV und Vortrag rechnen vom Juli an, nicht vom Januar."""
    from app.core.exceptions import ConflictError
    from app.finance.geschaeftsjahr import geschaeftsjahr_der_periode
    from app.finance.jahresabschluss import jahresbeginn
    from app.finance.ustva import berechne

    _lege_geschaeftsjahr_an(mandant, JAHR, f"{JAHR}-07-01", f"{JAHR + 1}-06-30")
    _lege_geschaeftsjahr_an(mandant, JAHR + 1, f"{JAHR + 1}-07-01", f"{JAHR + 2}-06-30")
    perioden = [f"{JAHR}-{m:02d}" for m in range(7, 13)] + [f"{JAHR + 1}-{m:02d}" for m in range(1, 7)]
    with SessionLocal() as db:
        assert geschaeftsjahr_der_periode(db, mandant, f"{JAHR + 1}-03").perioden == perioden
        assert jahresbeginn(db, mandant, f"{JAHR + 1}-03") == f"{JAHR}-07"
        with pytest.raises(ConflictError, match="kein Geschaeftsjahr angelegt"):
            jahresbeginn(db, mandant, f"{JAHR}-06")

    _buche(mandant, datetime(JAHR, 7, 1), "Bareinlage", [("1200", Decimal("10000.00"), NULL),
                                                        ("0800", NULL, Decimal("10000.00"))])
    for periode in perioden:
        jahr, monat = int(periode[:4]), int(periode[5:])
        ust, vst = _monat(mandant, jahr, monat)
        with SessionLocal() as db:
            stand = bilanz(db, mandant, periode)
            laufend = guv(db, mandant, f"{JAHR}-07", periode)
            assert berechne(db, mandant, periode).zahllast == ust - vst
        assert stand.ausgeglichen, periode
        # Ueber den Jahreswechsel: im Januar zaehlt das Ergebnis seit Juli, nicht seit Januar.
        assert stand.jahresergebnis == laufend.ergebnis, periode
        _monatsabschluss(mandant, periode)

    with SessionLocal() as db:
        jahr_eins = guv(db, mandant, f"{JAHR}-07", f"{JAHR + 1}-06")
    vortrag = _saldenvortrag(mandant, JAHR)
    assert vortrag.jahresergebnis == jahr_eins.ergebnis > NULL
    with SessionLocal() as db:
        periode_sv = db.execute(text("SELECT period, posting_date::date FROM domain_erp.journal_entries "
                                     "WHERE tenant_id = :t AND source = 'saldenvortrag'"), {"t": mandant}).one()
        eroeffnet = bilanz(db, mandant, f"{JAHR + 1}-07")
    assert periode_sv[0] == f"{JAHR + 1}-07" and str(periode_sv[1]) == f"{JAHR + 1}-07-01"
    assert eroeffnet.ausgeglichen and eroeffnet.jahresergebnis == NULL
    gewinnvortrag = next(k for k in eroeffnet.eigenkapital if k.nummer == "0860")
    assert -gewinnvortrag.saldo == jahr_eins.ergebnis


def test_saldenvortrag_wartet_auf_alle_perioden_des_abweichenden_jahres(mandant):
    from app.core.exceptions import ConflictError

    _lege_geschaeftsjahr_an(mandant, JAHR, f"{JAHR}-07-01", f"{JAHR + 1}-06-30")
    _monat(mandant, JAHR, 7)
    _monatsabschluss(mandant, f"{JAHR}-07")
    with pytest.raises(ConflictError, match=f"offen: {JAHR}-08") as fehler:
        _saldenvortrag(mandant, JAHR)
    assert f"{JAHR + 1}-06" in str(fehler.value) and f"{JAHR}-01" not in str(fehler.value)
    with pytest.raises(ConflictError, match="nicht angelegt"):
        _saldenvortrag(mandant, JAHR + 3)


def test_berichtswege_lesen_dasselbe_wie_das_modul(mandant):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import financial_reports
    from app.core.database import get_db
    from app.core.exceptions import register_domain_exception_handlers
    from testgrenze import ersetze_mandant, ersetze_nutzer

    _buche(mandant, datetime(JAHR, 1, 2), "Bareinlage", [("1200", Decimal("10000.00"), NULL),
                                                        ("0800", NULL, Decimal("10000.00"))])
    _monat(mandant, JAHR, 1)
    _monat(mandant, JAHR, 2)
    app = FastAPI()
    register_domain_exception_handlers(app)
    app.include_router(financial_reports.router, prefix="/finance")

    def sitzung():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = sitzung
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, "FINANCE_ADMIN")
    basis = "/finance/financial-reports"
    with TestClient(app) as client:
        bilanz_weg = client.get(f"{basis}/balance-sheet", params={"period": f"{JAHR}-02"})
        guv_monat = client.get(f"{basis}/profit-loss", params={"period": f"{JAHR}-02"})
        guv_jahr = client.get(f"{basis}/profit-loss", params={"period": f"{JAHR}-02", "from_period": f"{JAHR}-01"})
        bwa = client.get(f"{basis}/bwa", params={"period": f"{JAHR}-02"})
        drill = client.get(f"{basis}/drilldown", params={"account_number": "8400", "period": f"{JAHR}-02"})
        vergleich = client.get(f"{basis}/periodenvergleich",
                               params={"periode_aktuell": f"{JAHR}-02", "periode_vergleich": f"{JAHR}-01"})
        verkehrt = client.get(f"{basis}/profit-loss", params={"period": f"{JAHR}-01", "from_period": f"{JAHR}-02"})

    assert bilanz_weg.status_code == 200, bilanz_weg.text
    koerper = bilanz_weg.json()
    assert koerper["is_balanced"] is True
    assert {p["account_number"] for p in koerper["assets"]} == {"1200", "1576"}
    assert Decimal(str(koerper["total_assets"])) == Decimal(str(koerper["total_liabilities"])) + Decimal(
        str(koerper["total_equity"]))
    assert Decimal(str(koerper["current_year_result"])) == Decimal(str(guv_jahr.json()["net_income"]))

    # Erloese stehen in SKR03 auf 8xxx, Aufwand auf 3xxx/4xxx - erkannt an der Kontoart, nicht an der Nummer.
    monat = guv_monat.json()
    assert [p["account_number"] for p in monat["revenue"]] == ["8400"]
    assert {p["account_number"] for p in monat["expenses"]} == {"3400", "4120"}
    assert Decimal(str(monat["total_revenue"])) == Decimal("1020.00")
    assert Decimal(str(monat["net_income"])) == Decimal("1020.00") - Decimal("510.00") - Decimal("300.00")

    zeilen = {z["description"]: z for z in bwa.json()["items"]}
    assert Decimal(str(zeilen["Materialaufwand"]["current_period"])) == Decimal("510.00")
    assert Decimal(str(zeilen["Materialaufwand"]["previous_period"])) == Decimal("505.00")
    assert Decimal(str(zeilen["Umsatzerlöse"]["year_to_date"])) == Decimal("2030.00")

    assert drill.status_code == 200 and len(drill.json()) == 1
    assert Decimal(str(drill.json()[0]["credit"])) == Decimal("1020.00")
    erloes = next(z for z in vergleich.json()["zeilen"] if z["account_number"] == "8400")
    assert (erloes["saldo_aktuell"], erloes["saldo_vergleich"]) == (-1020.0, -1010.0)
    assert verkehrt.status_code == 400


def test_konto_ohne_kontoart_bricht_den_bericht_ab(mandant):
    from app.core.exceptions import ConflictError

    with SessionLocal() as db:
        db.execute(text(
            "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
            "is_active) VALUES (:id, :t, '1590', 'Durchlaufende Posten', 'clearing', true)"),
            {"id": f"{mandant}-1590", "t": mandant})
        db.commit()
    _buche(mandant, datetime(JAHR, 3, 1), "Durchlauf", [("1590", Decimal("50.00"), NULL),
                                                       ("1200", NULL, Decimal("50.00"))])

    with SessionLocal() as db, pytest.raises(ConflictError, match="1590"):
        bilanz(db, mandant, f"{JAHR}-03")


class _KaputteSitzung:
    """Sitzung, deren Lesen scheitert - der Bericht muss 503 sagen, nicht leer antworten."""

    def __init__(self) -> None:
        self.zurueckgerollt = 0

    def execute(self, *_args, **_kwargs):
        from sqlalchemy.exc import OperationalError

        raise OperationalError("SELECT", {}, Exception("Datenbank weg"))

    def rollback(self) -> None:
        self.zurueckgerollt += 1


@pytest.mark.parametrize("weg,params", [
    ("balance-sheet", {"period": "2024-02"}),
    ("profit-loss", {"period": "2024-02"}),
    ("bwa", {"period": "2024-02"}),
    ("drilldown", {"account_number": "8400", "period": "2024-02"}),
    ("periodenvergleich", {"periode_aktuell": "2024-02", "periode_vergleich": "2024-01"}),
])
def test_lesefehler_ist_nicht_verfuegbar_statt_leer(weg, params):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import financial_reports
    from app.core.database import get_db
    from testgrenze import ersetze_mandant, ersetze_nutzer

    sitzung = _KaputteSitzung()
    app = FastAPI()
    app.include_router(financial_reports.router, prefix="/finance")
    app.dependency_overrides[get_db] = lambda: sitzung
    ersetze_mandant(app, "mj-kaputt")
    ersetze_nutzer(app, "FINANCE_ADMIN")
    with TestClient(app) as client:
        antwort = client.get(f"/finance/financial-reports/{weg}", params=params)

    assert antwort.status_code == 503, antwort.text
    assert sitzung.zurueckgerollt >= 1
