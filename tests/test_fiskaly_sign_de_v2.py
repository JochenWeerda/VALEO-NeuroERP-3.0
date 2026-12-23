"""fiskaly SIGN DE API v2 als Referenzprovider (Freigabe 22.12.2026, ADR-FIN-CASH-001).

Ohne Netz und ohne Kosten: Ein Mock-Transport spielt fiskaly nach der offiziellen Spezifikation
(https://workspace.fiskaly.com/api/sign-de/, Version 2.2.3). Gegen die echte Sandbox laeuft
``tests/integration/test_fiskaly_sandbox.py``.
"""
from __future__ import annotations

import io
import json
import tarfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest

from app.services.fiscalization.contracts import (
    ExportCommand,
    FinishTransactionCommand,
    FiscalLine,
    PaymentLine,
    StartTransactionCommand,
)
from app.services.fiscalization.providers import (
    FiscalKonfigurationsfehler,
    FiscalProviderError,
    FiskalyProvider,
    SimulationProvider,
    SwissbitProvider,
    pruefe_tse_export,
    zertifikat_ablauf,
    zertifikat_status,
)

pytestmark = pytest.mark.unit

TSS, CLIENT, TX = "6a7f3f6e-3d3b-4c1e-9f4e-0b7c3f1d2a10", "1f0b3a52-7d65-4c3e-8a77-1b2c3d4e5f60", "TX-1"


@pytest.fixture
def test_env(monkeypatch):
    monkeypatch.setenv("FISKALY_API_KEY", "test_key")
    monkeypatch.setenv("FISKALY_API_SECRET", "test_secret")
    monkeypatch.setenv("FISKALY_ENV", "TEST")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("FISKALY_SIGN_BASE_URL", raising=False)
    monkeypatch.delenv("FISKALY_LIVE_TSS_FREIGABE", raising=False)


class Fiskaly:
    """Nachbau der Middleware: protokolliert Aufrufe und antwortet wie SIGN DE v2."""

    def __init__(self, env: str = "TEST", claims_env: str | None = None):
        self.env, self.claims_env = env, claims_env or env
        self.aufrufe: list[httpx.Request] = []
        self.tss_state = "CREATED"
        self.zertifikat: str | None = None
        self.export_state = "COMPLETED"
        self.export_datei = b""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.aufrufe.append(request)
        pfad, rumpf = request.url.path, json.loads(request.content) if request.content else {}
        if pfad.endswith("/auth"):
            return httpx.Response(200, json={"access_token": "tok", "access_token_expires_in": 86400,
                                             "access_token_claims": {"env": self.claims_env}})
        if "/tx/" in pfad:
            jetzt = 1766400000
            return httpx.Response(200, json={
                "_id": pfad.rsplit("/", 1)[-1], "_env": self.env, "state": rumpf["state"], "number": 17,
                "client_id": rumpf["client_id"], "tss_serial_number": "SERIAL-TSS",
                "time_start": jetzt, "time_end": jetzt + 3 if rumpf["state"] != "ACTIVE" else None,
                "qr_code_data": "V0;...", "signature": {"value": "SIG", "counter": "42",
                                                        "algorithm": "ecdsa-plain-SHA256"}})
        if pfad.endswith("/file"):
            return httpx.Response(200, content=self.export_datei)
        if "/export/" in pfad:
            return httpx.Response(200, json={"_id": pfad.rsplit("/", 1)[-1], "_env": self.env,
                                             "state": "PENDING" if request.method == "PUT" else self.export_state})
        if "/client/" in pfad:
            return httpx.Response(200, json={"_id": pfad.rsplit("/", 1)[-1], "_env": self.env, "state": "REGISTERED"})
        if pfad.endswith("/admin/auth") or pfad.endswith("/admin/logout") or pfad.endswith("/admin"):
            return httpx.Response(200, json={})
        if "/tss/" in pfad:
            if request.method == "PATCH":
                self.tss_state = rumpf["state"]
            antwort = {"_id": TSS, "_env": self.env, "state": self.tss_state, "serial_number": "SERIAL-TSS",
                       "certificate": self.zertifikat, "bsi_certification_id": "BSI-K-TR-0000-2026"}
            if request.method == "PUT":
                antwort["admin_puk"] = "PUK-1234567890"
            return httpx.Response(200, json=antwort)
        return httpx.Response(404, json={"code": "E_NOT_FOUND", "message": pfad})


