"""Angebot aus der Kundenakte mit Kundenkontext anlegen (M4 CRM-Paritaet, 24.12.2026).

Die Akte springt in die Angebotsanlage und gibt den Kunden ueber denselben Uebernahmeweg mit, den die Belegmaske nach
einer Stammanlage nutzt (``uebernahme``/``uebernahmeId``/``uebernahmeLabel``). Der Kunde ist damit Eingabe: Die Maske
setzt ihn ins Kundenfeld, der Server prueft ihn beim Speichern wie jede andere Auswahl.
"""
from app.core.screen_definitions import build_crm_customer_360_screen_definition
from app.core.screen_definitions_beleg import alle_beleg_screen_definitions


def _aktion(definition, key):
    return next(action for action in definition["actions"] if action["key"] == key)


def test_akte_springt_mit_dem_kunden_in_die_angebotsanlage():
    aktion = _aktion(build_crm_customer_360_screen_definition(), "angebot_anlegen")
    assert aktion["navigationRoute"] == (
        "/belege/sales_offer/neu?uebernahme=customer_id&uebernahmeId={entity_id}&uebernahmeLabel={entity.firma}")
    assert (aktion["localEffect"], aktion["dangerLevel"]) == ("navigation", "safe")
    assert "commandEndpoint" not in aktion  # reiner Sprung; angelegt wird erst mit Speichern in der Belegmaske


def test_uebernahmefeld_ist_das_beschreibbare_kundenfeld_der_angebotsanlage():
    angebot = alle_beleg_screen_definitions()["beleg/sales-offer"]
    felder = {feld["key"]: feld for feld in angebot["creation"]["fields"]}
    assert felder["customer_id"]["type"] == "lookup" and not felder["customer_id"].get("readOnly")
    # Dieselbe Berechtigung wie die Anlage selbst: ohne Belegrecht keine Aktion, die in eine verbotene Maske fuehrt.
    aktion = _aktion(build_crm_customer_360_screen_definition(), "angebot_anlegen")
    assert aktion["permission"] == angebot["creation"]["permission"]


def test_akte_springt_mit_dem_kunden_in_die_auftragsanlage_als_einstieg_der_belegkette():
    aktion = _aktion(build_crm_customer_360_screen_definition(), "auftrag_anlegen")
    assert aktion["navigationRoute"] == (
        "/belege/sales_order/neu?uebernahme=customer_id&uebernahmeId={entity_id}&uebernahmeLabel={entity.firma}")
    assert (aktion["localEffect"], aktion["dangerLevel"]) == ("navigation", "safe")
    auftrag = alle_beleg_screen_definitions()["beleg/sales-order"]
    felder = {feld["key"]: feld for feld in auftrag["creation"]["fields"]}
    assert felder["customer_id"]["type"] == "lookup" and not felder["customer_id"].get("readOnly")
    assert aktion["permission"] == auftrag["creation"]["permission"]


def test_ansprechpartner_haben_ein_detailband_mit_allen_feldern_des_lesewegs():
    from app.api.v1.schemas.crm_customer_tab import CustomerContactRowOut

    definition = build_crm_customer_360_screen_definition()
    tabelle = next(t for tab in definition["tabs"] for t in tab.get("tables", []) if t["key"] == "contacts")
    felder = [feld["key"] for feld in tabelle["rowDetail"]["fields"]]
    assert felder == ["salutation", "firstName", "name", "position", "department", "phone1", "phone2", "mobile",
                      "email"]
    # Jedes Feld des Bands ist im deklarierten Zeilenvertrag des Registers, sonst bliebe es leer.
    assert set(felder) <= set(CustomerContactRowOut.model_fields)
