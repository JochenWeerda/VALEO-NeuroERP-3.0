"""KS-22: NaWaRo-Lieferungen, Uebersicht, Ernteerklaerung und Druckmitteilung aus den Ernteannahmen.

Gegen PostgreSQL in einer zurueckgerollten Transaktion auf dem Pruefstand; Mandanten, Erzeuger, Artikel und
Annahmen synthetisch. Nur Annahmen mit Kennzeichen nachhaltige Biomasse zaehlen, Mengen in dt aus dem Nettogewicht
(Position 65).
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal

import pytest

D = Decimal


@pytest.fixture()
def nawaro():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from testgrenze import pruefstand_erlaubt

    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if not url or not pruefstand_erlaubt(url):
        pytest.skip("Nur gegen den Pruefstand")
    with create_engine(url).connect() as conn:
        tx = conn.begin()
        try:
            t, fremd = f"nw-{uuid.uuid4().hex[:8]}", f"nw-f-{uuid.uuid4().hex[:6]}"
            for m in (t, fremd):
                conn.execute(text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"),
                             {"t": m})
            db = Session(bind=conn, join_transaction_mode="create_savepoint")
            yield db, t, fremd
        finally:
            tx.rollback()


def _erzeuger(db, t, nummer, name):
    from rls_domain_support import seed_row

    return str(seed_row(db.connection(), "domain_crm.customers", t, customer_number=nummer, company_name=name)["id"])


def _artikel(db, t, nummer):
    from rls_domain_support import seed_row

    return str(seed_row(db.connection(), "domain_inventory.articles", t, article_number=nummer, name=nummer)["id"])


def _annahme(db, t, erzeuger, artikel, kg, tag, nachhaltig=True, nuts2="DE94", status="final"):
    from rls_domain_support import seed_row

    annahme = seed_row(db.connection(), "domain_inventory.harvest_acceptances", t,
                       acceptance_number=f"EA-{uuid.uuid4().hex[:6]}", customer_id=erzeuger, article_id=artikel,
                       delivery_date=tag, is_sustainable_biomass=nachhaltig, origin_nuts2_code=nuts2,
                       origin_city="Aurich", release_status=status)
    seed_row(db.connection(), "domain_inventory.harvest_acceptance_positions", t,
             harvest_acceptance_id=annahme["id"], position_number=65, description="Nettogewicht", quantity_kg=kg)
    return str(annahme["id"])


def test_lieferungen_uebersicht_und_ernteerklaerung(nawaro):
    from sqlalchemy import text

    from app.core.exceptions import EntityNotFoundError
    from app.core.nawaro_druck import ernteerklaerung_pdf, uebersicht_pdf
    from app.services import nawaro_ernte as dienst

    db, t, fremd = nawaro
    janssen, meyer = _erzeuger(db, t, "10001", "Hof Janssen"), _erzeuger(db, t, "10002", "Hof Meyer")
    raps = _artikel(db, t, "RAPS")
    _annahme(db, t, janssen, raps, 24850, date(2026, 7, 20))
    _annahme(db, t, janssen, raps, 12000, date(2026, 7, 22), nuts2="DE93")
    _annahme(db, t, janssen, raps, 9999, date(2026, 7, 23), nachhaltig=False)    # nicht nachhaltig: zaehlt nicht
    _annahme(db, t, janssen, raps, 7777, date(2026, 7, 24), status="cancelled")  # storniert: zaehlt nicht
    _annahme(db, t, meyer, raps, 30000, date(2025, 7, 15))                       # anderes Erntejahr

    posten = dienst.lieferungen(db, t, erntejahr=2026)
    assert [(p["erzeuger_nr"], p["menge_dt"]) for p in posten] == [("10001", D("248.50")), ("10001", D("120.00"))]
    [zeile] = dienst.uebersicht(db, t, erntejahr=2026, artikel="RAPS")
    assert (zeile["erzeuger"], zeile["lieferungen"], zeile["menge_dt"], zeile["herkuenfte"]) == (
        "Hof Janssen", 2, D("368.50"), "DE93, DE94")
    assert {z["erntejahr"] for z in dienst.uebersicht(db, t)} == {2025, 2026}

    erklaerung = dienst.ernteerklaerung(db, t, janssen, 2026)
    assert (erklaerung["summe_dt"], erklaerung["erzeuger_nr"], len(erklaerung["lieferungen"])) == (D("368.50"), "10001", 2)
    assert ernteerklaerung_pdf(erklaerung).startswith(b"%PDF")
    # KS-22 26.12.2026: Kernaussagen nach RED II und das System des Mandanten stehen im Druck, mit Umlauten.
    assert erklaerung["zertifizierungssystem"] is None
    db.execute(text("UPDATE domain_shared.tenants SET settings = COALESCE(settings, '{}'::jsonb) || "
                    "'{\"nawaro\": {\"zertifizierungssystem\": \"REDcert-DE\"}}'::jsonb WHERE id = :t"), {"t": t})
    erklaerung = dienst.ernteerklaerung(db, t, "10001", 2026)
    assert erklaerung["zertifizierungssystem"] == "REDcert-DE"
    druck = _pdf_text(ernteerklaerung_pdf(erklaerung))
    for teil in ("Selbsterklärung nachhaltige Biomasse", "REDcert-DE", "1. Januar 2008", "Torfmoor", "NUTS-2",
                 "Konditionalität", "Art. 29 Abs. 2 bis 5"):
        assert teil in druck, teil
    assert uebersicht_pdf(dienst.uebersicht(db, t, erntejahr=2026), 2026).startswith(b"%PDF")
    with pytest.raises(EntityNotFoundError):
        dienst.ernteerklaerung(db, t, meyer, 2026)

    # Mandantengrenze: der andere Mandant sieht nichts davon
    assert dienst.lieferungen(db, fremd) == [] and dienst.uebersicht(db, fremd) == []
    with pytest.raises(EntityNotFoundError):
        dienst.ernteerklaerung(db, fremd, janssen, 2026)


def test_druckmitteilung_je_erzeuger_im_debitorenbereich(nawaro):
    from app.core.exceptions import EntityNotFoundError
    from app.core.nawaro_druck import erntemitteilungen_pdf
    from app.services import nawaro_ernte as dienst
    from rls_domain_support import seed_row

    db, t, fremd = nawaro
    raps = _artikel(db, t, "RAPS")
    for nummer, kg in (("10001", 20000), ("10002", 15000), ("20001", 5000)):
        _annahme(db, t, _erzeuger(db, t, nummer, f"Hof {nummer}"), raps, kg, date(2026, 7, 20))
    auftrag = str(seed_row(db.connection(), "domain_inventory.nawaro_print_notifications", t,
                           document_name="Raps-Mitteilung", harvest_year="2026", article_number="RAPS",
                           debtor_from="10000", debtor_to="19999", copies=2)["id"])
    mitteilungen = dienst.mitteilungen(db, t, auftrag)
    assert sorted((m["erzeuger_nr"], m["summe_dt"]) for m in mitteilungen) == [("10001", D("200.00")),
                                                                              ("10002", D("150.00"))]
    assert all(m["kopien"] == 2 and m["titel"] == "Raps-Mitteilung" for m in mitteilungen)
    assert erntemitteilungen_pdf(mitteilungen).startswith(b"%PDF")
    with pytest.raises(EntityNotFoundError):
        dienst.mitteilungen(db, fremd, auftrag)


def test_wege_sind_registriert():
    from app.main import app

    pfade = {r.path for r in app.routes}
    for pfad in ("/api/v1/agrar/nawaro/lieferungen", "/api/v1/agrar/nawaro/uebersicht",
                 "/api/v1/agrar/nawaro/uebersicht/druck", "/api/v1/agrar/nawaro/ernteerklaerung/{zeile_id}/druck",
                 "/api/v1/agrar/nawaro/print-notifications/{item_id}/druck"):
        assert pfad in pfade, pfad


def _pdf_text(pdf: bytes) -> str:
    from io import BytesIO

    from pypdf import PdfReader

    return " ".join((seite.extract_text() or "") for seite in PdfReader(BytesIO(pdf)).pages).replace("\n", " ")
