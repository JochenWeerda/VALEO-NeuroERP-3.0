"""Sprung Kundenakte -> offene Posten des Kunden (M4 CRM-Paritaet, 23.12.2026).

Die Kundenakte fuehrt mit ``?kunde=<Kunden-ID>&kunde_name=<Firma>`` in die OP-Liste der Debitoren; die Liste
uebernimmt den deklarierten URL-Filter exakt auf ``kunde_id`` und zeigt ihn als entfernbaren Filterchip.
"""
from copy import deepcopy

from app.core.screen_definitions import build_crm_customer_360_screen_definition
from app.core.screen_definitions_domain_batch15 import build_finance_op_debitoren_screen_definition
from app.services.studio_list_contracts import validate_list_experience


def _aktion(definition, key):
    return next(action for action in definition["actions"] if action["key"] == key)


def test_kundenakte_springt_mit_kundenfilter_in_die_op_liste():
    aktion = _aktion(build_crm_customer_360_screen_definition(), "offene_posten")
    assert aktion["navigationRoute"] == "/finance/op-debitoren?kunde={entity_id}&kunde_name={entity.firma}"
    assert aktion["localEffect"] == "navigation"
    assert aktion["dangerLevel"] == "safe"
    assert "commandEndpoint" not in aktion  # reiner Sprung, keine Serverwirkung


def test_op_liste_liest_offene_forderungen_und_deklariert_den_kundenfilter():
    definition = build_finance_op_debitoren_screen_definition()
    assert definition["dataSources"][0]["endpoint"] == "/api/v1/finance/open-items?konto_typ=debitoren&only_open=true"
    spalten = {column["key"] for column in definition["tables"][0]["columns"]}
    # Kein Geruest mehr: die Spalten sind Felder des offenen Postens, nicht Registernamen.
    assert {"rechnungsnr", "kunde_name", "faelligkeit", "offen", "mahn_stufe"} <= spalten
    assert not spalten & {"grunddaten", "zahlungen_custom", "ausgleichshistorie"}
    assert definition["tables"][0]["rowRouteTemplate"] == "/finance/ar-open-item/{id}"
    assert definition["listExperience"]["urlFilters"] == [
        {"param": "kunde", "field": "kunde_id", "label": "Kunde", "labelParam": "kunde_name"}]
    assert validate_list_experience(definition) == []


def test_urlfilter_vertrag_lehnt_doppelte_parameter_und_fremde_schluessel_ab():
    basis = build_finance_op_debitoren_screen_definition()

    doppelt = deepcopy(basis)
    doppelt["listExperience"]["urlFilters"].append(
        {"param": "kunde", "field": "konto_nr", "label": "Konto"})
    assert validate_list_experience(doppelt) == ["listenvertrag_ungueltig"]

    namenskollision = deepcopy(basis)
    namenskollision["listExperience"]["urlFilters"][0]["labelParam"] = "kunde"
    assert validate_list_experience(namenskollision) == ["listenvertrag_ungueltig"]

    fremd = deepcopy(basis)
    fremd["listExperience"]["urlFilters"][0]["op"] = "contains"
    assert validate_list_experience(fremd) == ["listenvertrag_ungueltig"]

    reserviert = deepcopy(basis)
    reserviert["listExperience"]["urlFilters"][0]["field"] = "__proto__"
    assert validate_list_experience(reserviert) == ["listenvertrag_ungueltig"]
