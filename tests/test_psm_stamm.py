"""Regulatorischer PSM-Stamm, historisiert je Datenstand (ADR artikelvarianten-katalogquellen-20261215, Punkt 33;
Schritt A4a, 17.12.2026).

Zwei synthetische BVL-Staende: Im zweiten aendert sich eine Aufwandmenge, ein Mittel laeuft ab (nur noch in
MITTEL_ABGELAUFEN, ohne Anwendungen) und ein neues kommt hinzu. Der Stamm beantwortet beide Staende, ohne etwas zu
ueberschreiben. Alle Daten sind erfunden (Kennnummern SYN..., keine echten Mittel).
"""
from __future__ import annotations

import copy
from datetime import date

import pytest

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Fixture wiederverwenden

STAND_1 = {
    "stand": [{"datum": "2026-10-31T23:00:00Z", "m_row$$": "x1"}],  # 01.11.2026 in deutscher Zeit
    "mittel": [
        {"kennr": "SYN001-00", "mittelname": "Synthofungin", "zul_ende": "2030-12-31T00:00:00Z", "m_row$$": "a"},
        {"kennr": "SYN002-00", "mittelname": "Synthoherb", "zul_ende": "2026-11-30T00:00:00Z", "m_row$$": "b"},
    ],
    "mittel_abgelaufen": [],
    "wirkstoff": [{"wirknr": "W1", "wirkstoffname": "Synthazol", "genehmigt": "J"},
                  {"wirknr": "W2", "wirkstoffname": "Probenat", "genehmigt": "J"}],
    "wirkstoff_gehalt": [{"kennr": "SYN001-00", "wirknr": "W1", "wirkvar": "1", "gehalt_rein": 250,
                          "gehalt_einheit": "g/l"},
                         {"kennr": "SYN002-00", "wirknr": "W2", "wirkvar": "1", "gehalt_rein": 100,
                          "gehalt_einheit": "g/l"}],
    "awg": [{"awg_id": "SYN001-00/00-001", "kennr": "SYN001-00", "anwendungsbereich": "Ackerbau"},
            {"awg_id": "SYN002-00/00-001", "kennr": "SYN002-00", "anwendungsbereich": "Ackerbau"}],
    "awg_kultur": [{"awg_id": "SYN001-00/00-001", "kultur": "TRZAW", "ausgenommen": "N", "sortier_nr": 1},
                   {"awg_id": "SYN002-00/00-001", "kultur": "HORVW", "ausgenommen": "N", "sortier_nr": 1}],
    "awg_schadorg": [{"awg_id": "SYN001-00/00-001", "schadorg": "SEPTTR", "ausgenommen": "N", "sortier_nr": 1}],
    "awg_aufwand": [{"awg_id": "SYN001-00/00-001", "sortier_nr": 1, "m_aufwand": 1.0, "m_aufwand_einheit": "l/ha"}],
    "awg_wartezeit": [{"awg_id": "SYN001-00/00-001", "awg_wartezeit_nr": 7, "kultur": "TRZAW",
                       "gesetzt_wartezeit": 35}],
    "auflagen": [{"ebene": "SYN001-00/00-001", "auflagenr": 1, "auflage": "NW605"},
                 {"ebene": "SYN001-00", "auflagenr": 2, "auflage": "SB001"}],
    "ghs_gefahrenhinweise": [{"kennr": "SYN001-00", "gefahrenhinweis": "H410"}],
    "kode": [{"kodeliste": 1, "kode": "TRZAW", "sprache": "DE", "kodetext": "Winterweichweizen"},
             {"kodeliste": 2, "kode": "SEPTTR", "sprache": "DE", "kodetext": "Septoria-Blattduerre"}],
}


def _stand_2() -> dict:
    neu = copy.deepcopy(STAND_1)
    neu["stand"] = [{"datum": "2026-11-30T23:00:00Z"}]  # 01.12.2026
    neu["awg_aufwand"][0]["m_aufwand"] = 0.8  # Aufwandmenge gesenkt
    neu["mittel"] = [m for m in neu["mittel"] if m["kennr"] != "SYN002-00"] + [
        {"kennr": "SYN003-00", "mittelname": "Synthofungin Duo", "zul_ende": "2031-12-31T00:00:00Z"}]
    neu["mittel_abgelaufen"] = [{"kennr": "SYN002-00", "mittelname": "Synthoherb",
                                 "zul_ende": "2026-11-30T00:00:00Z", "aufbrauchfrist": "2027-11-30T00:00:00Z"}]
    for tabelle in ("awg", "awg_kultur"):  # das BVL liefert fuer abgelaufene Mittel keine Anwendungen mehr
        neu[tabelle] = [z for z in neu[tabelle] if not z["awg_id"].startswith("SYN002")]
    neu["wirkstoff_gehalt"] = [g for g in neu["wirkstoff_gehalt"] if g["kennr"] != "SYN002-00"] + [
        {"kennr": "SYN003-00", "wirknr": "W1", "wirkvar": "1", "gehalt_rein": 125, "gehalt_einheit": "g/l"}]
    return neu


