"""Ergebnisverwendung einer Agrar-eG als Lauf gegen die echte Datenbank - M3-Musterjahr mit Referenzfall (ADR-087).

Geschaeftsjahr 01.07.2025 - 30.06.2026 (Referenzprofil RWG Niedersachsen Mitte). Ergebnis vor Rückvergütung
1.000.000 EUR, Rückvergütung 200.000 EUR, Jahresueberschuss 800.000 EUR, 2.000.000 EUR dividendenberechtigtes
Guthaben, Generalversammlung beschliesst 4 % -> gesetzliche Ruecklage 400.000, andere 210.000, Dividende 80.000,
Gewinnvortrag 110.000. Die Mindestzufuehrungen werden bei der Aufstellung vorweg gebucht und beim Beschluss nicht
noch einmal; Ruecklagen und Dividende mindern die GuV nicht.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal as D

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.finance.jahresabschluss import bilanz, guv, kontensalden
from app.finance.satzungsprofil import referenzprofil_daten
from app.services import genossenschaft_ergebnisverwendung_service as ev
from app.services import genossenschaft_satzung_service as satzung

pytestmark = pytest.mark.integration
JAHR = 2025
NULL = D("0.00")
KONTEN = (
    ("1200", "Bank", "asset", "current_assets"),
    ("0846", "Gesetzliche Rücklage", "equity", "equity"),
    ("0851", "Andere Ergebnisrücklagen", "equity", "equity"),
    ("0855", "Ergebnisverwendung (Vorwegzuweisung)", "equity", "equity"),
    ("0861", "Gewinnvortrag", "equity", "equity"),
    ("0890", "Geschäftsguthaben der Mitglieder", "equity", "equity"),
    ("1745", "Dividendenverbindlichkeit", "liability", "current_liabilities"),
    ("1747", "Verbindlichkeit Rückvergütung", "liability", "current_liabilities"),
    ("8710", "Erlösschmälerung genossenschaftliche Rückvergütung", "revenue", "revenue"),
)
ROLLEN = {"gesetzliche_ruecklage": "0846", "andere_ergebnisruecklagen": "0851", "ergebnisverwendung": "0855",
          "gewinnvortrag_vor_verwendung": "0860", "gewinnvortrag": "0861", "dividende_verbindlichkeit": "1745",
          "rueckverguetung_verbindlichkeit": "1747", "geschaeftsguthaben": "0890"}
PERIODEN = [f"{JAHR}-{m:02d}" for m in range(7, 13)] + [f"{JAHR + 1}-{m:02d}" for m in range(1, 7)]


@pytest.fixture
def mandant():
    from app.finance.steuerschluessel import richte_skr03_ein

    kennung = f"gev-{uuid.uuid4().hex[:6]}"
    with SessionLocal() as db:
        db.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:id, :id, true)"),
                   {"id": kennung})
        richte_skr03_ein(db, kennung)
        for nummer, name, art, kategorie in KONTEN:
            db.execute(text(
                "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
                "category, is_active) VALUES (:id, :t, :nr, :name, :art, :kat, true)"),
                {"id": f"{kennung}-{nummer}", "t": kennung, "nr": nummer, "name": name, "art": art, "kat": kategorie})
        for jahr in (JAHR, JAHR + 1):
            db.execute(text(
                "INSERT INTO domain_shared.fibu_geschaeftsjahre (id, tenant_id, jahr_nr, bezeichnung, datum_beginn, "
                "datum_ende, status) VALUES (:id, :t, :j, :b, :von, :bis, 'offen')"),
                {"id": uuid.uuid4().hex, "t": kennung, "j": jahr, "b": f"{jahr}/{jahr + 1}",
                 "von": date(jahr, 7, 1), "bis": date(jahr + 1, 6, 30)})
        db.commit()
        satzung.lege_profil_an(db, kennung, referenzprofil_daten(), gueltig_ab=date(JAHR, 7, 1),
                               quelle="Satzung §§ 37-44", akteur="vorstand")
        for rolle, nummer in ROLLEN.items():
            satzung.setze_kontenrolle(db, kennung, rolle, nummer, akteur="vorstand")
    try:
        yield kennung
    finally:
        with SessionLocal() as db:
            for sql in ("DELETE FROM domain_shared.geno_ergebnisverwendungen WHERE tenant_id = :t",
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


def _buche(mandant: str, tag: date, text_: str, zeilen: list[tuple[str, D]]) -> str:
    from app.services.finance_transaction_service import FinanceTransactionService

    with SessionLocal() as db:
        dienst = FinanceTransactionService(db, mandant)
        konto = dienst.account_id_for_number
        eintrag = dienst.create(f"GEV-{uuid.uuid4().hex[:8]}", text_, datetime.combine(tag, datetime.min.time()), [
            {"account_id": konto(nr), "debit_amount": str(max(b, NULL)), "credit_amount": str(max(-b, NULL))}
            for nr, b in zeilen], reference=f"BELEG-{uuid.uuid4().hex[:6]}")
        dienst.post(eintrag.id)
        return str(eintrag.id)


def _schliesse(mandant: str, periode: str) -> None:
    from app.services.finance_closing_service import FinanceClosingService

    with SessionLocal() as db:
        FinanceClosingService(db, mandant).run(periode, actor="abschluss")


def _geschaeftsjahr_buchen(mandant: str) -> None:
    _buche(mandant, date(JAHR, 7, 1), "Geschaeftsguthaben", [("1200", D("2000000")), ("0890", D("-2000000"))])
    _buche(mandant, date(JAHR, 7, 1), "Gesetzliche Ruecklage Bestand", [("1200", D("500000")),
                                                                        ("0846", D("-500000"))])
    _buche(mandant, date(JAHR + 1, 3, 15), "Warenverkauf", [("1200", D("1000000")), ("8400", D("-1000000"))])
    for periode in PERIODEN[:-1]:
        _schliesse(mandant, periode)


def _saldo(mandant: str, nummer: str, von: str, bis: str) -> D:
    with SessionLocal() as db:
        return next((k.saldo for k in kontensalden(db, mandant, von, bis) if k.nummer == nummer), NULL)


def test_musterjahr_referenzfall_bis_zur_gebuchten_verwendung(mandant):
    _geschaeftsjahr_buchen(mandant)
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        lauf = ev.berechne(db, mandant, JAHR, akteur="buchhaltung", rueckverguetung="200000", dividendensatz="0.04",
                           dividendenbasis="2000000")
    v = lauf["vorschlag"]
    assert D(v["jahresergebnis"]) == D("800000.00")  # Vorschau nach der vorgesehenen Rückvergütung
    assert (D(v["gesetzliche"]), D(v["andere"]), D(v["dividende"]), D(v["gewinnvortrag_neu"])) == (
        D("400000.00"), D("210000.00"), D("80000.00"), D("110000.00"))
    assert v["beschlussfaehig"] is True

    with SessionLocal() as db:
        with pytest.raises(ConflictError, match="vier Augen"):
            ev.pruefe(db, mandant, JAHR, akteur="buchhaltung")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        with pytest.raises(ConflictError, match="erst zu beschliessen"):
            ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
        ev.beschliesse_rueckverguetung(db, mandant, JAHR, akteur="vorstand", beschluss_datum=date(JAHR + 1, 6, 20))

    zu_wenig = _buche(mandant, date(JAHR + 1, 6, 30), "Rückvergütung (Teil)", [("8710", D("1")), ("1747", D("-1"))])
    with SessionLocal() as db, pytest.raises(ConflictError, match="beschlossen 200000.00"):
        ev.weise_rueckverguetungsbuchung_nach(db, mandant, JAHR, akteur="vorstand", journal_entry_id=zu_wenig)
    _buche(mandant, date(JAHR + 1, 6, 30), "Storno Teil", [("8710", D("-1")), ("1747", D("1"))])
    rv = _buche(mandant, date(JAHR + 1, 6, 30), "Genossenschaftliche Rückvergütung",
                [("8710", D("200000")), ("1747", D("-200000"))])
    with SessionLocal() as db:
        ev.weise_rueckverguetungsbuchung_nach(db, mandant, JAHR, akteur="vorstand", journal_entry_id=rv)
        aufgestellt = ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="steht auf AUFGESTELLT"):
            ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
        schluss = bilanz(db, mandant, f"{JAHR + 1}-06")
        ergebnis = guv(db, mandant, f"{JAHR}-07", f"{JAHR + 1}-06")
    assert aufgestellt["vorweg_journal_id"]
    assert D(aufgestellt["vorschlag"]["jahresergebnis"]) == D("800000.00")
    # Ruecklagenzufuehrung ist Ergebnisverwendung, kein Aufwand: Die GuV zeigt den vollen Jahresueberschuss.
    assert ergebnis.ergebnis == D("800000.00")
    assert schluss.ausgeglichen
    assert _saldo(mandant, "0846", PERIODEN[0], PERIODEN[-1]) == D("-900000.00")
    assert _saldo(mandant, "0851", PERIODEN[0], PERIODEN[-1]) == D("-210000.00")
    assert _saldo(mandant, "0855", PERIODEN[0], PERIODEN[-1]) == D("610000.00")

    _schliesse(mandant, PERIODEN[-1])
    from app.services.finance_saldenvortrag_service import trage_salden_vor

    with SessionLocal() as db:
        trage_salden_vor(db, mandant, JAHR, actor="abschluss")
        ev.pruefe_durch_aufsichtsrat(db, mandant, JAHR, akteur="aufsichtsrat")
        ev.schlage_vor(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="steht auf VORGESCHLAGEN"):
            ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        ev.stelle_fest(db, mandant, JAHR, akteur="versammlungsleitung", versammlung_datum=date(JAHR + 1, 12, 10))
        # Die Generalversammlung kann anders beschliessen - und den Beschluss vor der Buchung noch aendern.
        erst = ev.beschliesse(db, mandant, JAHR, akteur="versammlungsleitung", beschluss_datum=date(JAHR + 1, 12, 10),
                              dividendensatz="0.03", dividendenbasis="2000000")
        assert D(erst["beschluss"]["verwendung"]["dividende"]) == D("60000.00")
        with pytest.raises(ConflictError, match="nicht zulaessig"):
            ev.beschliesse(db, mandant, JAHR, akteur="versammlungsleitung", beschluss_datum=date(JAHR + 1, 12, 10),
                           dividendensatz="0.10", dividendenbasis="2000000")
        ev.beschliesse(db, mandant, JAHR, akteur="versammlungsleitung", beschluss_datum=date(JAHR + 1, 12, 10),
                       dividendensatz="0.04", dividendenbasis="2000000")
        gebucht = ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        with pytest.raises(ConflictError, match="steht auf GEBUCHT"):
            ev.buche_verwendung(db, mandant, JAHR, akteur="vorstand")
        neu = bilanz(db, mandant, f"{JAHR + 1}-12")
        schritte = [s["aktion"] for s in ev.protokoll(db, mandant, JAHR)]
    assert gebucht["status"] == "GEBUCHT" and gebucht["beschluss_journal_id"]
    von, bis = f"{JAHR + 1}-07", f"{JAHR + 1}-12"
    assert _saldo(mandant, "0846", von, bis) == D("-900000.00")   # 500.000 Bestand + 400.000, nicht doppelt
    assert _saldo(mandant, "0851", von, bis) == D("-210000.00")
    assert _saldo(mandant, "1745", von, bis) == D("-80000.00")
    assert _saldo(mandant, "0861", von, bis) == D("-110000.00")
    assert _saldo(mandant, "0860", von, bis) == NULL
    assert _saldo(mandant, "0855", von, bis) == NULL
    assert neu.ausgeglichen and neu.jahresergebnis == NULL
    assert schritte == ["anlegen", "berechnen", "pruefen", "rueckverguetung_beschliessen",
                        "rueckverguetung_nachweisen", "aufstellen", "aufsichtsrat_pruefen", "vorschlagen",
                        "feststellen", "beschliessen", "beschliessen", "buchen"]


def test_gesperrter_letzter_monat_verhindert_die_aufstellung(mandant):
    _geschaeftsjahr_buchen(mandant)
    _schliesse(mandant, PERIODEN[-1])
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        ev.berechne(db, mandant, JAHR, akteur="buchhaltung", dividendensatz="0.04", dividendenbasis="2000000")
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        with pytest.raises(ValidationFailedError, match="gesperrt"):
            ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
    with SessionLocal() as db:
        assert ev.lies(db, mandant, JAHR)["status"] == "GEPRUEFT"
        assert db.execute(text("SELECT COUNT(*) FROM domain_erp.journal_entries WHERE tenant_id = :t AND source = "
                               "'geno_ergebnisverwendung'"), {"t": mandant}).scalar() == 0


def test_verlustjahr_geht_ohne_vorwegzuweisung_in_die_aufstellung(mandant):
    _buche(mandant, date(JAHR, 9, 1), "Erloesminderung", [("8710", D("50000")), ("1200", D("-50000"))])
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        lauf = ev.berechne(db, mandant, JAHR, akteur="buchhaltung")
        assert D(lauf["vorschlag"]["bilanzverlust"]) == D("50000.00")
        # Pruefen und Aufstellen gehen - ohne Vorwegzuweisung; eine Dividende waere nicht pruefbar.
        ev.pruefe(db, mandant, JAHR, akteur="pruefung")
        aufgestellt = ev.stelle_auf(db, mandant, JAHR, akteur="vorstand")
        assert aufgestellt["vorweg_journal_id"] is None
    with SessionLocal() as db:
        db.execute(text("DELETE FROM domain_shared.geno_ergebnisverwendungen WHERE tenant_id = :t"), {"t": mandant})
        db.commit()
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        ev.berechne(db, mandant, JAHR, akteur="buchhaltung", dividendensatz="0.04", dividendenbasis="1000")
        with pytest.raises(ConflictError, match="nicht beschlussfaehig"):
            ev.pruefe(db, mandant, JAHR, akteur="pruefung")


def test_lauf_braucht_satzung_rollen_und_ist_mandantengetrennt(mandant):
    with SessionLocal() as db:
        ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        with pytest.raises(ConflictError, match="bereits"):
            ev.lege_an(db, mandant, JAHR, akteur="buchhaltung")
        with pytest.raises(EntityNotFoundError):
            ev.lies(db, "gev-fremd", JAHR)
        db.execute(text("DELETE FROM domain_shared.geno_kontenrollen WHERE tenant_id = :t AND rolle = "
                        "'ergebnisverwendung'"), {"t": mandant})
        db.commit()
        with pytest.raises(ConflictError, match="keinem Konto zugeordnet"):
            ev.berechne(db, mandant, JAHR, akteur="buchhaltung")


def _client(mandant: str, rolle: str):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import genossenschaft_ergebnisverwendung
    from app.core.database import get_db
    from app.core.exceptions import register_domain_exception_handlers
    from testgrenze import ersetze_mandant, ersetze_nutzer

    app = FastAPI()
    register_domain_exception_handlers(app)
    app.include_router(genossenschaft_ergebnisverwendung.router)

    def sitzung():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = sitzung
    ersetze_mandant(app, mandant)
    ersetze_nutzer(app, rolle)
    return TestClient(app)


def test_rest_wege(mandant):
    _buche(mandant, date(JAHR + 1, 3, 15), "Warenverkauf", [("1200", D("100000")), ("8400", D("-100000"))])
    basis = f"/genossenschaft/ergebnisverwendung/{JAHR}"
    with _client(mandant, "FINANCE_LESEN") as leser:
        verboten = leser.post(basis)
        fehlt = leser.get(basis)
    with _client(mandant, "FINANCE_ADMIN") as client:
        angelegt = client.post(basis)
        unbekannt = client.post(f"{basis}/aktionen/ausschuetten", json={})
        berechnet = client.post(f"{basis}/aktionen/berechnen", json={"dividendensatz": "0.04",
                                                                     "dividendenbasis": "10000"})
        ohne_datum = client.post(f"{basis}/aktionen/feststellen", json={})
        protokoll = client.get(f"{basis}/protokoll")
    assert verboten.status_code == 403 and fehlt.status_code == 404
    assert angelegt.status_code == 201, angelegt.text
    assert angelegt.json()["status"] == "ENTWURF" and angelegt.json()["profil_version"] == 1
    assert unbekannt.status_code == 422
    assert berechnet.status_code == 200, berechnet.text
    assert berechnet.json()["vorschlag"]["gesetzliche"] == "50000.00"
    assert ohne_datum.status_code in (400, 409)
    assert [z["aktion"] for z in protokoll.json()] == ["anlegen", "berechnen"]
    assert protokoll.json()[0]["akteur"]
