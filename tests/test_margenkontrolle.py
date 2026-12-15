"""Margenkontrolle und Nebenkostenvorgaben (Spec preisbezug-saatguteinheiten-20261210, PR 3).

Gegen den Pruefstand, zurueckgerollt, nur synthetische Daten. Spec-Beispiel 1.3: Duenger EK 285 EUR/t ergibt
28,50 EUR/dt; mit 15 EUR/t Fracht ist der Einstand 30,00 EUR/dt. Bei VK 33,50 EUR/dt betraegt der Rohertrag
3,50 EUR/dt, die Spanne 10,45 % und der Aufschlag 11,67 %.
"""
from __future__ import annotations

import os
import uuid
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration

DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe")


@pytest.fixture
def m(monkeypatch):
    from stammsaetze import lege_kunden_an
    from testgrenze import pruefstand_erlaubt

    try:
        engine = sa.create_engine(DB_URL, connect_args={"connect_timeout": 5, "application_name": "agent:claude"})
        verbindung = engine.connect()
    except Exception as fehler:  # noqa: BLE001
        pytest.skip(f"Datenbank nicht erreichbar: {fehler}")
    assert pruefstand_erlaubt(engine.url)
    aussen = verbindung.begin()
    s = Session(bind=verbindung, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(s, "commit", s.flush)
    t = f"mk-{uuid.uuid4().hex[:8]}"
    kunde = f"kunde-{uuid.uuid4().hex[:6]}"
    s.execute(sa.text("INSERT INTO domain_shared.tenants (id, name, is_active) VALUES (:t, :t, true)"), {"t": t})
    lege_kunden_an(s, t, kunde)
    s.execute(sa.text("INSERT INTO domain_shared.hauptwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, aktiv) "
                      "VALUES (:id, :t, '100', 'Duenger', true)"), {"id": f"{t}-h", "t": t})
    s.execute(sa.text("INSERT INTO domain_shared.oberwarengruppen (id, tenant_id, gruppe_nr, bezeichnung, haupt_id, "
                      "aktiv) VALUES (:id, :t, '110', 'Stickstoff', :h, true)"), {"id": f"{t}-o", "t": t, "h": f"{t}-h"})
    s.execute(sa.text("INSERT INTO domain_shared.warengruppen (id, tenant_id, gruppe_nr, bezeichnung, ober_id, aktiv) "
                      "VALUES (:id, :t, '111', 'KAS lose', :o, true)"), {"id": f"{t}-wg", "t": t, "o": f"{t}-o"})
    gruppe = str(uuid.uuid4())
    s.execute(sa.text("INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                      "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) "
                      "VALUES (:id, :t, 'LOSE-DT', 'Lose, Preis je dt', 't', 't', 't', 'dt', true)"), {"id": gruppe, "t": t})
    for nr, ek, vk, mit_gruppe in (("KAS-1", 285, 335, True), ("KAS-2", None, 335, True), ("OHNE", 100, 120, False)):
        s.execute(sa.text(
            "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, purchase_price, "
            "sales_price, warengruppe_id, mengeneinheitengruppe_id, lagerorte, is_active, category) "
            "VALUES (:id, :t, :nr, :nr, 't', :ek, :vk, :wg, :g, '[]', true, 'Duenger')"),
            {"id": f"{t}-{nr}", "t": t, "nr": nr, "ek": ek, "vk": vk, "wg": f"{t}-wg",
             "g": gruppe if mit_gruppe else None})
    try:
        yield {"db": s, "t": t, "kunde": kunde, "wg": f"{t}-wg"}
    finally:
        s.close()
        aussen.rollback()
        verbindung.close()


def test_spec_beispiel_duenger_mit_frachtvorgabe_der_warengruppe(m):
    from app.services.margenkontrolle import kalkulation_des_artikels, lege_vorgabe_an

    db, t = m["db"], m["t"]
    lege_vorgabe_an(db, t, warengruppe_id=m["wg"], art="Fracht", betrag=D(15), einheit="t")
    k = kalkulation_des_artikels(db, t, "KAS-1")
    assert k["einheit"] == "dt" and k["herkunft"] == "kalkulatorisch" and k["hinweise"] == []
    assert k["einstand"]["ek"]["kalkulation"] == {"betrag": "28.5000", "einheit": "dt"}
    assert [(n["art"], n["herkunft"], n["je_einheit"]) for n in k["einstand"]["nebenkosten"]] == [
        ("fracht", "kalkulatorisch", "1.5000")]
    assert k["kennzahlen"] == {"version": "preisbezug-1", "einheit": "dt", "einstand": "30.0000", "vk": "33.5000",
                               "rohertrag": "3.5000", "spanne_prozent": "10.45", "aufschlag_prozent": "11.67"}


