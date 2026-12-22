"""Pflanzenschutz-Fristen und Verkaufswirkung (ADR artikelvarianten-katalogquellen-20261215, Punkt 23; K2).

Hinweis ab 60 Tagen vor Fristende, Klaerfall ohne erfasste Abverkaufsfrist, Sperre nach Ablauf der Abverkaufsfrist
oder bei Widerruf ohne Abverkaufsfrist - die Sperre greift in der Freigabe von Auftrag, Lieferschein, Rechnung und
Bon, das Angebot bekommt nur den Hinweis. Nur synthetische Kennnummern (SYN...).
"""
from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

T = date(2026, 12, 15)


@pytest.mark.parametrize("stichtag, zulassung, abverkauf, widerruf, erwartet", [
    (T, T + timedelta(days=200), None, None, "ok"),
    (T, T + timedelta(days=60), None, None, "hinweis"),
    (T, T + timedelta(days=61), None, None, "ok"),
    (T, T - timedelta(days=1), None, None, "klaerfall"),
    (T, T - timedelta(days=1), T + timedelta(days=90), None, "hinweis"),
    (T, T - timedelta(days=200), T - timedelta(days=1), None, "sperre"),
    (T, T + timedelta(days=300), None, T - timedelta(days=1), "sperre"),
    (T, T + timedelta(days=300), T + timedelta(days=10), T - timedelta(days=1), "hinweis"),
    (T, T + timedelta(days=300), T - timedelta(days=1), T - timedelta(days=30), "sperre"),
    (T, T + timedelta(days=300), None, T + timedelta(days=5), "ok"),  # Widerruf erst kuenftig wirksam
    (T, None, None, None, "ok"),
])
def test_stufe(stichtag, zulassung, abverkauf, widerruf, erwartet):
    from app.services.psm_fristen import stufe

    assert stufe(stichtag, zulassung, abverkauf, widerruf)[0] == erwartet


def test_unbekannte_kennnummer_ist_klaerfall():
    from app.services.psm_fristen import stufe

    assert stufe(T, None, None, None, im_katalog=False)[0] == "klaerfall"


@pytest.mark.parametrize("im_katalog", [True, False])
def test_erfasste_abverkaufsfrist_gilt_auch_ohne_zulassungsende(im_katalog):
    """Abnahme ST-08 (21.12.2026): die Frist aus dem Bescheid wurde ohne Katalogeintrag uebergangen."""
    from app.services.psm_fristen import stufe

    assert stufe(T, None, T - timedelta(days=1), None, im_katalog=im_katalog)[0] == "sperre"
    assert stufe(T, None, T, None, im_katalog=im_katalog)[0] == "hinweis"


# ------------------------------------------------------------------------------------------------ Pruefstand

@pytest.fixture
def k(require_db, monkeypatch):
    from stammsaetze import lege_kunden_an
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)
    t = f"psm-{uuid.uuid4().hex[:8]}"
    try:
        s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde = str(uuid.uuid4())
        lege_kunden_an(s, t, kunde)
        # Sachkunde des Erwerbers (Schritt P1) liegt vor - hier werden die Fristen geprueft, nicht die Sachkunde.
        from app.services import psm_sachkunde

        psm_sachkunde.hinterlegen(s, t, kunde, "test", rolle="betrieb", inhaber_name="Erika Probe",
                                  nachweis_nr="SYN-SK-F", ausstellende_stelle="Pflanzenschutzdienst Probeland",
                                  vorgelegt_am=date(2025, 1, 2), ausweis_geprueft=True)
        s.execute(sa.text(
            "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
            "is_active) VALUES (:a, :t, 'SYN-PSM-1', 'Probefungizid EC 5 l', 'Stk', 120, TRUE), "
            "(:b, :t, 'SYN-DUENGER', 'Kalkammonsalpeter', 'dt', 40, TRUE)"),
            {"a": f"art-{t}", "b": f"art2-{t}", "t": t})
        yield {"db": s, "t": t, "kunde": kunde, "artikel": f"art-{t}"}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _katalog(k, zul_ende: date, aufbrauch: date | None = None, weitere: list[dict] | None = None) -> None:
    """Echter (nicht synthetischer) Lauf mit Freischaltung - der Verkauf liest nur echte Katalogdaten."""
    from app.services.katalog import import_lauf, register
    from app.services.katalog.provider_bvl_psm import BvlPsmProvider

    mittel = {"kennr": "SYN100-00", "mittelname": "Probefungizid EC", "zul_ende": f"{zul_ende}T00:00:00Z"}
    abgelaufen = [{**mittel, "aufbrauchfrist": f"{aufbrauch}T00:00:00Z"}] if aufbrauch else []

    def holen(pfad: str, parameter: dict) -> dict:
        if pfad == "/stand/":
            return {"items": [{"stand": str(T)}]}
        return {"items": [mittel, *(weitere or [])] if pfad == "/mittel/" else abgelaufen, "hasMore": False}

    if not register.ist_freigeschaltet(k["db"], k["t"], "bvl_psm"):
        register.freischalten(k["db"], k["t"], "bvl_psm", "test")
    lauf = import_lauf.ausfuehren(k["db"], k["t"], "bvl_psm", "test", provider=BvlPsmProvider(holen=holen))
    assert lauf["status"] == "fertig"


