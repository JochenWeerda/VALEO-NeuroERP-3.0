"""Provider GS1/GDSN (K6): Catalogue Item Notification lesen, Datenminimierung, Sperre ohne Mitgliedsvertrag.

Die Testdatei ist synthetisch; echte GDSN-Daten sind lizenzpflichtig und gehoeren nicht ins Repository.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_register import _sitzung

DATEI = (Path(__file__).parent / "fixtures" / "katalog" / "gs1_gdsn_cin_synthetisch.xml").read_bytes()
HEUTE = date(2026, 12, 21)
GLN = "2000000999012"


def _provider(inhalt: bytes = DATEI):
    from app.services.katalog.provider_gs1_gdsn import Gs1GdsnProvider

    return Gs1GdsnProvider(holen=lambda: (inhalt, "2026-12-20"))


def _saetze(provider):
    return {s.externe_id: s for s in (provider.normalisieren(r, HEUTE) for r in provider.abrufen().saetze) if s}


def test_artikel_mit_verpackungsstufen_und_einheiten():
    provider = _provider()
    saetze = _saetze(provider)
    assert set(saetze) == {f"{GLN}-12000000000012-276", f"{GLN}-2000000000015-276", f"{GLN}-2000000000022-276"}
    kanister = saetze[f"{GLN}-2000000000015-276"]
    assert (kanister.eintragstyp, kanister.bezeichnung, kanister.status) == ("produkt", "SYN Blattduenger 5 l", "aktiv")
    assert kanister.daten == {
        "gtin": "2000000000015", "hersteller": "SYN Naehrstoff GmbH", "hersteller_nr": "SYN-100",
        "beschreibung": "Synthetischer Blattduenger im Kanister", "gebinde_menge": "5", "gebinde_einheit": "l",
        "verpackungseinheit": "Einzeleinheit",
        "gdsn": {"gln": GLN, "zielmarkt": "276", "marke": "SYNBLATT", "bruttogewicht": "6.4 kg"}}
    karton = saetze[f"{GLN}-12000000000012-276"].daten
    assert karton["verpackungseinheit"] == "Karton"
    assert karton["gdsn"]["enthaelt"] == [{"gtin": "2000000000015", "menge": "10"}]
    alt = saetze[f"{GLN}-2000000000022-276"]
    assert (alt.status, alt.gueltig_bis) == ("abgelaufen", date(2026, 6, 30))


def test_fehlerhafte_artikel_werden_gemeldet():
    provider = _provider()
    _saetze(provider)
    assert provider.anzahl_fehlerhaft == 1
    assert provider.fehlerhaft == ["GTIN 02000000000038: ungueltig"]


def test_ansprechpartner_erreichen_keinen_satz():
    from app.services.katalog.provider_gs1_gdsn import lesen

    assert b"Erika Beispielperson" in DATEI
    assert "Beispielperson" not in json.dumps(lesen(DATEI), ensure_ascii=False)


def test_unbrauchbare_nachrichten_sind_fehler():
    from defusedxml import EntitiesForbidden

    with pytest.raises(ValueError, match="keine GDSN"):
        _provider(b"<html>Wartung</html>").abrufen()
    with pytest.raises(ValueError, match="keine Artikel"):
        _provider(b"<m><catalogueItemNotification/></m>").abrufen()
    bombe = b'<!DOCTYPE m [<!ENTITY a "x">]><m><catalogueItemNotification>&a;</catalogueItemNotification></m>'
    with pytest.raises(EntitiesForbidden):
        _provider(bombe).abrufen()


def test_abruf_braucht_einrichtung_und_https(monkeypatch):
    from app.services.katalog.provider_gs1_gdsn import Gs1GdsnProvider

    monkeypatch.delenv("GS1_GDSN_URL", raising=False)
    monkeypatch.delenv("GS1_GDSN_TOKEN", raising=False)
    with pytest.raises(ValueError, match="nicht eingerichtet"):
        Gs1GdsnProvider().abrufen()
    monkeypatch.setenv("GS1_GDSN_URL", "http://pool.example.invalid/cin")
    monkeypatch.setenv("GS1_GDSN_TOKEN", "synthetisch")
    with pytest.raises(ValueError, match="https"):
        Gs1GdsnProvider().abrufen()


def test_http_abruf_ohne_weiterleitung(monkeypatch):
    import httpx

    from app.services.katalog import provider_gs1_gdsn as modul

    monkeypatch.setenv("GS1_GDSN_URL", "https://pool.example.invalid/cin")
    monkeypatch.setenv("GS1_GDSN_TOKEN", "synthetisch")
    anfragen = []

    def antworten(anfrage: httpx.Request) -> httpx.Response:
        anfragen.append(anfrage)
        if len(anfragen) == 1:
            return httpx.Response(200, content=DATEI, headers={"last-modified": "Sun, 20 Dec 2026 06:00:00 GMT"})
        return httpx.Response(302, headers={"location": "https://fremd.example.invalid/"})

    klient = httpx.Client(transport=httpx.MockTransport(antworten))
    monkeypatch.setattr(modul.httpx, "stream", klient.stream)
    assert modul.Gs1GdsnProvider().abrufen().stand == "Sun, 20 Dec 2026 06:00:00 GMT"
    assert anfragen[0].headers["authorization"] == "Bearer synthetisch"
    with pytest.raises(ValueError, match="Status 302"):
        modul.Gs1GdsnProvider().abrufen()
    assert len(anfragen) == 2  # der Zugang folgt keiner Weiterleitung


def test_echter_lauf_gesperrt_synthetischer_protokolliert(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import import_lauf, register

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        import_lauf.ausfuehren(db, TID, "gs1_gdsn", "pruefer", provider=_provider(), heute=HEUTE)
    with pytest.raises(ValidationFailedError, match="Rechte nicht geklaert"):
        register.freischalten(db, TID, "gs1_gdsn", "pruefer", nutzungsrecht_bestaetigt=True)
    erster = import_lauf.ausfuehren(db, TID, "gs1_gdsn", "pruefer", provider=_provider(), synthetisch=True, heute=HEUTE)
    assert (erster["status"], erster["anzahl_neu"], erster["anzahl_fehlerhaft"]) == ("fertig", 3, 1)
    zweiter = import_lauf.ausfuehren(db, TID, "gs1_gdsn", "pruefer", provider=_provider(), synthetisch=True,
                                     heute=HEUTE)
    assert zweiter["status"] == "unveraendert"
