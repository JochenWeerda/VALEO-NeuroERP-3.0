"""Masken der Kundenerklaerungen (Auftrag 27.12.2026, ``app/services/kundenerklaerungen.py``).

* ``compliance/erklaerungsarten`` - der Mandant legt seine Erklaerungsarten an (Wortlaut aus eigenen Schreiben).
* ``compliance/erklaerungen-offen`` - Kunden mit Ernteannahmen im Jahr, denen eine Erklaerung fehlt.
* ``portal/erklaerungen`` - der Kunde sieht, was vorliegt und fehlt, laedt den Vordruck und gibt elektronisch ab.
* Register "Erklaerungen" der Kundenakte - Stand je Art, Eingang erfassen (Scan/Papier), Verlauf mit Widerruf.

Die Eingabefelder haengen am Vordrucktyp der Art: je Typ eine Zeilenaktion, sichtbar nur in den Zeilen dieses Typs.
"""
from __future__ import annotations

from typing import Any

from app.core.cluster_spalten import datum, jahr, text, zahl
from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_export_action

_EXPORT = stamm_list_export_action()
_PDF = {"contentField": "pdf", "filenameField": "dateiname", "mediaType": "application/pdf", "contentEncoding": "base64"}

_BIOMASSE = [
    {"key": "erntejahr", "label": "Erntejahr", "type": "number", "required": True},
    {"key": "kulturen", "label": "Angebaute Kulturen", "type": "text", "required": True,
     "helpText": "z. B. Raps, Weizen"},
    {"key": "nuts2", "label": "Anbauregion (NUTS-2-Code)", "type": "text", "required": True, "helpText": "z. B. DE94"},
    {"key": "nachhaltigkeitskriterien", "label": "Die Anbauflächen erfüllen die Nachhaltigkeitskriterien",
     "type": "boolean", "required": True},
    {"key": "gute_praxis", "label": "Konditionalität und gute landwirtschaftliche Praxis eingehalten",
     "type": "boolean", "required": True},
    {"key": "thg_standardwert", "label": "Treibhausgas-Standardwert der Region verwendet", "type": "boolean"},
]
_UMSATZSTEUER = [
    {"key": "besteuerung", "label": "Besteuerung", "type": "select", "required": True,
     "options": [{"value": "regel", "label": "Regelbesteuerung"},
                 {"value": "durchschnitt", "label": "Durchschnittssatzbesteuerung (§ 24 UStG)"}]},
    {"key": "steuernummer", "label": "Steuernummer", "type": "text",
     "helpText": "Steuernummer oder USt-IdNr. ist Pflicht"},
    {"key": "ust_idnr", "label": "USt-IdNr.", "type": "text"},
]
#: Vordrucktyp -> (Aktionsschluessel, Bezeichnung, Felder)
_JE_VORDRUCK = [
    ("biomasse", ["biomasse"], _BIOMASSE),
    ("umsatzsteuer", ["umsatzsteuer"], _UMSATZSTEUER),
    ("bestaetigung", ["sortenschutz", "qualitaet", "allgemein"], []),
]


def _eingang_aktionen() -> list[dict[str, Any]]:
    gemeinsam = [
        {"key": "eingang", "label": "Eingang", "type": "select", "required": True,
         "options": [{"value": "papier", "label": "Papier (Original abgelegt)"},
                     {"value": "scan", "label": "Scan (PDF anhängen)"}]},
        {"key": "unterzeichner", "label": "Unterzeichnet von", "type": "text", "required": True},
        {"key": "erklaert_am", "label": "Datum auf dem Vordruck", "type": "date"},
        {"key": "scan", "label": "Scan (beim Eingang Scan)", "type": "file",
         "fileContent": {"encoding": "base64", "accept": [".pdf"], "maxBytes": 10485760}},
    ]
    return [{"key": f"erklaerung_eingang_{schluessel}", "label": "Eingang erfassen", "dangerLevel": "moderate",
             "permission": "crm.customer.update", "visibleWhen": {"field": "vordruck", "values": vordrucke},
             "commandEndpoint": "/api/v1/crm/kundenerklaerungen/{entity_id}/actions/eingang-erfassen",
             "method": "POST", "requiresConfirmation": False, "inputFields": gemeinsam + felder}
            for schluessel, vordrucke, felder in _JE_VORDRUCK]