def test_artikelvorgabe_ersetzt_warengruppe_und_neue_vorgabe_die_alte(m):
    from app.services.margenkontrolle import kalkulation_des_artikels, lege_vorgabe_an, vorgaben

    db, t = m["db"], m["t"]
    lege_vorgabe_an(db, t, warengruppe_id=m["wg"], art="fracht", betrag=D(15), einheit="t")
    lege_vorgabe_an(db, t, artikel_id="KAS-1", art="fracht", betrag=D(20), einheit="t")
    lege_vorgabe_an(db, t, artikel_id="KAS-1", art="maut", betrag=D("0.80"), einheit="dt")
    neu = lege_vorgabe_an(db, t, artikel_id="KAS-1", art="Maut", betrag=D("1.60"), einheit="dt", bezugsmenge=D(2))
    teile = {n["art"]: n["je_einheit"] for n in kalkulation_des_artikels(db, t, "KAS-1")["einstand"]["nebenkosten"]}
    assert teile == {"fracht": "2.0000", "maut": "0.8000"}  # Artikel 20 EUR/t statt Gruppe 15; 1,60 EUR je 2 dt

    alle = vorgaben(db, t, artikel_id=f"{t}-KAS-1", nur_aktive=False)
    assert sorted((v["art"], v["aktiv"]) for v in alle) == [("fracht", True), ("maut", False), ("maut", True)]
    assert neu["aktiv"] and neu["bezugsmenge"] == D(2)
    with pytest.raises(IntegrityError), db.begin_nested():  # zwei aktive gleicher Art: die Datenbank lehnt ab
        db.execute(sa.text("INSERT INTO domain_inventory.nebenkostenvorgaben (tenant_id, artikel_id, art, betrag, "
                           "einheit) VALUES (:t, :a, 'MAUT', 1, 'dt')"), {"t": t, "a": f"{t}-KAS-1"})


def test_hinweise_statt_sperre(m):
    from app.core.exceptions import ValidationFailedError
    from app.services.margenkontrolle import kalkulation_des_artikels, lege_vorgabe_an

    db, t = m["db"], m["t"]
    ohne_ek = kalkulation_des_artikels(db, t, "KAS-2")
    assert ohne_ek["einstand"] is None and ohne_ek["kennzahlen"] is None and ohne_ek["vk"]["kalkulation"]["betrag"] == "33.5000"
    assert "Einkaufspreis" in ohne_ek["hinweise"][0]
    ohne_bezug = kalkulation_des_artikels(db, t, "OHNE")
    assert ohne_bezug["einheit"] is None and "Kalkulationspreisbezug" in ohne_bezug["hinweise"][0]
    lege_vorgabe_an(db, t, artikel_id="KAS-1", art="energiezuschlag", betrag=D(3), einheit="eh")
    nicht = kalkulation_des_artikels(db, t, "KAS-1")
    assert nicht["einstand"] is None and nicht["kennzahlen"] is None and nicht["hinweise"]  # EH -> dt: kein Faktor
    with pytest.raises(ValidationFailedError):
        lege_vorgabe_an(db, t, artikel_id="KAS-1", warengruppe_id=m["wg"], art="fracht", betrag=D(1), einheit="t")


def test_marge_des_auftrags_je_position_und_summe(m):
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.docflow_service import DocflowService
    from app.services.margenkontrolle import lege_vorgabe_an, marge_des_belegs

    db, t = m["db"], m["t"]
    lege_vorgabe_an(db, t, warengruppe_id=m["wg"], art="fracht", betrag=D(15), einheit="t")
    zeilen = [DocflowLineInput(article_number="KAS-1", quantity=20, unit="t", unit_price=335, tax_rate=0),
              DocflowLineInput(article_number="KAS-1", quantity=50, unit="dt", unit_price=35, discount_percent=10,
                               tax_rate=0)]
    beleg = DocflowService(db, t, "verkauf-1").create_document(DocflowCreateRequest.model_validate({
        "doc_type": "sales_order", "doc_number": f"AU-{uuid.uuid4().hex[:6]}", "customer_id": m["kunde"],
        "items": [z.model_dump() for z in zeilen]}))

    marge = marge_des_belegs(db, t, beleg)
    pos = marge["positionen"]
    assert [p["rohertrag"] for p in pos] == ["700.00", "75.00"]  # 3,50 x 200 dt; (31,50 - 30) x 50 dt
    assert pos[1]["kennzahlen"]["vk"] == "31.5000" and pos[1]["menge"] == "50.0000"
    assert marge["summe"] == {"vk_netto": "8275.00", "einstand": "7500.00", "rohertrag": "775.00",
                              "spanne_prozent": "9.37", "aufschlag_prozent": "10.33", "vollstaendig": True}

    db.execute(sa.text("UPDATE domain_inventory.articles SET purchase_price = NULL WHERE id = :id"), {"id": f"{t}-KAS-1"})
    unvollstaendig = marge_des_belegs(db, t, beleg)
    assert unvollstaendig["summe"]["vollstaendig"] is False and unvollstaendig["summe"]["rohertrag"] == "0.00"
    assert "Einkaufspreis" in unvollstaendig["positionen"][0]["hinweis"]


