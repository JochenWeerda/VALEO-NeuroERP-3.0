"""TSE-Zertifikat in tse.csv der DSFinV-K, anbieterneutral (TSE-04 Nachtrag, 24.12.2026).

Der Export nimmt das Zertifikat aus der gespeicherten Transaktionsantwort, sonst vom Anbieter der eingerichteten TSE
(``FiscalProvider.tse_zertifikat``), und schreibt es als Base64 ohne PEM-Kopf in TSE_ZERTIFIKAT_I/II.
"""
import base64

import pytest
from datetime import datetime, timezone

from test_fiskaly_sign_de_v2 import TSS, Fiskaly, _provider, _zertifikat, test_env  # noqa: F401 - Fixture

from app.services.fiscalization import service as service_modul
from app.services.fiscalization.dsfinvk_quelle import DsfinvkQuelle
from app.services.fiscalization.providers import FiscalProviderError, SimulationProvider, zertifikat_base64

PEM = _zertifikat(datetime(2031, 1, 1, tzinfo=timezone.utc))
KOERPER = "".join(z for z in PEM.splitlines() if z and not z.startswith("-----"))


def test_zertifikat_wird_base64_ohne_kopf_und_umbrueche():
    assert zertifikat_base64(PEM) == KOERPER
    base64.b64decode(KOERPER, validate=True)
    # Base64-DER (fiskaly) bleibt, Leerraum faellt weg
    assert zertifikat_base64(f" {KOERPER[:40]}\n{KOERPER[40:]} ") == KOERPER
    for unbrauchbar in (None, "", "   ", "kein base64 !!", "-----BEGIN CERTIFICATE-----\n-----END CERTIFICATE-----"):
        assert zertifikat_base64(unbrauchbar) == ""


def test_anbieter_ohne_abfrageweg_liefert_nichts():
    assert SimulationProvider().tse_zertifikat(TSS) is None


def test_fiskaly_liefert_seriennummer_und_zertifikat_der_tss(test_env):  # noqa: F811
    fiskaly = Fiskaly()
    fiskaly.zertifikat = KOERPER
    assert _provider(fiskaly).tse_zertifikat(TSS) == {"seriennummer": "SERIAL-TSS", "zertifikat": KOERPER}
    fiskaly.zertifikat = None
    assert _provider(fiskaly).tse_zertifikat(TSS) is None


class _Anbieter:
    def __init__(self, antwort=None, fehler=None):
        self.antwort, self.fehler = antwort, fehler

    def tse_zertifikat(self, tss_id):
        if self.fehler:
            raise self.fehler
        return self.antwort


def _dienst(monkeypatch, config, anbieter):
    dienst = service_modul.FiscalizationService(None, "t")
    monkeypatch.setattr(dienst, "get_config", lambda: config)
    monkeypatch.setattr(service_modul.FiscalizationService, "_provider", staticmethod(lambda name: anbieter))
    return dienst


def test_dienst_sammelt_zertifikate_je_seriennummer_und_bleibt_ohne_antwort_leer(monkeypatch):
    eingerichtet = {"configured": True, "provider": "fiskaly", "cash_register_id": TSS}
    gut = _Anbieter({"seriennummer": "SN-1", "zertifikat": PEM})
    assert _dienst(monkeypatch, eingerichtet, gut).tse_zertifikate() == {"SN-1": PEM}
    assert _dienst(monkeypatch, eingerichtet, _Anbieter(fehler=FiscalProviderError("weg"))).tse_zertifikate() == {}
    assert _dienst(monkeypatch, eingerichtet, _Anbieter()).tse_zertifikate() == {}
    assert _dienst(monkeypatch, {"configured": False}, gut).tse_zertifikate() == {}


def test_quelle_nimmt_antwort_vor_anbieter_und_schreibt_base64():
    quelle = DsfinvkQuelle(None, "t", {"SN-1": PEM})
    tses: dict = {}
    quelle._tse({"serial_number": "SN-1", "provider_response": {"signature": {"algorithm": "ecdsa"}}}, tses)
    assert tses["SN-1"].zertifikat == KOERPER
    aus_antwort = "".join(KOERPER.split())[:200]
    quelle._tse({"serial_number": "SN-2", "provider_response": {"certificate": aus_antwort}}, tses)
    assert tses["SN-2"].zertifikat == aus_antwort
    quelle._tse({"serial_number": "SN-3", "provider_response": {}}, tses)
    assert tses["SN-3"].zertifikat == ""


def test_zu_langes_zertifikat_wird_nicht_still_gekuerzt():
    from app.core.exceptions import ValidationFailedError

    quelle = DsfinvkQuelle(None, "t", {"SN-L": "A" * 2004})
    with pytest.raises(ValidationFailedError, match="2000 Zeichen"):
        quelle._tse({"serial_number": "SN-L", "provider_response": {}}, {})
