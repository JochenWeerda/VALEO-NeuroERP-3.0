"""Sorteneigenschaften aus der Beschreibenden Sortenliste (K4c): Spaltenleser, Provider, Zuordnung zur Sorte.
Die PDF-Testdatei entsteht synthetisch (``tests/sortenliste_synthetisch.py``); echte Listen gehoeren nicht ins Repo."""
from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from sortenliste_synthetisch import lwk_standard, standard
from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_bsa_upov import HEUTE
from test_katalog_bsa_upov import _provider as bsa_provider
from test_katalog_register import _app, _sitzung


def _lwk(inhalt: bytes | None = None):
    from app.services.katalog.provider_lwk_lsv import LwkLsvProvider

    return LwkLsvProvider(holen=lambda: [("1057_Wintergerste", "lsv_gw.pdf", inhalt or lwk_standard(), None)])


def _bsl(inhalt: bytes | None = None):
    from app.services.katalog.provider_bsl import BslProvider

    return BslProvider(holen=lambda: [("getreide", 2026, inhalt or standard(), "Mon, 02 Mar 2026 08:00:00 GMT")])


def test_spaltenleser_liest_gedrehte_koepfe_und_abschnitte():
    from app.services.katalog.pdf_spalten import lesen
    from app.services.katalog.provider_bsl import ABSCHNITT

    zeilen = lesen(standard(), abschnitt=ABSCHNITT)
    assert [(z.abschnitt.split(" ")[0], z.schluessel) for z in zeilen] == [
        ("Wintergerste", "neu Probegerste"), ("Wintergerste", "Musterkorn*"), ("Wintergerste", "Leerprobe"),
        ("Phazelie", "Probegerste")]
    assert zeilen[0].werte == {"Reife": "5", "Lager": "3", "Netzflecken": "4", "Kornertrag Stufe 1": "8",
                               "2024": "107"}


def test_provider_normalisiert_merkmale():
    provider = _bsl()
    roh = provider.abrufen()
    assert roh.stand == "getreide 2026 (Mon, 02 Mar 2026 08:00:00 GMT)"
    saetze = {s.externe_id: s for s in (provider.normalisieren(r, HEUTE) for r in roh.saetze)}
    assert set(saetze) == {"BSL Wintergerste mehrzeilig | Probegerste", "BSL Wintergerste mehrzeilig | Musterkorn",
                           "BSL Phazelie | Probegerste"}  # Leerprobe ohne Noten entfaellt
    gerste = saetze["BSL Wintergerste mehrzeilig | Probegerste"]
    assert (gerste.eintragstyp, gerste.bezeichnung, gerste.daten["neu"], gerste.daten["art_botanisch"]) == (
        "sorteneigenschaft", "Probegerste", True, "Hordeum vulgare L. sensu lato")
    assert gerste.daten["merkmale"] == {"Reife": "5", "Lager": "3", "Netzflecken": "4", "Kornertrag Stufe 1": "8"}
    assert "Netzflecken" not in saetze["BSL Wintergerste mehrzeilig | Musterkorn"].daten["merkmale"]  # "-"


def test_fremdes_pdf_ist_ein_fehler():
    from reportlab.pdfgen import canvas
    import io

    puffer = io.BytesIO()
    c = canvas.Canvas(puffer)
    c.drawString(40, 700, "Wartungsseite")
    c.showPage()
    c.save()
    with pytest.raises(ValueError, match="keine Sortenuebersicht"):
        _bsl(puffer.getvalue()).abrufen()


