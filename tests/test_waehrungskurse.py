"""Amtliche Waehrungskurse und Standardwaehrung (Nutzervorgabe 03.12.2026)."""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

# Ausschnitt der BMF-Jahresdatei (ISO-8859-1, Semikolon, Tausenderpunkt) und der EZB-CSV, wie geliefert.
BMF = ("Monatlich fortgeschriebene Übersicht der Umsatzsteuer-Umrechnungskurse 2026 (Euro-Referenzkurse);;;;;;;;;;;;;\r\n"
       "Land;Währung;Januar[1];Februar [2];März [3];April [4];Mai [5];Juni [6];Juli [7];August [8];"
       "September [9];Oktober [10];November [11];Dezember [12]\r\n"
       "Indonesien;1 Euro;19.757,02 IDR;19.896,39 IDR;;;;;;;;;;\r\n"
       "USA;1 Euro;1,0412 USD;1,0398 USD;;;;;;;;;;\r\n"
       "Schweiz;1 Euro;0,9402 CHF;;;;;;;;;;;\r\n").encode("latin-1")
EZB = ("KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"
       "EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2026-12-01,1.0907\n"
       "EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2026-12-02,1.0856\n"
       "EXR.D.TRY.EUR.SP00.A,D,TRY,EUR,SP00,A,2026-12-02,NaN\n")


def test_bmf_jahresdatei_wird_gelesen():
    from app.services.waehrungskurse import UST_MONAT, bmf_kurse_lesen

    kurse = {(k.waehrung, k.stichtag): k for k in bmf_kurse_lesen(BMF, 2026)}
    assert kurse[("IDR", date(2026, 1, 1))].kurs == Decimal("19757.02")
    assert kurse[("USD", date(2026, 2, 1))].kurs == Decimal("1.0398")
    assert len(kurse) == 5 and all(k.art == UST_MONAT for k in kurse.values())
    assert kurse[("USD", date(2026, 2, 1))].beschreibung == (
        "1 EUR = 1,0398 USD, BMF Umsatzsteuer-Umrechnungskurse (§ 16 Abs. 6 UStG), Februar 2026")
    with pytest.raises(ValueError, match="Kopfzeile"):
        bmf_kurse_lesen(b"irgendwas;anderes\r\n", 2026)


def test_ezb_tageskurse_werden_gelesen():
    from app.services.waehrungskurse import EZB_REFERENZ, ezb_kurse_lesen

    kurse = ezb_kurse_lesen(EZB)
    assert [(k.waehrung, k.stichtag, k.kurs) for k in kurse] == [
        ("USD", date(2026, 12, 1), Decimal("1.0907")), ("USD", date(2026, 12, 2), Decimal("1.0856"))]
    assert kurse[1].art == EZB_REFERENZ and kurse[1].beschreibung.endswith("EZB Euro-Referenzkurs, 02.12.2026")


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
            s = Session(bind=conn, join_transaction_mode="create_savepoint")
            mandant = f"wk-{uuid.uuid4().hex[:8]}"
            s.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": mandant})
            yield s, mandant
        finally:
            tx.rollback()


def test_kurse_speichern_und_fuer_den_beleg_finden(sitzung):
    from app.services.waehrungskurse import (EZB_REFERENZ, UST_MONAT, bmf_kurse_lesen, ezb_kurse_lesen, kurs_fuer,
                                             kurse_speichern)

    db, mandant = sitzung
    assert kurse_speichern(db, mandant, bmf_kurse_lesen(BMF, 2026)) == 5
    assert kurse_speichern(db, mandant, bmf_kurse_lesen(BMF, 2026)) == 5  # erneut: Upsert, keine Dubletten
    kurse_speichern(db, mandant, ezb_kurse_lesen(EZB))
    monat = kurs_fuer(db, mandant, "usd", date(2026, 2, 17))
    assert (monat.kurs, monat.art, monat.stichtag) == (Decimal("1.0398"), UST_MONAT, date(2026, 2, 1))
    # Steuerlich kein Rueckfall auf den EZB-Tageskurs (Vorgabe 03.12.2026); der bleibt Handelskurs.
    assert kurs_fuer(db, mandant, "USD", date(2026, 12, 5)) is None
    tag = kurs_fuer(db, mandant, "USD", date(2026, 12, 5), EZB_REFERENZ)
    assert (tag.kurs, tag.art, tag.stichtag) == (Decimal("1.0856"), EZB_REFERENZ, date(2026, 12, 2))
    assert kurs_fuer(db, mandant, "USD", date(2026, 12, 1), EZB_REFERENZ).kurs == Decimal("1.0907")
    assert kurs_fuer(db, mandant, "GBP", date(2026, 12, 1)) is None
    assert kurs_fuer(db, mandant, "EUR", date(2026, 12, 1)).kurs == 1


