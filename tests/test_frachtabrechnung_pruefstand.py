"""LO-10: Sammelabrechnung und Gutschrift an den Spediteur gegen die echte DB (Transaktion, die zurueckrollt).

Drei Touren, eine Gutschrift ueber zwei davon: Nummer vom System, Titel "Gutschrift", Steuer aus dem Satz, Touren mit
Anteil, FiBu-Entwurf Frachtkosten + Vorsteuer an Verbindlichkeit. Eine schon abgerechnete Tour ist 409 - im
Sammelbeleg wie in der Einzelrechnung; eine fremde Tour 404; eine Rechnung ohne Nummer 422.
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.frachtabrechnung import lese_abrechnung, rechne_ab
from testgrenze import pruefstand_erlaubt

pytestmark = pytest.mark.integration
DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
TAG = date(2026, 12, 20)


@pytest.fixture
def spedition():
    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t = f"fra-{uuid.uuid4().hex[:8]}"
    touren = [str(uuid.uuid4()) for _ in range(3)]
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    for nr, tour in enumerate(touren):
        s.execute(sa.text("INSERT INTO domain_logistics.tours (id, tenant_id, date, status) "
                          "VALUES (:id, :t, :d, 'completed')"), {"id": tour, "t": t, "d": date(2026, 12, 10 + nr)})
    for nummer, art in (("4820", "EXPENSE"), ("1600", "LIABILITY"), ("1576", "ASSET")):
        s.execute(sa.text(
            "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
            "is_active, is_summary) VALUES (:id, :t, :n, :n, :a, TRUE, FALSE)"),
            {"id": str(uuid.uuid4()), "t": t, "n": nummer, "a": art})
    s.commit()
    try:
        yield {"db": s, "t": t, "touren": touren}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _zeilen(sp, nummer: str) -> list[tuple]:
    return [(r[0], D(str(r[1])), D(str(r[2]))) for r in sp["db"].execute(sa.text(
        "SELECT a.account_number, l.debit_amount, l.credit_amount FROM domain_erp.journal_entry_lines l "
        "JOIN domain_erp.journal_entries e ON e.id = l.journal_entry_id "
        "JOIN domain_erp.chart_of_accounts a ON a.id = l.account_id "
        "WHERE e.tenant_id = :t AND e.entry_number = :n ORDER BY a.account_number"),
        {"t": sp["t"], "n": f"JE-FRACHT-{nummer}"}).fetchall()]


def test_gutschrift_ueber_zwei_touren(spedition):
    a, b, c = spedition["touren"]
    beleg = rechne_ab(spedition["db"], spedition["t"], belegart="gutschrift", carrier_id="SPED-1",
                      touren=[(a, D("310.40")), (b, D("189.60"))], datum=TAG, steuersatz=D("19"))
    spedition["db"].commit()

    assert beleg["dokumenttitel"] == "Gutschrift" and beleg["invoice_number"].startswith("GS-FR-20261220-")
    assert (beleg["net_amount_eur"], beleg["tax_amount_eur"], beleg["gross_amount_eur"]) == (500.0, 95.0, 595.0)
    assert [t["tour_id"] for t in beleg["touren"]] == [a, b] and beleg["tour_id"] is None
    assert beleg["status"] == "entwurf" and beleg["buchungsfehler"] is None
    assert _zeilen(spedition, beleg["invoice_number"]) == [
        ("1576", D("95.00"), D("0")), ("1600", D("0"), D("595.00")), ("4820", D("500.00"), D("0"))]

    with pytest.raises(HTTPException) as doppelt:
        rechne_ab(spedition["db"], spedition["t"], belegart="rechnung", carrier_id="SPED-1", nummer="R-77",
                  touren=[(b, D("100")), (c, D("50"))], datum=TAG, steuersatz=D("19"))
    assert doppelt.value.status_code == 409

    # Sammelrechnung des Spediteurs ueber die dritte Tour; Einzelrechnung zur Tour danach gesperrt.
    rechnung = rechne_ab(spedition["db"], spedition["t"], belegart="rechnung", carrier_id="SPED-1", nummer="R-78",
                         touren=[(c, D("120"))], datum=TAG, steuersatz=D("7"))
    assert rechnung["dokumenttitel"] == "Rechnung" and rechnung["tax_amount_eur"] == 8.4 and rechnung["tour_id"] == c
    from app.services.frachtabrechnung import tour_in_sammelbeleg

    assert tour_in_sammelbeleg(spedition["db"], spedition["t"], c) == "R-78"
    assert lese_abrechnung(spedition["db"], spedition["t"], beleg["id"])["touren"][0]["tour_datum"] == "2026-12-10"
    with pytest.raises(HTTPException) as fremd:
        lese_abrechnung(spedition["db"], f"fremd-{uuid.uuid4().hex[:6]}", beleg["id"])
    assert fremd.value.status_code == 404


def test_fehlerwege(spedition):
    a = spedition["touren"][0]
    with pytest.raises(HTTPException) as ohne_nummer:
        rechne_ab(spedition["db"], spedition["t"], belegart="rechnung", carrier_id="S", touren=[(a, D("1"))],
                  datum=TAG, steuersatz=D("19"))
    assert ohne_nummer.value.status_code == 422
    with pytest.raises(HTTPException) as nummer_bei_gutschrift:
        rechne_ab(spedition["db"], spedition["t"], belegart="gutschrift", carrier_id="S", nummer="X",
                  touren=[(a, D("1"))], datum=TAG, steuersatz=D("19"))
    assert nummer_bei_gutschrift.value.status_code == 422
    with pytest.raises(HTTPException) as fremde_tour:
        rechne_ab(spedition["db"], spedition["t"], belegart="gutschrift", carrier_id="S",
                  touren=[(str(uuid.uuid4()), D("1"))], datum=TAG, steuersatz=D("19"))
    assert fremde_tour.value.status_code == 404
    with pytest.raises(HTTPException) as doppelte_tour:
        rechne_ab(spedition["db"], spedition["t"], belegart="gutschrift", carrier_id="S",
                  touren=[(a, D("1")), (a, D("2"))], datum=TAG, steuersatz=D("19"))
    assert doppelte_tour.value.status_code == 422