def _holen(daten: dict, seite: int = 2):
    """Synthetisches BVL mit Seitenteilung wie die ORDS-Schnittstelle (limit/offset/hasMore)."""
    def holen(pfad: str, parameter: dict) -> dict:
        zeilen = daten.get(pfad.strip("/"), [])
        if pfad == "/stand/":
            return {"items": zeilen}
        ab = parameter["offset"] // 1000 * seite
        return {"items": zeilen[ab:ab + seite], "hasMore": ab + seite < len(zeilen)}
    return holen


def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def test_zwei_datenstaende_ohne_ueberschreiben(verbindung):  # noqa: F811
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services import psm_stamm as s

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        s.importieren(db, TID, "pruefer", holen=_holen(STAND_1))
    erster = s.importieren(db, TID, "pruefer", holen=_holen(STAND_1), synthetisch=True)
    assert erster["stand"] == date(2026, 11, 1) and not erster["unveraendert"]
    assert erster["anzahl_neu"] == sum(len(v) for k, v in STAND_1.items() if k != "stand")
    nochmal = s.importieren(db, TID, "pruefer", holen=_holen(STAND_1), synthetisch=True)
    assert nochmal["unveraendert"] and nochmal["id"] == erster["id"]

    zweiter = s.importieren(db, TID, "pruefer", holen=_holen(_stand_2()), synthetisch=True)
    # geaendert: Aufwand; neu: Mittel 3, Gehalt 3, abgelaufen 2; entfallen: Mittel 2, AWG 2, Kultur 2, Gehalt 2
    assert (zweiter["anzahl_neu"], zweiter["anzahl_geaendert"], zweiter["anzahl_entfallen"]) == (3, 1, 4)
    with pytest.raises(ValidationFailedError, match="aelter"):
        s.importieren(db, TID, "pruefer", holen=_holen(STAND_1), synthetisch=True)

    heute = s.mittel(db, TID, "SYN001-00", synthetisch=True)
    damals = s.mittel(db, TID, "SYN001-00", stichtag=date(2026, 11, 15), synthetisch=True)
    assert heute["datenstand"]["stand"] == date(2026, 12, 1) and damals["datenstand"]["stand"] == date(2026, 11, 1)
    assert heute["anwendungen"][0]["aufwand"][0]["m_aufwand"] == 0.8
    assert damals["anwendungen"][0]["aufwand"][0]["m_aufwand"] == 1.0
    awg = heute["anwendungen"][0]
    assert awg["kulturen"][0]["kultur_text"] == "Winterweichweizen"
    assert awg["schadorganismen"][0]["schadorg_text"] == "Septoria-Blattduerre"
    assert awg["wartezeiten"][0]["gesetzt_wartezeit"] == 35 and awg["auflagen"][0]["auflage"] == "NW605"
    assert heute["auflagen"][0]["auflage"] == "SB001" and heute["kennzeichnung"]["gefahrenhinweise"] == ["H410"]
    assert heute["wirkstoffe"][0]["wirkstoff"]["wirkstoffname"] == "Synthazol"
    assert heute["quellenangabe"] == "BVL 2026: https://psm-api.bvl.bund.de/, Stand 01.12.2026"

    # Das abgelaufene Mittel: heute ohne Anwendungen, mit Aufbrauchfrist; im alten Stand mit Anwendung.
    abgelaufen = s.mittel(db, TID, "SYN002-00", synthetisch=True)
    assert abgelaufen["abgelaufen"] and abgelaufen["aufbrauchfrist"].startswith("2027-11-30")
    assert abgelaufen["anwendungen"] == []
    assert s.mittel(db, TID, "SYN002-00", stichtag=date(2026, 11, 20), synthetisch=True)["anwendungen"]
    with pytest.raises(EntityNotFoundError):
        s.mittel(db, TID, "SYN003-00", stichtag=date(2026, 11, 20), synthetisch=True)  # gab es damals nicht
    with pytest.raises(EntityNotFoundError):
        s.mittel(db, TID, "SYN001-00", stichtag=date(2026, 10, 1), synthetisch=True)  # vor dem ersten Stand
    with pytest.raises(EntityNotFoundError):
        s.mittel(db, TID, "SYN001-00")  # echte Staende gibt es nicht; synthetische mischen sich nicht ein

    gleich = s.wirkstoffgleich(db, TID, "SYN001-00", synthetisch=True)
    assert [m["kennr"] for m in gleich["mittel"]] == ["SYN003-00"] and "massgeblich" in gleich["hinweis"]
    assert gleich["mittel"][0]["mittelname"] == "Synthofungin Duo"
    assert [d["stand"] for d in s.datenstaende(db, TID, synthetisch=True)] == [date(2026, 12, 1), date(2026, 11, 1)]

    from app.api.v1.endpoints.psm_stamm import DatenstandOut, ImportOut, MittelOut, WirkstoffgleichOut

    MittelOut.model_validate(heute)
    MittelOut.model_validate(abgelaufen)
    WirkstoffgleichOut.model_validate(gleich)
    ImportOut.model_validate(zweiter)
    DatenstandOut.model_validate(s.datenstaende(db, TID, synthetisch=True)[0])


