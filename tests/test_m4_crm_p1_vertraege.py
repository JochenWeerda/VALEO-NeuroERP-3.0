"""M4 CRM: Vertraege hinter den P1-Luecken CR-01, CR-05 und CR-09 (Abnahmeblatt docs/abnahme/domaenen/crm.yaml).

Geprueft wird, was eine Maske zusagt, gegen das, was Route und Endpunkt halten:

- CR-09: Die Lead-Liste oeffnet Zeilen unter einer Route, die es gibt, und zeigt Spalten der Lead-Antwort.
- CR-05: Die Aktion "Aktivitaet anlegen" der Kundenakte schickt einen Idempotenzschluessel und nur Felder, die der
  Umschlag von ``create_activity_action`` annimmt (sonst 422).
- CR-01: Die Kundenliste liest einen Weg mit ``id``, und ihre Zeilenroute fuehrt in die Kundenakte.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

WURZEL = Path(__file__).resolve().parents[1]
ROUTEN = WURZEL / "packages/frontend-web/src/app/routing/route-tree.gen.tsx"


def _definition(screen_id: str) -> dict:
    import app.main  # noqa: F401
    from app.core.screen_definitions import get_screen_definition

    definition = get_screen_definition(screen_id)
    assert definition, screen_id
    return definition


def _antwortfelder(pfad: str) -> set[str]:
    spec = json.loads((WURZEL / "docs/schnittstellen/openapi.json").read_text(encoding="utf-8"))
    komponenten = spec["components"]["schemas"]
    schema = spec["paths"][pfad]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    huelle = komponenten[schema["$ref"].split("/")[-1]]
    zeile = huelle["properties"]["items"]["items"]
    return set(komponenten[zeile["$ref"].split("/")[-1]]["properties"])


def _route_vorhanden(route: str) -> bool:
    muster = route.lstrip("/").replace("{id}", "$id").split("?")[0]
    return f'path: "{muster}"' in ROUTEN.read_text(encoding="utf-8")


def _liste(screen_id: str) -> dict:
    definition = _definition(screen_id)
    (tabelle,) = [t for t in definition.get("tables") or [] if t.get("columns")][:1]
    return tabelle


def test_lead_liste_oeffnet_zeilen_und_anlage_unter_vorhandenen_routen() -> None:
    definition = _definition("crm/leads-liste")
    tabelle = _liste("crm/leads-liste")
    zeile = tabelle.get("rowRouteTemplate") or tabelle.get("rowRoute")
    assert zeile == "/crm/lead/{id}"
    assert _route_vorhanden(zeile)
    neu = [a for a in definition["actions"] if a.get("label") == "Neu"]
    assert neu and neu[0]["navigationRoute"] == "/crm/leads/new"
    assert _route_vorhanden("/crm/leads/new")


def test_lead_liste_zeigt_nur_felder_der_lead_antwort() -> None:
    spalten = {spalte["key"] for spalte in _liste("crm/leads-liste")["columns"]}
    assert spalten <= _antwortfelder("/api/v1/crm/leads")
    assert {"company_name", "contact_person", "status"} <= spalten


def test_aktivitaet_aus_der_akte_passt_in_den_umschlag() -> None:
    aktionen = [a for a in _definition("crm/customer-360")["actions"] if a["key"] == "create_activity"]
    assert aktionen, "Kundenakte ohne Aktion create_activity"
    for aktion in aktionen:
        assert aktion["requiresIdempotencyKey"] is True
        eingaben = {feld["key"] for feld in aktion.get("inputFields") or []}
        # Umschlag von crm_360.create_activity_action; alles andere wird mit 422 abgelehnt.
        assert eingaben <= {"betreff", "typ", "datum", "verantwortlich", "notiz"}


def test_kundenliste_oeffnet_die_kundenakte() -> None:
    tabelle = _liste("crm/kunden-liste")
    assert (tabelle.get("rowRouteTemplate") or tabelle.get("rowRoute")) == "/crm/kunden/{id}"
    assert "id" in _antwortfelder("/api/v1/crm/customers/")
    baum = ROUTEN.read_text(encoding="utf-8")
    eintrag = baum[baum.index('path: "crm/kunden/$id"'):][:200]
    assert "customer-360-native" in eintrag


def test_ansprechpartner_der_akte_zeigen_die_ganze_person() -> None:
    """CR-03: Zeilenklick im Register Ansprechpartner zeigt Person mit Funktion, Abteilung, Telefon und Mail."""
    (register,) = [t for t in _definition("crm/customer-360")["tabs"] if t["key"] == "contacts"]
    (tabelle,) = register["tables"]
    detail = {feld["key"] for feld in tabelle["rowDetail"]["fields"]}
    assert {"firstName", "name", "position", "department", "phone1", "mobile", "email"} <= detail
    assert {"aendern", "entfernen"} <= {a["key"] for a in tabelle.get("rowActions") or []}
