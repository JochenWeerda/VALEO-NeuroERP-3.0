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
