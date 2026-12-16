"""Rechteklaerungs-Register (ADR artikelvarianten-katalogquellen-20261215, Punkte 27-28; Schritt R1, 16.12.2026).

Fehlende Rechte sind nie ein Entwicklungsblocker, nur Freigabekriterium: Status und Einzelrechte je Datensatz,
Anfragen mit Wiedervorlage und Nachweis im DMS, Widerruf beendet Freischaltungen, Quellenangabe an jedem Eintrag.
"""
from __future__ import annotations

from datetime import date

import pytest

from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_register import HEUTE, _app, _provider, _sitzung

FREMD = "fremder-testmandant"


def _dokument(conn, doc_id: str = "dms-nachweis-1") -> str:
    from sqlalchemy import text

    conn.execute(text("INSERT INTO domain_ops.ops_dokumente (id, name, typ, kategorie, tenant_id) "
                      "VALUES (:id, 'Zustimmung Datennutzung.pdf', 'pdf', 'rechteklaerung', :t)"),
                 {"id": doc_id, "t": TID})
    return doc_id


def test_register_fuehrt_status_und_einzelrechte_je_datensatz(verbindung):  # noqa: F811
    from app.services.katalog import register

    quellen = {q["schluessel"]: q for q in register.quellen(_sitzung(verbindung), TID)}
    assert quellen["bvl_psm"]["rechtestatus"] == "open_data" and quellen["bvl_psm"]["freischaltbar"]
    for schluessel in ("bsa_sortenzulassung", "bsa_sortenschutz"):
        bsa = quellen[schluessel]
        assert (bsa["rechtestatus"], bsa["abruf_automatisiert"], bsa["freischaltbar"]) == ("open_data", "ja", True)
        assert "officialWork" in bsa["lizenz"] and "<731>" in bsa["lizenz"]  # Personenangaben nicht gespeichert
    assert quellen["bsa_sorten"]["rechtestatus"] == "permission_required"  # Beschreibende Sortenliste
    assert quellen["gs1_gdsn"]["rechtestatus"] == "contract_required"
    assert quellen["eu_sorten"]["rechtestatus"] == "restricted" and not quellen["eu_sorten"]["freischaltbar"]
    assert {q["rechtestatus"] for q in quellen.values()} <= {
        "open_data", "permission_required", "permission_requested", "permission_granted", "contract_required",
        "restricted", "revoked"}


def test_rechte_setzen_braucht_begruendung_und_widerspruchsfreiheit(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import rechte

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="Begruendung"):
        rechte.rechte_setzen(db, "stv_vertragssorten", "permission_granted", {}, " ", "pruefer")
    with pytest.raises(ValidationFailedError, match="widerspricht"):
        rechte.rechte_setzen(db, "stv_vertragssorten", "permission_granted", {"kommerziell": "nein"}, "Test",
                             "pruefer")
    with pytest.raises(ValidationFailedError, match="Rechtestatus"):
        rechte.rechte_setzen(db, "stv_vertragssorten", "frei", {}, "Test", "pruefer")
    zeile = rechte.rechte_setzen(db, "stv_vertragssorten", "contract_required", {"verarbeitung": "nein"},
                                 "Vertrag mit Lizenzgebuehr angeboten", "pruefer")
    assert (zeile["rechtestatus"], zeile["verarbeitung"]) == ("contract_required", "nein")
    assert "Vertrag mit Lizenzgebuehr angeboten (pruefer," in zeile["rechtsklaerung"]