def test_marge_nur_mit_sicht_auf_ek():
    from app.auth.bereich_roles import MARGE_SICHT, NEBENKOSTENVORGABEN
    from app.auth.deps import require_roles

    sicht = require_roles(*MARGE_SICHT)
    for rollen in (["MARGE_LESEN"], ["EINKAUF_BEARBEITEN"], ["CONTROLLING"], ["admin"]):
        assert sicht({"sub": "x", "roles": rollen})
    for rollen in (["SALES_BEARBEITEN"], ["SALES_ADMIN", "CRM_BEARBEITEN"], ["LAGER_LESEN"]):
        with pytest.raises(HTTPException) as fehler:
            sicht({"sub": "x", "roles": rollen})
        assert fehler.value.status_code == 403
    assert "MARGE_LESEN" not in NEBENKOSTENVORGABEN and "SALES_BEARBEITEN" not in NEBENKOSTENVORGABEN

    from app.main import app

    wege = {r.path: r for r in app.routes if "/margenkontrolle/" in getattr(r, "path", "")}
    for pfad, weg in wege.items():
        rollen = {z for d in weg.dependant.dependencies for z in (getattr(d.call, "__closure__", None) or ())
                  for z in ([z.cell_contents] if isinstance(z.cell_contents, tuple) else [])}
        angemeldet = any(d.call.__name__ == "get_current_user" for d in weg.dependant.dependencies)
        # Tabellenwege der Masken pruefen die Sicht selbst (Hinweiszeile statt 403), brauchen aber die Anmeldung.
        assert rollen or (pfad.endswith(("/zeilen", "/artikel/{artikel}/nebenkostenvorgaben")) and angemeldet), \
            f"{pfad}: kein Rollenschutz"


def test_register_der_artikelmaske_mit_und_ohne_sicht(m):
    from app.api.v1.endpoints.margenkontrolle import lies_artikelvorgaben, lies_kalkulationszeilen
    from app.services.margenkontrolle import OHNE_SICHT, lege_vorgabe_an

    db, t = m["db"], m["t"]
    lege_vorgabe_an(db, t, warengruppe_id=m["wg"], art="fracht", betrag=D(15), einheit="t")
    lege_vorgabe_an(db, t, warengruppe_id=m["wg"], art="maut", betrag=D(1), einheit="t")
    lege_vorgabe_an(db, t, artikel_id="KAS-1", art="maut", betrag=D("0.50"), einheit="t")
    einkauf = {"sub": "e", "roles": ["EINKAUF_BEARBEITEN"]}
    zeilen = lies_kalkulationszeilen("KAS-1", user=einkauf, tenant_id=t, db=db)["items"]
    assert [(z["bestandteil"], z["betrag"]) for z in zeilen] == [
        ("Einkaufspreis (Stamm)", "28.5000"), ("Nebenkosten fracht", "1.5000"), ("Nebenkosten maut", "0.0500"),
        ("Einstandspreis", "30.0500"), ("Verkaufspreis (Stamm)", "33.5000"), ("Rohertrag", "3.4500"),
        ("Handelsspanne (vom VK)", "10.30"), ("Kalkulationsaufschlag (vom Einstand)", "11.48")]
    vorgaben = lies_artikelvorgaben("KAS-1", user=einkauf, tenant_id=t, db=db)["items"]
    assert sorted((v["ebene"], v["art"], v["wirksam"]) for v in vorgaben) == [
        ("Artikel", "maut", True), ("Warengruppe", "fracht", True), ("Warengruppe", "maut", False)]

    verkauf = {"sub": "v", "roles": ["SALES_BEARBEITEN"]}
    ohne = lies_kalkulationszeilen("KAS-1", user=verkauf, tenant_id=t, db=db)["items"]
    assert ohne == [{"id": "0", "bestandteil": "Hinweis", "rechenweg": OHNE_SICHT}]
    assert lies_artikelvorgaben("KAS-1", user=verkauf, tenant_id=t, db=db)["items"][0]["bemerkung"] == OHNE_SICHT