def erklaerungen_register(definition: dict[str, Any]) -> None:
    """Register "Erklaerungen" der Kundenakte: Stand je Erklaerungsart und Verlauf."""
    definition["dataSources"] += [
        {"key": "erklaerungen", "endpoint": "/api/v1/crm/customers/{entity_id}/erklaerungen", "pageSize": 100},
        {"key": "erklaerungen_verlauf", "endpoint": "/api/v1/crm/customers/{entity_id}/erklaerungen/verlauf",
         "pageSize": 200},
    ]
    tabelle = {"serverPagination": False, "virtualized": False, "rowHeight": 52, "rowDetail": False}
    definition["tabs"].append({
        "key": "erklaerungen", "label": "Erklärungen", "lazy": True, "keepAlive": True,
        "tables": [
            {**tabelle, "key": "erklaerungen", "label": "Stand je Erklärung", "dataSourceKey": "erklaerungen",
             "pageSize": 100,
             "columns": [
                 {"key": "bezeichnung", "label": "Erklärung", "width": 260},
                 {"key": "erntejahr", "label": "Erntejahr", "width": 90},
                 {"key": "stand_anzeige", "label": "Stand", "width": 100, "filterable": True},
                 {"key": "wirkung_anzeige", "label": "Wenn sie fehlt", "width": 170},
                 {"key": "erklaert_am", "label": "Erklärt am", "renderKind": "date", "width": 110},
                 {"key": "eingang_anzeige", "label": "Eingang", "width": 90},
                 {"key": "unterzeichner", "label": "Unterzeichnet von", "width": 170},
             ],
             "rowActions": [
                 {"key": "erklaerung_vordruck", "label": "Vordruck", "dangerLevel": "safe", "permission": "crm.read",
                  "localEffect": "download",
                  "download": {"endpoint": "/api/v1/crm/kundenerklaerungen/{entity_id}/vordruck", **_PDF}},
                 *_eingang_aktionen(),
             ]},
            {**tabelle, "key": "erklaerungen_verlauf", "label": "Verlauf", "dataSourceKey": "erklaerungen_verlauf",
             "pageSize": 200,
             "columns": [
                 {"key": "bezeichnung", "label": "Erklärung", "width": 240},
                 {"key": "fassung", "label": "Fassung", "numeric": True, "width": 80},
                 {"key": "erntejahr", "label": "Erntejahr", "width": 90},
                 {"key": "eingang_anzeige", "label": "Eingang", "width": 90},
                 {"key": "unterzeichner", "label": "Unterzeichnet von", "width": 170},
                 {"key": "erklaert_am", "label": "Erklärt am", "renderKind": "date", "width": 110},
                 {"key": "erfasst_von", "label": "Erfasst von", "width": 140},
                 {"key": "stand_anzeige", "label": "Stand", "width": 100, "filterable": True},
                 {"key": "widerrufen_grund", "label": "Widerrufsgrund", "width": 200},
             ],
             "rowActions": [
                 {"key": "erklaerung_scan", "label": "Scan ansehen", "dangerLevel": "safe", "permission": "crm.read",
                  "visibleWhen": {"field": "hat_scan", "values": [True]}, "localEffect": "download",
                  "download": {"endpoint": "/api/v1/crm/kundenerklaerungen/{entity_id}/scan", **_PDF}},
                 {"key": "erklaerung_widerrufen", "label": "Widerrufen", "dangerLevel": "moderate",
                  "permission": "crm.customer.update", "visibleWhen": {"field": "stand", "values": ["gueltig"]},
                  "commandEndpoint": "/api/v1/crm/kundenerklaerungen/{entity_id}/actions/widerrufen",
                  "method": "POST", "requiresConfirmation": True,
                  "inputFields": [{"key": "grund", "label": "Grund", "type": "text", "required": True,
                                   "helpText": "z. B. schriftlicher Widerruf des Kunden; die Erklärung bleibt "
                                               "als Nachweis erhalten."}]},
             ]},
        ],
    })


