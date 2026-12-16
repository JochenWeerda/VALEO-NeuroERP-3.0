"""Merkmale, Artikelvorlagen, Varianten und Aenderungsprotokoll (ADR artikelvarianten-katalogquellen-20261215, A2a).

Gegen den Pruefstand, zurueckgerollt. Beispiel Saatgut: Vorlage "Winterweizen Z-Saatgut" mit den Identitaetsmerkmalen
Sorte und Beizung, fester Kulturart und vorbelegter Einheit.
"""
from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


@pytest.fixture
def k(require_db, monkeypatch):
    from testgrenze import pruefstand_erlaubt

    url = sa.engine.make_url(os.environ["TEST_DATABASE_URL"])
    assert pruefstand_erlaubt(url)
    engine = sa.create_engine(url, poolclass=sa.pool.NullPool,
                              connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
    verbindung = engine.connect()
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)
    t = f"av-{uuid.uuid4().hex[:8]}"
    try:
        s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
        s.execute(sa.text("INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv) "
                          "VALUES (:id, :t, '300', 'Saatgut', true)"), {"id": f"{t}-h", "t": t})
        s.execute(sa.text("INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                          "haupt_id, aktiv) VALUES (:id, :t, '310', 'Getreide', :h, true)"),
                  {"id": f"{t}-o", "t": t, "h": f"{t}-h"})
        s.execute(sa.text("INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, "
                          "aktiv) VALUES (:id, :t, '311', 'Winterweizen', :o, true)"),
                  {"id": f"{t}-wg", "t": t, "o": f"{t}-o"})
        yield {"db": s, "t": t, "wg": f"{t}-wg"}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def _vorlage(k):
    from app.services import artikel_vorlagen as av

    db, t = k["db"], k["t"]
    av.merkmal_anlegen(db, t, schluessel="sorte", bezeichnung="Sorte", datentyp="referenz", merkmalsart="identitaet",
                       referenz_auf="sorte")
    av.merkmal_anlegen(db, t, schluessel="beizung", bezeichnung="Beizung", datentyp="auswahl",
                       merkmalsart="identitaet", auswahlwerte=["ungebeizt", "Standard", "Insektizid"])
    av.merkmal_anlegen(db, t, schluessel="kulturart", bezeichnung="Kulturart", datentyp="text",
                       merkmalsart="information")
    av.merkmal_anlegen(db, t, schluessel="koerner_je_eh", bezeichnung="Koerner je EH", datentyp="zahl_einheit",
                       einheit="Korn", merkmalsart="spezifikation")
    return av.vorlage_anlegen(db, t, warengruppe_id=k["wg"], bezeichnung="Winterweizen Z-Saatgut", akteur="anna",
                              merkmale_=[{"merkmal": "sorte", "regel": "je_variante"},
                                         {"merkmal": "beizung", "regel": "vorbelegt", "wert": "Standard"},
                                         {"merkmal": "kulturart", "regel": "fest", "wert": "Winterweizen"},
                                         {"merkmal": "koerner_je_eh", "regel": "vorbelegt", "wert": 500000}],
                              vorbelegungen=[{"feld": "unit", "wert": "EH", "regel": "vorbelegt"},
                                             {"feld": "chargenpflicht", "wert": True, "regel": "fest"}])