def test_artikel_lesen_zeigt_ek_nur_mit_sicht(m):
    """Artikel lesen, suchen, Positionskontext und Scan: der Einkaufspreis nur mit Sicht auf EK und Marge."""
    import asyncio

    from app.api.v1.endpoints.articles import get_article, get_article_position_context, search_articles
    from app.auth.bereich_roles import hat_marge_sicht

    db, t = m["db"], m["t"]
    einkauf = {"sub": "e", "roles": ["EINKAUF_BEARBEITEN"]}
    verkauf = {"sub": "v", "roles": ["SALES_BEARBEITEN"]}
    assert hat_marge_sicht(einkauf) and not hat_marge_sicht(verkauf) and not hat_marge_sicht(None)

    assert asyncio.run(get_article(f"{t}-KAS-1", tenant_id=t, db=db, user=einkauf)).purchase_price == D(285)
    ohne = asyncio.run(get_article(f"{t}-KAS-1", tenant_id=t, db=db, user=verkauf))
    assert ohne.purchase_price is None and ohne.sales_price == D(335)  # VK bleibt sichtbar
    gefunden = asyncio.run(search_articles(q="KAS-1", limit=5, db=db, tenant_id=t, user=verkauf))
    assert gefunden and all(a.purchase_price is None for a in gefunden)

    kontext = asyncio.run(get_article_position_context(f"{t}-KAS-1", customer_id=None, tenant_id=t, db=db,
                                                       user=verkauf))
    assert {k: kontext["purchase_pricing"][k] for k in ("avg_purchase_price_90d", "last_purchase_price")} == {
        "avg_purchase_price_90d": None, "last_purchase_price": None}


def test_speichern_ohne_sicht_ueberschreibt_den_ek_nicht(m):
    """Die Maske zeigt ohne Sicht ein leeres EK-Feld; das Speichern laesst den hinterlegten Preis stehen."""
    import asyncio

    from app.api.v1.endpoints.articles import update_article
    from app.api.v1.schemas.inventory import ArticleUpdate

    db, t = m["db"], m["t"]
    verkauf = {"sub": "v", "roles": ["SALES_BEARBEITEN"]}  # darf Stammdaten schreiben, sieht keinen EK
    antwort = asyncio.run(update_article(f"{t}-KAS-1", ArticleUpdate(purchase_price=None, name="KAS neu"),
                                         tenant_id=t, db=db, user=verkauf))
    assert antwort.name == "KAS neu" and antwort.purchase_price is None
    assert db.execute(sa.text("SELECT purchase_price FROM domain_inventory.articles WHERE id = :id"),
                      {"id": f"{t}-KAS-1"}).scalar() == D(285)

    einkauf = {"sub": "e", "roles": ["EINKAUF_BEARBEITEN"]}
    asyncio.run(update_article(f"{t}-KAS-1", ArticleUpdate(purchase_price=D(290)), tenant_id=t, db=db, user=einkauf))
    assert db.execute(sa.text("SELECT purchase_price FROM domain_inventory.articles WHERE id = :id"),
                      {"id": f"{t}-KAS-1"}).scalar() == D(290)


def test_angebot_und_auftrag_haben_das_register_marge():
    """Spec Regel 4: Marge direkt in Angebot und Auftrag, hinter den Positionen; andere Belege ohne."""
    from app.core.screen_definitions_beleg import build_beleg_screen_definition

    for belegart in ("sales_offer", "sales_order"):
        d = build_beleg_screen_definition(belegart)
        assert [r["key"] for r in d["tabs"]][:3] == ["kopf", "positionen", "marge"]
        quelle = next(q for q in d["dataSources"] if q["key"] == "marge")
        assert quelle["endpoint"] == "/api/v1/margenkontrolle/belege/{entity_id}/marge/zeilen"
        assert {"einstand", "rohertrag", "spanne_prozent"} <= set(d["agentContract"]["sensitiveFields"])
    for belegart in ("sales_delivery", "sales_invoice", "purchase_order"):
        assert "marge" not in [r["key"] for r in build_beleg_screen_definition(belegart)["tabs"]]