def build_compliance_erklaerungsarten() -> dict[str, Any]:
    from app.services.kundenerklaerungen import VORDRUCKE  # noqa: PLC0415

    return build_stamm_list_screen(
        screen_id="compliance/erklaerungsarten", domain="compliance", bundle="compliance",
        title="Erklärungsarten", subtitle="Welche Erklärungen der Landhandel von seinen Kunden einholt",
        endpoint="/api/v1/kundenerklaerungen/arten", row_route=None,
        columns=[text("bezeichnung", "Erklärung", "primary"), text("vordruck_anzeige", "Vordruck", "secondary"),
                 zahl("fassung", "Fassung", "secondary"), text("gueltigkeit_anzeige", "Gültigkeit", "primary"),
                 text("wirkung_anzeige", "Wenn sie fehlt", "primary"), text("schluessel", "Schlüssel", "tertiary"),
                 text("original_dateiname", "Originalschreiben", "secondary"),
                 datum("angelegt_am", "Angelegt", "tertiary"), text("angelegt_von", "Von", "tertiary"),
                 text("wortlaut", "Wortlaut", "tertiary")],
        actions=[_EXPORT, {
            "key": "erklaerungsart_anlegen", "label": "Erklärungsart anlegen", "kind": "primary",
            "dangerLevel": "moderate", "permission": "compliance.write", "zone": "header",
            "commandEndpoint": "/api/v1/kundenerklaerungen/arten", "method": "POST", "requiresConfirmation": True,
            "inputFields": [
                {"key": "vordruck", "label": "Vordruck", "type": "select", "required": True,
                 "options": [{"value": k, "label": v["bezeichnung"]} for k, v in VORDRUCKE.items()],
                 "helpText": "Bestimmt die Angaben, die der Kunde macht. Gleicher Vordruck = neue Fassung."},
                {"key": "wortlaut", "label": "Wortlaut", "type": "textarea", "required": True,
                 "helpText": "Text der Erklärung aus Ihrem eigenen Schreiben. Absätze durch Leerzeile trennen."},
                {"key": "bezeichnung", "label": "Bezeichnung (Standard: Name des Vordrucks)", "type": "text"},
                {"key": "gueltigkeit", "label": "Gültigkeit", "type": "select",
                 "options": [{"value": "bis_widerruf", "label": "Bis auf Widerruf"},
                             {"value": "erntejahr", "label": "Je Erntejahr"}],
                 "helpText": "Standard des Vordrucks: Biomasse je Erntejahr, sonst bis auf Widerruf"},
                {"key": "wirkung", "label": "Wenn sie fehlt", "type": "select",
                 "options": [{"value": "hinweis", "label": "Hinweis an Annahme und Abrechnung"},
                             {"value": "sperre", "label": "Abrechnung sperren"}],
                 "helpText": "Standard: Biomasse und Umsatzsteuer sperren, Sortenschutz und Qualität weisen hin"},
                {"key": "erneut_einholen", "label": "Bei neuer Fassung von allen Kunden neu einholen",
                 "type": "boolean"},
                {"key": "schluessel", "label": "Schlüssel (nur beim Vordruck Allgemein)", "type": "text"},
                {"key": "original", "label": "Ihr Schreiben (PDF, optional)", "type": "file",
                 "fileContent": {"encoding": "base64", "accept": [".pdf"], "maxBytes": 10485760},
                 "helpText": "Wird dem vorbefüllten Vordruck angehängt. Ein neues Schreiben ist eine neue Fassung."},
            ]}],
        row_actions=[{"key": "erklaerungsart_original", "label": "Schreiben ansehen", "dangerLevel": "safe",
                      "permission": "compliance.read", "visibleWhen": {"field": "hat_original", "values": [True]},
                      "localEffect": "download",
                      "download": {"endpoint": "/api/v1/kundenerklaerungen/arten/{entity_id}/original", **_PDF}},
                     {"key": "erklaerungsart_beenden", "label": "Nicht mehr einholen", "dangerLevel": "moderate",
                      "permission": "compliance.write",
                      "commandEndpoint": "/api/v1/kundenerklaerungen/arten/{entity_id}/actions/beenden",
                      "method": "POST", "requiresConfirmation": True}],
        purpose="Erklärungen festlegen, die Kunden abgeben (Biomasse, Umsatzsteuer, Sortenschutz, Qualität), "
                "und was geschieht, wenn eine fehlt.",
        prompts=["Welche Erklärungen sperren die Abrechnung?", "Lege die Biomasse-Selbsterklärung an."],
        no_workflow="Stammliste mit Fassungen; eine Änderung ist eine neue Fassung, Erklärungen bleiben belegt.",
    )


