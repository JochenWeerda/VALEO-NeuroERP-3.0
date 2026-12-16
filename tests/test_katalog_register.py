"""Datenquellen- und Lizenzregister, BVL-Provider und protokollierter Katalogimport (ADR K1, 15.12.2026).

Fehlende Rechte sperren nur die produktive Freischaltung, nicht die Entwicklung: synthetische Laeufe gehen immer,
echte nur mit Freischaltung - im Dienst und per Trigger in der Datenbank.
"""
from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pytest

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "katalog" / "bvl_psm_synthetisch.json").read_text("utf-8"))
HEUTE = date(2026, 12, 15)


class _Seitenweise:
    """Liefert die Fixture-Seiten nacheinander, wie ORDS mit offset blaettert."""

    def __init__(self, daten: dict) -> None:
        self.daten, self.aufrufe = daten, []

    def __call__(self, pfad: str, parameter: dict) -> dict:
        self.aufrufe.append((pfad, dict(parameter)))
        if pfad == "/stand/":
            return self.daten["stand"]
        liste = "seiten" if pfad == "/mittel/" else "abgelaufen"
        seiten = self.daten.get(liste) or [{"items": [], "hasMore": False}]
        return seiten[len([a for a in self.aufrufe if a[0] == pfad]) - 1]


def _provider(daten: dict | None = None):
    from app.services.katalog.provider_bvl_psm import BvlPsmProvider

    return BvlPsmProvider(holen=_Seitenweise(daten or FIXTURE))


# ------------------------------------------------------------------------------------------------ ohne Datenbank

def test_bvl_provider_blaettert_und_normalisiert():
    from app.services.katalog.provider_bvl_psm import BvlPsmProvider

    holen = _Seitenweise(FIXTURE)
    provider = BvlPsmProvider(holen=holen)
    roh = provider.abrufen()
    assert roh.stand == "2026-12-01"
    assert [a[1].get("offset") for a in holen.aufrufe if a[0] == "/mittel/"] == [0, 1000]
    saetze = [s for s in (provider.normalisieren(r, HEUTE) for r in roh.saetze) if s]
    assert [(s.externe_id, s.status, s.gueltig_bis) for s in saetze] == [
        ("SYN001-00", "aktiv", date(2031, 12, 31)),
        ("SYN002-00", "abgelaufen", date(2025, 6, 30)),
        ("SYN003-00", "aktiv", date(2033, 1, 31)),
        ("SYN009-00", "abgelaufen", date(2024, 3, 31)),  # nur noch in der Abgelaufen-Liste
    ]
    assert saetze[1].daten["aufbrauchfrist"] == "2026-12-31T00:00:00Z"  # aus /mittel_abgelaufen/ ergaenzt
    assert "links" not in saetze[0].daten and saetze[0].bezeichnung == "Probefungizid EC"


def test_pruefsumme_haengt_nicht_an_der_reihenfolge():
    from app.services.katalog.provider import rohdaten_pruefsumme

    saetze = FIXTURE["seiten"][0]["items"]
    assert rohdaten_pruefsumme(saetze) == rohdaten_pruefsumme(list(reversed(saetze)))
    geaendert = copy.deepcopy(saetze)
    geaendert[0]["zul_ende"] = "2032-01-01T00:00:00Z"
    assert rohdaten_pruefsumme(saetze) != rohdaten_pruefsumme(geaendert)


def test_katalogsatz_lehnt_unbekannte_werte_ab():
    from app.services.katalog.provider import KatalogSatz

    with pytest.raises(ValueError, match="Eintragstyp"):
        KatalogSatz("artikel", "x", "x", {})
    with pytest.raises(ValueError, match="Status"):
        KatalogSatz("psm_mittel", "x", "x", {}, status="frei")
    with pytest.raises(ValueError, match="Externe ID"):
        KatalogSatz("psm_mittel", "  ", "x", {})


# ------------------------------------------------------------------------------------------------ Pruefstand

def _sitzung(conn):
    from sqlalchemy.orm import Session

    return Session(bind=conn, join_transaction_mode="create_savepoint")


def test_register_gibt_die_rechtelage_wieder(verbindung):  # noqa: F811
    from app.services.katalog import register

    quellen = {q["schluessel"]: q for q in register.quellen(_sitzung(verbindung), TID)}
    assert {"bvl_psm", "stv_vertragssorten", "bsa_sorten", "eu_sorten", "lwk_sortenempfehlung",
            "hersteller_liste", "lieferant_preisliste", "gs1_gdsn"} <= set(quellen)
    bvl = quellen["bvl_psm"]
    assert (bvl["kommerziell"], bvl["speicherung"], bvl["freischaltbar"]) == ("ja", "ja", True)
    assert "psm-api.bvl.bund.de" in bvl["quellenangabe"]
    assert not quellen["stv_vertragssorten"]["freischaltbar"]
    assert not quellen["bsa_sorten"]["freischaltbar"] and quellen["bsa_sorten"]["kommerziell"] == "nein"
    assert quellen["hersteller_liste"]["mandantenquelle"] and quellen["hersteller_liste"]["freischaltbar"]


