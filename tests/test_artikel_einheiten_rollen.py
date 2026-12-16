"""Einheiten je Zweck, Umrechnung mit Gueltigkeit, Artikelrollen (ADR artikelvarianten-katalogquellen-20261215, A3).

Gegen den Pruefstand; Testwerte, keine Stammdaten.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.business_time import business_today
from app.core.database import SessionLocal
from app.services.gebinde_aufloesung import berechne_position
from app.services.preisbezug_position import StammUmrechnung
from test_gebinde_stamm_beleg import BASIS, _artikel, _einheit, _rechne, client, mandant  # noqa: F401

pytestmark = pytest.mark.integration


def test_umrechnung_mit_gueltigkeit(client, mandant):  # noqa: F811
    artikel = _artikel(mandant, "PSM-KAN")
    _einheit(client, "kan", "Kanister", gebindetyp=1, faktorherkunft=3, ergebniseinheit="l")
    assert client.put(f"{BASIS}/kan/gebindefaktoren/3/{artikel}", json={"faktor1": "5"}).status_code == 200
    wechsel = business_today() + timedelta(days=10)
    antwort = client.put(f"{BASIS}/kan/gebindefaktoren/3/{artikel}",
                         json={"faktor1": "10", "gueltig_ab": wechsel.isoformat()})
    assert antwort.status_code == 200, antwort.text
    zeilen = [(Decimal(str(z["faktor1"])), z["gueltig_ab"], z["gueltig_bis"])
              for z in antwort.json() if z["artikel_id"] == artikel]
    assert zeilen == [(Decimal(5), "2000-01-01", (wechsel - timedelta(days=1)).isoformat()),
                      (Decimal(10), wechsel.isoformat(), None)]

    assert _rechne(client, "kan", 4, artikel_id=artikel).json()["ergebnis"] == "20.000"  # heute: 5 l
    with SessionLocal() as db:
        assert berechne_position(db, mandant, "kan", Decimal(4), artikel_id=artikel,
                                 stichtag=wechsel).ergebnis == "40.000"
        assert StammUmrechnung(db, mandant, artikel, wechsel).faktor("kan", "l") == Decimal(10)
        assert StammUmrechnung(db, mandant, artikel, wechsel - timedelta(days=1)).faktor("kan", "l") == Decimal(5)
        with pytest.raises(IntegrityError, match="ex_gebindefaktor_ueberlappung"):  # Zeitraeume duerfen sich nicht decken
            db.execute(text(
                "INSERT INTO domain_shared.artikel_gebindefaktoren (id, tenant_id, einheit_kuerzel, stufe, artikel_id, "
                "faktor1, gueltig_ab) VALUES (gen_random_uuid()::text, :t, 'kan', 3, :a, 7, :ab)"),
                {"t": mandant, "a": artikel, "ab": wechsel + timedelta(days=5)})
        db.rollback()

    # ohne Datum aendert den heute gueltigen Zeitraum, der kuenftige bleibt
    assert client.put(f"{BASIS}/kan/gebindefaktoren/3/{artikel}", json={"faktor1": "6"}).status_code == 200
    assert _rechne(client, "kan", 1, artikel_id=artikel).json()["ergebnis"] == "6.000"
    rueckwaerts = client.put(f"{BASIS}/kan/gebindefaktoren/3/{artikel}",
                             json={"faktor1": "4", "gueltig_ab": date(1999, 1, 1).isoformat()})
    assert rueckwaerts.status_code == 200, rueckwaerts.text  # Luecke davor: endet am Tag vor dem naechsten Zeitraum
    assert [(z["gueltig_ab"], z["gueltig_bis"]) for z in rueckwaerts.json() if z["artikel_id"] == artikel][0] == (
        "1999-01-01", "1999-12-31")


def test_einheiten_je_zweck_an_der_gruppe(client):  # noqa: F811
    gruppe = {"gruppe_nr": "A3-DUE", "bezeichnung": "Duenger lose/Sack", "bestand_einheit": "dt", "ek_einheit": "t",
              "vk_einheit": "dt", "preis_einheit": "dt", "abrechnung_einheit": "t", "verpackung_einheit": "sack50",
              "transport_einheit": "pal"}
    angelegt = client.post("/artikel/mengeneinheiten/gruppen", json=gruppe)
    assert angelegt.status_code == 201, angelegt.text
    assert {k: angelegt.json()[k] for k in ("abrechnung_einheit", "verpackung_einheit", "transport_einheit")} == {
        "abrechnung_einheit": "t", "verpackung_einheit": "sack50", "transport_einheit": "pal"}
    geaendert = client.put("/artikel/mengeneinheiten/gruppen/A3-DUE", json={**gruppe, "transport_einheit": None})
    assert geaendert.status_code == 200 and geaendert.json()["transport_einheit"] is None


def test_artikelrollen(mandant):  # noqa: F811
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_protokoll, artikel_rollen

    artikel = _artikel(mandant, "ROLLE-1")
    with SessionLocal() as db:
        assert artikel_rollen.rollen(db, mandant, artikel) == []
        ergebnis = artikel_rollen.setzen(db, mandant, artikel, ["handelsware", "rohstoff"], "test")
        assert [r["bezeichnung"] for r in ergebnis] == ["Handelsware", "Rohstoff"]
        assert [r["rolle"] for r in artikel_rollen.setzen(db, mandant, artikel, ["rohstoff"], "test")] == ["rohstoff"]
        with pytest.raises(ValidationFailedError, match="mindestens eine"):
            artikel_rollen.setzen(db, mandant, artikel, [], "test")
        with pytest.raises(ValidationFailedError, match="Unbekannte Rolle"):
            artikel_rollen.setzen(db, mandant, artikel, ["lagerhaus"], "test")
        felder = [z["feld"] for z in artikel_protokoll.verlauf(db, mandant, "artikel", artikel)]
        assert felder.count("rollen") == 2
        db.rollback()