def test_anfrage_bis_erteilung_mit_nachweis_im_dms(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import register, rechte

    db = _sitzung(verbindung)
    with pytest.raises(ValidationFailedError, match="offene Daten"):
        rechte.anfrage_anlegen(db, "bvl_psm", "BVL", "email", "Nutzung", "pruefer")
    a = rechte.anfrage_anlegen(db, "lwk_sortenempfehlung", "Landwirtschaftskammer (Test)", "email",
                               "Automatisierter Abruf und Speicherung der Sortenempfehlungen", "pruefer")
    assert (a["status"], a["faellig"]) == ("vorbereitet", False)
    with pytest.raises(ValidationFailedError, match="nicht versendet"):
        rechte.anfrage_beantworten(db, TID, a["id"], "pruefer", erteilt=True, antwort="ja")

    a = rechte.anfrage_versendet(db, a["id"], "pruefer", versendet_am=date(2026, 11, 1))
    assert (a["status"], a["wiedervorlage_am"], a["rechtestatus"]) == (
        "versendet", date(2026, 11, 29), "permission_requested")
    assert a["faellig"]  # Wiedervorlage liegt vor heute
    assert a["id"] in {z["id"] for z in rechte.anfragen(db, offen=True)}

    with pytest.raises(ValidationFailedError, match="Nachweisdokument"):
        rechte.anfrage_beantworten(db, TID, a["id"], "pruefer", erteilt=True, antwort="Zustimmung per Mail")
    with pytest.raises(ValidationFailedError, match="nicht vorhanden"):
        rechte.anfrage_beantworten(db, TID, a["id"], "pruefer", erteilt=True, antwort="Zustimmung",
                                   nachweis_dokument_id="gibt-es-nicht")
    dok = _dokument(verbindung)
    a = rechte.anfrage_beantworten(db, TID, a["id"], "pruefer", erteilt=True, antwort="Zustimmung fuer alle Zwecke",
                                   nachweis_dokument_id=dok, rechte={
                                       "kommerziell": "ja", "abruf_automatisiert": "ja", "speicherung": "ja",
                                       "verarbeitung": "ja", "veraenderung": "nein", "weitergabe": "nein"})
    assert (a["status"], a["nachweis_dokument_id"], a["rechtestatus"]) == ("erteilt", dok, "permission_granted")
    assert a["id"] not in {z["id"] for z in rechte.anfragen(db, offen=True)}
    lwk = next(q for q in register.quellen(db, TID) if q["schluessel"] == "lwk_sortenempfehlung")
    assert lwk["freischaltbar"] and "Antwort auf Rechteanfrage" in lwk["rechtsklaerung"]
    assert register.freischalten(db, TID, "lwk_sortenempfehlung", "pruefer")["freigeschaltet"]


def test_ablehnung_und_widerruf_beenden_freischaltungen_aller_mandanten(verbindung):  # noqa: F811
    from sqlalchemy import exc, text

    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import import_lauf, register, rechte

    db = _sitzung(verbindung)
    register.freischalten(db, TID, "bsa_sortenzulassung", "pruefer")
    register.freischalten(db, FREMD, "bsa_sortenzulassung", "pruefer")
    rechte.rechte_setzen(db, "bsa_sortenzulassung", "revoked", {}, "Test: Widerruf durch Rechteinhaber", "pruefer")
    assert not register.ist_freigeschaltet(db, TID, "bsa_sortenzulassung")
    assert not register.ist_freigeschaltet(db, FREMD, "bsa_sortenzulassung")
    bemerkung = verbindung.execute(text(
        "SELECT bemerkung FROM domain_shared.katalog_quellen_freigaben WHERE tenant_id = :t "
        "AND quelle = 'bsa_sortenzulassung'"), {"t": TID}).scalar_one()
    assert bemerkung == "Freischaltung beendet: Rechtestatus revoked"
    with pytest.raises(ValidationFailedError, match="Status revoked"):
        register.freischalten(db, TID, "bsa_sortenzulassung", "pruefer")
    sp = verbindung.begin_nested()
    with pytest.raises(exc.DBAPIError, match="Rechtestatus revoked"):
        verbindung.execute(text("UPDATE domain_shared.katalog_quellen_freigaben SET aktiv = true "
                                "WHERE tenant_id = :t AND quelle = 'bsa_sortenzulassung'"), {"t": TID})
    sp.rollback()

    # Synthetische Laeufe bleiben moeglich - fehlende Rechte blockieren die Entwicklung nicht.
    lauf = import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True, heute=HEUTE)
    assert lauf["status"] == "fertig"

    a = rechte.anfrage_anlegen(db, "stv_vertragssorten", "Saatgut-Treuhand (Test)", "brief", "Vertragssortenliste",
                               "pruefer")
    rechte.anfrage_versendet(db, a["id"], "pruefer")
    a = rechte.anfrage_beantworten(db, TID, a["id"], "pruefer", erteilt=False, antwort="Nur gegen Lizenzvertrag")
    assert (a["status"], a["rechtestatus"], a["nachweis_dokument_id"]) == ("abgelehnt", "restricted", None)


