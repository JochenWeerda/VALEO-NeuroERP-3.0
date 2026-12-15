"""Artikelsperre: ein Zustand, eine Geschichte, Wirkung im Beleg (Plan 15.12.2026, Paket 2.1), gegen den Pruefstand."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from test_beleg_artikel import TID, _bestand, verbindung  # noqa: F401 - Fixture und Bestand wiederverwenden


@pytest.fixture()
def sitzung(verbindung):  # noqa: F811
    from sqlalchemy.orm import Session

    _bestand(verbindung)
    return Session(bind=verbindung)


def _nummern(sitzung, eingabe="BA-47") -> list[str]:
    from app.services.beleg_artikel import suche_artikel

    return [z["nummer"] for z in suche_artikel(sitzung, TID, eingabe, 25)]


def test_sperre_wirkt_in_auswahl_und_vorbelegung_und_steht_in_der_geschichte(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.services import compliance_artikel_sperre as artikel_sperre
    from app.services.beleg_artikel import vorbelegung

    assert _nummern(sitzung) == ["BA-4711", "BA-4712"]
    artikel_sperre.sperren(sitzung, TID, "art-t1", sperrgrund="MYKOTOXIN", bemerkung="DON ueber Grenzwert",
                           akteur="qs@test")
    assert _nummern(sitzung) == ["BA-4712"]  # die Auswahl bietet ihn nicht mehr an
    with pytest.raises(ValidationFailedError, match="BA-4711 ist gesperrt \\(MYKOTOXIN\\)"):
        vorbelegung(sitzung, TID, "sales_order", "BA-4711", None)
    assert artikel_sperre.aktive_sperre(sitzung, TID, "art-t1")["sperrgrund"] == "MYKOTOXIN"

    artikel_sperre.aufheben(sitzung, TID, "art-t1", akteur="qs@test", bemerkung="Nachanalyse in Ordnung")
    assert _nummern(sitzung) == ["BA-4711", "BA-4712"]
    assert vorbelegung(sitzung, TID, "sales_order", "BA-4711", None)["article_number"] == "BA-4711"
    geschichte = artikel_sperre.geschichte(sitzung, TID, "art-t1")
    assert [(g["aktion"], g["operator"]) for g in geschichte] == [("SPERRE", "qs@test"), ("FREIGABE", "qs@test")]
    assert geschichte[0]["grund"] == "MYKOTOXIN: DON ueber Grenzwert"


def test_befristung_storno_und_fehlerfaelle(sitzung):
    from app.core.exceptions import ValidationFailedError
    from app.services import compliance_artikel_sperre as artikel_sperre

    artikel_sperre.sperren(sitzung, TID, "art-t2", sperrgrund="MANUELL", akteur="qs@test",
                           gesperrt_bis=date.today() - timedelta(days=1))
    assert artikel_sperre.aktive_sperre(sitzung, TID, "art-t2") is None  # abgelaufen = frei
    assert "BA-4712" in _nummern(sitzung)
    assert [s["artikel_id"] for s in artikel_sperre.liste(sitzung, TID)] == []

    artikel_sperre.sperren(sitzung, TID, "art-t2", sperrgrund="QUALITAET", akteur="qs@test")
    assert [s["sperrgrund"] for s in artikel_sperre.liste(sitzung, TID)] == ["QUALITAET"]
    artikel_sperre.aufheben(sitzung, TID, "art-t2", akteur="qs@test", storno=True, bemerkung="Irrtum")
    assert [g["aktion"] for g in artikel_sperre.geschichte(sitzung, TID, "art-t2")] == ["SPERRE", "SPERRE", "STORNO"]

    with pytest.raises(ValidationFailedError, match="nicht gesperrt"):
        artikel_sperre.aufheben(sitzung, TID, "art-t2", akteur="qs@test")
    with pytest.raises(ValidationFailedError, match="Sperrgrund"):
        artikel_sperre.sperren(sitzung, TID, "art-t2", sperrgrund="LAUNE", akteur="qs@test")
    with pytest.raises(ValidationFailedError, match="nicht bekannt"):
        artikel_sperre.sperren(sitzung, "00000000-0000-0000-0000-00000000beef", "art-t2", sperrgrund="MANUELL",
                               akteur="qs@test")


class _Anfrage:
    """Request mit geprueften Claims, wie ``require_bearer_token`` sie ablegt."""

    def __init__(self, sub: str | None = "qs@test") -> None:
        self.state = type("Zustand", (), {"token_claims": {"sub": sub} if sub else {}})()


def test_beide_endpunktfamilien_fuehren_in_denselben_dienst(verbindung):  # noqa: F811
    """POST /artikel-sperre und POST /artikel/{id}/sperre schreiben denselben Zustand und dieselbe Geschichte."""
    import asyncio

    from fastapi import HTTPException
    from sqlalchemy.orm import Session

    from app.api.v1.endpoints import compliance as api

    _bestand(verbindung)
    db = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    gesperrt = asyncio.run(api.sperre_artikel(
        api.ArtikelSperreIn(artikel_id="art-t1", sperrgrund="QUALITAET", gesperrt_bis=date.today() + timedelta(days=5),
                            bemerkung="Feuchte", nachweis_ref="LAB-1"), _Anfrage(), TID, db))
    assert (gesperrt["status"], gesperrt["sperrgrund"], gesperrt["gesperrt_bis"]) == (
        "AKTIV", "QUALITAET", (date.today() + timedelta(days=5)).isoformat())
    status = asyncio.run(api.get_artikel_sperre("art-t1", TID, db))
    assert (status["gesperrt"], status["bemerkung"]) == (True, "Feuchte")
    assert [s["artikel_id"] for s in asyncio.run(api.list_artikel_sperren("QUALITAET", TID, db))["items"]] == ["art-t1"]
    frei = asyncio.run(api.freigabe_artikel("art-t1", api.ArtikelFreigabeIn(bemerkung="ok"), _Anfrage(), TID, db))
    assert (frei["status"], frei["aktion"]) == ("AUFGEHOBEN", "FREIGABE")
    assert asyncio.run(api.get_artikel_sperre("art-t1", TID, db)) == {
        "artikel_id": "art-t1", "gesperrt": False, "sperrgrund": None}

    # Audit-Familie: Freitext wird MANUELL mit Bemerkung, ein bekannter Code bleibt der Code.
    manuell = api.sperre_artikel_audit("art-t2", api.SperreIn(grund="Etikett fehlt"), _Anfrage(), TID, db)
    assert (manuell["sperrgrund"], manuell["bemerkung"]) == ("MANUELL", "Etikett fehlt")
    storno = api.storno_artikel_sperre("art-t2", api.SperreStornoIn(grund="Fehlbuchung"), _Anfrage(), TID, db)
    assert storno["aktion"] == "STORNO"
    code = api.sperre_artikel_audit("art-t2", api.SperreIn(grund=" mykotoxin "), _Anfrage(), TID, db)
    assert (code["sperrgrund"], code["bemerkung"]) == ("MYKOTOXIN", None)
    api.freigabe_artikel_audit("art-t2", api.FreigabeIn(bemerkung="Nachanalyse"), _Anfrage(), TID, db)
    assert api.get_artikel_sperre_audit("art-t2", TID, db)["count"] >= 4

    with pytest.raises(HTTPException) as fehler:  # unbekannter Grund
        asyncio.run(api.sperre_artikel(api.ArtikelSperreIn(artikel_id="art-t1", sperrgrund="ERFUNDEN"),
                                       _Anfrage(), TID, db))
    assert fehler.value.status_code == 422
    with pytest.raises(HTTPException) as fehler:  # nichts zum Aufheben
        api.freigabe_artikel_audit("art-t1", api.FreigabeIn(), _Anfrage(), TID, db)
    assert fehler.value.status_code == 404
    with pytest.raises(HTTPException) as fehler:  # ohne gepruefte Identitaet nicht zurechenbar
        api.sperre_artikel_audit("art-t1", api.SperreIn(grund="QUALITAET"), _Anfrage(None), TID, db)
    assert fehler.value.status_code == 403
