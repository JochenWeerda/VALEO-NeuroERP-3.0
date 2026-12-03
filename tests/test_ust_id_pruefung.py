"""USt-IdNr.-Pruefung ueber VIES mit Protokoll (Steuer-Wave B, Vorgabe 03.12.2026 Abschnitt 6)."""
from __future__ import annotations

import asyncio
import importlib.util
import os
import uuid
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("http_status, daten, erwartet", [
    (200, {"valid": True, "requestIdentifier": "WAPIAAAAX"}, "VALID"),
    (200, {"valid": False}, "INVALID"),
    (200, {"actionSucceed": False, "errorWrappers": [{"error": "MS_UNAVAILABLE"}]}, "SERVICE_UNAVAILABLE"),
    (200, {"valid": False, "userError": "TIMEOUT"}, "SERVICE_UNAVAILABLE"),
    (200, {"actionSucceed": False, "errorWrappers": [{"error": "INVALID_INPUT"}]}, "INVALID"),
    (503, None, "SERVICE_UNAVAILABLE"),
])
def test_ungueltig_und_ausfall_sind_verschieden(http_status, daten, erwartet):
    from app.finance.steuerfindung.ust_id_pruefung import einordnen

    assert einordnen(http_status, daten)[0] == erwartet


def test_nur_auslaendische_eu_nummern():
    from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, normalisieren

    assert normalisieren("nl 1234.56789 b01") == "NL123456789B01"
    assert auslaendisch_eu("NL123456789B01") and auslaendisch_eu("EL123456789")
    assert not auslaendisch_eu("DE123456789") and not auslaendisch_eu("CHE123456789")


@pytest.fixture()
def sitzung():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            mandant = f"ui-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) VALUES "
                              "(:t, :t, true, '{\"ust_id\": \"DE 123 456 789\"}'::jsonb)"), {"t": mandant})
            if not conn.execute(text("SELECT to_regclass('domain_crm.ust_id_pruefungen')")).scalar():
                spec = importlib.util.spec_from_file_location(
                    "m", WURZEL / "alembic/versions/ust_id_pruefungen_20261203.py")
                modul = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(modul)
                with Operations.context(MigrationContext.configure(conn)):
                    modul.upgrade()
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), mandant
        finally:
            tx.rollback()


def test_pruefung_wird_protokolliert_und_ausfall_wiederholt(sitzung):
    from datetime import timedelta

    from sqlalchemy import text

    from app.core.business_time import business_today
    from app.finance.steuerfindung import ust_id_pruefung as up

    db, mandant = sitzung
    gesendet = []

    def antwort(status, daten):
        async def abruf(url, koerper):
            gesendet.append(koerper)
            return status, daten
        return abruf

    gueltig = asyncio.run(up.pruefen(db, mandant, "nl123456789b01", partner_id="bp-1",
                                     abruf=antwort(200, {"valid": True, "requestIdentifier": "WAPI-1", "name": "BV"})))
    assert (gueltig.status, gueltig.transaktionsreferenz) == ("VALID", "WAPI-1")
    assert gesendet[0] == {"countryCode": "NL", "vatNumber": "123456789B01", "requesterMemberStateCode": "DE",
                           "requesterNumber": "123456789"}
    zeile = db.execute(text("SELECT anfragende_ust_id, provider, naechste_pruefung FROM domain_crm.ust_id_pruefungen "
                            "WHERE tenant_id = :t"), {"t": mandant}).one()
    assert tuple(zeile) == ("DE123456789", "VIES", business_today() + timedelta(days=90))

    async def kaputt(url, koerper):
        raise ConnectionError("keine Verbindung")

    ausfall = asyncio.run(up.pruefen(db, mandant, "FR12345678901", abruf=kaputt))
    assert ausfall.status == "SERVICE_UNAVAILABLE" and "nicht erreichbar" in ausfall.fehler
    assert up.letzter_status(db, mandant, "FR 12345678901") == "SERVICE_UNAVAILABLE"
    assert up.letzter_status(db, mandant, "AT U12345678") == "NOT_CHECKED"
    assert asyncio.run(up.pruefen(db, mandant, "DE123456789")) is None  # deutsche Nummer: keine VIES-Pruefung
    db.execute(text("UPDATE domain_crm.ust_id_pruefungen SET naechste_pruefung = :heute WHERE tenant_id = :t "
                    "AND geprueft_ust_id = 'FR12345678901'"), {"t": mandant, "heute": business_today()})
    assert up.faellige_wiederholungen(db, mandant) == [("FR12345678901", None)]


def test_steuerfindung_nutzt_den_pruefstatus(sitzung):
    from datetime import date

    from app.finance.steuerfindung import Steuerfall, bestimme
    from app.finance.steuerfindung import ust_id_pruefung as up

    db, mandant = sitzung

    async def ausfall(url, koerper):
        return 503, None

    asyncio.run(up.pruefen(db, mandant, "NL123456789B01", abruf=ausfall))
    fall = Steuerfall(richtung="verkauf", leistungsdatum=date(2026, 12, 3), warenklasse="regel", partner_land="NL",
                      partner_unternehmer=True, bestimmungsland="NL",
                      ust_id_status=up.letzter_status(db, mandant, "NL123456789B01"))
    entscheidung = bestimme(fall, lambda art, am: None)
    assert entscheidung.pruefung_noetig  # Ausfall: weder steuerfrei noch automatisch deutsche Steuer
