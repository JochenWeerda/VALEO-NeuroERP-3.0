"""Lieferantenpreislisten K3c: Lieferant an der Preisdatei, Preisvorschau gegen die Einkaufskonditionen, Uebernahme
nur bestaetigt und mit Herkunft (ADR Punkte 22, 28, 30). Nur synthetische Lieferanten und Preise."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from stammsaetze import lege_lieferanten_an
from test_beleg_artikel import TID, verbindung  # noqa: F401 - Pruefstand-Fixture wiederverwenden
from test_katalog_abgleich import _artikel
from test_katalog_dateiquellen import G1, G2
from test_katalog_register import HEUTE, _app, _sitzung

LF = "lf-k3c-syn"
PREIS_ZUORDNUNG = {"externe_id": "Nr", "bezeichnung": "Name", "preis": "Preis", "gueltig_ab": "Ab", "gtin": "EAN",
                   "waehrung": "Whg", "staffel_ab": "Staffel", "preiseinheit": "PE"}
PREIS_CSV = (
    "Nr;Name;Preis;Ab;EAN;Whg;Staffel;PE\n"
    "SYN-P1;Probeduenger 25 kg;21,50;01.12.2026;;EUR;;1\n"          # Kondition vorhanden: aendern
    f"SYN-P2;Probeduenger 600 kg;345,00;01.12.2026;{G2};;;\n"        # nur GTIN: neue Kondition
    "SYN-P3;Probeduenger gleich;10,00;01.12.2026;;;;\n"              # gleich
    "SYN-P4;Probeduenger Zukunft;12,00;01.03.2027;;;;\n"             # erst kuenftig gueltig
    "SYN-P5;Probeduenger Dollar;9,00;01.12.2026;;USD;;\n"            # Fremdwaehrung
    "SYN-P6;Probeduenger Staffel;19,00;01.12.2026;;;10;\n"           # Staffelpreis
    "SYN-P7;Unbekannt;5,00;01.12.2026;;;;\n"                         # kein Artikel
)


def _welt(conn):
    from app.services import artikel_kennungen
    from app.services.katalog import dateiquellen

    db = _sitzung(conn)
    lege_lieferanten_an(conn, TID, LF)
    for aid, nr in (("art-p1", "K3C-1"), ("art-p2", "K3C-2"), ("art-p3", "K3C-3"), ("art-p4", "K3C-4"),
                    ("art-p5", "K3C-5"), ("art-p6", "K3C-6")):
        _artikel(conn, aid, nr, f"Testartikel {nr}")
    for aid, nr, preis in (("art-p1", "SYN-P1", "20.00"), ("art-p3", "SYN-P3", "10.00"), ("art-p4", "SYN-P4", "11"),
                           ("art-p5", "SYN-P5", "8"), ("art-p6", "SYN-P6", "18")):
        conn.execute(text(
            "INSERT INTO domain_inventory.article_suppliers (id, tenant_id, article_id, partner_id, "
            "supplier_article_number, purchase_price, price_valid_from) VALUES (:id, :t, :a, :p, :nr, :preis, "
            "'2026-01-01')"), {"id": f"as-{aid}", "t": TID, "a": aid, "p": LF, "nr": nr, "preis": Decimal(preis)})
    artikel_kennungen.anlegen(db, TID, "art-p2", "gtin", G2, "pruefer")
    d = dateiquellen.anlegen(db, TID, {
        "quelle": "lieferant_preisliste", "bezeichnung": "Probelieferant Duenger 2027 (synthetisch)",
        "format": "csv", "eintragstyp": "preis", "feldzuordnung": PREIS_ZUORDNUNG, "partner_id": LF}, "pruefer")
    dateiquellen.importieren(db, TID, d["id"], PREIS_CSV.encode(), "preise.csv", "pruefer", synthetisch=True,
                             heute=HEUTE)
    return db, d


def test_lieferant_nur_an_preisdateien(verbindung):  # noqa: F811
    from app.core.exceptions import EntityNotFoundError, ValidationFailedError
    from app.services.katalog import dateiquellen

    db, d = _welt(verbindung)
    assert (d["partner_id"], d["lieferant"]) == (LF, f"Testlieferant {LF}")
    with pytest.raises(ValidationFailedError, match="nur Preisdateien"):
        dateiquellen.anlegen(db, TID, {"quelle": "hersteller_liste", "bezeichnung": "Saat mit Lieferant",
                                       "format": "csv", "eintragstyp": "sorte", "partner_id": LF,
                                       "feldzuordnung": {"externe_id": "A", "bezeichnung": "B"}}, "pruefer")
    with pytest.raises(EntityNotFoundError):
        dateiquellen.aendern(db, TID, d["id"], {"partner_id": "gibt-es-nicht"}, "pruefer")


def test_preisvorschau_gegen_die_einkaufskonditionen(verbindung):  # noqa: F811
    from app.services.katalog import lieferantenpreise

    db, d = _welt(verbindung)
    zeilen = {z["externe_id"]: z for z in lieferantenpreise.vorschau(db, TID, d["id"], heute=HEUTE)}
    assert {k: (z["aktion"], z["artikelnummer"]) for k, z in zeilen.items()} == {
        "SYN-P1": ("aendern", "K3C-1"), "SYN-P2": ("neu", "K3C-2"), "SYN-P3": ("gleich", "K3C-3"),
        "SYN-P4": ("hinweis", "K3C-4"), "SYN-P5": ("hinweis", "K3C-5"), "SYN-P6": ("hinweis", "K3C-6"),
        "SYN-P7": ("hinweis", None)}
    p1 = zeilen["SYN-P1"]
    assert (p1["ek_alt"], p1["ek_neu"], p1["aenderung_prozent"], p1["gueltig_ab"]) == (
        Decimal("20.00"), Decimal("21.5"), 7.5, date(2026, 12, 1))
    assert zeilen["SYN-P4"]["grund"] == "Gilt erst ab 01.03.2027"
    assert zeilen["SYN-P5"]["grund"].startswith("Fremdwaehrung USD")
    assert zeilen["SYN-P6"]["grund"].startswith("Staffelpreis")
    assert lieferantenpreise.anzahl_aenderungen(db, TID, d["id"], heute=HEUTE) == 2


def test_preise_uebernehmen_mit_herkunft_und_protokoll(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import lieferantenpreise

    db, d = _welt(verbindung)
    with pytest.raises(ValidationFailedError, match="Vorschau hat sich geaendert"):
        lieferantenpreise.uebernehmen(db, TID, d["id"], "pruefer", erwartet=3, heute=HEUTE)
    preis = verbindung.execute(text("SELECT purchase_price FROM domain_inventory.article_suppliers "
                                    "WHERE id = 'as-art-p1'")).scalar_one()
    assert preis == Decimal("20.00")  # nichts geschrieben

    ergebnis = lieferantenpreise.uebernehmen(db, TID, d["id"], "pruefer", erwartet=2, heute=HEUTE)
    assert (ergebnis["anzahl_geaendert"], ergebnis["anzahl_neu"]) == (1, 1)
    p1 = verbindung.execute(text(
        "SELECT purchase_price, price_valid_from, preis_einheit, preis_quelle, preis_uebernommen_von "
        "FROM domain_inventory.article_suppliers WHERE id = 'as-art-p1'")).mappings().one()
    assert (p1["purchase_price"], p1["price_valid_from"], p1["preis_einheit"], p1["preis_quelle"],
            p1["preis_uebernommen_von"]) == (Decimal("21.5"), date(2026, 12, 1), Decimal("1"),
                                             "lieferant_preisliste", "pruefer")
    p2 = verbindung.execute(text(
        "SELECT supplier_article_number, purchase_price, is_preferred FROM domain_inventory.article_suppliers "
        "WHERE tenant_id = :t AND article_id = 'art-p2' AND partner_id = :p"), {"t": TID, "p": LF}).mappings().one()
    assert (p2["supplier_article_number"], p2["purchase_price"], p2["is_preferred"]) == ("SYN-P2", Decimal("345"),
                                                                                         False)
    protokoll = verbindung.execute(text(
        "SELECT alt, neu, quelle FROM domain_inventory.artikel_aenderungen WHERE tenant_id = :t "
        "AND objekt_id = 'art-p1' AND feld = :f"), {"t": TID, "f": f"einkaufspreis.{LF}"}).mappings().one()
    assert (protokoll["alt"], protokoll["neu"], protokoll["quelle"]) == ("20", "21.5", "katalog")
    # Danach ist alles gleich: kein zweites Schreiben.
    assert lieferantenpreise.anzahl_aenderungen(db, TID, d["id"], heute=HEUTE) == 0
    # Der kuenftige Preis wird an seinem Tag uebernehmbar.
    assert lieferantenpreise.anzahl_aenderungen(db, TID, d["id"], heute=date(2027, 3, 1)) == 1


def test_echte_preise_nur_mit_freischaltung(verbindung):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services.katalog import dateiquellen, lieferantenpreise, register

    db, d = _welt(verbindung)
    register.freischalten(db, TID, "lieferant_preisliste", "admin", nutzungsrecht_bestaetigt=True,
                          bemerkung="Liefervertrag (Test)")
    dateiquellen.importieren(db, TID, d["id"], PREIS_CSV.replace("21,50", "22,00").encode(), "echt.csv", "pruefer",
                             heute=HEUTE)
    register.sperren(db, TID, "lieferant_preisliste", "admin")
    with pytest.raises(ValidationFailedError, match="nicht freigeschaltet"):
        lieferantenpreise.uebernehmen(db, TID, d["id"], "pruefer", erwartet=2, heute=HEUTE)


def test_http_preise_nur_mit_margensicht(verbindung):  # noqa: F811
    from fastapi import Depends

    from app.api.v1.endpoints import katalog_dateiquellen, katalog_lieferantenpreise
    from app.core.security import require_bearer_token

    _db, d = _welt(verbindung)
    einkauf, lesen = _app(verbindung, "EINKAUF_BEARBEITEN"), _app(verbindung)
    for client in (einkauf, lesen):
        for modul in (katalog_lieferantenpreise, katalog_dateiquellen):
            client.app.include_router(modul.router, prefix="/api/v1", dependencies=[Depends(require_bearer_token)])
    basis = "/api/v1/stammdaten/katalog"
    assert lesen.get(f"{basis}/lieferantenpreise").status_code == 403
    vorschau = einkauf.get(f"{basis}/lieferantenpreise", params={"dateiquelle_id": d["id"]})
    assert vorschau.status_code == 200, vorschau.text
    erwartet = sum(1 for z in vorschau.json() if z["aktion"] in ("aendern", "neu"))
    liste = {z["id"]: z for z in lesen.get(f"{basis}/dateiquellen").json()}
    assert liste[d["id"]]["preisaenderungen"] == erwartet  # nur die Zahl, kein Preis
    pfad = f"{basis}/dateiquellen/{d['id']}/actions/preise-uebernehmen"
    assert lesen.post(pfad, json={"erwartet": erwartet}).status_code == 403
    assert einkauf.post(pfad, json={"erwartet": erwartet + 1}).status_code == 409
    antwort = einkauf.post(pfad, json={"erwartet": erwartet})
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["anzahl_geaendert"] + antwort.json()["anzahl_neu"] == erwartet