def test_merkmal_typen_werden_geprueft(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_vorlagen as av

    db, t = k["db"], k["t"]
    with pytest.raises(ValidationFailedError, match="Einheit"):
        av.merkmal_anlegen(db, t, schluessel="tkg", bezeichnung="TKG", datentyp="zahl", einheit="g",
                           merkmalsart="spezifikation")
    with pytest.raises(ValidationFailedError, match="Merkmalsart"):
        av.merkmal_anlegen(db, t, schluessel="tkg", bezeichnung="TKG", datentyp="zahl", merkmalsart="istwert")
    m = av.merkmal_anlegen(db, t, schluessel="n_gehalt", bezeichnung="N-Gehalt", datentyp="zahl_einheit",
                           einheit="%", merkmalsart="identitaet")
    assert av.wert_pruefen(m, "27,0") == 27
    assert av.wert_pruefen(m, "13.5") == 13.5
    with pytest.raises(ValidationFailedError, match="passt nicht"):
        av.wert_pruefen(m, "viel")
    with pytest.raises(ValidationFailedError, match="gibt es schon"):
        av.merkmal_anlegen(db, t, schluessel="n_gehalt", bezeichnung="N", datentyp="zahl", merkmalsart="information")
    with pytest.raises(ValidationFailedError, match="Schluessel"):
        av.merkmal_anlegen(db, t, schluessel="N-Gehalt", bezeichnung="N", datentyp="zahl", merkmalsart="information")


def test_varianten_nach_vorlage_eindeutig_und_ohne_kartesik(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_vorlagen as av

    db, t = k["db"], k["t"]
    v = _vorlage(k)
    assert [m["schluessel"] for m in v["merkmale"]] == ["sorte", "beizung", "kulturart", "koerner_je_eh"]
    assert next(m for m in v["merkmale"] if m["schluessel"] == "sorte")["pflicht"]  # Identitaet ist Pflicht
    a = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-RGT-STD", bezeichnung="RGT Reform Z, Standardbeize",
                            akteur="anna", merkmalwerte={"sorte": "RGT Reform"})
    assert a["merkmale"] == {"sorte": "RGT Reform", "beizung": "Standard", "kulturart": "Winterweizen",
                             "koerner_je_eh": 500000}
    assert (a["unit"], a["chargenpflicht"], a["vorlage_id"]) == ("EH", True, v["id"])
    b = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-RGT-UNG", bezeichnung="RGT Reform Z, ungebeizt",
                            akteur="anna", merkmalwerte={"sorte": "RGT Reform", "beizung": "ungebeizt"},
                            felder={"unit": "Sack"})
    assert b["unit"] == "Sack" and b["identitaet_schluessel"] != a["identitaet_schluessel"]
    # Nur die angelegten Kombinationen existieren - keine Erzeugung aller Sorten x Beizungen.
    assert len(av.varianten(db, t, v["id"])) == 2
    with pytest.raises(ValidationFailedError, match="schon vergeben: Artikel WW-RGT-STD"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-RGT-2", bezeichnung="doppelt", akteur="anna",
                            merkmalwerte={"sorte": "RGT Reform", "beizung": "Standard", "koerner_je_eh": 450000})
    with pytest.raises(ValidationFailedError, match="Sorte fehlt"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-X", bezeichnung="ohne Sorte", akteur="anna")
    with pytest.raises(ValidationFailedError, match="Kulturart ist in der Vorlage fest"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-X", bezeichnung="x", akteur="anna",
                            merkmalwerte={"sorte": "Asory", "kulturart": "Sommerweizen"})
    with pytest.raises(ValidationFailedError, match="chargenpflicht ist in der Vorlage fest"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-X", bezeichnung="x", akteur="anna",
                            merkmalwerte={"sorte": "Asory"}, felder={"chargenpflicht": False})
    with pytest.raises(ValidationFailedError, match="keine erlaubte Auswahl"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-X", bezeichnung="x", akteur="anna",
                            merkmalwerte={"sorte": "Asory", "beizung": "Fungizid extra"})
    with pytest.raises(ValidationFailedError, match="nicht in der Vorlage: tkg"):
        av.variante_anlegen(db, t, v["id"], artikelnummer="WW-X", bezeichnung="x", akteur="anna",
                            merkmalwerte={"sorte": "Asory", "tkg": 48})


def test_merkmalwert_aendern_regeln_und_protokoll(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_protokoll, artikel_vorlagen as av

    db, t = k["db"], k["t"]
    v = _vorlage(k)
    a = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-1", bezeichnung="a", akteur="anna",
                            merkmalwerte={"sorte": "Asory"})
    b = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-2", bezeichnung="b", akteur="anna",
                            merkmalwerte={"sorte": "Asory", "beizung": "ungebeizt"})
    with pytest.raises(ValidationFailedError, match="fest; aendern nur ueber die Vorlage"):
        av.merkmalwert_setzen(db, t, a["id"], "kulturart", "Dinkel", "bernd")
    with pytest.raises(ValidationFailedError, match="schon vergeben: Artikel WW-1"):
        av.merkmalwert_setzen(db, t, b["id"], "beizung", "Standard", "bernd")
    neu = av.merkmalwert_setzen(db, t, b["id"], "beizung", "Insektizid", "bernd", grund="Umstellung Beize")
    assert neu["identitaet_schluessel"] != b["identitaet_schluessel"]
    verlauf = artikel_protokoll.verlauf(db, t, "artikel", b["id"])
    assert [(e["feld"], e["alt"], e["neu"], e["akteur"], e["grund"]) for e in verlauf][0] == (
        "merkmal.beizung", "ungebeizt", "Insektizid", "bernd", "Umstellung Beize")
    assert verlauf[-1]["feld"] == "anlage" and verlauf[-1]["quelle"] == "vorlage"
    with pytest.raises(sa.exc.DBAPIError, match="unveraenderbar"):
        with db.begin_nested():
            db.execute(sa.text("UPDATE domain_inventory.artikel_aenderungen SET akteur = 'x' WHERE tenant_id = :t"),
                       {"t": t})


