"""Aufzeichnungen nach SaatAufzV aus den Belegen (Schritt S1a, 17.12.2026).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Sorten, Partien und Partner (SYN...).
"""
from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core import business_time

pytestmark = pytest.mark.integration


@pytest.fixture
def s(require_db, monkeypatch):
    from stammsaetze import lege_kunden_an, lege_lieferanten_an
    from testgrenze import pruefstand_erlaubt

    from app.services import artikel_vorlagen

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    db = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(db, "commit", db.flush)
    t = f"sav-{uuid.uuid4().hex[:8]}"
    try:
        db.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde, lieferant = str(uuid.uuid4()), str(uuid.uuid4())
        lege_kunden_an(db, t, kunde)
        lege_lieferanten_an(db, t, lieferant)
        sorte = str(uuid.uuid4())
        db.execute(sa.text(
            "INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, crop_type, art_botanisch, "
            "aktiv) VALUES (:id, :t, 'SYN-1', 'Synthetica', 'Winterweizen', 'Triticum aestivum L.', true)"),
            {"id": sorte, "t": t})
        for nr, name in (("SYN-WW", "Synthetica Z-Saatgut 25 kg"), ("SYN-GERSTE", "Gerste Partie"),
                         ("SYN-DUENGER", "Kalkammonsalpeter")):
            db.execute(sa.text(
                "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
                "is_active) VALUES (:id, :t, :nr, :name, 'kg', 1, TRUE)"), {"id": f"{t}-{nr}", "t": t, "nr": nr,
                                                                             "name": name})
        artikel_vorlagen.merkmal_anlegen(db, t, schluessel="sorte", bezeichnung="Sorte", datentyp="referenz",
                                         merkmalsart="spezifikation", referenz_auf="sorte")
        artikel_vorlagen.merkmalwert_setzen(db, t, f"{t}-SYN-WW", "sorte", sorte, "test")
        # Gerste ohne Sortenmerkmal: Sorte, Kategorie und Anerkennungsnummer kommen aus der Saatgutpartie der Charge.
        partie = str(uuid.uuid4())
        db.execute(sa.text(
            "INSERT INTO domain_agrar.saatgut_partien (id, tenant_id, partie_nr, sorte_bezeichnung, art_code, z_stufe, "
            "anerkennungsnr, anerkennungsdatum, status, vermehrungsbetrieb, anbauflaeche_ha, saatgutmenge_kg) VALUES (:id, :t, 'SYN-P-1', 'Synthegerste', 'Hordeum vulgare L.', 'Z', "
            "'SYN-AN-0001', DATE '2026-08-01', 'ANERKANNT', 'SYN-Vermehrer', 5, 20000)"), {"id": partie, "t": t})
        db.execute(sa.text(
            "INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, "
            "initial_qty, current_qty, unit, saatgut_partie_id) VALUES (:id, :t, :a, 'LAGER-1', 'SYN-CH-1', 100, 100, "
            "'kg', :p)"), {"id": str(uuid.uuid4()), "t": t, "a": f"{t}-SYN-GERSTE", "p": partie})
        yield {"heute": business_time.business_today(), "db": db, "t": t, "kunde": kunde, "lieferant": lieferant, "sorte": sorte}
    finally:
        db.close()
        aussen.rollback()
        verbindung.close()


def _beleg(s, doc_type: str, positionen: list[dict], freigeben: bool = True) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    partner = {"supplier_id": s["lieferant"]} if doc_type == "goods_receipt" else {"customer_id": s["kunde"]}
    svc = DocflowService(s["db"], s["t"], "anna")
    beleg = svc.create_document(DocflowCreateRequest.model_validate({
        **partner, "doc_type": doc_type, "document_date": s["heute"].isoformat(),
        "items": [{"quantity": 10, "unit": "kg", "unit_price": 1, **p} for p in positionen]}))
    if freigeben:
        svc.release(beleg, f"rel-{uuid.uuid4().hex}", None, None)
    return beleg


def _liste(s, **mehr):
    from app.services.saatgut_aufzeichnungen import aufzeichnungen

    return aufzeichnungen(s["db"], s["t"], date(s["heute"].year, 1, 1), s["heute"], **mehr)


def test_eingang_und_ausgang_mit_pflichtangaben(s):
    _beleg(s, "goods_receipt", [{"article_number": "SYN-GERSTE", "charge": "SYN-CH-1"},
                                {"article_number": "SYN-DUENGER"}])
    _beleg(s, "sales_delivery", [{"article_number": "SYN-WW"}])
    _beleg(s, "sales_delivery", [{"article_number": "SYN-WW"}], freigeben=False)  # Entwurf: keine Bewegung

    zeilen = _liste(s)
    assert [(z["richtung"], z["artikelnummer"]) for z in zeilen] == [("eingang", "SYN-GERSTE"), ("ausgang", "SYN-WW")]
    eingang, ausgang = zeilen
    assert (eingang["sortenbezeichnung"], eingang["art"], eingang["kategorie"], eingang["nummer"]) == (
        "Synthegerste", "Hordeum vulgare L.", "Z", "SYN-AN-0001")
    assert eingang["partner"] == f"Testlieferant {s['lieferant']}"
    assert eingang["fehlt"] == []
    assert (ausgang["sortenbezeichnung"], ausgang["art"]) == ("Synthetica", "Triticum aestivum L.")
    assert ausgang["partner"]
    # Ohne Partie fehlen Kategorie und Anerkennungsnummer - die Aufzeichnung sagt es, statt sie still zu lassen.
    assert ausgang["fehlt"] == ["Kategorie", "Anerkennungsnummer"]
    assert [z["artikelnummer"] for z in _liste(s, richtung="eingang")] == ["SYN-GERSTE"]