def test_datenbank_ueberschreibt_keinen_satz(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    from app.services import psm_stamm as s

    db = _sitzung(verbindung)
    s.importieren(db, TID, "pruefer", holen=_holen(STAND_1), synthetisch=True, tabellen=["mittel"])
    s.importieren(db, TID, "pruefer", holen=_holen(_stand_2()), synthetisch=True, tabellen=["mittel"])
    db.flush()
    geschlossen = verbindung.execute(text(
        "SELECT id FROM domain_agrar.psm_saetze WHERE tenant_id = :t AND kennr = 'SYN002-00' "
        "AND bis_stand_id IS NOT NULL"), {"t": TID}).scalar_one()
    laufend = verbindung.execute(text(
        "SELECT id FROM domain_agrar.psm_saetze WHERE tenant_id = :t AND kennr = 'SYN001-00' "
        "AND bis_stand_id IS NULL"), {"t": TID}).scalar_one()

    def scheitert(sql: str, satz_id: int) -> None:
        with verbindung.begin_nested() as sp:
            with pytest.raises(exc.DBAPIError, match="historisiert"):
                verbindung.execute(text(sql), {"id": satz_id})
            sp.rollback()

    scheitert("UPDATE domain_agrar.psm_saetze SET daten = '{}'::jsonb WHERE id = :id", laufend)
    scheitert("UPDATE domain_agrar.psm_saetze SET bis_stand_id = ab_stand_id WHERE id = :id", geschlossen)
    with verbindung.begin_nested() as sp:  # zweiter laufender Satz zum selben Schluessel
        with pytest.raises(exc.IntegrityError):
            verbindung.execute(text(
                "INSERT INTO domain_agrar.psm_saetze (tenant_id, tabelle, schluessel, kennr, synthetisch, daten, "
                "pruefsumme, ab_stand_id) SELECT tenant_id, tabelle, schluessel, kennr, synthetisch, daten, "
                "pruefsumme, ab_stand_id FROM domain_agrar.psm_saetze WHERE id = :id"), {"id": laufend})
        sp.rollback()


def test_abruffehler_hinterlaesst_keinen_datenstand(verbindung):  # noqa: F811
    from app.services import psm_stamm as s

    db = _sitzung(verbindung)

    def kaputt(pfad: str, parameter: dict) -> dict:
        if pfad == "/awg/":
            raise RuntimeError("BVL nicht erreichbar")
        return _holen(STAND_1)(pfad, parameter)

    with pytest.raises(RuntimeError):
        s.importieren(db, TID, "pruefer", holen=kaputt, synthetisch=True)
    assert s.datenstaende(db, TID, synthetisch=True) == []


def test_tabellen_ohne_personenbezug():
    from app.services import psm_stamm as s

    assert not {"adresse", "antrag", "staerkung", "zusatzstoff", "staerkung_vertrieb",
                "zusatzstoff_vertrieb"} & set(s.NAMEN)
    assert {"mittel", "mittel_abgelaufen", "awg", "awg_kultur", "awg_schadorg", "awg_aufwand", "awg_wartezeit",
            "awg_zeitpunkt", "awg_zulassung", "wirkstoff", "wirkstoff_gehalt", "mittel_abpackung", "mittel_vertrieb",
            "auflagen", "auflage_redu", "kode", "kultur_gruppe", "schadorg_gruppe", "ghs_gefahrenhinweise",
            "parallelimport_gueltig", "parallelimport_abgelaufen"} <= set(s.NAMEN)  # ADR Punkt 33


def test_liste_kopf_und_register_fuer_die_masken(verbindung):  # noqa: F811
    from app.api.v1.endpoints.psm_stamm import (AnwendungZeileOut, KennzeichnungZeileOut, MittelKopfOut,
                                                MittelListeOut, WirkstoffZeileOut)
    from app.services import psm_stamm as s

    db = _sitzung(verbindung)
    leer = s.mittel_liste(db, TID, synthetisch=True)
    assert leer["items"] == [] and "Noch kein BVL-Datenstand" in leer["hinweis"]
    s.importieren(db, TID, "pruefer", holen=_holen(STAND_1), synthetisch=True)
    s.importieren(db, TID, "pruefer", holen=_holen(_stand_2()), synthetisch=True)

    liste = s.mittel_liste(db, TID, synthetisch=True)
    zeilen = {z["kennr"]: z for z in liste["items"]}
    assert set(zeilen) == {"SYN001-00", "SYN002-00", "SYN003-00"}
    assert zeilen["SYN001-00"]["wirkstoffe"] == "Synthazol" and zeilen["SYN001-00"]["status"] == "zugelassen"
    assert zeilen["SYN002-00"]["status"] == "abgelaufen" and zeilen["SYN002-00"]["aufbrauchfrist"] == date(2027, 11, 30)
    assert [z["kennr"] for z in s.mittel_liste(db, TID, suche="probenat", synthetisch=True)["items"]] == []
    assert [z["kennr"] for z in s.mittel_liste(db, TID, suche="Synthazol", synthetisch=True)["items"]] == [
        "SYN001-00", "SYN003-00"]
    assert [z["kennr"] for z in s.mittel_liste(db, TID, nur_zugelassen=True, synthetisch=True)["items"]] == [
        "SYN001-00", "SYN003-00"]
    damals = s.mittel_liste(db, TID, stichtag=date(2026, 11, 15), synthetisch=True)
    assert {z["kennr"] for z in damals["items"]} == {"SYN001-00", "SYN002-00"}  # SYN002 damals noch zugelassen
    assert next(z for z in damals["items"] if z["kennr"] == "SYN002-00")["wirkstoffe"] == "Probenat"
    MittelListeOut.model_validate({**liste, "total": len(liste["items"])})

    daten = s.mittel(db, TID, "SYN001-00", synthetisch=True)
    kopf = s.kopf(daten)
    assert (kopf["mittelname"], kopf["status"], kopf["anzahl_anwendungen"]) == ("Synthofungin", "zugelassen", 1)
    assert kopf["zul_ende"] == date(2030, 12, 31) and kopf["datenstand"] == date(2026, 12, 1)
    MittelKopfOut.model_validate(kopf)
    anwendung = s.register_zeilen(daten, "anwendungen")[0]
    assert anwendung["kulturen"] == "Winterweichweizen" and anwendung["schadorganismen"] == "Septoria-Blattduerre"
    assert anwendung["aufwand"] == "0.8 l/ha" and anwendung["wartezeit"] == "35 (TRZAW)"
    assert anwendung["auflagen"] == "NW605"
    AnwendungZeileOut.model_validate(anwendung)
    WirkstoffZeileOut.model_validate(s.register_zeilen(daten, "wirkstoffe")[0])
    kennzeichnung = s.register_zeilen(daten, "kennzeichnung")
    assert {(z["art"], z["code"]) for z in kennzeichnung} == {("Gefahrenhinweis", "H410"), ("Auflage", "SB001")}
    for z in kennzeichnung:
        KennzeichnungZeileOut.model_validate(z)


def test_masken_lesen_den_stamm():
    from app.core.screen_definitions_listen import build_agrar_psm_liste
    from app.core.screen_definitions_stamm import build_agrar_psm_stamm

    liste = build_agrar_psm_liste()
    assert liste["dataSources"][0]["endpoint"].startswith("/api/v1/stammdaten/psm-stamm/mittel")
    assert [a["key"] for a in liste["actions"]][0] == "bvl_importieren"
    maske = build_agrar_psm_stamm()
    assert not any(a["key"] == "bearbeiten" or a.get("label") == "Bearbeiten" for a in maske["actions"])
    quellen = {q["key"]: q["endpoint"] for q in maske["dataSources"]}
    assert quellen["anwendungen"] == "/api/v1/stammdaten/psm-stamm/mittel/{entity_id}/anwendungen"
    assert [t["key"] for t in maske["tabs"]] == ["kopf", "anwendungen", "wirkstoffe", "kennzeichnung"]