def test_freischaltung_nur_mit_geklaerten_rechten(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services.katalog import register

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="Rechte nicht geklaert"):
        register.freischalten(db, TID, "stv_vertragssorten", "pruefer")
    with pytest.raises(ValidationFailedError, match="Nutzungsrecht"):
        register.freischalten(db, TID, "lieferant_preisliste", "pruefer")
    with pytest.raises(EntityNotFoundError):
        register.freischalten(db, TID, "erfunden", "pruefer")
    zeile = register.freischalten(db, TID, "lieferant_preisliste", "pruefer", nutzungsrecht_bestaetigt=True)
    assert zeile["freigeschaltet"] and zeile["nutzungsrecht_bestaetigt"]
    assert register.freischalten(db, TID, "bvl_psm", "pruefer")["freigegeben_von"] == "pruefer"
    assert not register.ist_freigeschaltet(db, "fremder-testmandant", "bvl_psm")

    # Die Datenbank haelt die Regel auch ohne den Dienst.
    for quelle, bestaetigt in (("bsa_sorten", True), ("hersteller_liste", False)):
        sp = verbindung.begin_nested()
        with pytest.raises(exc.DBAPIError, match="Katalogquelle"):
            verbindung.execute(text(
                "INSERT INTO domain_shared.katalog_quellen_freigaben (tenant_id, quelle, nutzungsrecht_bestaetigt, "
                "freigegeben_von) VALUES (:t, :q, :b, 'direkt')"), {"t": TID, "q": quelle, "b": bestaetigt})
        sp.rollback()

    register.sperren(db, TID, "bvl_psm", "pruefer")
    assert not register.ist_freigeschaltet(db, TID, "bvl_psm")
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        register.sperren(db, TID, "bvl_psm", "pruefer")


def test_echter_lauf_braucht_freischaltung(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), heute=HEUTE)
    sp = verbindung.begin_nested()
    with pytest.raises(exc.DBAPIError, match="nicht freigeschaltet"):
        verbindung.execute(text("INSERT INTO domain_shared.katalog_importlaeufe (tenant_id, quelle, gestartet_von) "
                                "VALUES (:t, 'stv_vertragssorten', 'direkt')"), {"t": TID})
    sp.rollback()


def test_synthetischer_lauf_zaehlt_neu_unveraendert_geaendert_entfallen(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    erster = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True, heute=HEUTE)
    assert (erster["status"], erster["anzahl_neu"], erster["quelle_stand"]) == ("fertig", 4, "2026-12-01")
    assert len(erster["pruefsumme"]) == 64

    zweiter = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True,
                                     heute=HEUTE)
    assert (zweiter["anzahl_neu"], zweiter["anzahl_unveraendert"], zweiter["pruefsumme"]) == (
        0, 4, erster["pruefsumme"])

    neu = copy.deepcopy(FIXTURE)
    neu["seiten"][0]["items"][0]["zul_ende"] = "2032-06-30T00:00:00Z"  # geaendert
    neu["seiten"][1]["items"] = [{"kennr": "SYN004-00", "mittelname": "Probebeize FS",
                                  "zul_ende": "2030-01-01T00:00:00Z"}]  # SYN003 entfaellt, SYN004 neu
    dritter = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(neu), synthetisch=True,
                                     heute=HEUTE)
    assert (dritter["anzahl_neu"], dritter["anzahl_geaendert"], dritter["anzahl_unveraendert"],
            dritter["anzahl_entfallen"]) == (1, 1, 2, 1)
    assert dritter["pruefsumme"] != erster["pruefsumme"]

    eintraege = {e["externe_id"]: e for e in import_lauf.eintraege(db, TID, "bvl_psm", limit=200)["items"]
                 if e["externe_id"].startswith("SYN")}
    assert {k: (e["status"], e["synthetisch"]) for k, e in eintraege.items()} == {
        "SYN001-00": ("aktiv", True), "SYN002-00": ("abgelaufen", True),
        "SYN003-00": ("entfallen", True), "SYN004-00": ("aktiv", True), "SYN009-00": ("abgelaufen", True)}
    assert eintraege["SYN001-00"]["gueltig_bis"] == date(2032, 6, 30)
    assert import_lauf.eintraege(db, TID, "bvl_psm", suche="beize")["total"] >= 1
    assert import_lauf.eintraege(db, "fremder-testmandant", "bvl_psm")["total"] == 0
    assert [lauf["id"] for lauf in import_lauf.laeufe(db, TID, "bvl_psm")][:3] == [
        dritter["id"], zweiter["id"], erster["id"]]


