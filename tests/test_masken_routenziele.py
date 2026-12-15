"""Ratsche: Ziele von Maskennavigation muessen existieren (Abnahme 15.12.2026, Befund Dauerauftraege).

Eine Listenzeile (`rowRouteTemplate`) und das Anlegen (`creation.detailRoute`) navigieren auf eine Route. Gibt es sie
nicht, landet der Anwender nach einem Klick auf "Not Found" - beim Dauerauftrag war damit ein angelegter Auftrag nicht
wieder auffindbar und die Deaktivierung nicht erreichbar. Geprueft gegen das generierte Routeninventar.

ALTBESTAND ist der Stand vom 15.12.2026 und darf nur schrumpfen: neue tote Ziele scheitern, behobene muessen aus der
Liste.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
INVENTAR = ROOT / "packages" / "frontend-web" / "src" / "app" / "routing" / "route-inventory.gen.json"

ALTBESTAND = {
    "agrar/feeding-business rowRouteTemplate=/futtermittel/ration/{id}",
    "agrar/feeding-business rowRouteTemplate=/futtermittel/tiergruppe/{id}",
    "agrar/kultur-stamm-liste rowRouteTemplate=/agrar/kultur/{id}",
    "agrar/maschinen-auslastung-liste rowRouteTemplate=/agrar/maschine/{id}",
    "agrar/psm-abgabedokumentation-liste rowRouteTemplate=/agrar/psm/abgabedokumentation/{id}",
    "agrar/rohwarengruppen detailRoute=/agrar/rohwarengruppen/{entity_id}",
    "agrar/saatgut-bestellungen-liste rowRouteTemplate=/agrar/saatgut/bestellung/{id}",
    "agrar/schlaege-karte-liste rowRouteTemplate=/agrar/schlag/{id}",
    "agrar/schlaege-kulturhistorie-liste rowRouteTemplate=/agrar/schlag/{id}",
    "agrar/schlaege-liste rowRouteTemplate=/agrar/schlag/{id}",
    "agrar/vermehrungsvertraege detailRoute=/agrar/vermehrungsvertraege/{entity_id}",
    "agribusiness/field-service-tasks/neu detailRoute=/agribusiness/field-service-tasks/{entity_id}",
    "crm/betriebsprofil detailRoute=/crm/betriebsprofile/{entity_id}",
    "crm/betriebsprofile-liste rowRouteTemplate=/crm/betriebsprofile/{id}",
    "crm/leads-liste rowRouteTemplate=/crm/leads/{id}",
    "crm/vertreter detailRoute=/crm/vertreterstamm/{entity_id}",
    "einkauf/kontrakte-service-liste rowRouteTemplate=/einkauf/kontrakt/{id}",
    "fibu/buchungsjournal-liste rowRouteTemplate=/fibu/buchungsjournal/{id}",
    "fibu/geschaeftsjahre detailRoute=/fibu/geschaeftsjahre/{entity_id}",
    "fibu/op-skonto-auszifferung detailRoute=/fibu/op-skonto-auszifferung/{entity_id}",
    "fibu/stammdaten detailRoute=/fibu/stammdaten/{entity_id}",
    "fibu/zahlungslaeufe-liste rowRouteTemplate=/fibu/zahlungslaeufe/{id}",
    "fibu/zahlungsmeldungen detailRoute=/fibu/zahlungsmeldungen/{entity_id}",
    "genossenschaft/mitglieder-liste rowRouteTemplate=/genossenschaft/mitglieder/{id}",
    "lager/lagerbewegungen-liste rowRouteTemplate=/lager/lagerbewegungen/{id}",
    "lager/massebilanz detailRoute=/lager/massebilanz/{entity_id}",
    "lager/partiestamm-liste rowRouteTemplate=/lager/partiestamm/{id}",
    "lager/permanente-inventur detailRoute=/lager/permanente-inventur/{entity_id}",
    "personal/schulung-neu detailRoute=/personal/schulungen/{entity_id}",
    "preise/individualpreise detailRoute=/preise/individualpreise/{entity_id}",
    "preise/rabattgruppen detailRoute=/preise/rabattgruppen/{entity_id}",
    "preise/zu-abschlaggruppen detailRoute=/preise/zu-abschlaggruppen/{entity_id}",
    "produktion/rezepturgruppen detailRoute=/produktion/rezepturgruppen/{entity_id}",
    "qualitaet/labor-liste rowRouteTemplate=/qualitaet/labor-auftrag/{id}",
    "stammdaten/artikel-stoffstrom detailRoute=/stammdaten/artikel-stoffstrom/{entity_id}",
    "stammdaten/artikelbestandteile detailRoute=/stammdaten/artikelbestandteile/{entity_id}",
    "stammdaten/betriebsstaetten detailRoute=/stammdaten/betriebsstaetten/{entity_id}",
    "stammdaten/hausbanken detailRoute=/stammdaten/hausbanken/{entity_id}",
    "stammdaten/individuelle-artikelnummern detailRoute=/stammdaten/individuelle-artikelnummern/{entity_id}",
    "stammdaten/mengeneinheiten detailRoute=/stammdaten/mengeneinheiten/{entity_id}",
    "verladung/liste rowRouteTemplate=/verladung/{id}",
}


# Eigene Adresse der Listenmasken (config/screen_list_routes.generated.json) ohne Frontend-Route, Stand 15.12.2026.
LISTEN_ALTBESTAND = {
    "admin/system-einstellungen /admin/system-einstellungen",
    "agrar/annahme-abrechnung /agrar/annahme-abrechnung",
    "agrar/maschinen/formular /agrar/maschinen/formular",
    "agrar/schlaege/bodenprobe /agrar/schlaege/bodenprobe",
    "agrar/schlaege/duengung /agrar/schlaege/duengung",
    "agrar/schlaege/ernte /agrar/schlaege/ernte",
    "agrar/schlaege/formular /agrar/schlaege/formular",
    "agrar/schlaege/pflanzenschutz /agrar/schlaege/pflanzenschutz",
    "agrar/schlaege/saat /agrar/schlaege/saat",
    "agrar/vertraege/formular /agrar/vertraege/formular",
    "aktien/mitglieder /aktien/mitglieder",
    "annahme/erfassung /annahme/erfassung",
    "annahme/labor /annahme/labor",
    "annahme/trocknung /annahme/trocknung",
    "annahme/voranmeldung /annahme/voranmeldung",
    "annahme/wiegeschein /annahme/wiegeschein",
    "auswertungen/lieferantenbewertung /auswertungen/lieferantenbewertung",
    "crm/aktivitaet /crm/aktivitaet",
    "crm/betriebsprofil /crm/betriebsprofil",
    "crm/campaign /crm/campaign",
    "crm/campaign-template /crm/campaign-template",
    "crm/consent /crm/consent",
    "crm/gdpr-request /crm/gdpr-request",
    "crm/kontakt /crm/kontakt",
    "crm/segment /crm/segment",
    "fibu/anlage /fibu/anlage",
    "service/anfrage /service/anfrage",
    "verkauf/kunde /verkauf/kunde",
    "waage/wiegeschein /waage/wiegeschein",
}


def _routenmuster() -> list[re.Pattern[str]]:
    daten = json.loads(INVENTAR.read_text(encoding="utf-8"))
    eintraege = daten if isinstance(daten, list) else daten.get("routes", [])
    return [re.compile("^" + re.sub(r":[A-Za-z_]+", "[^/]+", e["path"].strip("/")) + "$") for e in eintraege]


def _existiert(route: str, muster: list[re.Pattern[str]]) -> bool:
    pfad = re.sub(r"\{[^}]+\}", "X1", route.split("?")[0].strip("/"))
    return any(m.match(pfad) for m in muster)


def _tote_ziele() -> set[str]:
    from app.core.screen_definitions import SCREEN_DEFINITION_BUILDERS, get_screen_definition
    from app.core.stamm_object_page_parent import ensure_stamm_screen_registry

    ensure_stamm_screen_registry()
    muster = _routenmuster()
    tot: set[str] = set()
    for screen_id in sorted(SCREEN_DEFINITION_BUILDERS):
        definition = get_screen_definition(screen_id) or {}
        ziele = [("detailRoute", (definition.get("creation") or {}).get("detailRoute"))]
        ziele += [("rowRouteTemplate", r) for r in re.findall(r'"rowRouteTemplate": "([^"]+)"', json.dumps(definition))]
        for art, route in ziele:
            if isinstance(route, str) and route.startswith("/") and not _existiert(route, muster):
                tot.add(f"{screen_id} {art}={route}")
    return tot


def test_muster_erkennt_platzhalter_und_query():
    muster = [re.compile("^verkauf/dauerauftraege/[^/]+$")]
    assert _existiert("/verkauf/dauerauftraege/{da_nr}", muster)
    assert _existiert("/verkauf/dauerauftraege/{entity_id}?tab=kopf", muster)
    assert not _existiert("/verkauf/dauerauftraege", muster)


def test_keine_neuen_toten_navigationsziele():
    neu = sorted(_tote_ziele() - ALTBESTAND)
    assert not neu, "Navigationsziel ohne Route (Alias in route-aliases.json oder Seite anlegen):\n" + "\n".join(neu)


def test_altbestand_schrumpft_nur():
    behoben = sorted(ALTBESTAND - _tote_ziele())
    assert not behoben, "Behoben - aus ALTBESTAND streichen:\n" + "\n".join(behoben)


def _tote_listenadressen() -> set[str]:
    daten = json.loads((ROOT / "config" / "screen_list_routes.generated.json").read_text(encoding="utf-8"))
    muster = _routenmuster()
    return {f"{sid} {route}" for sid, route in daten["routen"].items() if not _existiert(route, muster)}


def test_listenmasken_haben_eine_frontend_route():
    """Eine neue Listenmaske braucht ihre Seite im Routenbaum (route-aliases.json); sonst zeigt die Navigation
    "Not Found" - die Navigationspruefung des Frontends erkennt das nicht."""
    tot = _tote_listenadressen()
    neu = sorted(tot - LISTEN_ALTBESTAND)
    assert not neu, "Listenmaske ohne Frontend-Route (Eintrag in route-aliases.json):\n" + "\n".join(neu)
    behoben = sorted(LISTEN_ALTBESTAND - tot)
    assert not behoben, "Behoben - aus LISTEN_ALTBESTAND streichen:\n" + "\n".join(behoben)


def test_dauerauftrag_ist_aus_der_liste_erreichbar():
    from app.core.screen_definitions import get_screen_definition

    liste = get_screen_definition("verkauf/dauerauftraege-liste")
    assert liste is not None
    assert "/verkauf/dauerauftraege/{da_nr}" in json.dumps(liste)
    assert _existiert("/verkauf/dauerauftraege/{da_nr}", _routenmuster())
    assert _existiert("/verkauf/dauerauftraege-liste", _routenmuster())