def test_eigenschaften_zur_sorte_nach_art(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf, sorten

    db = _sitzung(verbindung)
    assert "bsa_sorten" in import_lauf.PROVIDER
    lauf = import_lauf.ausfuehren(db, TID, "bsa_sorten", "pruefer", provider=_bsl(), synthetisch=True, heute=HEUTE)
    assert (lauf["status"], lauf["anzahl_neu"]) == ("fertig", 3)
    import_lauf.ausfuehren(db, TID, "bsa_sortenzulassung", "pruefer", provider=bsa_provider(), synthetisch=True,
                           heute=HEUTE)
    zulassung = import_lauf.eintraege(db, TID, "bsa_sortenzulassung", suche="SYN 00001", limit=1)["items"][0]
    gerste = sorten.sorte_uebernehmen(db, TID, zulassung["id"], "pruefer")
    zeilen = sorten.eigenschaften(db, TID, gerste["id"])
    assert {(z["merkmal"], z["wert"]) for z in zeilen} == {("Reife", "5"), ("Lager", "3"), ("Netzflecken", "4"),
                                                          ("Kornertrag Stufe 1", "8")}
    assert {(z["art"], z["jahr"], z["quelle"], z["neu"], z["synthetisch"]) for z in zeilen} == {
        ("Wintergerste mehrzeilig", 2026, "bsa_sorten", True, True)}  # Phazelie "Probegerste" gehoert nicht dazu

    verbindung.execute(text("INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, aktiv) "
                            "VALUES ('sorte-ohne-art', :t, 'H-2', 'probegerste', true)"), {"t": TID})
    ohne_art = sorten.eigenschaften(db, TID, "sorte-ohne-art")
    assert {z["art"] for z in ohne_art} == {"Wintergerste mehrzeilig", "Phazelie"}  # ohne Art: beide zeigen
    assert sorten.eigenschaften(db, TID, gerste["id"])[0]["skala"] == "1-9"


def test_http_eigenschaften(verbindung):  # noqa: F811
    from fastapi import Depends

    from app.api.v1.endpoints import agrar_sorten_referenz
    from app.core.security import require_bearer_token
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    import_lauf.ausfuehren(db, TID, "bsa_sorten", "pruefer", provider=_bsl(), synthetisch=True, heute=HEUTE)
    verbindung.execute(text("INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, aktiv, "
                            "art_botanisch) VALUES ('sorte-http', :t, 'H-3', 'Musterkorn', true, 'Hordeum vulgare L.')"),
                       {"t": TID})
    client = _app(verbindung)
    client.app.include_router(agrar_sorten_referenz.router, prefix="/api/v1",
                              dependencies=[Depends(require_bearer_token)])
    antwort = client.get("/api/v1/stammdaten/sorten/sorte-http/eigenschaften")
    assert antwort.status_code == 200, antwort.text
    assert sorted(z["merkmal"] for z in antwort.json()) == ["Kornertrag Stufe 1", "Lager", "Reife"]
    assert client.get("/api/v1/stammdaten/sorten/gibt-es-nicht/eigenschaften").status_code == 404
    assert "Mustervertreter" not in json.dumps(antwort.json())


def test_lwk_empfehlungen_vorspalten_und_noten():
    provider = _lwk()
    roh = provider.abrufen()
    assert roh.stand == "1057_Wintergerste: lsv_gw.pdf"
    saetze = {s.bezeichnung: s for s in (provider.normalisieren(r, HEUTE) for r in roh.saetze)}
    gerste, korn = saetze["Probegerste"], saetze["Musterkorn"]
    assert gerste.externe_id == "LSV Niedersachsen Wintergerste 2025 | Probegerste"
    assert gerste.daten["empfehlungen"] == {"Marsch": "x", "Lehmstandorte Nordwest": "(x)"}  # zweizeiliger Kopf
    assert gerste.daten["merkmale"] == {"Mehltau": "+ +", "Netzflecken": "o", "Rhynchosporium": "-"}
    assert (gerste.daten["resistenz"], gerste.daten["reife"], gerste.daten["eingetragen_seit"],
            gerste.daten["vertrieb"], gerste.daten["vermehrung_nds_ha"], gerste.daten["vermehrung_d_ha"]) == (
        "2xGMV", "m", "2022", "Probezucht", 12, 340)
    assert (korn.daten["hybrid"], korn.daten["vorlaeufig"], korn.daten["vermehrung_nds_ha"],
            korn.daten["empfehlungen"]) == (True, True, None, {"Lehmstandorte Nordwest": "P"})
    assert gerste.daten["art_botanisch"] == "Hordeum vulgare L." and gerste.daten["region"] == "Niedersachsen"


def test_lwk_ohne_eigenschaftstabelle_ist_ein_fehler():
    with pytest.raises(ValueError, match="Eigenschaften der Sorten"):
        _lwk(standard()).abrufen()


def test_eigenschaften_bundesweit_und_regional(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf, sorten

    db = _sitzung(verbindung)
    assert "lwk_sortenempfehlung" in import_lauf.PROVIDER
    import_lauf.ausfuehren(db, TID, "bsa_sorten", "pruefer", provider=_bsl(), synthetisch=True, heute=HEUTE)
    lauf = import_lauf.ausfuehren(db, TID, "lwk_sortenempfehlung", "pruefer", provider=_lwk(), synthetisch=True,
                                  heute=HEUTE)
    assert (lauf["status"], lauf["anzahl_neu"]) == ("fertig", 2)
    verbindung.execute(text("INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, aktiv, "
                            "art_botanisch) VALUES ('sorte-beide', :t, 'H-4', 'Probegerste', true, "
                            "'Hordeum vulgare L.')"), {"t": TID})
    zeilen = sorten.eigenschaften(db, TID, "sorte-beide")
    regional = {(z["merkmal"], z["wert"]) for z in zeilen if z["region"] == "Niedersachsen"}
    assert {("Empfehlung Marsch", "x"), ("Empfehlung Lehmstandorte Nordwest", "(x)"), ("Reife", "m"),
            ("Resistenzen", "2xGMV"), ("Mehltau", "+ +")} <= regional
    bund = {(z["merkmal"], z["wert"]) for z in zeilen if z["region"] == "Deutschland"}
    assert ("Kornertrag Stufe 1", "8") in bund and not any(m.startswith("Empfehlung") for m, _ in bund)
    assert [z["jahr"] for z in zeilen] == sorted((z["jahr"] for z in zeilen), reverse=True)  # neueste Liste zuerst
