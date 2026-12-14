"""Preisbezug an der Belegposition und tatsaechlicher Einstand (Spec preisbezug-saatguteinheiten-20261210, PR 2).

Gegen den Pruefstand, nur synthetische Daten. Duenger DUENGER-1 wird in t gefuehrt, seine Mengeneinheitengruppe
rechnet in EUR/dt. Strecke 25 t zu 320 EUR/t, Qualitaetsabrechnung: 24 t, C -100 EUR, D +150 EUR Eingangsfracht
(Anschaffungsnebenkosten), D +60 EUR Wiegegebuehr (Dienstleistung).

Erwartet: Jede Position traegt ihr Abbild aus dem Schreibweg; die Ware 315,8333 EUR/t ist 31,5833 EUR/dt; Einstand
= 31,5833 + 150 EUR / 240 dt = 32,21 EUR/dt (die Dienstleistung zaehlt nicht); nach der Buchung ist das Abbild
festgeschrieben.
"""
from __future__ import annotations

import uuid
from decimal import Decimal as D

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.preisbezug import Herkunft, PreisbezugNichtRechenbar, gerundet, normiere, Preis
from app.services.preisbezug_position import StammUmrechnung, einstand_der_position, schreibe_preisbezug
from test_qualitaetsabrechnung import _buchen, _entwurf, _uebernehmen
from test_we_re_strecke import strecke  # noqa: F401 - Fixture

pytestmark = pytest.mark.integration


def _gruppe(db, t, preis_einheit="dt", artikel="DUENGER-1"):
    gid = str(uuid.uuid4())
    db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheitengruppen (id, tenant_id, gruppe_nr, bezeichnung, "
                    "bestand_einheit, ek_einheit, vk_einheit, preis_einheit, aktiv) "
                    "VALUES (:id, :t, 'LOSE-DT', 'Lose, Preis je dt', 't', 't', 't', :p, true)"),
               {"id": gid, "t": t, "p": preis_einheit})
    db.execute(text("UPDATE domain_inventory.articles SET mengeneinheitengruppe_id = :g "
                    "WHERE tenant_id = :t AND article_number = :a"), {"g": gid, "t": t, "a": artikel})
    return gid


def _positionen(db, rechnung):
    return db.execute(text("SELECT id, article_number, preisbezug FROM domain_docflow.document_items "
                           "WHERE header_id = :h ORDER BY line_number"), {"h": rechnung}).all()


def test_abbild_einstand_und_festschreibung(strecke):  # noqa: F811 - Fixture
    db, t, lieferant = strecke
    _gruppe(db, t)
    rechnung, ware = _entwurf(db, t, lieferant)
    abbild = _positionen(db, rechnung)[0][2]
    assert abbild["kalkulation"] == {"betrag": "32.0000", "einheit": "dt"}  # 320 EUR/t aus dem Schreibweg
    assert abbild["rechenweg"] == "320 EUR/t x 0,1 t/dt = 32 EUR/dt"

    _uebernehmen(db, t, rechnung, ware)
    zeilen = _positionen(db, rechnung)
    assert zeilen[0][2]["kalkulation"] == {"betrag": "31.5833", "einheit": "dt"}  # nach C: 315,8333 EUR/t

    einstand = einstand_der_position(db, t, ware)
    assert gerundet(einstand.ek.ergebnis.betrag) == D("31.58")
    assert [b.nebenkosten.herkunft for b in einstand.bestandteile] == [Herkunft.TATSAECHLICH]
    assert gerundet(einstand.bestandteile[0].je_einheit, D("0.001")) == D("0.625")  # 150 EUR / 240 dt
    assert gerundet(einstand.preis.betrag) == D("32.21")
    assert einstand.abbild()["einheit"] == "dt"

    _buchen(db, t, rechnung)
    assert schreibe_preisbezug(db, t, rechnung) == 0  # gebucht: nicht angefasst
    with pytest.raises(DBAPIError, match="festgeschrieben"), db.begin_nested():
        db.execute(text("UPDATE domain_docflow.document_items SET preisbezug = '{}'::jsonb WHERE id = :id"),
                   {"id": ware})


def test_ohne_kalkulationsbezug_hinweis_statt_sperre(strecke):  # noqa: F811 - Fixture
    db, t, lieferant = strecke
    rechnung, ware = _entwurf(db, t, lieferant)  # DUENGER-1 ohne Mengeneinheitengruppe
    assert _positionen(db, rechnung)[0][2]["kalkulation"] is None
    assert "Kalkulationspreisbezug" in _positionen(db, rechnung)[0][2]["grund"]
    with pytest.raises(PreisbezugNichtRechenbar, match="keinen Kalkulationspreisbezug"):
        einstand_der_position(db, t, ware)


def test_wiederholung_aendert_nichts(strecke):  # noqa: F811 - Fixture
    db, t, lieferant = strecke
    _gruppe(db, t)
    rechnung, _ware = _entwurf(db, t, lieferant)
    assert schreibe_preisbezug(db, t, rechnung) == 0


def test_sackpreis_ueber_gebinde_mengeneinheit_des_stamms(strecke):  # noqa: F811 - Fixture
    db, t, _lieferant = strecke
    from app.services.mengeneinheiten_grund import richte_grundeinheiten_ein

    richte_grundeinheiten_ein(db, t)
    db.execute(text("INSERT INTO domain_shared.artikel_mengeneinheiten (id, tenant_id, einheit_kuerzel, bezeichnung, "
                    "aktiv, gebindetyp, faktorherkunft, ergebniseinheit, dezimalstellen, faktor1) "
                    "VALUES (:id, :t, 'SA25', 'Sack 25 kg', true, 1, 1, 'kg', 3, 25)"), {"id": str(uuid.uuid4()), "t": t})
    profil = StammUmrechnung(db, t, f"{t}-DUENGER-1")
    assert normiere(Preis(D("8.75"), "SA25"), "dt", profil).ergebnis.betrag == D("35")
    assert profil.faktor("eh", "dt") is None  # EH hat keinen globalen Faktor - nicht raten