def test_vorlage_aendern_wirkt_erst_nach_bestaetigter_vorschau(k):
    from app.core.exceptions import ValidationFailedError
    from app.services import artikel_protokoll, artikel_vorlagen as av

    db, t = k["db"], k["t"]
    v = _vorlage(k)
    a = av.variante_anlegen(db, t, v["id"], artikelnummer="WW-1", bezeichnung="a", akteur="anna",
                            merkmalwerte={"sorte": "Asory"})
    av.variante_anlegen(db, t, v["id"], artikelnummer="WW-2", bezeichnung="b", akteur="anna",
                        merkmalwerte={"sorte": "Julius"})
    assert av.anwenden_vorschau(db, t, v["id"]) == []
    av.vorlage_aendern(db, t, v["id"], "chef", grund="Gefahrstoffkennzeichnung",
                       merkmale_=[{"merkmal": "kulturart", "regel": "fest", "wert": "Winterweichweizen"}],
                       vorbelegungen=[{"feld": "gefahrgutklasse", "wert": "9", "regel": "fest"}])
    assert av.variante(db, t, a["id"])["merkmale"]["kulturart"] == "Winterweizen"  # nicht still geaendert
    vorschau = av.anwenden_vorschau(db, t, v["id"])
    assert sorted((z["artikelnummer"], z["feld"], z["soll"]) for z in vorschau) == [
        ("WW-1", "feld.gefahrgutklasse", "9"), ("WW-1", "merkmal.kulturart", "Winterweichweizen"),
        ("WW-2", "feld.gefahrgutklasse", "9"), ("WW-2", "merkmal.kulturart", "Winterweichweizen")]
    with pytest.raises(ValidationFailedError, match="Vorschau hat sich geaendert"):
        av.anwenden(db, t, v["id"], "chef", erwartet=3)
    av.anwenden(db, t, v["id"], "chef", erwartet=4, grund="Gefahrstoffkennzeichnung")
    nach = av.variante(db, t, a["id"])
    assert (nach["merkmale"]["kulturart"], nach["gefahrgutklasse"]) == ("Winterweichweizen", "9")
    assert av.anwenden_vorschau(db, t, v["id"]) == []
    felder = {e["feld"]: e["quelle"] for e in artikel_protokoll.verlauf(db, t, "artikel", a["id"])}
    assert felder["merkmal.kulturart"] == "vorlage" and felder["feld.gefahrgutklasse"] == "vorlage"
    assert {e["feld"] for e in artikel_protokoll.verlauf(db, t, "vorlage", v["id"])} >= {
        "anlage", "merkmal.kulturart", "feld.gefahrgutklasse"}


def _client(k, *rollen):
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1.endpoints import artikel_vorlagen
    from app.core.database import get_db
    from app.core.security import require_bearer_token
    from testgrenze import ersetze_bearer, ersetze_mandant

    app = FastAPI()
    ersetze_mandant(app, k["t"])
    ersetze_bearer(app, *rollen)
    app.include_router(artikel_vorlagen.router, prefix="/api/v1", dependencies=[Depends(require_bearer_token)])
    k["db"].rollback = lambda: None  # Fachfehler rollen im Test nicht die ganze Testtransaktion zurueck
    app.dependency_overrides[get_db] = lambda: k["db"]
    return TestClient(app, raise_server_exceptions=False)


