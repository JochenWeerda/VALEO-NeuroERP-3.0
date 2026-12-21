"""Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (Schritt S1c, 17.12.2026).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Sorten, Partner und Gebuehren (SYN...).
"""
from __future__ import annotations

import os
import uuid
from datetime import date
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

WJ = "2025/26"
TAG = date(2026, 3, 15)


@pytest.fixture
def s(require_db, monkeypatch):
    from stammsaetze import lege_kunden_an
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
    monkeypatch.setattr(db, "rollback", lambda: None)  # Ablehnungen fallen vor jedem Schreiben
    t = f"sla-{uuid.uuid4().hex[:8]}"
    try:
        db.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde = str(uuid.uuid4())
        lege_kunden_an(db, t, kunde)
        sorten = {}
        for nr, name in (("SYN-1", "Synthetica"), ("SYN-2", "Synthorama")):
            sorten[name] = str(uuid.uuid4())
            db.execute(sa.text(
                "INSERT INTO domain_shared.agrar_sorten (id, tenant_id, variety_number, name, crop_type, aktiv) "
                "VALUES (:id, :t, :nr, :name, 'Winterweizen', true)"), {"id": sorten[name], "t": t, "nr": nr,
                                                                        "name": name})
        artikel_vorlagen.merkmal_anlegen(db, t, schluessel="sorte", bezeichnung="Sorte", datentyp="referenz",
                                         merkmalsart="spezifikation", referenz_auf="sorte")
        for nr, name, einheit, sorte in (("SYN-WW", "Synthetica Z 25 kg", "kg", "Synthetica"),
                                         ("SYN-WW2", "Synthorama Z", "dt", "Synthorama"),
                                         ("SYN-OHNE", "Saatgut ohne Sorte", "kg", None)):
            db.execute(sa.text(
                "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
                "is_active) VALUES (:id, :t, :nr, :name, :e, 1, TRUE)"), {"id": f"{t}-{nr}", "t": t, "nr": nr,
                                                                          "name": name, "e": einheit})
            if sorte:
                artikel_vorlagen.merkmalwert_setzen(db, t, f"{t}-{nr}", "sorte", sorten[sorte], "test")
        yield {"db": db, "t": t, "kunde": kunde, "sorten": sorten}
    finally:
        db.close()
        aussen.rollback()
        verbindung.close()


def _lieferung(s, artikel: str, menge: int, einheit: str = "kg", tag: date = TAG) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    svc = DocflowService(s["db"], s["t"], "anna")
    beleg = svc.create_document(DocflowCreateRequest.model_validate({
        "customer_id": s["kunde"], "doc_type": "sales_delivery", "document_date": tag.isoformat(),
        "items": [{"article_number": artikel, "quantity": menge, "unit": einheit, "unit_price": 1}]}))
    svc.release(beleg, f"rel-{uuid.uuid4().hex}", None, None)
    return beleg


def _satz(s, sorte: str, eur_dt: str) -> None:
    from app.services.katalog import sorten

    sorten.gebuehr_setzen(s["db"], s["t"], s["sorten"][sorte], WJ, "test", lizenzgebuehr_eur_dt=D(eur_dt),
                          quelle="SYN-Gebuehrenliste 2025/26")


def _je_sorte(ergebnis):
    return {z["sorte"]: z for z in ergebnis["items"]}


def test_vorschau_je_sorte_mit_menge_satz_und_hinweisen(s):
    from app.services import saatgut_lizenzabrechnung as la

    _lieferung(s, "SYN-WW", 500)
    storno = _lieferung(s, "SYN-WW", 250)
    _lieferung(s, "SYN-WW2", 3, "dt")
    _lieferung(s, "SYN-OHNE", 100)
    _lieferung(s, "SYN-WW", 999, tag=date(2026, 7, 1))  # folgendes Wirtschaftsjahr
    s["db"].execute(sa.text("UPDATE domain_docflow.document_headers SET status = 'reversed' WHERE id = :id"),
                    {"id": storno})
    _satz(s, "Synthetica", "12.50")

    ergebnis = la.abrechnung(s["db"], s["t"], WJ)
    zeilen = _je_sorte(ergebnis)
    assert (zeilen["Synthetica"]["menge_kg"], zeilen["Synthetica"]["betrag"], zeilen["Synthetica"]["stand"]) == (
        D(500), D("62.50"), "offen")
    assert zeilen["Synthetica"]["gebuehr_quelle"] == "SYN-Gebuehrenliste 2025/26"
    assert (zeilen["Synthorama"]["menge_kg"], zeilen["Synthorama"]["stand"]) == (D(300), "ohne_gebuehr")
    # Ohne Sorte und ohne Saatgutpartie ist eine Position kein Saatgut (S1a) und zaehlt nirgends.
    assert (ergebnis["ohne_sorte"], ergebnis["offen"], ergebnis["summe_eur"]) == (0, 1, D("62.50"))
    with pytest.raises(la.ValidationFailedError, match="JJJJ/JJ"):
        la.abrechnung(s["db"], s["t"], "2025/27")