def test_quellenangabe_an_jedem_katalogeintrag(verbindung):  # noqa: F811
    from app.services.katalog import import_lauf

    db = _sitzung(verbindung)
    import_lauf.ausfuehren(db, TID, "bvl_psm", "pruefer", provider=_provider(), synthetisch=True, heute=HEUTE)
    eintrag = import_lauf.eintraege(db, TID, "bvl_psm", suche="SYN001")["items"][0]
    herkunft = eintrag["herkunft"]
    assert herkunft["datenstand"] == "2026-12-01" and herkunft["abgerufen_am"] is not None
    assert "BVL" in herkunft["quellenangabe"] and "2026-12-01" in herkunft["quellenangabe"]
    assert "{" not in herkunft["quellenangabe"] and eintrag["quellenangabe"] == herkunft["quellenangabe"]
    assert herkunft["lizenz"] == "bvl-psm-api-nutzungsbedingungen-1.0"
    assert "normalisiert" in herkunft["veraenderungshinweis"]


def test_http_rechte_und_anfragen_nur_plattformverwaltung(verbindung):  # noqa: F811
    basis = "/api/v1/stammdaten/katalog"
    stammdaten = _app(verbindung, "EINKAUF_BEARBEITEN")
    admin = _app(verbindung, "admin")
    rumpf = {"quelle": "hersteller_liste", "adressat": "Hersteller (Test)", "kanal": "email",
             "gegenstand": "Downloadliste Saatgut 2027"}
    assert stammdaten.post(f"{basis}/rechteanfragen", json=rumpf).status_code == 403
    assert stammdaten.put(f"{basis}/quellen/gs1_gdsn/rechte",
                          json={"rechtestatus": "open_data", "begruendung": "Test"}).status_code == 403

    antwort = admin.post(f"{basis}/rechteanfragen", json=rumpf)
    assert antwort.status_code == 201, antwort.text
    anfrage = antwort.json()
    assert anfrage["angelegt_von"] == "5f0c2a9e"
    antwort = admin.post(f"{basis}/rechteanfragen/{anfrage['id']}/actions/versendet", json={})
    assert antwort.status_code == 200 and antwort.json()["status"] == "versendet"
    antwort = admin.post(f"{basis}/rechteanfragen/{anfrage['id']}/actions/beantworten",
                         json={"erteilt": True, "antwort": "Zustimmung"})
    assert antwort.status_code == 409 and "Nachweisdokument" in antwort.json()["detail"]
    assert admin.post(f"{basis}/rechteanfragen/gibt-es-nicht/actions/versendet", json={}).status_code == 404

    offen = stammdaten.get(f"{basis}/rechteanfragen", params={"offen": True}).json()  # Lesen ohne Schreibrolle
    assert anfrage["id"] in {z["id"] for z in offen}
    antwort = admin.put(f"{basis}/quellen/gs1_gdsn/rechte",
                        json={"rechtestatus": "permission_granted", "kommerziell": "ja", "speicherung": "ja",
                              "abruf_automatisiert": "ja", "begruendung": "Test: GDSN-Vertrag geschlossen"})
    assert antwort.status_code == 200 and antwort.json()["freischaltbar"] is True
    eintraege = stammdaten.get(f"{basis}/eintraege", params={"limit": 1}).json()
    assert all("quellenangabe" in e and "herkunft" in e for e in eintraege["items"])