def test_http_vorlage_variante_vorschau_und_rollen(k):
    basis = "/api/v1/stammdaten"
    leser = _client(k)
    assert leser.post(f"{basis}/merkmale", json={"schluessel": "sorte", "bezeichnung": "Sorte",
                                                 "datentyp": "text", "merkmalsart": "identitaet"}).status_code == 403
    c = _client(k, "EINKAUF_BEARBEITEN")
    assert c.post(f"{basis}/merkmale", json={"schluessel": "sorte", "bezeichnung": "Sorte", "datentyp": "text",
                                             "merkmalsart": "identitaet"}).status_code == 201
    antwort = c.post(f"{basis}/merkmale", json={"schluessel": "beizung", "bezeichnung": "Beizung",
                                                "datentyp": "auswahl", "merkmalsart": "identitaet",
                                                "auswahlwerte_text": "ungebeizt\nStandard\n"})
    assert antwort.status_code == 201 and antwort.json()["auswahlwerte"] == ["ungebeizt", "Standard"]
    v = c.post(f"{basis}/artikelvorlagen", json={"warengruppe_id": k["wg"], "bezeichnung": "WW Z-Saatgut"}).json()
    assert c.post(f"{basis}/artikelvorlagen/{v['id']}/merkmale", json={"merkmal": "sorte"}).status_code == 200
    assert c.post(f"{basis}/artikelvorlagen/{v['id']}/merkmale",
                  json={"merkmal": "beizung", "regel": "vorbelegt", "wert": "Standard"}).status_code == 200
    antwort = c.post(f"{basis}/artikelvorlagen/{v['id']}/vorbelegungen",
                     json={"feld": "chargenpflicht", "wert": "ja", "regel": "fest"})
    assert antwort.status_code == 200 and antwort.json()["vorbelegungen"][0]["wert"] is True
    antwort = c.post(f"{basis}/artikelvorlagen/{v['id']}/varianten",
                     json={"artikelnummer": "WW-1", "bezeichnung": "Asory Z", "merkmale_text": "sorte = Asory"})
    assert antwort.status_code == 201, antwort.text
    art = antwort.json()
    assert art["merkmale"] == {"sorte": "Asory", "beizung": "Standard"} and art["chargenpflicht"] is True
    doppelt = c.post(f"{basis}/artikelvorlagen/{v['id']}/varianten",
                     json={"artikelnummer": "WW-2", "bezeichnung": "x", "merkmalwerte": {"sorte": "Asory"}})
    assert doppelt.status_code == 409 and "WW-1" in doppelt.json()["detail"]
    assert c.get(f"{basis}/artikelvorlagen/unbekannt").status_code == 404
    assert [z["merkmal"] for z in c.get(f"/api/v1/articles/{art['id']}/merkmale").json()] == ["sorte", "beizung"]
    gesetzt = c.post(f"/api/v1/articles/{art['id']}/merkmale", json={"merkmal": "beizung", "wert": "ungebeizt"})
    assert gesetzt.status_code == 200 and gesetzt.json()["merkmale"]["beizung"] == "ungebeizt"
    aenderungen = c.get(f"/api/v1/articles/{art['id']}/aenderungen").json()
    assert [a["feld"] for a in aenderungen] == ["merkmal.beizung", "anlage"]
    assert aenderungen[0]["akteur"] == "5f0c2a9e"

    c.post(f"{basis}/artikelvorlagen/{v['id']}/merkmale", json={"merkmal": "beizung", "regel": "fest",
                                                                 "wert": "Standard"})
    vorschau = c.get(f"{basis}/artikelvorlagen/anwenden-vorschau").json()
    assert [(z["vorlage"], z["artikelnummer"], z["ist"], z["soll"]) for z in vorschau] == [
        ("WW Z-Saatgut", "WW-1", "ungebeizt", "Standard")]
    assert c.post(f"{basis}/artikelvorlagen/{v['id']}/actions/anwenden", json={"erwartet": 0}).status_code == 409
    assert c.post(f"{basis}/artikelvorlagen/{v['id']}/actions/anwenden", json={"erwartet": 1}).status_code == 200
    assert c.get(f"{basis}/artikelvorlagen/{v['id']}/anwenden-vorschau").json() == []
    assert c.get(f"{basis}/artikelvorlagen").json()[0]["varianten"] == 1