def test_festschreiben_zahlung_und_unveraenderlichkeit(s):
    from app.services import saatgut_lizenzabrechnung as la

    _lieferung(s, "SYN-WW", 500)
    _satz(s, "Synthetica", "12.50")
    with pytest.raises(la.ValidationFailedError, match="bestaetigt wurden 2"):
        la.festschreiben(s["db"], s["t"], WJ, "anna", 2)
    with pytest.raises(la.ValidationFailedError, match="noch nicht abgelaufen"):
        la.festschreiben(s["db"], s["t"], la.wirtschaftsjahr_am(la.business_today()), "anna", 1)
    fest = _je_sorte(la.festschreiben(s["db"], s["t"], WJ, "anna", 1))["Synthetica"]
    assert (fest["stand"], fest["festgeschrieben_betrag"]) == ("festgeschrieben", D("62.50"))
    with pytest.raises(la.ValidationFailedError, match="Keine offene Sorte"):
        la.festschreiben(s["db"], s["t"], WJ, "anna", 1)

    _lieferung(s, "SYN-WW", 100)  # Nachlieferung im selben Wirtschaftsjahr
    assert _je_sorte(la.abrechnung(s["db"], s["t"], WJ))["Synthetica"]["stand"] == "abweichend"

    with pytest.raises(DBAPIError, match="bleibt unveraendert"):
        with s["db"].begin_nested():
            s["db"].execute(sa.text("UPDATE domain_agrar.agrar_saatgut_lizenzen SET gesamt_gebuehr = 1 WHERE id = :id"),
                            {"id": fest["abrechnung_id"]})
    with pytest.raises(la.ValidationFailedError, match="Zukunft"):
        la.bezahlt(s["db"], s["t"], fest["abrechnung_id"], date(2099, 1, 1))
    la.bezahlt(s["db"], s["t"], fest["abrechnung_id"], date(2026, 9, 1))
    assert _je_sorte(la.abrechnung(s["db"], s["t"], WJ))["Synthetica"]["stand"] == "bezahlt"
    with pytest.raises(la.ValidationFailedError, match="bereits bezahlt"):
        la.verwerfen(s["db"], s["t"], fest["abrechnung_id"])
    with pytest.raises(DBAPIError, match="nicht geloescht"):
        with s["db"].begin_nested():
            s["db"].execute(sa.text("DELETE FROM domain_agrar.agrar_saatgut_lizenzen WHERE id = :id"),
                            {"id": fest["abrechnung_id"]})


def test_verwerfen_oeffnet_die_sorte_wieder(s):
    from app.services import saatgut_lizenzabrechnung as la

    _lieferung(s, "SYN-WW", 500)
    _satz(s, "Synthetica", "12.50")
    fest = _je_sorte(la.festschreiben(s["db"], s["t"], WJ, "anna", 1))["Synthetica"]
    _lieferung(s, "SYN-WW", 100)
    la.verwerfen(s["db"], s["t"], fest["abrechnung_id"])
    neu = _je_sorte(la.festschreiben(s["db"], s["t"], WJ, "anna", 1))["Synthetica"]
    assert (neu["stand"], neu["festgeschrieben_betrag"]) == ("festgeschrieben", D("75.00"))
    with pytest.raises(la.EntityNotFoundError):
        la.verwerfen(s["db"], s["t"], fest["abrechnung_id"])


def test_rest_wege(s, monkeypatch):
    from fastapi import HTTPException

    from app.api.v1.endpoints import saatgut_lizenzabrechnung as wege

    monkeypatch.setattr(wege, "gepruefter_akteur_aus_request", lambda _request: "anna")
    _lieferung(s, "SYN-WW", 500)
    _satz(s, "Synthetica", "12.50")
    db, t = s["db"], s["t"]
    vorschau = wege.LizenzabrechnungOut.model_validate(wege.lizenzabrechnung(WJ, t, db))
    assert (vorschau.offen, vorschau.items[0].id) == (1, s["sorten"]["Synthetica"])
    with pytest.raises(HTTPException) as fehler:
        wege.festschreiben(wege.FestschreibenIn(wirtschaftsjahr=WJ, anzahl=3), None, t, db)
    assert fehler.value.status_code == 409
    fest = wege.festschreiben(wege.FestschreibenIn(wirtschaftsjahr=WJ, anzahl=1), None, t, db)
    abrechnung_id = fest["items"][0]["abrechnung_id"]
    assert fest["items"][0]["id"] == abrechnung_id  # Zeilenaktionen adressieren die Abrechnung
    assert wege.bezahlt(abrechnung_id, wege.BezahltIn(), t, db)["summary"] == "Zahlung vermerkt."
    with pytest.raises(HTTPException) as fehler:
        wege.verwerfen(abrechnung_id, t, db)
    assert fehler.value.status_code == 409
    with pytest.raises(HTTPException) as fehler:
        wege.verwerfen(str(uuid.uuid4()), t, db)
    assert fehler.value.status_code == 404
    assert wege.lizenzabrechnung(None, t, db)["wirtschaftsjahr"] == wege.dienst.abzurechnendes_wirtschaftsjahr()