def _befehl(art=StartTransactionCommand, zahlart="CASH"):
    return art(terminal_id="T1", cash_register_id=TSS, client_id=CLIENT, transaction_id=TX,
               lines=[FiscalLine(text="Saatgut", gross_amount=Decimal("10.7"), vat_rate=Decimal("7")),
                      FiscalLine(text="Duenger", gross_amount=Decimal("11.9"), vat_rate=Decimal("19"))],
               payments=[PaymentLine(method=zahlart, amount=Decimal("22.6"))])


def _provider(fiskaly: Fiskaly) -> FiskalyProvider:
    return FiskalyProvider(transport=httpx.MockTransport(fiskaly))


def test_transaktion_mit_revision_und_vertragsgemaessem_rumpf(test_env):
    fiskaly = Fiskaly()
    provider = _provider(fiskaly)

    start = provider.start(_befehl())
    ende = provider.finish(_befehl(FinishTransactionCommand))

    tx = [a for a in fiskaly.aufrufe if "/tx/" in a.url.path]
    assert [(a.method, a.url.path, a.url.params["tx_revision"]) for a in tx] == [
        ("PUT", f"/api/v2/tss/{TSS}/tx/{TX}", "1"), ("PUT", f"/api/v2/tss/{TSS}/tx/{TX}", "2")]
    rumpf = json.loads(tx[1].content)
    assert rumpf["state"] == "FINISHED" and rumpf["client_id"] == CLIENT
    beleg = rumpf["schema"]["standard_v1"]["receipt"]
    assert beleg["receipt_type"] == "RECEIPT"
    assert beleg["amounts_per_vat_rate"] == [{"vat_rate": "REDUCED_1", "amount": "10.70"},
                                             {"vat_rate": "NORMAL", "amount": "11.90"}]
    assert beleg["amounts_per_payment_type"] == [{"payment_type": "CASH", "amount": "22.60"}]
    assert start.state == "ACTIVE" and ende.state == "FINISHED"
    assert ende.signature == "SIG" and ende.signature_counter == 42 and ende.serial_number == "SERIAL-TSS"
    assert ende.started_at == datetime.fromtimestamp(1766400000, tz=timezone.utc)
    assert ende.finished_at - ende.started_at == timedelta(seconds=3)
    # Sandbox: jeder Beleg ist ein Testbeleg und wird nie gebucht.
    assert ende.umgebung == "TEST" and ende.simulated is True
    assert sum(a.url.path == "/api/v2/auth" for a in fiskaly.aufrufe) == 1


def test_abbruch_beendet_mit_cancelled_in_revision_2(test_env):
    fiskaly = Fiskaly()
    _provider(fiskaly).cancel(_befehl(FinishTransactionCommand))
    (tx,) = [a for a in fiskaly.aufrufe if "/tx/" in a.url.path]
    assert tx.url.params["tx_revision"] == "2" and json.loads(tx.content)["state"] == "CANCELLED"


@pytest.mark.parametrize(("kasse", "fiskaly"), [("bar", "CASH"), ("BAR", "CASH"), ("KARTE", "NON_CASH"),
                                                ("NON_CASH", "NON_CASH"), ("Unbar", "NON_CASH")])
def test_zahlarten_werden_auf_cash_und_non_cash_abgebildet(test_env, kasse, fiskaly):
    zahlungen = FiskalyProvider._receipt_payload(_befehl(zahlart=kasse), "ACTIVE")[
        "schema"]["standard_v1"]["receipt"]["amounts_per_payment_type"]
    assert zahlungen == [{"payment_type": fiskaly, "amount": "22.60"}]