def test_belegwaehrung_vom_partner_sonst_standard(sitzung):
    from sqlalchemy import text

    from app.api.v1.endpoints import waehrung
    from app.services.docflow_create_command import _belegwaehrung
    from app.services.waehrungskurse import standardwaehrung

    db, mandant = sitzung
    assert standardwaehrung(db, mandant) == "EUR"
    assert waehrung.standard_setzen(waehrung._Standardwaehrung(waehrung="chf"), tenant_id=mandant, db=db) == {
        "waehrung": "CHF"}
    assert standardwaehrung(db, mandant) == "CHF"
    db.execute(text(
        "INSERT INTO domain_crm.business_partners (partner_id, tenant_id, partner_number, name_1, status, currency_code, "
        "created_at, updated_at) VALUES ('bp-wk', :t, 'GP-WK', 'Farm', 'active', 'usd', now(), now())"), {"t": mandant})
    db.execute(text(
        "INSERT INTO domain_crm.customers (id, tenant_id, customer_number, company_name, business_partner_id, "
        "is_active, created_at, updated_at) VALUES ('kd-wk', :t, 'WK-1', 'Farm', 'bp-wk', true, now(), now())"),
        {"t": mandant})
    assert _belegwaehrung(db, mandant, "sales_offer", "kd-wk") == "USD"
    assert _belegwaehrung(db, mandant, "sales_offer", None) == "CHF"
    with pytest.raises(Exception, match="nicht zugelassen"):
        waehrung.standard_setzen(waehrung._Standardwaehrung(waehrung="XYZ"), tenant_id=mandant, db=db)


def test_kursabruf_meldet_ausfall_der_quelle(monkeypatch):
    import httpx
    from fastapi import HTTPException

    from app.api.v1.endpoints import waehrung
    from app.services import waehrungskurse

    class Sitzung:
        def __init__(self):
            self.stand = []

        def rollback(self):
            self.stand.append("rollback")

        def commit(self):
            self.stand.append("commit")

    def kaputt(db, t, jahr):
        raise httpx.ConnectError("keine Verbindung")

    db = Sitzung()
    monkeypatch.setattr(waehrungskurse, "kurse_abrufen", kaputt)
    with pytest.raises(HTTPException) as fehler:
        waehrung.kurse_abrufen(jahr=2026, tenant_id="t", db=db)
    assert fehler.value.status_code == 502 and db.stand == ["rollback"]
    monkeypatch.setattr(waehrungskurse, "kurse_abrufen", lambda db, t, jahr: {"ust_monat": 3, "ezb_referenz": 2})
    assert waehrung.kurse_abrufen(jahr=2026, tenant_id="t", db=db) == {"ust_monat": 3, "ezb_referenz": 2}
    assert db.stand[-1] == "commit"


def test_umrechnen_ueber_den_ezb_tageskurs(sitzung):
    from app.services.waehrungskurse import EZB_REFERENZ, Kurs, kurse_speichern, umrechnen

    db, mandant = sitzung
    kurse_speichern(db, mandant, [Kurs("USD", date(2026, 12, 2), Decimal("1.0856"), EZB_REFERENZ),
                                  Kurs("CHF", date(2026, 12, 2), Decimal("0.9223"), EZB_REFERENZ)])
    wert, angabe = umrechnen(db, mandant, Decimal("32.50"), "EUR", "usd", date(2026, 12, 3))
    assert wert == Decimal("35.2820") and angabe == "1 EUR = 1,0856 USD, EZB Euro-Referenzkurs, 02.12.2026"
    assert umrechnen(db, mandant, Decimal("10"), "CHF", "USD", date(2026, 12, 3))[0] == Decimal("11.7706")
    assert umrechnen(db, mandant, Decimal("10"), "EUR", "EUR", date(2026, 12, 3)) == (Decimal("10"), "")
    assert umrechnen(db, mandant, Decimal("10"), "EUR", "GBP", date(2026, 12, 3)) is None


def test_preisvorschlag_in_belegwaehrung(monkeypatch):
    from decimal import Decimal as D

    from app.api.v1.endpoints import belege
    from app.services import waehrungskurse

    monkeypatch.setattr(waehrungskurse, "umrechnen",
                        lambda db, t, betrag, von, nach, tag: (betrag * D("1.0856"), "Kurs") if nach == "USD" else None)
    preis = {"unit_price": 32.5, "discount_percent": 0, "quelle": "base"}
    assert belege._in_belegwaehrung(None, "t", dict(preis), None) == preis
    assert belege._in_belegwaehrung(None, "t", dict(preis), "EUR") == preis
    usd = belege._in_belegwaehrung(None, "t", dict(preis), "USD")
    assert (round(usd["unit_price"], 4), usd["umrechnung"]) == (35.282, "Kurs")
    ohne = belege._in_belegwaehrung(None, "t", {**preis, "waehrung": "EUR"}, "GBP")
    assert ohne["unit_price"] is None and "Kein Tageskurs fuer EUR/GBP" in ohne["fehler"]
    # Letzter Einkaufspreis schon in Belegwaehrung: keine Umrechnung.
    assert belege._in_belegwaehrung(None, "t", {**preis, "waehrung": "USD"}, "usd")["unit_price"] == 32.5


def test_systemeinstellungen_ist_eine_registrierte_maske():
    from app.core.screen_definitions import get_screen_definition

    definition = get_screen_definition("einstellungen/system")
    assert definition["dataSources"][0]["endpoint"] == "/api/v1/finance/waehrung/standard"
    aktionen = {a["key"]: a for a in definition["actions"]}
    festlegen = aktionen["standardwaehrung"]
    assert (festlegen["commandEndpoint"], festlegen["method"]) == ("/api/v1/finance/waehrung/standard", "PUT")
    assert festlegen["inputFields"][0]["options"][0]["value"] == "EUR"
    assert aktionen["kurse_abrufen"]["commandEndpoint"] == "/api/v1/finance/waehrung/kurse/abrufen"