def _beleg(k, doc_type: str, datum: date | None = None) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    kopf = {"document_date": f"{datum}T10:00:00+00:00"} if datum else {}
    return DocflowService(k["db"], k["t"], "anna").create_document(DocflowCreateRequest.model_validate({
        **kopf, "doc_type": doc_type, "customer_id": k["kunde"], "items": [
            {"article_number": "SYN-DUENGER", "quantity": 10, "unit": "dt", "unit_price": 40},
            {"article_number": "SYN-PSM-1", "quantity": 2, "unit": "Stk", "unit_price": 120}]}))


def _freigeben(k, kennung: str) -> None:
    from app.services.docflow_service import DocflowService

    DocflowService(k["db"], k["t"], "anna").release(kennung, f"rel-{uuid.uuid4().hex}", None, None)


def test_ohne_bvl_kennnummer_kein_pflanzenschutz(k):
    from app.services import psm_fristen

    assert psm_fristen.bewertung(k["db"], k["t"], k["artikel"]) is None
    assert psm_fristen.beleg_pruefen(k["db"], k["t"], _beleg(k, "sales_order")) == []


def test_fristen_wirken_im_beleg(k):
    from app.core.business_time import business_today
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_kennungen, psm_fristen

    heute = business_today()  # Abstaende von Tagen: Belegdatum (UTC) und Geschaeftstag (Berlin) koennen um Mitternacht auseinanderliegen
    db = k["db"]
    artikel_kennungen.anlegen(db, k["t"], k["artikel"], "bvl_kennnummer", "SYN100-00", "test")
    assert psm_fristen.bewertung(db, k["t"], k["artikel"])["stufe"] == "klaerfall"  # noch nicht im Katalog

    _katalog(k, heute + timedelta(days=30))
    b = psm_fristen.bewertung(db, k["t"], k["artikel"])
    assert (b["stufe"], b["kennnummer"], b["mittel"]) == ("hinweis", "SYN100-00", "Probefungizid EC")
    auftrag = _beleg(k, "sales_order")
    assert [(z["position"], z["stufe"]) for z in psm_fristen.beleg_pruefen(db, k["t"], auftrag)] == [(2, "hinweis")]
    _freigeben(k, auftrag)  # Hinweis sperrt nicht

    _katalog(k, heute - timedelta(days=10), aufbrauch=heute + timedelta(days=300))
    b = psm_fristen.bewertung(db, k["t"], k["artikel"])
    assert (b["stufe"], b["aufbrauch_bis"]) == ("klaerfall", heute + timedelta(days=300))
    _freigeben(k, _beleg(k, "sales_delivery"))  # Klaerfall sperrt nicht

    with pytest.raises(ValidationFailedError, match="Fundstelle"):
        psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="bescheid",
                                   abverkauf_bis=heute - timedelta(days=5))
    psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="bescheid", fundstelle="AZ 1234-SYN",
                               abverkauf_bis=heute - timedelta(days=5))
    assert psm_fristen.bewertung(db, k["t"], k["artikel"])["stufe"] == "sperre"
    for doc_type in ("sales_order", "sales_invoice"):
        with pytest.raises(ValidationFailedError, match="nicht mehr verkehrsfaehig.*SYN-PSM-1.*SYN100-00"):
            _freigeben(k, _beleg(k, doc_type))
    angebot = _beleg(k, "sales_offer")
    assert psm_fristen.beleg_pruefen(db, k["t"], angebot)[0]["stufe"] == "hinweis"
    _freigeben(k, angebot)  # das Angebot sperrt nicht, der Folgeauftrag schon

    zeile = psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="manuell",
                                       widerrufen_am=heute - timedelta(days=5), bemerkung="Widerrufsliste")
    assert zeile["abverkauf_bis"] is None  # ersetzt die vorige Erfassung
    assert "widerrufen" in psm_fristen.bewertung(db, k["t"], k["artikel"])["meldung"]
    assert [f["kennnummer"] for f in psm_fristen.fristen(db, k["t"])] == ["SYN100-00"]
    assert [(f["artikelnummer"], f["stufe"]) for f in psm_fristen.faellige(db, k["t"])] == [("SYN-PSM-1", "sperre")]