def test_unbekannte_zahlart_wird_nicht_geraten(test_env):
    with pytest.raises(FiscalProviderError, match="CASH oder NON_CASH"):
        FiskalyProvider._receipt_payload(_befehl(zahlart="gutschein"), "ACTIVE")


def test_ohne_fiskaly_env_kein_aufruf(test_env, monkeypatch):
    monkeypatch.delenv("FISKALY_ENV")
    fiskaly = Fiskaly()
    provider = _provider(fiskaly)
    assert provider.readiness().ready is False
    assert "FISKALY_ENV fehlt (TEST oder LIVE)" in provider.readiness().blockers
    # Fehlende Einrichtung ist kein TSE-Ausfall: kein Weiterverkauf ohne Signatur
    with pytest.raises(FiscalKonfigurationsfehler, match="FISKALY_ENV"):
        provider.start(_befehl())
    assert not issubclass(FiscalKonfigurationsfehler, FiscalProviderError)
    assert fiskaly.aufrufe == []


def test_test_schluessel_mit_live_erwartung_bricht_ab(test_env, monkeypatch):
    """Ein TEST-Schluessel darf nie als LIVE durchgehen: die Umgebung kommt aus der Antwort, nicht aus der Annahme."""
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(FiscalKonfigurationsfehler, match="Umgebung TEST"):
        _provider(Fiskaly(env="TEST", claims_env="TEST")).start(_befehl())


def test_umgebung_der_transaktion_wird_gegengeprueft(test_env):
    """Auch ohne Claim im Token: eine Antwort aus LIVE in einem TEST-System bricht ab."""
    fiskaly = Fiskaly(env="LIVE", claims_env="")
    fiskaly.claims_env = None  # type: ignore[assignment]
    with pytest.raises(FiscalKonfigurationsfehler, match="Umgebung LIVE"):
        _provider(fiskaly).start(_befehl())


def test_live_zugang_nur_in_produktion_und_test_nie_dort(test_env, monkeypatch):
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    assert any("nur auf dem Produktivsystem" in b for b in FiskalyProvider().readiness().blockers)
    monkeypatch.setenv("FISKALY_ENV", "TEST")
    monkeypatch.setenv("APP_ENV", "production")
    assert any("nur ein LIVE-Zugang" in b for b in FiskalyProvider().readiness().blockers)
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    readiness = FiskalyProvider().readiness()
    assert readiness.ready and readiness.live and readiness.umgebung == "LIVE"


def test_live_beleg_ist_kein_testbeleg(test_env, monkeypatch):
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    monkeypatch.setenv("APP_ENV", "production")
    ergebnis = _provider(Fiskaly(env="LIVE")).finish(_befehl(FinishTransactionCommand))
    assert ergebnis.umgebung == "LIVE" and ergebnis.simulated is False


