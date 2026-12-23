"""Kassenmeldung nach Paragraf 146a Abs. 4 AO (ADR-FIN-CASH-001): Datensatz, Pflichtangaben, Frist, Status."""
from __future__ import annotations

from datetime import date

import pytest

from app.services.fiscalization.meldung import PFLICHT, kassenmeldung, monat_spaeter


class _Ergebnis:
    def __init__(self, wert):
        self.wert = wert

    def one(self):
        return self.wert

    def scalar(self):
        return self.wert


class _Sitzung:
    """Antwortet auf die zwei Abfragen der Meldung: Mandant (Name, Einstellungen) und Seriennummer der TSE."""

    def __init__(self, einstellungen: dict, seriennummer: str | None = "TSE-SN-1"):
        self.einstellungen, self.seriennummer = einstellungen, seriennummer

    def execute(self, sql, _params):
        if "domain_shared.tenants" in str(sql):
            return _Ergebnis(("Synthetik Landhandel eG", self.einstellungen))
        return _Ergebnis(self.seriennummer)


MANDANT = {"anschrift": {"strasse": "Hofweg 1", "plz": "26000", "ort": "Probedorf"}, "steuernummer": "SYN-1"}
VOLLSTAENDIG = {"hersteller": "Synthetik GmbH", "modell": "Kasse 1", "seriennummer": "K-1",
                "tse_bsi_zertifizierungs_id": "BSI-K-TR-0000-2026", "anschaffung": "2026-12-01"}


def _konfig(meldung: dict | None = None, provider: str = "fiskaly") -> dict:
    return {"provider": provider, "cash_register_id": "tss-1", "client_id": "client-1",
            "settings": {"meldung": meldung or {}}}


def _meldung(meldung=None, *, umgebung="LIVE", heute=date(2026, 12, 23), mandant=MANDANT, **kw):
    return kassenmeldung(_Sitzung(mandant, **kw), "t", _konfig(meldung), umgebung=umgebung, heute=heute)


@pytest.mark.parametrize(("tag", "frist"), [
    (date(2026, 12, 1), date(2027, 1, 1)),
    (date(2027, 1, 31), date(2027, 2, 28)),
    (date(2028, 1, 31), date(2028, 2, 29)),
    (date(2026, 12, 31), date(2027, 1, 31)),
])
def test_frist_ein_monat_nach_dem_anlass(tag, frist):
    assert monat_spaeter(tag) == frist


def test_vollstaendige_meldung_ist_zu_melden_mit_frist():
    m = _meldung(VOLLSTAENDIG)
    assert (m["status"], m["anlass"], m["frist"], m["fehlende_angaben"]) == (
        "zu_melden", "Anschaffung", date(2027, 1, 1), [])
    d = m["datensatz"]
    assert d["unternehmen"] == {"name": "Synthetik Landhandel eG", "steuernummer": "SYN-1"}
    assert d["sicherheitseinrichtung"] == {"art": "Cloud-TSE", "bsi_zertifizierungs_id": "BSI-K-TR-0000-2026",
                                           "seriennummer": "TSE-SN-1"}
    assert d["aufzeichnungssystem"]["software"] == "VALEO NeuroERP"


def test_frist_verstrichen_ist_ueberfaellig_und_meldung_schliesst_ab():
    assert _meldung(VOLLSTAENDIG, heute=date(2027, 1, 2))["status"] == "ueberfaellig"
    assert _meldung(VOLLSTAENDIG | {"gemeldet_am": "2026-12-20"}, heute=date(2027, 3, 1))["status"] == "gemeldet"


def test_ausserbetriebnahme_ist_eine_eigene_meldung():
    alt = VOLLSTAENDIG | {"gemeldet_am": "2026-12-10", "ausserbetriebnahme": "2027-03-15"}
    m = _meldung(alt, heute=date(2027, 3, 20))
    assert (m["status"], m["anlass"], m["frist"]) == ("zu_melden", "Ausserbetriebnahme", date(2027, 4, 15))
    assert _meldung(alt | {"gemeldet_am": "2027-03-16"}, heute=date(2027, 3, 20))["status"] == "gemeldet"


def test_fehlende_angaben_werden_benannt():
    m = _meldung({}, mandant={}, seriennummer=None)
    assert m["status"] == "unvollstaendig"
    # Name kommt aus dem Mandanten, die Art der TSE aus dem Provider, die Seriennummer der Kasse ersatzweise aus der
    # Client-ID; alles andere fehlt.
    vorhanden = {"Name des Unternehmens", "Art der TSE", "Seriennummer des Kassensystems"}
    assert m["fehlende_angaben"] == [titel for _, _, titel in PFLICHT if titel not in vorhanden]
    ohne_provider = kassenmeldung(_Sitzung({}, seriennummer=None), "t", _konfig({}, provider="simulation"),
                                  umgebung="LIVE", heute=date(2026, 12, 23))
    assert "Art der TSE" in ohne_provider["fehlende_angaben"]


def test_mock_und_sandbox_sind_nicht_meldepflichtig():
    for umgebung in ("MOCK", "TEST"):
        assert _meldung(VOLLSTAENDIG, umgebung=umgebung)["status"] == "nicht_meldepflichtig"


def test_angaben_des_providers_fuellen_luecken_angaben_des_mandanten_gehen_vor():
    ohne_bsi = {k: v for k, v in VOLLSTAENDIG.items() if k != "tse_bsi_zertifizierungs_id"}
    m = kassenmeldung(_Sitzung(MANDANT, seriennummer=None), "t", _konfig(ohne_bsi), umgebung="LIVE",
                      tse={"seriennummer": "AUS-TSS", "bsi_zertifizierung": "BSI-K-TR-1111-2026"},
                      heute=date(2026, 12, 23))
    tse = m["datensatz"]["sicherheitseinrichtung"]
    assert (tse["seriennummer"], tse["bsi_zertifizierungs_id"], m["status"]) == (
        "AUS-TSS", "BSI-K-TR-1111-2026", "zu_melden")
    eigene = kassenmeldung(_Sitzung(MANDANT), "t", _konfig(VOLLSTAENDIG | {"tse_seriennummer": "EIGEN"}),
                           umgebung="LIVE", tse={"seriennummer": "AUS-TSS"}, heute=date(2026, 12, 23))
    assert eigene["datensatz"]["sicherheitseinrichtung"]["seriennummer"] == "EIGEN"
