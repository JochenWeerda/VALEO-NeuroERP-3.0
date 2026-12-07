"""Rohertragsrechnung (Finanz-Wave D5): uebliche Definition, periodisch und laufend - synthetische Daten."""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import ValidationFailedError

D = Decimal


def test_beispiel_aus_dem_auftrag():
    from app.finance.rohertrag import rechne

    r = rechne(D("1000000"), D("850000"), D("200000"), D("250000"))
    assert (r["wareneinsatz"], r["rohertrag"], r["rohertragsquote"], r["inventurdifferenz"]) == (
        D("800000"), D("200000"), D("20.0"), None)
    # Laufende Bestandsfuehrung: der gebuchte Wareneinsatz zaehlt, die Abweichung ist Inventurdifferenz.
    r = rechne(D("1000000"), D("850000"), D("200000"), D("250000"), gebuchter_wareneinsatz=D("790000"))
    assert (r["wareneinsatz"], r["rohertrag"], r["inventurdifferenz"]) == (D("790000"), D("210000"), D("10000"))
    assert rechne(D("0"), D("10"), D("0"), D("0"))["rohertragsquote"] is None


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
            if not conn.execute(text("SELECT to_regclass('domain_erp.berichtsschemata')")).scalar():
                pytest.skip("Pruefstand ohne berichtsschemata")
            t = f"rh-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            konten = {}
            for nr, art in (("1200", "asset"), ("3980", "asset"), ("3400", "expense"), ("3960", "expense"),
                            ("3990", "expense"), ("8400", "revenue"), ("0800", "equity")):
                konten[nr] = str(uuid.uuid4())
                db.execute(text("INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, "
                                "account_type, category, is_active, posting_blocked) VALUES (:id, :t, :nr, :nr, :a, "
                                "'test', true, false)"), {"id": konten[nr], "t": t, "nr": nr, "a": art})
            yield db, t, konten
        finally:
            tx.rollback()


def _buchung(db, t, konten, periode, zeilen, quelle="test"):
    from sqlalchemy import text

    je = str(uuid.uuid4())
    tag = date.fromisoformat(periode + "-15")
    db.execute(text("INSERT INTO domain_erp.journal_entries (id, tenant_id, entry_number, entry_date, posting_date, "
                    "description, status, period, source) VALUES (:id, :t, :nr, :d, :d, 'Test', 'posted', :p, :q)"),
               {"id": je, "t": t, "nr": f"R-{uuid.uuid4().hex[:8]}", "d": tag, "p": periode, "q": quelle})
    for i, (konto, soll, haben) in enumerate(zeilen, 1):
        db.execute(text("INSERT INTO domain_erp.journal_entry_lines (id, journal_entry_id, account_id, line_number, "
                        "tenant_id, debit_amount, credit_amount) VALUES (:id, :je, :k, :n, :t, :s, :h)"),
                   {"id": str(uuid.uuid4()), "je": je, "k": konten[konto], "n": i, "t": t, "s": D(soll), "h": D(haben)})


def _periodisch(db, t, konten):
    _buchung(db, t, konten, "2026-01", [("3980", "2000", "0"), ("1200", "3000", "0"), ("0800", "0", "5000")],
             quelle="saldenvortrag")  # Anfangsbestand Ware 2000
    _buchung(db, t, konten, "2026-02", [("3400", "1000", "0"), ("1200", "0", "1000")])  # Einkauf
    _buchung(db, t, konten, "2026-03", [("1200", "1500", "0"), ("8400", "0", "1500")])  # Verkauf
    _buchung(db, t, konten, "2026-03", [("3980", "500", "0"), ("3960", "0", "500")])  # Inventur: EB 2500