def test_fehlercode_des_anbieters_bleibt_erhalten(test_env):
    def abgelaufen(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth"):
            return httpx.Response(200, json={"access_token": "tok", "access_token_claims": {"env": "TEST"}})
        return httpx.Response(400, json={"status_code": 400, "error": "Bad Request",
                                         "code": "E_CERTIFICATE_EXPIRED", "message": "certificate expired"})

    with pytest.raises(FiscalProviderError) as fehler:
        FiskalyProvider(transport=httpx.MockTransport(abgelaufen)).start(_befehl())
    assert fehler.value.code == "E_CERTIFICATE_EXPIRED" and fehler.value.status == 400


def test_abgelaufenes_token_wird_erneuert(test_env):
    fiskaly = Fiskaly()
    provider = _provider(fiskaly)
    provider.start(_befehl())
    provider._token_bis = 0  # abgelaufen
    provider.finish(_befehl(FinishTransactionCommand))
    assert sum(a.url.path == "/api/v2/auth" for a in fiskaly.aufrufe) == 2


def test_tss_einrichtung_nach_schnellstart(test_env):
    fiskaly = Fiskaly()
    ergebnis = _provider(fiskaly).tss_einrichten(TSS, CLIENT, "KASSE-1", "123456")

    schritte = [(a.method, a.url.path.removeprefix(f"/api/v2/tss/{TSS}"), json.loads(a.content or b"{}"))
                for a in fiskaly.aufrufe if a.url.path != "/api/v2/auth"]
    assert [(m, p) for m, p, _ in schritte] == [
        ("PUT", ""), ("PATCH", ""), ("PATCH", "/admin"), ("POST", "/admin/auth"), ("GET", ""), ("PATCH", ""),
        ("PUT", f"/client/{CLIENT}"), ("POST", "/admin/logout"), ("GET", "")]
    assert schritte[1][2] == {"state": "UNINITIALIZED"} and schritte[5][2] == {"state": "INITIALIZED"}
    assert schritte[2][2] == {"admin_puk": "PUK-1234567890", "new_admin_pin": "123456"}
    assert schritte[6][2] == {"serial_number": "KASSE-1"}
    assert ergebnis["zustand"] == "INITIALIZED" and ergebnis["umgebung"] == "TEST"


def test_live_tss_wird_ohne_freigabe_nicht_angelegt(test_env, monkeypatch):
    """Eine LIVE-TSS kostet Geld: ohne ausdrueckliche Freigabe kein Aufruf (ADR-FIN-CASH-001)."""
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    monkeypatch.setenv("APP_ENV", "production")
    fiskaly = Fiskaly(env="LIVE")
    with pytest.raises(FiscalKonfigurationsfehler, match="kostenpflichtig"):
        _provider(fiskaly).tss_einrichten(TSS, CLIENT, "KASSE-1", "123456")
    assert fiskaly.aufrufe == []


@pytest.mark.parametrize(("pin", "serie"), [("12345", "KASSE-1"), ("123456", " KASSE-1"), ("123456", "")])
def test_tss_einrichtung_prueft_pin_und_seriennummer(test_env, pin, serie):
    with pytest.raises(FiscalKonfigurationsfehler):
        _provider(Fiskaly()).tss_einrichten(TSS, CLIENT, serie, pin)


def _zertifikat(gueltig_bis: datetime) -> str:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    schluessel = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Pruef-TSE")])
    zertifikat = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(schluessel.public_key())
                  .serial_number(1).not_valid_before(gueltig_bis - timedelta(days=3650)).not_valid_after(gueltig_bis)
                  .sign(schluessel, hashes.SHA256()))
    return zertifikat.public_bytes(serialization.Encoding.PEM).decode()


def test_zertifikatsueberwachung(test_env):
    jetzt = datetime(2026, 12, 22, tzinfo=timezone.utc)
    ablauf = zertifikat_ablauf(_zertifikat(datetime(2027, 1, 10, tzinfo=timezone.utc)))
    assert ablauf == datetime(2027, 1, 10, tzinfo=timezone.utc)
    assert zertifikat_status(ablauf, jetzt=jetzt)["status"] == "LAEUFT_AB"
    assert zertifikat_status(ablauf, jetzt=jetzt, warnung_tage=7)["status"] == "GUELTIG"
    assert zertifikat_status(ablauf, jetzt=jetzt + timedelta(days=30))["status"] == "ABGELAUFEN"
    assert zertifikat_status(zertifikat_ablauf("kein Zertifikat"))["status"] == "UNBEKANNT"
    # fiskaly SIGN DE v2 liefert das Zertifikat als nacktes Base64-DER (TEST-Umgebung 23.12.2026)
    der = "".join(_zertifikat(datetime(2027, 1, 10, tzinfo=timezone.utc)).splitlines()[1:-1])
    assert zertifikat_ablauf(der) == datetime(2027, 1, 10, tzinfo=timezone.utc)
    assert zertifikat_ablauf("kein*base64") is None and zertifikat_ablauf("AAAA") is None

    fiskaly = Fiskaly()
    fiskaly.tss_state = "INITIALIZED"
    fiskaly.zertifikat = _zertifikat(datetime.now(timezone.utc) + timedelta(days=400))
    status = _provider(fiskaly).zertifikat(TSS)
    assert status["status"] == "GUELTIG" and status["resttage"] >= 398 and status["seriennummer"] == "SERIAL-TSS"


