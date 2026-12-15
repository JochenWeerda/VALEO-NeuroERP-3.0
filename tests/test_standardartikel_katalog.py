"""Standardartikel-Katalog ohne Datenbank: Eindeutigkeit, Steuer, Bezug der Fachlogik (10.12.2026)."""
from __future__ import annotations

import pytest

from app.core.exceptions import ValidationFailedError
from app.finance.steuerschluessel import SKR03_STEUERSCHLUESSEL
from app.services import standardartikel
from app.services.ers_ernte import LEISTUNGSROLLEN

pytestmark = pytest.mark.unit
KATALOG = standardartikel.KATALOG


def test_rollen_und_nummern_sind_eindeutig():
    assert len({v.rolle for v in KATALOG}) == len(KATALOG)
    assert len({v.artikel_nr for v in KATALOG}) == len(KATALOG)
    assert all(len(v.artikel_nr) <= 50 and len(v.bezeichnung) <= 100 and len(v.einheit) <= 10 for v in KATALOG)


def test_jede_rolle_der_ernteabrechnung_steht_im_katalog_und_ist_vorausgewaehlt():
    nach_rolle = {v.rolle: v for v in KATALOG}
    for rolle in LEISTUNGSROLLEN.values():
        assert rolle in nach_rolle and nach_rolle[rolle].vorausgewaehlt


def test_steuerschluessel_gehoeren_zum_regelkontenrahmen():
    verkauf = {c for c, _n, _s, _p, _t, vst, ust, _e in SKR03_STEUERSCHLUESSEL if ust}
    einkauf = {c for c, _n, _s, _p, _t, vst, ust, _e in SKR03_STEUERSCHLUESSEL if vst}
    # kein fester Verkaufsschluessel im Katalog: der Regelsatz-Schluessel kommt aus dem Mandanten
    assert all(v.steuerschluessel_verkauf is None for v in KATALOG)
    assert verkauf
    assert all(v.steuerschluessel_einkauf in einkauf for v in KATALOG if v.steuerschluessel_einkauf)


def test_zuschlaege_sind_als_nebenleistung_gekennzeichnet_und_keine_kunstartikel():
    """Fracht, Maut, Energie, Siloblasen, Verpackung folgen als Zuschlag der Ware; keine Abzugs-/Steuer-/Skontoartikel."""
    neben = {v.rolle for v in KATALOG if v.nebenleistung}
    assert neben == {"fracht", "maut", "energiezuschlag", "siloblasgebuehr", "verpackung"}
    assert not [v for v in KATALOG if any(w in v.rolle for w in ("abzug", "skonto", "steuer", "korrektur", "pfand"))]
    assert all(v.warengruppe == "Dienstleistungen" for v in KATALOG)


def test_unbekannte_rolle_wird_abgelehnt():
    with pytest.raises(ValidationFailedError, match="Unbekannte Standardrolle"):
        standardartikel.uebernehme(None, "t", [{"rolle": "gibt.es.nicht"}])


def test_vorauswahl_und_kommando():
    from scripts.standardartikel_einrichten import auswahl

    vor = {e["rolle"] for e in standardartikel.vorauswahl()}
    assert "trocknung" in vor and "mahlen" not in vor
    rollen = {e["rolle"] for e in auswahl(nur=[], mit=["mahlen"], ohne=["reinigung"])}
    assert "mahlen" in rollen and "reinigung" not in rollen and vor - {"reinigung"} <= rollen
    assert auswahl(nur=["umschlag"], mit=["mischen"], ohne=[]) == [{"rolle": "umschlag"}]
