"""PSM-Abgabe mit Sachkundepruefung (Paragraf 23 Abs. 1 PflSchG; Schritt P1, 17.12.2026).

Nur synthetische Personen, Nummern und Kennnummern (SYN...); keine echten Nachweise oder Ausweise.
"""
from __future__ import annotations

import os
import uuid
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

PDF = b"%PDF-1.4\n% synthetischer Nachweis\n%%EOF\n"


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
    t = f"psk-{uuid.uuid4().hex[:8]}"
    try:
        s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        kunde = str(uuid.uuid4())
        lege_kunden_an(s, t, kunde)
        s.execute(sa.text(
            "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, sales_price, "
            "is_active) VALUES (:a, :t, 'SYN-PROFI', 'Profifungizid 5 l', 'Stk', 120, TRUE), "
            "(:b, :t, 'SYN-HAUS', 'Gartenfungizid 250 ml', 'Stk', 9, TRUE), "
            "(:c, :t, 'SYN-DUENGER', 'Kalkammonsalpeter', 'dt', 40, TRUE)"),
            {"a": f"profi-{t}", "b": f"haus-{t}", "c": f"duenger-{t}", "t": t})
        from app.services import artikel_kennungen

        artikel_kennungen.anlegen(s, t, f"profi-{t}", "bvl_kennnummer", "SYN201-00", "test")
        artikel_kennungen.anlegen(s, t, f"haus-{t}", "bvl_kennnummer", "SYN202-00", "test")
        yield {"db": s, "t": t, "kunde": kunde}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _bvl(k) -> None:
    """Echter (nicht synthetischer) Datenstand mit Freischaltung: SYN202 hat eine Abpackung fuer Haus und Garten."""
    from app.services import psm_stamm
    from app.services.katalog import register

    daten = {"stand": [{"datum": "2026-12-01T00:00:00Z"}],
             "mittel": [{"kennr": "SYN201-00", "mittelname": "Profifungizid"},
                        {"kennr": "SYN202-00", "mittelname": "Gartenfungizid"}],
             "mittel_abpackung": [{"kennr": "SYN201-00", "abpackung_id": 1, "nichtberufliche_anwender": "N"},
                                  {"kennr": "SYN202-00", "abpackung_id": 2, "nichtberufliche_anwender": "N"},
                                  {"kennr": "SYN202-00", "abpackung_id": 3, "nichtberufliche_anwender": "J"}]}

    def holen(pfad: str, parameter: dict) -> dict:
        zeilen = daten.get(pfad.strip("/"), [])
        return {"items": zeilen} if pfad == "/stand/" else {"items": zeilen, "hasMore": False}

    if not register.ist_freigeschaltet(k["db"], k["t"], "bvl_psm"):
        register.freischalten(k["db"], k["t"], "bvl_psm", "test")
    psm_stamm.importieren(k["db"], k["t"], "test", holen=holen, tabellen=["mittel", "mittel_abpackung"])


def _beleg(k, doc_type: str, *artikel: str, kunde: bool = True) -> str:
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.services.docflow_service import DocflowService

    kopf = {"customer_id": k["kunde"]} if kunde else {}
    return DocflowService(k["db"], k["t"], "anna").create_document(DocflowCreateRequest.model_validate({
        **kopf, "doc_type": doc_type,
        "items": [{"article_number": a, "quantity": 1, "unit": "Stk", "unit_price": 10} for a in artikel]}))


def _freigeben(k, beleg: str) -> None:
    from app.services.docflow_service import DocflowService

    DocflowService(k["db"], k["t"], "anna").release(beleg, f"rel-{uuid.uuid4().hex}", None, None)


def _nachweis(k, **mehr):
    from app.services import psm_sachkunde

    angaben = {"rolle": "betrieb", "inhaber_name": "Erika Probe", "nachweis_nr": "SYN-SK-1",
               "ausstellende_stelle": "Pflanzenschutzdienst Probeland", "vorgelegt_am": date(2026, 12, 1),
               "ausweis_geprueft": True, **mehr}
    return psm_sachkunde.hinterlegen(k["db"], k["t"], k["kunde"], "verkauf", **angaben)


def test_nur_beruflich_aus_dem_bvl_stamm(k):
    from app.services import psm_sachkunde as p

    assert p.nur_beruflich(k["db"], k["t"], "SYN201-00")  # ohne Datenstand: im Zweifel Nachweis
    _bvl(k)
    assert p.nur_beruflich(k["db"], k["t"], "SYN201-00")
    assert not p.nur_beruflich(k["db"], k["t"], "SYN202-00")  # eine Abpackung fuer nichtberufliche Anwender