def _tar(**dateien: bytes) -> bytes:
    puffer = io.BytesIO()
    with tarfile.open(fileobj=puffer, mode="w") as archiv:
        for name, inhalt in dateien.items():
            eintrag = tarfile.TarInfo(name.replace("__", "."))
            eintrag.size = len(inhalt)
            archiv.addfile(eintrag, io.BytesIO(inhalt))
    return puffer.getvalue()


def test_tse_export_mit_der_zertifikaten_wie_fiskaly():
    """So sieht der echte fiskaly-Export aus (TEST, 23.12.2026): Zertifikatskette als ``<hash>_X509.der``."""
    datei = _tar(info__csv=b"a", **{"Unixt_1798060287_Sig-25_Log-Sys_initialize__log": b"x",
                                    "2d6140dd_X509__der": b"y"})
    assert pruefe_tse_export(datei)["gueltig"] is True


def test_tse_export_ausloesen_abfragen_und_pruefen(test_env):
    fiskaly = Fiskaly()
    fiskaly.export_datei = _tar(info__csv=b"a;b", **{"Unixt_1_Sig-1_Log-Tra__log": b"x", "K_X509__cer": b"y"})
    provider = _provider(fiskaly)

    angestossen = provider.request_export(ExportCommand(export_id="EXP-1", cash_register_id=TSS,
                                                        period_from=date(2026, 12, 1), period_to=date(2026, 12, 21),
                                                        export_type="tse"))
    (put,) = [a for a in fiskaly.aufrufe if a.method == "PUT"]
    assert put.url.path == f"/api/v2/tss/{TSS}/export/EXP-1" and json.loads(put.content) == {}
    assert int(put.url.params["start_date"]) == int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())
    assert int(put.url.params["end_date"]) == int(datetime(2026, 12, 22, tzinfo=timezone.utc).timestamp()) - 1
    assert angestossen.status == "PENDING" and angestossen.simulated is True

    assert provider.tse_export_status(TSS, "EXP-1")["state"] == "COMPLETED"
    pruefung = pruefe_tse_export(provider.tse_export_datei(TSS, "EXP-1"))
    assert pruefung == {"gueltig": True, "fehler": None, "dateien": 3, "protokolle": 1, "zertifikate": 1,
                        "info_csv": True}


@pytest.mark.parametrize(("datei", "fehler"), [
    (b"kein tar", "kein lesbares TAR"),
    (_tar(info__csv=b"a"), "keine Protokolldatei"),
    (_tar(**{"a__log": b"x", "K_X509__cer": b"y"}), "info.csv fehlt"),
], ids=["kein-tar", "ohne-protokoll", "ohne-info"])
def test_unvollstaendiger_tse_export_faellt_auf(datei, fehler):
    pruefung = pruefe_tse_export(datei)
    assert pruefung["gueltig"] is False and fehler in pruefung["fehler"]


def test_mock_und_swissbit_ohne_live_sind_testbetrieb(monkeypatch):
    monkeypatch.delenv("SWISSBIT_ENV", raising=False)
    assert SimulationProvider().umgebung == "MOCK"
    assert SwissbitProvider(gateway=False).umgebung == "TEST"
    monkeypatch.setenv("SWISSBIT_ENV", "LIVE")
    assert SwissbitProvider(gateway=True).umgebung == "LIVE"


def test_ausserbetriebnahme_nur_in_test(test_env, monkeypatch):
    fiskaly = Fiskaly()
    assert _provider(fiskaly).tss_ausser_betrieb(TSS, "123456")["zustand"] == "DISABLED"
    assert [(a.method, a.url.path) for a in fiskaly.aufrufe if a.url.path != "/api/v2/auth"] == [
        ("POST", f"/api/v2/tss/{TSS}/admin/auth"), ("PATCH", f"/api/v2/tss/{TSS}")]
    monkeypatch.setenv("FISKALY_ENV", "LIVE")
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(FiscalKonfigurationsfehler, match="nur fuer TEST"):
        _provider(Fiskaly(env="LIVE")).tss_ausser_betrieb(TSS, "123456")