def test_periodisch_mit_anfangs_und_endbestand(sitzung):
    from app.finance import berichtsengine as be
    from app.finance import rohertrag as rh

    db, t, konten = sitzung
    _periodisch(db, t, konten)
    sid = be.schema_anlegen(db, t, rh.ROHERTRAG_ENTWURF, date(2026, 1, 1))
    r = rh.berechne(db, t, sid, "2026-01", "2026-03")
    w = r["werte"]
    assert (w["umsatz"], w["einkauf"], w["anfangsbestand"], w["endbestand"]) == ("1500.00", "1000.00", "2000.00",
                                                                                  "2500.00")
    assert (w["wareneinsatz"], w["rohertrag"], w["rohertragsquote"]) == ("500.00", "1000.00", "66.7")
    assert r["verfahren"] == "periodisch" and r["klaerungen"] == []
    # Bestandsveraenderung 3960 liegt ausserhalb des Einkaufs - sonst zaehlte sie doppelt.
    assert all(k["konto"] != "3960" for k in r["drilldown"]["einkauf"])
    # Ab Februar: Anfangsbestand = alle Buchungen vor Februar (Vortrag), Endbestand gleich.
    feb = rh.berechne(db, t, sid, "2026-02", "2026-03")["werte"]
    assert (feb["anfangsbestand"], feb["endbestand"], feb["wareneinsatz"]) == ("2000.00", "2500.00", "500.00")
    nur_maerz = rh.berechne(db, t, sid, "2026-03", "2026-03")["werte"]
    assert (nur_maerz["einkauf"], nur_maerz["anfangsbestand"], nur_maerz["wareneinsatz"]) == ("0.00", "2000.00",
                                                                                             "-500.00")


def test_laufend_mit_inventurdifferenz_und_klaerungen(sitzung):
    from app.finance import berichtsengine as be
    from app.finance import rohertrag as rh

    db, t, konten = sitzung
    _buchung(db, t, konten, "2026-01", [("3980", "2000", "0"), ("0800", "0", "2000")], quelle="saldenvortrag")
    _buchung(db, t, konten, "2026-02", [("3400", "1000", "0"), ("1200", "0", "1000")])
    _buchung(db, t, konten, "2026-03", [("1200", "1500", "0"), ("8400", "0", "1500")])
    _buchung(db, t, konten, "2026-03", [("3990", "480", "0"), ("3980", "0", "480")])  # gebuchter Wareneinsatz
    profil = {**rh.ROHERTRAG_ENTWURF, "schluessel": "rohertrag_laufend",
              "zeilen": rh.ROHERTRAG_ENTWURF["zeilen"] + [{"zeile": "WE", "bezeichnung": "Wareneinsatz",
                                                            "art": "konten"}],
              "selektoren": [{"zeile": "VK", "von": "8000", "bis": "8799"}, {"zeile": "EK", "von": "3000",
                                                                            "bis": "3959"},
                             {"zeile": "BEST", "von": "3970", "bis": "3989"}, {"zeile": "WE", "von": "3990",
                                                                              "bis": "3999"}]}
    sid = be.schema_anlegen(db, t, profil, date(2026, 1, 1))
    r = rh.berechne(db, t, sid, "2026-01", "2026-03")
    w = r["werte"]
    assert r["verfahren"] == "laufend" and (w["wareneinsatz"], w["rohertrag"]) == ("480.00", "1020.00")
    assert w["endbestand"] == "1520.00" and w["inventurdifferenz"] == "1000.00"  # Einkauf nicht ins Lager gebucht
    assert any("Inventurdifferenz" in k for k in r["klaerungen"])

    periodisch = be.schema_anlegen(db, t, {**rh.ROHERTRAG_ENTWURF, "schluessel": "rohertrag_p"}, date(2026, 1, 1))
    mit_sparte = rh.berechne(db, t, periodisch, "2026-01", "2026-03", sparte="getreide")
    assert any("laufende Bestandsfuehrung" in k for k in mit_sparte["klaerungen"])
    with pytest.raises(ValidationFailedError):
        rh.berechne(db, t, periodisch, "2026-12", "2027-01")  # ueber das Geschaeftsjahr hinaus
    ohne = be.schema_anlegen(db, t, {**rh.ROHERTRAG_ENTWURF, "schluessel": "rohertrag_x",
                                     "zeilen": rh.ROHERTRAG_ENTWURF["zeilen"][:2],
                                     "selektoren": rh.ROHERTRAG_ENTWURF["selektoren"][:2]}, date(2026, 1, 1))
    with pytest.raises(ValidationFailedError, match="BEST"):
        rh.berechne(db, t, ohne, "2026-01", "2026-03")


def test_leseweg_und_vorlage(sitzung):
    from app.api.v1.endpoints import berichtsschemata as ep

    db, t, konten = sitzung
    _periodisch(db, t, konten)
    sid = ep.aus_vorlage("rohertrag-agrar", gueltig_von=date(2026, 1, 1), tenant_id=t, db=db)["id"]
    r = ep.rohertrag(sid, von="2026-01", bis="2026-03", sparte=None, tenant_id=t, db=db)
    assert r["werte"]["rohertrag"] == "1000.00" and r["status"] == "entwurf"