def test_rechnung_nach_rechtmaessiger_lieferung_sperrt_nicht(k):
    """Abgabe ist die Lieferung: die spaetere Rechnung prueft zum Lieferdatum, nicht zum Rechnungsdatum."""
    from app.api.v1.schemas.docflow_schemas import DocflowConvertRequest
    from app.core.business_time import business_today
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_kennungen, psm_fristen
    from app.services.docflow_service import DocflowService

    heute = business_today()
    db = k["db"]
    artikel_kennungen.anlegen(db, k["t"], k["artikel"], "bvl_kennnummer", "SYN100-00", "test",
                              gueltig_ab=heute - timedelta(days=60))
    _katalog(k, heute - timedelta(days=40), aufbrauch=heute + timedelta(days=300))
    psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="manuell",
                               abverkauf_bis=heute - timedelta(days=10), aufbrauch_bis=heute + timedelta(days=300))

    lieferung = _beleg(k, "sales_delivery", heute - timedelta(days=20))  # in der Abverkaufsfrist geliefert
    _freigeben(k, lieferung)
    rechnung = str(DocflowService(db, k["t"], "anna").convert(lieferung, DocflowConvertRequest(
        target_doc_type="sales_invoice", idempotency_key=f"conv-{uuid.uuid4().hex}"))["target_doc_id"])
    zeile = [z for z in psm_fristen.beleg_pruefen(db, k["t"], rechnung)][0]
    assert zeile["stufe"] == "hinweis" and zeile["abgabe_aus"]
    assert zeile["stichtag"] == heute - timedelta(days=20)
    assert "Aufbrauch durch Anwender bis" in zeile["meldung"] and "geliefert mit" in zeile["meldung"]
    # Die Umwandlung ist gelungen und der Folgebeleg offen: nachtraegliche Rechnung ueber rechtmaessige Lieferung.

    auftrag = _beleg(k, "sales_order", heute - timedelta(days=20))
    _freigeben(k, auftrag)  # in der Abverkaufsfrist bestaetigt
    with pytest.raises(ValidationFailedError, match="Abverkaufsfrist"), db.begin_nested():
        DocflowService(db, k["t"], "anna").convert(auftrag, DocflowConvertRequest(
            target_doc_type="sales_delivery", idempotency_key=f"conv-{uuid.uuid4().hex}"))

    with pytest.raises(ValidationFailedError, match="Abverkaufsfrist"):  # Direktrechnung heute: Abgabe heute
        _freigeben(k, _beleg(k, "sales_invoice"))


def test_bvl_zeitangaben_sind_utc():
    """PSM-API-Erlaeuterungen 2.3: 2012-03-20T23:00:00Z ist der 21.03.2012 (MEZ), Sommerzeit zwei Stunden."""
    from app.services.katalog.provider_bvl_psm import bvl_datum

    assert bvl_datum("2012-03-20T23:00:00Z") == date(2012, 3, 21)
    assert bvl_datum("2009-08-10T22:00:00Z") == date(2009, 8, 11)
    assert bvl_datum("2031-12-31T00:00:00Z") == date(2031, 12, 31)
    assert bvl_datum("") is None and bvl_datum("kein Datum") is None


def test_erneute_zulassung_ist_kein_klaerfall(k):
    """Neue Generation derselben Kenn-Nummer: Hinweis zum Aktualisieren statt Klaerfall oder Sperre."""
    from app.core.business_time import business_today
    from app.services import artikel_kennungen, psm_fristen

    heute = business_today()
    artikel_kennungen.anlegen(k["db"], k["t"], k["artikel"], "bvl_kennnummer", "SYN100-00", "test")
    _katalog(k, heute - timedelta(days=10), weitere=[
        {"kennr": "SYN100-01", "mittelname": "Probefungizid EC", "zul_ende": f"{heute + timedelta(days=3650)}T00:00:00Z"}])
    b = psm_fristen.bewertung(k["db"], k["t"], k["artikel"])
    assert b["stufe"] == "hinweis" and "erneut zugelassen als SYN100-01" in b["meldung"]
    _freigeben(k, _beleg(k, "sales_delivery"))


def test_aufbrauchfrist_sperrt_den_verkauf_nicht_frei():
    """Die Aufbrauchfrist gilt fuer den Anwender; nach der Abverkaufsfrist bleibt der Verkauf gesperrt."""
    from app.services.psm_fristen import stufe

    art, _ = stufe(T, T - timedelta(days=200), T - timedelta(days=20), None)
    assert art == "sperre"


def test_frist_erfassen_prueft_eingaben(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import psm_fristen

    db = k["db"]
    with pytest.raises(ValidationFailedError, match="Mindestens"):
        psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="manuell")
    with pytest.raises(ValidationFailedError, match="vor der Abverkaufsfrist"):
        psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="manuell", abverkauf_bis=T,
                                   aufbrauch_bis=T - timedelta(days=1))
    with pytest.raises(ValidationFailedError, match="Quelle"):
        psm_fristen.frist_erfassen(db, k["t"], "SYN100-00", "test", quelle="geraten", abverkauf_bis=T)
    with pytest.raises(ValidationFailedError, match="Kennnummer"):
        psm_fristen.frist_erfassen(db, k["t"], "  ", "test", quelle="manuell", abverkauf_bis=T)