def build_compliance_erklaerungen_offen() -> dict[str, Any]:
    return build_stamm_list_screen(
        screen_id="compliance/erklaerungen-offen", domain="compliance", bundle="compliance",
        title="Fehlende Kundenerklärungen", subtitle="Kunden mit Anlieferungen im Erntejahr, denen eine Erklärung fehlt",
        endpoint="/api/v1/kundenerklaerungen/offen", row_route="/crm/customer-360/{id}",
        columns=[text("kunde", "Kunde", "primary"), text("kundennummer", "Kundennummer", "secondary"),
                 zahl("annahmen", "Annahmen", "secondary"), text("gesperrt", "Abrechnung gesperrt", "primary"),
                 text("sperrend", "Fehlt (sperrt)", "primary"), text("hinweise", "Fehlt (Hinweis)", "secondary"),
                 jahr("erntejahr", "Erntejahr", "tertiary")],
        actions=[_EXPORT], row_actions=[],
        purpose="Vor der Abrechnung sehen, wer Biomasse- oder Steuerangaben noch nicht abgegeben hat.",
        prompts=["Welche Lieferanten sind für die Abrechnung gesperrt?"],
        no_workflow="Arbeitsliste; erfasst wird in der Kundenakte (Register Erklärungen) oder vom Kunden im Portal.",
    )


def build_portal_erklaerungen() -> dict[str, Any]:
    abgeben_gemeinsam = [
        {"key": "unterzeichner", "label": "Ihr Name", "type": "text", "required": True},
        {"key": "bestaetigt", "label": "Ich habe den Wortlaut (Vordruck) gelesen und gebe diese Erklärung ab",
         "type": "boolean", "required": True},
    ]
    abgeben = [{"key": f"erklaerung_abgeben_{schluessel}", "label": "Elektronisch abgeben", "dangerLevel": "moderate",
                "permission": "portal.write", "visibleWhen": {"field": "vordruck", "values": vordrucke},
                "commandEndpoint": "/api/v1/portal/erklaerungen/{entity_id}/abgeben", "method": "POST",
                "requiresConfirmation": True, "inputFields": felder + abgeben_gemeinsam}
               for schluessel, vordrucke, felder in _JE_VORDRUCK]
    return build_stamm_list_screen(
        screen_id="portal/erklaerungen", domain="portal", bundle="portal", title="Erklärungen",
        subtitle="Erklärungen für Ihren Landhandel: was vorliegt, was noch fehlt",
        endpoint="/api/v1/portal/erklaerungen", row_route=None,
        columns=[text("bezeichnung", "Erklärung", "primary"), jahr("erntejahr", "Erntejahr", "secondary"),
                 text("stand_anzeige", "Stand", "primary"), text("wirkung_anzeige", "Wenn sie fehlt", "secondary"),
                 datum("erklaert_am", "Erklärt am", "secondary"), text("eingang_anzeige", "Eingang", "tertiary"),
                 text("wortlaut", "Wortlaut", "tertiary")],
        actions=[_EXPORT],
        row_actions=[
            {"key": "erklaerung_vordruck", "label": "Vordruck", "dangerLevel": "safe", "permission": "portal.read",
             "localEffect": "download",
             "download": {"endpoint": "/api/v1/portal/erklaerungen/{entity_id}/vordruck", **_PDF}},
            *abgeben,
            {"key": "erklaerung_widerrufen", "label": "Widerrufen", "dangerLevel": "moderate",
             "permission": "portal.write", "visibleWhen": {"field": "vorliegend", "values": [True]},
             "commandEndpoint": "/api/v1/portal/erklaerungen/{entity_id}/widerrufen", "method": "POST",
             "requiresConfirmation": True,
             "inputFields": [{"key": "grund", "label": "Grund", "type": "text", "required": True}]},
        ],
        purpose="Erklärungen elektronisch abgeben oder den Vordruck zum Unterschreiben herunterladen.",
        prompts=["Welche Erklärungen fehlen noch?", "Lade die Biomasse-Selbsterklärung herunter."],
        no_workflow="Abgabe mit Bestätigung des Wortlauts; Papier oder Scan erfasst der Landhandel.",
    )


ERKLAERUNGEN_SCREEN_BUILDERS: dict[str, Any] = {
    "compliance/erklaerungsarten": build_compliance_erklaerungsarten,
    "compliance/erklaerungen-offen": build_compliance_erklaerungen_offen,
    "portal/erklaerungen": build_portal_erklaerungen,
}