def test_rechnung_aus_lieferschein_zaehlt_nicht_doppelt_storno_bleibt_sichtbar(s):
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(s["db"], s["t"], "anna")
    lieferung = _beleg(s, "sales_delivery", [{"article_number": "SYN-WW"}])
    quelle = svc.fetch_items(lieferung)[0]
    rechnung = svc.convert(lieferung, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"conv-{uuid.uuid4().hex}",
        quantities_by_source_item_id={str(quelle["id"]): 10}))["target_doc_id"]
    if svc.fetch_header(rechnung)["status"] == "draft":
        svc.release(rechnung, f"rel-{uuid.uuid4().hex}", None, None)
    direkt = _beleg(s, "sales_invoice", [{"article_number": "SYN-WW"}])  # Rechnung ohne Lieferung: eigener Ausgang

    zeilen = _liste(s)
    assert sorted(z["beleg_id"] for z in zeilen) == sorted([lieferung, direkt])
    s["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'reversed' WHERE id = :id"),
                    {"id": direkt})
    assert [z["storniert"] for z in _liste(s) if z["beleg_id"] == direkt] == [True]


def test_referenzmerkmal_nur_mit_vorhandener_sorte(s):
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_vorlagen

    with pytest.raises(ValidationFailedError, match="Sortenregister"):
        artikel_vorlagen.merkmalwert_setzen(s["db"], s["t"], f"{s['t']}-SYN-DUENGER", "sorte", "Phantasiesorte",
                                            "test")
    zulassung = artikel_vorlagen.merkmal_anlegen(
        s["db"], s["t"], schluessel="zulassung", bezeichnung="Zulassung", datentyp="referenz",
        merkmalsart="spezifikation", referenz_auf="zulassung")
    with pytest.raises(ValidationFailedError, match="PSM-Stamm"):
        artikel_vorlagen.referenz_pruefen(s["db"], s["t"], zulassung, "SYN999-00")
    assert artikel_vorlagen.referenz_pruefen(s["db"], s["t"], {"datentyp": "text"}, "frei") == "frei"


@pytest.mark.parametrize(("stunde", "erwartet"), [
    (22, date(2026, 12, 31)),
    (23, date(2027, 1, 1)),
])
def test_csv_rest_und_maske(s, monkeypatch, stunde, erwartet):
    from fastapi import HTTPException

    from app.api.v1.endpoints import saatgut_aufzeichnungen as wege
    from app.services.saatgut_aufzeichnungen import als_csv

    # Simulate the UTC runner just before and after midnight in Berlin.
    monkeypatch.setenv("BUSINESS_TIMEZONE", "Europe/Berlin")
    instant = datetime(2026, 12, 31, stunde, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(business_time, "business_now", lambda: instant.astimezone(business_time.business_timezone()))
    s["heute"] = business_time.business_today()
    assert s["heute"] == erwartet
    assert wege._zeitraum(None, None) == (date(erwartet.year, 1, 1), erwartet)

    _beleg(s, "sales_delivery", [{"article_number": "SYN-WW"}])
    antwort = wege.liste(None, None, None, s["t"], s["db"])
    assert (antwort["total"], antwort["unvollstaendig"]) == (1, 1)
    wege.AufzeichnungListeOut.model_validate(antwort)
    datei = wege.export(None, None, "ausgang", s["t"], s["db"])
    assert datei["filename"].startswith("saatgut-aufzeichnungen-")
    assert datei["filename"].endswith(".csv")
    inhalt = datei["csv"]
    kopf, zeile = inhalt.strip().split("\r\n")
    assert kopf.startswith("datum;richtung;beleg_nr;partner")
    assert ";Synthetica;" in zeile
    assert zeile.endswith("Kategorie, Anerkennungsnummer")
    with pytest.raises(HTTPException) as fehler:
        wege.liste(s["heute"], date(s["heute"].year - 1, 1, 1), None, s["t"], s["db"])
    assert fehler.value.status_code == 422
    # Formelbeginn aus Stammdaten wird entschaerft, Zahlen bleiben Zahlen.
    assert "'=HYPERLINK" in als_csv([{"partner": "=HYPERLINK(1)", "menge": "-5", "fehlt": []}])
    assert ";-5;" in als_csv([{"partner": "x", "menge": "-5", "fehlt": []}])


def test_maske_liste_und_download():
    from app.core.screen_definitions import get_screen_definition

    maske = get_screen_definition("agrar/saatgut/aufzeichnungen")
    assert maske["dataSources"][0]["endpoint"] == "/api/v1/saatgut/aufzeichnungen"
    csv = next(a for a in maske["actions"] if a["key"] == "csv")
    assert csv["download"]["endpoint"] == "/api/v1/saatgut/aufzeichnungen/export"
    assert {f["key"] for f in csv["inputFields"]} == {"von", "bis", "richtung"}