def test_abruffehler_bleibt_als_lauf_protokolliert(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf
    from app.services.katalog.provider_bvl_psm import BvlPsmProvider

    def kaputt(pfad: str, parameter: dict) -> dict:
        raise ConnectionError("BVL nicht erreichbar")

    lauf = import_lauf.ausfuehren(_sitzung(verbindung), TID, "bvl_psm", "pruefer",
                                  provider=BvlPsmProvider(holen=kaputt), synthetisch=True, heute=HEUTE)
    assert (lauf["status"], lauf["anzahl_neu"]) == ("fehler", 0)
    assert "BVL nicht erreichbar" in lauf["fehler"] and lauf["beendet_am"] is not None


# ------------------------------------------------------------------------------------------------ HTTP

def _app(verbindung, *rollen):  # noqa: F811
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import katalog_quellen
    from app.core.database import get_db
    from app.core.security import require_bearer_token
    from testgrenze import ersetze_bearer, ersetze_mandant

    app = FastAPI()
    ersetze_mandant(app, TID)
    ersetze_bearer(app, *rollen)
    app.include_router(katalog_quellen.router, prefix="/api/v1", dependencies=[Depends(require_bearer_token)])

    def db():
        sitzung = _sitzung(verbindung)
        try:
            yield sitzung
        finally:
            sitzung.close()

    app.dependency_overrides[get_db] = db
    return TestClient(app, raise_server_exceptions=False)


def test_http_freischalten_importieren_und_rollen(verbindung, monkeypatch):  # noqa: F811
    from app.services.katalog import import_lauf
    from app.services.katalog.provider_bvl_psm import BvlPsmProvider

    basis = "/api/v1/stammdaten/katalog"
    stammdaten = _app(verbindung, "EINKAUF_BEARBEITEN")
    assert stammdaten.post(f"{basis}/quellen/bvl_psm/freischaltung", json={}).status_code == 403
    assert stammdaten.post(f"{basis}/quellen/bvl_psm/import").status_code == 409  # nicht freigeschaltet

    admin = _app(verbindung, "admin")
    antwort = admin.post(f"{basis}/quellen/stv_vertragssorten/freischaltung", json={})
    assert antwort.status_code == 409 and "Rechte nicht geklaert" in antwort.json()["detail"]
    assert admin.post(f"{basis}/quellen/erfunden/freischaltung", json={}).status_code == 404
    antwort = admin.post(f"{basis}/quellen/bvl_psm/freischaltung", json={"bemerkung": "Nutzungsbedingungen v1.0"})
    assert antwort.status_code == 200 and antwort.json()["freigeschaltet"] is True
    assert antwort.json()["freigegeben_von"] == "5f0c2a9e"

    monkeypatch.setitem(import_lauf.PROVIDER, "bvl_psm", lambda: BvlPsmProvider(holen=_Seitenweise(FIXTURE)))
    antwort = stammdaten.post(f"{basis}/quellen/bvl_psm/import")
    assert antwort.status_code == 201, antwort.text
    lauf = antwort.json()
    assert (lauf["status"], lauf["synthetisch"], lauf["anzahl_neu"] + lauf["anzahl_geaendert"]
            + lauf["anzahl_unveraendert"]) == ("fertig", False, 4)
    assert stammdaten.get(f"{basis}/importlaeufe", params={"quelle": "bvl_psm"}).json()[0]["id"] == lauf["id"]
    liste = stammdaten.get(f"{basis}/eintraege", params={"quelle": "bvl_psm", "q": "SYN00"}).json()
    assert liste["total"] == 4 and {e["synthetisch"] for e in liste["items"]} == {False}

    def kaputt(pfad: str, parameter: dict) -> dict:
        raise ConnectionError("Wartung")

    monkeypatch.setitem(import_lauf.PROVIDER, "bvl_psm", lambda: BvlPsmProvider(holen=kaputt))
    antwort = stammdaten.post(f"{basis}/quellen/bvl_psm/import")
    assert antwort.status_code == 502 and "Wartung" in antwort.json()["detail"]
    assert stammdaten.get(f"{basis}/importlaeufe").json()[0]["status"] == "fehler"
    assert stammdaten.get(f"{basis}/quellen").json()  # Lesen ohne Schreibrolle
