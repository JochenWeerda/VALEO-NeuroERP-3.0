"""Sorte als Referenz aus dem Bundessortenamt und Gebuehren je Wirtschaftsjahr (K4b, ADR Punkte 24, 30, 32).
Nur synthetische BSA-Daten."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_bsa_upov import HEUTE, _provider
from test_katalog_register import _app, _sitzung

PBR = (
    "<000>1\r\n<190>DE\r\n<010>PBR SYN 00101\r\n<500>Hordeum vulgare L.\r\n<510>Wintergerste\r\n<511>HORDE_VUL\r\n"
    "<600>Probegerste\r\n<210>SYN 00101\r\n<610>20210601\r\n<665>20460601\r\n<730>Probezucht GmbH\r\n"
    "<731>Erika Beispielperson\r\n<733>Probezucht Rechte GmbH\r\n<740>Max Mustervertreter, Musterweg 1\r\n"
).encode("latin-1")


def _bsa(conn):
    from app.services.katalog import import_lauf

    db = _sitzung(conn)
    import_lauf.ausfuehren(db, TID, "bsa_sortenzulassung", "pruefer", provider=_provider(), synthetisch=True,
                           heute=HEUTE)
    import_lauf.ausfuehren(db, TID, "bsa_sortenschutz", "pruefer", provider=_provider(PBR, "bsa_sortenschutz"),
                           synthetisch=True, heute=HEUTE)
    eintraege = {}
    for quelle in ("bsa_sortenzulassung", "bsa_sortenschutz"):
        for e in import_lauf.eintraege(db, TID, quelle, suche="SYN", limit=20)["items"]:
            eintraege[e["externe_id"]] = e
    return db, eintraege


def test_wirtschaftsjahr_beginnt_am_ersten_juli():
    from app.services.katalog.sorten import wirtschaftsjahr

    assert wirtschaftsjahr(date(2026, 6, 30)) == "2025/26"
    assert wirtschaftsjahr(date(2026, 7, 1)) == "2026/27"
    assert wirtschaftsjahr(date(2099, 12, 31)) == "2099/00"


def test_sorte_aus_zulassung_anlegen_und_fortschreiben(verbindung):  # noqa: F811
    from app.services.katalog import sorten

    db, e = _bsa(verbindung)
    s = sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00001"]["id"], "pruefer")
    assert (s["variety_number"], s["name"], s["crop_type"], s["zulassungsjahr"], s["bsa_kennung"], s["upov_code"],
            s["bsa_status"], s["bsa_gueltig_bis"]) == (
        "SYN 00001", "Probegerste", "BARLEY", 2021, "NLI SYN 00001", "HORDE_VUL", "eingetragen", date(2031, 12, 31))
    verbindung.execute(text("UPDATE domain_shared.agrar_sorten SET reifezahl = 'mittel', crop_type = 'GERSTE' "
                            "WHERE id = :id"), {"id": s["id"]})
    wieder = sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00001"]["id"], "pruefer")
    assert wieder["id"] == s["id"]
    assert (wieder["reifezahl"], wieder["crop_type"]) == ("mittel", "GERSTE")  # gepflegte Felder bleiben

    zurueck = sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00002"]["id"], "pruefer")
    assert (zurueck["bsa_status"], zurueck["bsa_gueltig_bis"], zurueck["crop_type"]) == (
        "beendet (zurueckgezogen)", date(2024, 1, 31), None)


def test_vorhandene_sorte_ohne_kennung_wird_verknuepft(verbindung):  # noqa: F811
    from app.services.katalog import sorten

    db, e = _bsa(verbindung)
    verbindung.execute(text(
        "INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, aktiv, qualitaetsgruppe) "
        "VALUES ('sorte-hand-1', :t, 'H-1', 'Probegerste', true, 'B')"), {"t": TID})
    s = sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00001"]["id"], "pruefer")
    assert (s["id"], s["variety_number"], s["qualitaetsgruppe"], s["bsa_kennung"]) == (
        "sorte-hand-1", "H-1", "B", "NLI SYN 00001")


def test_sortenschutz_an_der_uebernommenen_sorte(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import sorten

    db, e = _bsa(verbindung)
    with pytest.raises(ValidationFailedError, match="zuerst aus der Sortenzulassung"):
        sorten.sorte_uebernehmen(db, TID, e["PBR SYN 00101"]["id"], "pruefer")
    sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00001"]["id"], "pruefer")
    s = sorten.sorte_uebernehmen(db, TID, e["PBR SYN 00101"]["id"], "pruefer")
    assert (s["sortenschutz_art"], s["schutzinhaber"]) == ("D", "Probezucht Rechte GmbH")
    zeile = verbindung.execute(text("SELECT row_to_json(s)::text FROM domain_shared.agrar_sorten s WHERE id = :id"),
                               {"id": s["id"]}).scalar_one()
    assert "Beispielperson" not in zeile and "Musterweg" not in zeile


def test_nur_bsa_eintraege_und_freie_nummer(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import import_lauf, sorten
    from test_katalog_register import _provider as bvl_provider

    db, e = _bsa(verbindung)
    import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=bvl_provider(), synthetisch=True, heute=HEUTE)
    bvl = import_lauf.eintraege(db, TID, "bvl_psm", suche="SYN001", limit=5)["items"][0]
    with pytest.raises(ValidationFailedError, match="nur Eintraege des Bundessortenamts"):
        sorten.sorte_uebernehmen(db, TID, bvl["id"], "pruefer")
    verbindung.execute(text("INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, aktiv) "
                            "VALUES ('sorte-x', :t, 'SYN 00003', 'Andere Sorte', true)"), {"t": TID})
    with pytest.raises(ValidationFailedError, match="Sortennummer SYN 00003 ist vergeben"):
        sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00003"]["id"], "pruefer")
    assert sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00003"]["id"], "pruefer",
                                    sortennummer="M-2026")["variety_number"] == "M-2026"


def test_gebuehren_je_wirtschaftsjahr(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import sorten

    db, e = _bsa(verbindung)
    s = sorten.sorte_uebernehmen(db, TID, e["NLI SYN 00001"]["id"], "pruefer")
    sorten.gebuehr_setzen(db, TID, s["id"], "2025/26", "pruefer", lizenzgebuehr_eur_dt=Decimal("4.10"),
                          nachbaugebuehr_eur_dt=Decimal("2.05"), ust_satz=Decimal("7"), quelle="Testliste 2025/26")
    sorten.gebuehr_setzen(db, TID, s["id"], "2026/27", "pruefer", lizenzgebuehr_eur_dt=Decimal("4.30"),
                          quelle="Testliste 2026/27")
    assert sorten.gebuehr_am(db, TID, s["id"], date(2026, 6, 30))["lizenzgebuehr_eur_dt"] == Decimal("4.1000")
    assert sorten.gebuehr_am(db, TID, s["id"], date(2026, 7, 1))["lizenzgebuehr_eur_dt"] == Decimal("4.3000")
    assert sorten.gebuehr_am(db, TID, s["id"], date(2027, 7, 1)) is None
    korrigiert = sorten.gebuehr_setzen(db, TID, s["id"], "2026/27", "pruefer", lizenzgebuehr_eur_dt=Decimal("4.35"),
                                       quelle="Testliste 2026/27, berichtigt")
    assert (korrigiert["lizenzgebuehr_eur_dt"], len(sorten.gebuehren(db, TID, s["id"]))) == (Decimal("4.3500"), 2)
    with pytest.raises(ValidationFailedError, match="Lizenz- oder Nachbaugebuehr"):
        sorten.gebuehr_setzen(db, TID, s["id"], "2027/28", "pruefer", quelle="leer")


def test_http_sorte_und_gebuehren(verbindung):  # noqa: F811
    from fastapi import Depends

    from app.api.v1.endpoints import agrar_sorten_referenz
    from app.core.security import require_bearer_token

    _db, e = _bsa(verbindung)
    agrar, lesen = _app(verbindung, "AGRAR_BEARBEITEN"), _app(verbindung)
    for client in (agrar, lesen):
        client.app.include_router(agrar_sorten_referenz.router, prefix="/api/v1",
                                  dependencies=[Depends(require_bearer_token)])
    pfad = f"/api/v1/stammdaten/katalog/eintraege/{e['NLI SYN 00001']['id']}/actions/sorte-uebernehmen"
    assert lesen.post(pfad, json={}).status_code == 403
    antwort = agrar.post(pfad, json={})
    assert antwort.status_code == 200, antwort.text
    sorte_id = antwort.json()["id"]
    rumpf = {"sorte_id": sorte_id, "wirtschaftsjahr": "2026/27", "lizenzgebuehr_eur_dt": "4.30",
             "quelle": "Testliste 2026/27"}
    assert agrar.post("/api/v1/stammdaten/sorten/gebuehren", json={**rumpf, "wirtschaftsjahr": "2026"}
                      ).status_code == 422
    assert agrar.post("/api/v1/stammdaten/sorten/gebuehren", json=rumpf).status_code == 201
    am = lesen.get(f"/api/v1/stammdaten/sorten/{sorte_id}/gebuehr-am", params={"tag": "2026-09-01"})
    assert am.status_code == 200 and am.json()["wirtschaftsjahr"] == "2026/27"
    assert lesen.get("/api/v1/stammdaten/sorten/gibt-es-nicht/gebuehr-am",
                     params={"tag": "2026-09-01"}).status_code == 404
    assert [g["sorte"] for g in lesen.get("/api/v1/stammdaten/sorten/gebuehren").json()] == ["Probegerste"]
