"""PM-14: Bewertete Produktion gegen die echte DB (Transaktion, die am Ende zurueckrollt).

Rohstoffe zum gleitenden Durchschnitt, Erzeugnis zum Herstellwert je t, Buchungsentwurf Bestand Erzeugnis an Bestand
Rohstoff; fehlt eine Bewertung oder ein Konto, entsteht nichts (kein Nullwert, keine Teilbuchung).
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.services.bestandsbewertung import BuchungNichtMoeglich, gleitender_durchschnitt
from app.services.produktionsbewertung import (
    bewerte_verbrauch, einstandspreis_je_t, entwerfe_produktionsbuchung, herstellwert)
from testgrenze import pruefstand_erlaubt

pytestmark = pytest.mark.integration
DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
TAG = date(2026, 12, 20)


@pytest.fixture
def werk():
    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t = f"pbw-{uuid.uuid4().hex[:8]}"
    gerste, soja, futter, lager = (str(uuid.uuid4()) for _ in range(4))
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    from app.services.funktionale_gruppen import KONTENFINDUNG, anlegen, zuordnen

    for gruppe in ("ROHWARE", "MISCHFUTTER"):
        anlegen(s, t, KONTENFINDUNG, gruppe)
    for artikel, nummer, gruppe in ((gerste, "GERSTE", "ROHWARE"), (soja, "SOJA", "ROHWARE"),
                                    (futter, "MF-RIND", "MISCHFUTTER")):
        s.execute(sa.text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit) "
                          "VALUES (:id, :t, :n, :n, 't')"), {"id": artikel, "t": t, "n": nummer})
        zuordnen(s, t, artikel, KONTENFINDUNG, gruppe)
    s.execute(sa.text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                      "VALUES (:id, :t, 'W1', 'Werk 1')"), {"id": lager, "t": t})
    for nummer in ("3970", "3980", "2800", "3400"):
        s.execute(sa.text(
            "INSERT INTO domain_erp.chart_of_accounts (id, tenant_id, account_number, account_name, account_type, "
            "is_active, is_summary) VALUES (:id, :t, :n, :n, 'ASSET', TRUE, FALSE)"),
            {"id": str(uuid.uuid4()), "t": t, "n": nummer})
    for artikel, menge, preis in ((gerste, 10, 200), (soja, 5, 400)):  # Einstand: Gerste 200, Soja 400 EUR/t
        s.execute(sa.text(
            "INSERT INTO domain_inventory.inventory_stock_movements (id, tenant_id, article_id, warehouse_id, "
            "movement_type, quantity, unit, unit_cost, previous_stock, new_stock, movement_date, ownership_type, "
            "storage_fee_relevant) VALUES (:id, :t, :a, :w, 'einlagerung', :m, 't', :p, 0, 0, :d, 'owned', false)"),
            {"id": str(uuid.uuid4()), "t": t, "a": artikel, "w": lager, "m": menge, "p": preis,
             "d": date(2026, 11, 1)})
    s.commit()
    try:
        yield {"db": s, "t": t, "gerste": gerste, "soja": soja, "futter": futter, "lager": lager}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _konten(w, gruppe: str, bestand: str) -> None:
    w["db"].execute(sa.text(
        "INSERT INTO domain_einkauf.lager_kontenzuordnung (id, tenant_id, artikelgruppe, bestandskonto, "
        "gegenkonto_zugang, gegenkonto_abgang, aktiv) VALUES (:id, :t, :g, :b, '2800', '3400', true)"),
        {"id": str(uuid.uuid4()), "t": w["t"], "g": gruppe, "b": bestand})
    w["db"].commit()


def _snapshot(w) -> list[dict]:  # 2 t Mischfutter: 1,5 t Gerste + 0,5 t Soja
    return bewerte_verbrauch(w["db"], w["t"], [
        {"einzelfutter_id": "ef-gerste", "name": "Gerste", "menge_t": 1.5},
        {"einzelfutter_id": "ef-soja", "name": "Soja", "menge_t": 0.5},
    ], {"ef-gerste": w["gerste"], "ef-soja": w["soja"]}, TAG)


def test_erzeugnis_zum_herstellwert_und_umbuchung_rohstoff_an_erzeugnis(werk):
    _konten(werk, "ROHWARE", "3970")
    _konten(werk, "MISCHFUTTER", "3980")
    snapshot = _snapshot(werk)
    assert [z["wert_eur"] for z in snapshot] == [300.0, 200.0]
    assert herstellwert(snapshot) == D("500.00")
    assert einstandspreis_je_t(snapshot, 2) == D("250.0000")

    eintrag = entwerfe_produktionsbuchung(werk["db"], werk["t"], "PROD-T1", "Produktion T1", TAG, werk["futter"],
                                          snapshot)
    zeilen = werk["db"].execute(sa.text(
        "SELECT a.account_number, l.debit_amount, l.credit_amount FROM domain_erp.journal_entry_lines l "
        "JOIN domain_erp.chart_of_accounts a ON a.id = l.account_id WHERE l.journal_entry_id = :e "
        "ORDER BY l.debit_amount DESC, l.credit_amount DESC"), {"e": eintrag}).fetchall()
    assert [(r[0], D(str(r[1])), D(str(r[2]))) for r in zeilen] == [
        ("3980", D("500.00"), D("0")), ("3970", D("0"), D("300.00")), ("3970", D("0"), D("200.00"))]
    status = werk["db"].execute(sa.text("SELECT status FROM domain_erp.journal_entries WHERE id = :e"),
                                {"e": eintrag}).scalar()
    assert str(status).lower() == "draft"  # gebucht wird ueber die Freigabe des Hauptbuchs

    # Zugang mit dem Einstandspreis: der Durchschnitt des Erzeugnisses ist der Herstellwert je t.
    werk["db"].execute(sa.text(
        "INSERT INTO domain_inventory.inventory_stock_movements (id, tenant_id, article_id, warehouse_id, "
        "movement_type, quantity, unit, unit_cost, previous_stock, new_stock, movement_date, ownership_type, "
        "storage_fee_relevant) VALUES (:id, :t, :a, :w, 'in', 2, 't', :p, 0, 2, :d, 'owned', false)"),
        {"id": str(uuid.uuid4()), "t": werk["t"], "a": werk["futter"], "w": werk["lager"],
         "p": einstandspreis_je_t(snapshot, 2), "d": TAG})
    assert gleitender_durchschnitt(werk["db"], werk["t"], werk["futter"], TAG).preis == D("250.000000")


def test_ohne_bewertung_oder_konto_entsteht_nichts(werk):
    snapshot = _snapshot(werk)
    with pytest.raises(BuchungNichtMoeglich):  # keine Kontenzuordnung
        entwerfe_produktionsbuchung(werk["db"], werk["t"], "PROD-T2", "Produktion T2", TAG, werk["futter"], snapshot)

    _konten(werk, "ROHWARE", "3970")
    _konten(werk, "MISCHFUTTER", "3980")
    ohne_preis = bewerte_verbrauch(werk["db"], werk["t"], [
        {"einzelfutter_id": "ef-gerste", "name": "Gerste", "menge_t": 1.5},
        {"einzelfutter_id": "ef-neu", "name": "Mineral", "menge_t": 0.1},  # kein Lagerartikel, kein Durchschnitt
    ], {"ef-gerste": werk["gerste"]}, TAG)
    assert herstellwert(ohne_preis) is None and einstandspreis_je_t(ohne_preis, 1.6) is None
    with pytest.raises(BuchungNichtMoeglich):
        entwerfe_produktionsbuchung(werk["db"], werk["t"], "PROD-T3", "Produktion T3", TAG, werk["futter"], ohne_preis)
    assert werk["db"].execute(sa.text("SELECT count(*) FROM domain_erp.journal_entries WHERE tenant_id = :t"),
                              {"t": werk["t"]}).scalar() == 0
