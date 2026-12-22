"""Ende-zu-Ende gegen die echte fiskaly-Sandbox (SIGN DE v2, Umgebung TEST).

Laeuft nur mit Sandbox-Zugang: ``FISKALY_API_KEY``, ``FISKALY_API_SECRET`` und ``FISKALY_ENV=TEST`` (lokal aus der
Umgebung, in der CI aus GitHub Secrets, Workflow ``fiskaly-sandbox``). Ohne Zugang wird er mit Grund uebersprungen;
die Vertragstests ohne Netz stehen in ``tests/test_fiskaly_sign_de_v2.py``.

Die Sandbox kostet nichts. Jeder Lauf legt eine eigene TSS an und setzt sie am Ende auf DISABLED, weil fiskaly in TEST
hoechstens fuenf aktive TSS zulaesst. Bestanden heisst: technische Entwicklungsabnahme, keine steuerrechtliche
Produktionsfreigabe (ADR-FIN-CASH-001).
"""
from __future__ import annotations

import os
import secrets
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.services.fiscalization.contracts import (
    ExportCommand,
    FinishTransactionCommand,
    FiscalLine,
    PaymentLine,
    StartTransactionCommand,
)
from app.services.fiscalization.providers import FiskalyProvider, pruefe_tse_export

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (os.getenv("FISKALY_API_KEY") and os.getenv("FISKALY_API_SECRET") and os.getenv("FISKALY_ENV") == "TEST"),
        reason="kein fiskaly-Sandbox-Zugang (FISKALY_API_KEY, FISKALY_API_SECRET, FISKALY_ENV=TEST)",
    ),
]


@pytest.fixture(scope="module")
def tss():
    os.environ.setdefault("APP_ENV", "development")
    provider = FiskalyProvider()
    tss_id, client_id, pin = str(uuid.uuid4()), str(uuid.uuid4()), secrets.token_hex(6)
    eingerichtet = provider.tss_einrichten(tss_id, client_id, f"VALEO-CI-{client_id[:8]}", pin)
    assert eingerichtet["zustand"] == "INITIALIZED" and eingerichtet["umgebung"] == "TEST"
    yield provider, tss_id, client_id
    provider.tss_ausser_betrieb(tss_id, pin)


def _befehl(art, tss_id, client_id, tx, zahlart="CASH"):
    return art(terminal_id="CI", cash_register_id=tss_id, client_id=client_id, transaction_id=tx,
               lines=[FiscalLine(text="Saatgut", gross_amount=Decimal("10.70"), vat_rate=Decimal("7")),
                      FiscalLine(text="Duenger", gross_amount=Decimal("11.90"), vat_rate=Decimal("19"))],
               payments=[PaymentLine(method=zahlart, amount=Decimal("22.60"))])


def test_verkauf_wird_signiert_und_ist_testbeleg(tss):
    provider, tss_id, client_id = tss
    tx = str(uuid.uuid4())
    start = provider.start(_befehl(StartTransactionCommand, tss_id, client_id, tx))
    assert start.state == "ACTIVE" and start.started_at is not None
    # Wiederholung nach Netzfehler: gleiche Revision, gleicher Inhalt -> keine zweite Transaktion
    assert provider.start(_befehl(StartTransactionCommand, tss_id, client_id, tx)).provider_reference == start.provider_reference

    ende = provider.finish(_befehl(FinishTransactionCommand, tss_id, client_id, tx, zahlart="NON_CASH"))
    assert ende.state == "FINISHED" and ende.signature and ende.signature_counter
    assert ende.finished_at >= ende.started_at
    assert ende.umgebung == "TEST" and ende.simulated is True
    assert ende.raw.get("_env") == "TEST"


def test_abbruch_wird_signiert(tss):
    provider, tss_id, client_id = tss
    tx = str(uuid.uuid4())
    provider.start(_befehl(StartTransactionCommand, tss_id, client_id, tx))
    abbruch = provider.cancel(_befehl(FinishTransactionCommand, tss_id, client_id, tx))
    assert abbruch.state == "CANCELLED" and abbruch.signature


def test_zertifikat_ist_lesbar(tss):
    provider, tss_id, _ = tss
    zertifikat = provider.zertifikat(tss_id)
    assert zertifikat["tss_zustand"] == "INITIALIZED"
    assert zertifikat["status"] in ("GUELTIG", "LAEUFT_AB"), zertifikat


def test_tse_export_ist_ein_vollstaendiges_tar(tss):
    provider, tss_id, _ = tss
    export_id = str(uuid.uuid4())
    heute = date.today()
    provider.request_export(ExportCommand(export_id=export_id, cash_register_id=tss_id,
                                          period_from=heute - timedelta(days=1), period_to=heute, export_type="tse"))
    for _ in range(30):  # hoechstens 12 Abfragen je Minute und Export (SIGN DE v2)
        status = provider.tse_export_status(tss_id, export_id)["state"]
        if status in ("COMPLETED", "ERROR", "CANCELLED"):
            break
        time.sleep(6)
    assert status == "COMPLETED"
    pruefung = pruefe_tse_export(provider.tse_export_datei(tss_id, export_id))
    assert pruefung["gueltig"], pruefung
