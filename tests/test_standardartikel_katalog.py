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
    assert all(v.steuerschluessel_verkauf in verkauf for v in KATALOG)
    assert all(v.steuerschluessel_einkauf in einkauf for v in KATALOG if v.steuerschluessel_einkauf)


def test_keine_nebenleistung_mit_festem_satz():
    """Zustellpauschale/Mindermengenzuschlag teilen den Satz der Ware - gehoeren nicht in den Katalog."""
    assert not [v for v in KATALOG if any(w in v.rolle for w in ("zustell", "mindermenge"))]


def test_unbekannte_rolle_wird_abgelehnt():
    with pytest.raises(ValidationFailedError, match="Unbekannte Vorschlaege"):
        standardartikel.uebernehme(None, "t", [{"rolle": "gibt.es.nicht"}])


def test_vorauswahl_und_kommando():
    from scripts.standardartikel_einrichten import auswahl

    vor = {e["rolle"] for e in standardartikel.vorauswahl()}
    assert "ernte.trocknung" in vor and "lohn.maehdrusch" not in vor
    rollen = {e["rolle"] for e in auswahl(nur=[], mit=["lohn.maehdrusch"], ohne=["pfand.gitterbox"])}
    assert "lohn.maehdrusch" in rollen and "pfand.gitterbox" not in rollen and vor - {"pfand.gitterbox"} <= rollen
    assert auswahl(nur=["frei.7"], mit=["lohn.guelle"], ohne=[]) == [{"rolle": "frei.7"}]
