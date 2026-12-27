"""Firmenangaben: eine Quelle, eine Maske (26.12.2026).

``/setup/firma`` speicherte bisher ein freies JSON in ``system_properties``, das kein Beleg las; Etikett,
NaWaRo-Selbsterklaerung, Streckendruck und CRM lesen ``tenants.settings``. Die Maske ``setup/firma`` pflegt jetzt
genau diese Angaben (flache Felder, dieselbe Schreibfunktion wie ``PUT /mandant/firmenangaben``).
"""
from __future__ import annotations

import os
import uuid

import pytest


@pytest.fixture()
def sitzung():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t = f"fa-{uuid.uuid4().hex[:8]}"
            conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active, settings) "
                              "VALUES (:t, 'Altname', true, CAST(:s AS jsonb))"),
                         {"t": t, "s": '{"futtermittel": {"registriernummer": "ALT", "weiteres": 1}, "waehrung": "EUR"}'})
            yield Session(bind=conn, join_transaction_mode="create_savepoint"), t
        finally:
            tx.rollback()


def test_maske_schreibt_die_eine_quelle_der_belege(sitzung):
    from app.api.v1.endpoints.mandant_firmenangaben import (
        FirmenangabenFlachIn,
        lese_firmenangaben,
        pflege_firmenangaben_maske,
    )
    from app.services.futtermittel_etikett import firmenangaben
    from app.services.nawaro_ernte import zertifizierungssystem

    db, t = sitzung
    leer = lese_firmenangaben(tenant_id=t, db=db)
    assert leer.id == "current" and not leer.vollstaendig and "USt-IdNr." in leer.fehlend

    teil = pflege_firmenangaben_maske(FirmenangabenFlachIn(firmenname=" Landhandel Test eG ", ort="Leer"),
                                      tenant_id=t, db=db)
    assert teil.id == "current"  # resource.v1: die Antwort bestaetigt das Objekt der Maske
    assert teil.summary.startswith("Firmenangaben gespeichert. Für Rechnungen fehlt noch: Straße, PLZ, USt-IdNr.")

    voll = pflege_firmenangaben_maske(FirmenangabenFlachIn(
        firmenname="Landhandel Test eG", strasse="Hafenstr. 1", plz="26789", ort="Leer", ust_id="de 123 456 789",
        rechnungskontakt_name="Buchhaltung", rechnungskontakt_email="rechnung@example.org",
        futtermittel_registriernummer="DE-NI-1", nawaro_zertifizierungssystem="REDcert-DE"), tenant_id=t, db=db)
    assert voll.vollstaendig and voll.summary == "Firmenangaben gespeichert." and voll.fehlend_text == "nichts"
    assert voll.ust_id == "DE123456789"

    # Die Leser der Belege sehen dieselben Angaben - keine zweite Quelle.
    assert firmenangaben(db, t) == {"name": "Landhandel Test eG", "strasse": "Hafenstr. 1", "plz": "26789",
                                    "ort": "Leer", "registriernummer": "DE-NI-1"}
    assert zertifizierungssystem(db, t) == "REDcert-DE"
    # Fremde Einstellungen und Teilschluessel bleiben erhalten.
    from sqlalchemy import text

    s = db.execute(text("SELECT settings FROM domain_shared.tenants WHERE id = :t"), {"t": t}).scalar()
    assert s["waehrung"] == "EUR" and s["futtermittel"]["weiteres"] == 1


def test_maskenfelder_entsprechen_dem_vertrag():
    from app.api.v1.endpoints.mandant_firmenangaben import FirmenangabenFlachIn, FirmenangabenOut
    from app.core.screen_definitions_domain_batch15 import build_setup_firma_screen_definition

    d = build_setup_firma_screen_definition()
    assert d["mode"] == "detail" and d["dataSources"][0]["endpoint"] == "/api/v1/mandant/firmenangaben"
    bearbeiten = next(a for a in d["actions"] if a["key"] == "edit")
    assert bearbeiten["commandEndpoint"] == "/api/v1/mandant/firmenangaben/actions/pflegen"
    assert {f["key"] for f in bearbeiten["inputFields"]} == set(FirmenangabenFlachIn.model_fields)
    angezeigt = {f["key"] for tab in d["tabs"] for f in tab["fields"]} | {s["key"] for s in d.get("summary", [])}
    assert angezeigt <= set(FirmenangabenOut.model_fields)


def test_alter_setup_weg_ist_entfernt():
    from app.main import app

    pfade = {getattr(r, "path", "") for r in app.routes}
    assert "/api/v1/setup/firma" not in pfade
    assert "/api/v1/mandant/firmenangaben/actions/pflegen" in pfade
