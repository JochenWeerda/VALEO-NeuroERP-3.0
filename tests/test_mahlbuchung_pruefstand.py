"""PM-08: Mahlbuchung gegen die echte DB (Transaktion, die am Ende zurueckrollt).

Weizen-Charge vermahlen: 10 t Weizen -> 7,5 t Mehl + 2 t Kleie, 0,5 t Schwund, 300 Saecke Verpackung. Bestand,
Charge, Ausbeute, Einstandspreis und Chargenkette werden geprueft; Storno bucht alles zurueck, ein verkauftes
Erzeugnis blockiert den Storno, eine Uebermenge die Buchung.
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

from app.core.chargen_kette import kette
from app.services.inventory_stock_balance import current_stock
from app.services.mahlbuchung import Posten, buche_mahlung, liste_mahlungen, lese_mahlung, storniere_mahlung
from testgrenze import pruefstand_erlaubt

pytestmark = pytest.mark.integration
DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
TAG = date(2026, 12, 20)


@pytest.fixture
def muehle():
    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    t = f"mahl-{uuid.uuid4().hex[:8]}"
    ids = {k: str(uuid.uuid4()) for k in ("weizen", "mehl", "kleie", "sack", "lager")}
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    for k, nummer, einheit in (("weizen", "WEIZEN", "t"), ("mehl", "MEHL-550", "t"), ("kleie", "KLEIE", "t"),
                               ("sack", "SACK-25", "Stk")):
        s.execute(sa.text("INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit) "
                          "VALUES (:id, :t, :n, :n, :e)"), {"id": ids[k], "t": t, "n": nummer, "e": einheit})
    s.execute(sa.text("INSERT INTO domain_inventory.warehouses (id, tenant_id, warehouse_code, name) "
                      "VALUES (:id, :t, 'M1', 'Muehle')"), {"id": ids["lager"], "t": t})
    for artikel, menge, einheit, preis, charge, tag in (
            (ids["weizen"], 6, "t", 250, "WE-1", date(2026, 11, 1)),
            (ids["weizen"], 8, "t", 250, "WE-2", date(2026, 11, 20)),
            (ids["sack"], 1000, "Stk", D("0.40"), None, date(2026, 11, 1))):
        s.execute(sa.text(
            "INSERT INTO domain_inventory.inventory_stock_movements (id, tenant_id, article_id, warehouse_id, "
            "movement_type, quantity, unit, unit_cost, previous_stock, new_stock, movement_date, ownership_type, "
            "storage_fee_relevant, charge) VALUES (:id, :t, :a, :w, 'wareneingang', :m, :e, :p, 0, 0, :d, 'owned', "
            "false, :c)"),
            {"id": str(uuid.uuid4()), "t": t, "a": artikel, "w": ids["lager"], "m": menge, "e": einheit, "p": preis,
             "d": tag, "c": charge})
    s.commit()
    try:
        yield {"db": s, "t": t, **ids}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _bestand(m, artikel: str) -> D:
    return D(str(current_stock(m["db"], tenant_id=m["t"], article_id=m[artikel], warehouse_id=m["lager"])))


def _mahlen(m, menge=10, erzeugnisse=((7.5, "MEHL-550"), (2, "KLEIE")), charge=None):
    return buche_mahlung(m["db"], m["t"], lager_ref="M1", rohware=Posten("WEIZEN", D(str(menge)), "t"),
                         rohware_charge=charge, erzeugnisse=[Posten(a, D(str(x))) for x, a in erzeugnisse],
                         verpackung=[Posten("SACK-25", D("300"), "Stk")], datum=TAG, akteur="it-muehle")


def test_mahlung_bucht_rohware_fifo_erzeugnisse_verpackung_und_kette(muehle):
    m = _mahlen(muehle)
    muehle["db"].commit()

    assert m["status"] == "gebucht" and m["erzeugnisse"] == 2
    assert m["schwund_menge"] == 0.5 and m["ausbeute_prozent"] == 95.0
    roh = [(p["charge"], p["menge"]) for p in m["positionen"] if p["rolle"] == "rohware"]
    assert roh == [("WE-1", 6.0), ("WE-2", 4.0)], "aelteste Charge zuerst"
    erz = {p["artikel_id"]: p for p in m["positionen"] if p["rolle"] == "erzeugnis"}
    assert erz[muehle["mehl"]]["ausbeute_prozent"] == 75.0 and erz[muehle["kleie"]]["ausbeute_prozent"] == 20.0
    # Wert: 10 t x 250 + 300 x 0,40 = 2620 EUR auf 9,5 t Erzeugnis = 275,7895 EUR/t
    assert erz[muehle["mehl"]]["einstandspreis"] == pytest.approx(275.7895)

    assert _bestand(muehle, "weizen") == D("4") and _bestand(muehle, "sack") == D("700")
    assert _bestand(muehle, "mehl") == D("7.5") and _bestand(muehle, "kleie") == D("2")

    mehl_charge = erz[muehle["mehl"]]["charge"]
    assert mehl_charge.startswith(m["nummer"])
    vorgaenger = {z["charge"] for z in kette(muehle["db"], muehle["t"], mehl_charge) if z["stufe"] == "Vorgaengercharge"}
    assert vorgaenger == {"WE-1", "WE-2"}
    folge = {z["charge"] for z in kette(muehle["db"], muehle["t"], "WE-1") if z["stufe"] == "Folgecharge"}
    assert folge == {mehl_charge, erz[muehle["kleie"]]["charge"]}

    assert [x["nummer"] for x in liste_mahlungen(muehle["db"], muehle["t"])] == [m["nummer"]]
    assert lese_mahlung(muehle["db"], muehle["t"], m["nummer"])["id"] == m["id"]
    with pytest.raises(HTTPException) as fremd:
        lese_mahlung(muehle["db"], f"fremd-{uuid.uuid4().hex[:6]}", m["id"])
    assert fremd.value.status_code == 404

    s = storniere_mahlung(muehle["db"], muehle["t"], m["id"], "it-muehle", TAG)
    muehle["db"].commit()
    assert s["status"] == "storniert"
    assert _bestand(muehle, "weizen") == D("14") and _bestand(muehle, "sack") == D("1000")
    assert _bestand(muehle, "mehl") == D("0") and _bestand(muehle, "kleie") == D("0")
    assert not [z for z in kette(muehle["db"], muehle["t"], "WE-1") if z["stufe"] == "Folgecharge"]
    with pytest.raises(HTTPException) as doppelt:
        storniere_mahlung(muehle["db"], muehle["t"], m["id"], "it-muehle", TAG)
    assert doppelt.value.status_code == 409


def test_genannte_charge_und_massenbilanz(muehle):
    m = _mahlen(muehle, menge=5, erzeugnisse=((4, "MEHL-550"),), charge="WE-2")
    assert [(p["charge"], p["menge"]) for p in m["positionen"] if p["rolle"] == "rohware"] == [("WE-2", 5.0)]
    with pytest.raises(HTTPException) as zuviel:
        _mahlen(muehle, menge=5, erzeugnisse=((4, "MEHL-550"), (1.5, "KLEIE")))
    assert zuviel.value.status_code == 422
    with pytest.raises(HTTPException) as charge_leer:
        _mahlen(muehle, menge=5, erzeugnisse=((4, "MEHL-550"),), charge="WE-1-UNBEKANNT")
    assert charge_leer.value.status_code == 409
    with pytest.raises(HTTPException) as ueber_bestand:
        _mahlen(muehle, menge=50, erzeugnisse=((40, "MEHL-550"),))
    assert ueber_bestand.value.status_code == 409


def test_storno_nach_verkauf_des_erzeugnisses_bricht_ab(muehle):
    m = _mahlen(muehle)
    from app.domains.inventory.application.services.inventory_service import InventoryService

    InventoryService(muehle["db"]).process_stock_movement(
        muehle["mehl"], muehle["lager"], "out", D("7"), unit="t", tenant_id=muehle["t"], commit=False)
    with pytest.raises(HTTPException) as verkauft:
        storniere_mahlung(muehle["db"], muehle["t"], m["id"], "it-muehle", TAG)
    assert verkauft.value.status_code == 409
