"""Provider Bundessortenamt (UPOV-Format) K4a: Lesen in Latin-1, Datenminimierung nach Punkt 32, Status aus
Eintragung und Ende, Import als protokollierter Lauf. Die Testdatei ist synthetisch; echte BSA-Dateien enthalten
Namen natuerlicher Personen und gehoeren nicht ins Repository."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_register import _sitzung

DATEI = (Path(__file__).parent / "fixtures" / "katalog" / "bsa_nli_synthetisch.sgml").read_bytes()
HEUTE = date(2026, 12, 15)


def _provider(inhalt: bytes = DATEI, quelle: str = "bsa_sortenzulassung"):
    from app.services.katalog.provider_bsa_upov import BsaUpovProvider

    return BsaUpovProvider(quelle, holen=lambda: (inhalt, "Tue, 01 Dec 2026 06:00:00 GMT"))


def test_fixture_ist_latin1_mit_crlf():
    assert b"\r\n" in DATEI and "Weißklee".encode("latin-1") in DATEI
    with pytest.raises(UnicodeDecodeError):
        DATEI.decode("utf-8")


def test_lesen_verwirft_personenbezogene_felder():
    from app.services.katalog.provider_bsa_upov import lesen

    saetze = lesen(DATEI)
    assert [s["register"] for s in saetze] == ["NLI SYN 00001", "NLI SYN 00002", "NLI SYN 00003", "NLI SYN 00004"]
    alles = json.dumps(saetze, ensure_ascii=False)
    for verboten in ("Erika Beispielperson", "Mustervertreter", "Musterweg", "AT NLI"):
        assert verboten not in alles  # <731>, <740>, <310> erreichen nie einen Satz
    erster = saetze[0]
    assert (erster["antragsteller"], erster["erhalter"], erster["art"]) == (["Probezucht GmbH"], ["Probezucht GmbH"],
                                                                         "Wintergerste")
    assert saetze[1]["art"] == "Weißklee" and saetze[1]["bezeichnung_vorgeschlagen"] == "20220510 Probeklee Süß"
    assert erster["zuechter_referenz"] == "PZ 17-204"  # <600> ist der Zuchtstamm, nicht die Sortenbezeichnung
    assert lesen(DATEI.replace(b"\r\n", b"\n")) == saetze  # Zeilenende egal


def test_normalisieren_status_und_daten():
    provider = _provider()
    roh = provider.abrufen()
    assert roh.stand == "Tue, 01 Dec 2026 06:00:00 GMT"
    saetze = {s.externe_id: s for s in (provider.normalisieren(r, HEUTE) for r in roh.saetze)}
    gerste = saetze["NLI SYN 00001"]
    assert (gerste.eintragstyp, gerste.bezeichnung, gerste.status, gerste.gueltig_bis) == (
        "sorte", "Probegerste", "aktiv", date(2031, 12, 31))
    assert (gerste.daten["bsa_status"], gerste.daten["eingetragen_am"], gerste.daten["bsa_nr"],
            gerste.daten["bezeichnung_genehmigt_am"], gerste.daten["upov_code"]) == (
        "eingetragen", "2021-04-15", "SYN 00001", "2021-03-01", "HORDE_VUL")
    assert (gerste.daten["sorte"], gerste.daten["zuechter_referenz"], gerste.daten["bezeichnung_vorgeschlagen_am"]) == (
        "Probegerste", "PZ 17-204", "2020-01-15")
    klee = saetze["NLI SYN 00002"]
    assert klee.bezeichnung == "Probeklee Süß"  # nur vorgeschlagen, trotzdem vor dem Zuchtstamm
    assert (klee.status, klee.gueltig_bis, klee.daten["bsa_status"], klee.daten["ende_grund"]) == (
        "widerrufen", date(2024, 1, 31), "beendet (zurueckgezogen)", "zurueckgezogen")
    mais = saetze["NLI SYN 00003"]
    assert mais.bezeichnung == "SYN-Z 2026"  # ohne Bezeichnung bleibt nur der Zuchtstamm
    assert (mais.status, mais.daten["bsa_status"], mais.gueltig_bis) == ("aktiv", "beantragt", None)
    hafer = saetze["NLI SYN 00004"]
    assert (hafer.status, hafer.daten["bsa_status"]) == ("abgelaufen", "abgelaufen")


def test_leere_oder_fremde_datei_ist_ein_fehler():
    with pytest.raises(ValueError, match="keine Saetze"):
        _provider(b"<html>Wartung</html>").abrufen()
    from app.services.katalog.provider_bsa_upov import BsaUpovProvider

    with pytest.raises(ValueError, match="Unbekannter BSA-Datensatz"):
        BsaUpovProvider("bsa_sorten")


def test_import_als_lauf_und_versionserkennung(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    assert {"bsa_sortenzulassung", "bsa_sortenschutz"} <= set(import_lauf.PROVIDER)
    erster = import_lauf.ausfuehren(db, TID, "bsa_sortenzulassung", "pruefer", provider=_provider(), synthetisch=True,
                                    heute=HEUTE)
    assert (erster["status"], erster["anzahl_neu"]) == ("fertig", 4)
    zweiter = import_lauf.ausfuehren(db, TID, "bsa_sortenzulassung", "pruefer", provider=_provider(),
                                     synthetisch=True, heute=HEUTE)
    assert zweiter["status"] == "unveraendert"
    eintraege = {e["externe_id"]: e for e in import_lauf.eintraege(db, TID, "bsa_sortenzulassung", suche="SYN",
                                                                     limit=10)["items"]}
    assert eintraege["NLI SYN 00002"]["status"] == "widerrufen"
    assert "Beispielperson" not in json.dumps(eintraege, ensure_ascii=False, default=str)