def test_lieferschein_sperrt_ohne_nachweis_und_haelt_die_pruefung_fest(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import psm_sachkunde as p

    _bvl(k)
    lieferung = _beleg(k, "sales_delivery", "SYN-DUENGER", "SYN-PROFI", "SYN-HAUS")
    status = p.beleg_status(k["db"], k["t"], lieferung)
    assert status["sperrt"] and not status["erfuellt"]
    assert [(z["position"], z["kennnummer"]) for z in status["positionen"]] == [(2, "SYN201-00")]
    with pytest.raises(ValidationFailedError, match="Sachkundenachweis des Erwerbers liegt nicht vor"):
        _freigeben(k, lieferung)

    eintrag = _nachweis(k)
    assert eintrag["status"] == "gueltig" and eintrag["wiedervorlage_am"] == date(2029, 12, 1)
    assert eintrag["kunde"] == f"Testkunde {k['kunde']}"
    _freigeben(k, lieferung)
    pruefung = p.beleg_status(k["db"], k["t"], lieferung)["pruefung"]
    assert (pruefung["grundlage"], pruefung["nachweis_id"], pruefung["kennnummern"]) == (
        "register", eintrag["id"], ["SYN201-00"])
    assert pruefung["abholer"] is None and pruefung["geprueft_von"] == "anna"
    with pytest.raises(sa.exc.DBAPIError, match="bleibt unveraendert"):
        with k["db"].begin_nested():
            k["db"].execute(sa.text("UPDATE domain_agrar.psm_abgabepruefungen SET abholer = 'erwerber' "
                                    "WHERE header_id = :h"), {"h": lieferung})


def test_angebot_und_auftrag_nur_hinweis_haus_und_garten_frei(k):
    from app.services import psm_sachkunde as p

    _bvl(k)
    auftrag = _beleg(k, "sales_order", "SYN-PROFI")
    status = p.beleg_status(k["db"], k["t"], auftrag)
    assert status["erforderlich"] and not status["sperrt"]
    _freigeben(k, auftrag)  # Auftrag sperrt nicht - die Abgabe ist die Lieferung
    _freigeben(k, _beleg(k, "sales_delivery", "SYN-HAUS"))  # Abpackung fuer Haus und Garten: kein Nachweis


def test_vorlage_am_tresen_fuer_den_barverkauf(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import psm_sachkunde as p

    _bvl(k)
    bon = _beleg(k, "pos_receipt", "SYN-PROFI", kunde=False)
    with pytest.raises(ValidationFailedError, match="Ausweis"):
        p.vorlage_erfassen(k["db"], k["t"], bon, "kasse", inhaber_name="Max Probe", nachweis_nr="SYN-SK-9",
                           ausstellende_stelle="LWK Probe", ausweis_geprueft=False, abholer="erwerber")
    with pytest.raises(ValidationFailedError, match="Vollmacht"):
        p.vorlage_erfassen(k["db"], k["t"], bon, "kasse", inhaber_name="Max Probe", nachweis_nr="SYN-SK-9",
                           ausstellende_stelle="LWK Probe", ausweis_geprueft=True, abholer="beauftragter")
    pruefung = p.vorlage_erfassen(k["db"], k["t"], bon, "kasse", inhaber_name="Max Probe", nachweis_nr="SYN-SK-9",
                                  ausstellende_stelle="LWK Probe", ausweis_geprueft=True,
                                  abholer="beauftragter", vollmacht_geprueft=True)
    assert (pruefung["grundlage"], pruefung["abholer"], pruefung["geprueft_von"]) == ("vorlage", "beauftragter", "kasse")
    with pytest.raises(ValidationFailedError, match="bereits erfasst"):
        p.vorlage_erfassen(k["db"], k["t"], bon, "kasse", inhaber_name="X", nachweis_nr="Y",
                           ausstellende_stelle="Z", ausweis_geprueft=True, abholer="erwerber")
    _freigeben(k, bon)


def test_register_wiedervorlage_dienstleister_und_unveraenderlich(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import psm_sachkunde as p

    heute = p.business_today()  # Betriebszeitzone statt UTC-Datum des Testrechners
    _bvl(k)
    alt = _nachweis(k, vorgelegt_am=date(2023, 1, 10))
    assert alt["status"] == "wiedervorlage"  # drei Jahre vorbei
    lieferung = _beleg(k, "sales_delivery", "SYN-PROFI")
    with pytest.raises(ValidationFailedError):
        _freigeben(k, lieferung)  # abgelaufene Wiedervorlage genuegt nicht

    with pytest.raises(ValidationFailedError, match="Dienstleister"):
        _nachweis(k, rolle="dienstleister", nachweis_nr="SYN-SK-2")
    lu = _nachweis(k, rolle="dienstleister", dienstleister_firma="Lohnunternehmen Probe", nachweis_nr="SYN-SK-2",
                   inhaber_name="Lars Lohn", vorgelegt_am=heute - timedelta(days=1), kopie=PDF)
    assert lu["kopie_vorhanden"]
    assert p.kopie(k["db"], k["t"], lu["id"])[0] == PDF
    _freigeben(k, lieferung)  # der Dienstleister ist sachkundig und beauftragt

    neu = _nachweis(k, vorgelegt_am=heute)  # erneute Vorlage derselben Nummer loest die alte ab
    zeilen = {z["id"]: z for z in p.liste(k["db"], k["t"], k["kunde"])}
    assert zeilen[alt["id"]]["beendet_grund"] == "Erneut vorgelegt" and zeilen[neu["id"]]["status"] == "gueltig"
    with pytest.raises(sa.exc.DBAPIError, match="bleibt unveraendert"):
        with k["db"].begin_nested():
            k["db"].execute(sa.text("UPDATE domain_agrar.psm_sachkundenachweise SET nachweis_nr = 'X' "
                                    "WHERE id = :id"), {"id": neu["id"]})
    with pytest.raises(sa.exc.DBAPIError, match="nicht geloescht"):
        with k["db"].begin_nested():
            k["db"].execute(sa.text("DELETE FROM domain_agrar.psm_sachkundenachweise WHERE id = :id"),
                            {"id": neu["id"]})
    with pytest.raises(ValidationFailedError, match="Zukunft"):
        _nachweis(k, nachweis_nr="SYN-SK-3", vorgelegt_am=heute + timedelta(days=1))


def test_rest_modelle_und_kompatible_compliance_sicht(k):
    from app.api.v1.endpoints.psm_sachkunde import BelegStatusOut, NachweisOut, PruefungOut
    from app.services import psm_sachkunde as p

    _bvl(k)
    eintrag = _nachweis(k)
    NachweisOut.model_validate(eintrag)
    lieferung = _beleg(k, "sales_delivery", "SYN-PROFI")
    _freigeben(k, lieferung)
    status = p.beleg_status(k["db"], k["t"], lieferung)
    BelegStatusOut.model_validate({**status, "nachweis": {**status["nachweis"], "status": "gueltig"}})
    PruefungOut.model_validate(status["pruefung"])


def test_belegmaske_bietet_die_vorlage_nur_bei_bedarf_an(k):
    from app.services.docflow_belegadapter import lies_beleg
    from app.services.docflow_service import DocflowService

    _bvl(k)
    svc = DocflowService(k["db"], k["t"], "anna")
    profi = _beleg(k, "sales_delivery", "SYN-PROFI")
    haus = _beleg(k, "sales_delivery", "SYN-HAUS")
    angeboten = {a.key for a in lies_beleg(svc, profi).aktionen}
    assert "sachkunde_vorlage" in angeboten and "freigeben" in angeboten
    assert "sachkunde_vorlage" not in {a.key for a in lies_beleg(svc, haus).aktionen}
    _nachweis(k)
    assert "sachkunde_vorlage" not in {a.key for a in lies_beleg(svc, profi).aktionen}  # Register genuegt


def test_masken_kundenakte_listen_und_beleg():
    from app.core.belegkommandos import BELEGKOMMANDOS
    from app.core.screen_definitions import get_screen_definition
    from app.core.screen_definitions_beleg import build_beleg_screen_definition

    akte = get_screen_definition("crm/customer-360")
    assert "psm_sachkunde" in [t["key"] for t in akte["tabs"]]
    assert "psm_sachkunde_hinterlegen" in [a["key"] for a in akte["actions"]]
    for liste in ("compliance/sachkunde-liste", "agrar/psm-sachkunde-register-liste"):
        assert get_screen_definition(liste)["dataSources"][0]["endpoint"] == "/api/v1/stammdaten/psm-sachkunde"
    for art, erwartet in (("sales_delivery", True), ("sales_invoice", True), ("sales_order", False)):
        keys = [a["key"] for a in build_beleg_screen_definition(art)["actions"]]
        assert ("sachkunde_vorlage" in keys) is erwartet, art
    assert BELEGKOMMANDOS["psm.sachkunde_vorlage"].pfad == "/docflow/{doc_id}/psm-sachkunde/vorlage"


def test_rest_wege_register_kopie_und_beendigung(k, monkeypatch):
    import base64

    from fastapi import HTTPException

    from app.api.v1.endpoints import psm_sachkunde as wege

    monkeypatch.setattr(wege, "gepruefter_akteur_aus_request", lambda request: "verkauf")
    db, t = k["db"], k["t"]
    # Die Ablehnungen fallen vor jedem Schreiben; ein echtes rollback wuerfe die Testdaten der Hilfstransaktion weg.
    monkeypatch.setattr(db, "rollback", lambda: None)
    angaben = {"rolle": "dienstleister", "inhaber_name": "Lohn Probe", "dienstleister_firma": "SYN Lohnbetrieb",
               "nachweis_nr": "SYN-SK-L", "ausstellende_stelle": "Pflanzenschutzdienst Probeland",
               "vorgelegt_am": "2026-12-01", "ausweis_geprueft": True}
    with pytest.raises(HTTPException) as fehler:
        wege.hinterlegen(k["kunde"], wege.NachweisIn(**angaben, kopie="kein base64!"), None, t, db)
    assert fehler.value.status_code == 422
    with pytest.raises(HTTPException) as fehler:
        wege.hinterlegen(k["kunde"], wege.NachweisIn(**{**angaben, "ausweis_geprueft": False}), None, t, db)
    assert fehler.value.status_code == 409
    with pytest.raises(HTTPException) as fehler:
        wege.hinterlegen(str(uuid.uuid4()), wege.NachweisIn(**angaben), None, t, db)
    assert fehler.value.status_code == 404

    neu = wege.hinterlegen(k["kunde"], wege.NachweisIn(**angaben, kopie=base64.b64encode(PDF).decode()), None, t, db)
    assert neu["dienstleister_firma"] == "SYN Lohnbetrieb"
    assert [z["id"] for z in wege.je_kunde(k["kunde"], t, db)] == [neu["id"]]
    assert wege.alle(t, db)["total"] == 1
    antwort = wege.kopie(neu["id"], t, db)
    assert antwort.body == PDF
    assert antwort.media_type == "application/pdf"
    with pytest.raises(HTTPException) as fehler:
        wege.kopie(str(uuid.uuid4()), t, db)
    assert fehler.value.status_code == 404

    beendet = wege.beenden(neu["id"], wege.BeendenIn(grund="Nachweis entzogen"), None, t, db)
    assert beendet["status"] == "beendet"
    with pytest.raises(HTTPException) as fehler:
        wege.beenden(str(uuid.uuid4()), wege.BeendenIn(grund="x"), None, t, db)
    assert fehler.value.status_code == 404


def test_rest_wege_am_beleg(k, monkeypatch):
    import asyncio

    from fastapi import HTTPException

    from app.api.v1.endpoints import docflow, psm_sachkunde as wege

    _bvl(k)
    db, t = k["db"], k["t"]
    monkeypatch.setattr(db, "rollback", lambda: None)  # Ablehnungen fallen vor jedem Schreiben
    lieferung = _beleg(k, "sales_delivery", "SYN-PROFI")
    stand = wege.beleg_status(lieferung, t, db)
    assert stand["sperrt"] is True
    assert stand["nachweis"] is None
    with pytest.raises(HTTPException) as fehler:
        wege.beleg_status(str(uuid.uuid4()), t, db)
    assert fehler.value.status_code == 404

    def vorlage(nutzer, **mehr):
        body = wege.VorlageIn(**{"inhaber_name": "Max Probe", "nachweis_nr": "SYN-SK-T",
                                 "ausstellende_stelle": "LWK Probe", "ausweis_geprueft": True,
                                 "abholer": "erwerber", **mehr})
        return asyncio.run(docflow.psm_sachkunde_vorlage(lieferung, body, tenant_id=t, db=db, nutzer=nutzer))

    verkauf = {"sub": "anna", "roles": ["SALES_BEARBEITEN"]}
    with pytest.raises(HTTPException) as fehler:
        vorlage({"sub": "gast", "roles": []})
    assert fehler.value.status_code == 403
    with pytest.raises(HTTPException) as fehler:
        vorlage({"roles": ["SALES_BEARBEITEN"]})
    assert fehler.value.status_code == 403
    with pytest.raises(HTTPException) as fehler:
        vorlage(verkauf, abholer="beauftragter")
    assert fehler.value.status_code == 409
    pruefung = vorlage(verkauf)
    assert pruefung.grundlage == "vorlage"
    assert pruefung.geprueft_von == "anna"
    assert wege.beleg_status(lieferung, t, db)["pruefung"]["nachweis_nr"] == "SYN-SK-T"
    _freigeben(k, lieferung)
