"""Studio-Masken der genossenschaftlichen Ergebnisverwendung (M3, ADR-087, Schnitt 8).

Eine Objektmaske fuer den Lauf eines Geschaeftsjahres traegt alle Schritte als Aktionen - Berechnen und Pruefen,
Rückvergütung, Aufstellen, Organbeschluesse, Verlustdeckung, Buchen, Mitgliederabrechnung und Auszahlung. Getrennte
Assistentenmasken waeren dieselbe Belegfolge in mehreren Masken; der Prozessstand steht im ProcessBand. Dazu die Listen
der Satzungsprofile, Kontenrollen, Laeufe, Mitgliedskonten und der Abstimmung Nebenbuch gegen Hauptbuch.

Jede Aktion ruft einen Fachweg, keine Maske rechnet selbst. Organentscheidungen, Buchungen und Zahlungen sind
menschliche Handlungen (Agentenmatrix 25.11.2026); Agenten duerfen lesen und den Vorschlag berechnen.
"""
from __future__ import annotations

from typing import Any

from app.core.cluster_spalten import betrag, datum, jahr, janein, status, text, zahl
from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_export_action
from app.core.stamm_object_page_parent import (build_stamm_object_page, stamm_entity_source, stamm_kopf_tab,
                                               stamm_lazy_table_tab, stamm_tab_source)

_EXPORT = stamm_list_export_action()
_BASIS = "/api/v1/genossenschaft"
_LAUF = f"{_BASIS}/ergebnisverwendung"
_RECHT = "finance.genossenschaft"

#: Zustaende des Laufs (``genossenschaft_ergebnisverwendung_service.ZUSTAENDE``) als Phasen des ProcessBands.
PHASEN = (
    ("ENTWURF", "Entwurf"), ("BERECHNET", "Berechnet"), ("GEPRUEFT", "Geprüft"),
    ("RV_BESCHLOSSEN", "Rückvergütung beschlossen"), ("RV_GEBUCHT", "Rückvergütung gebucht"),
    ("AUFGESTELLT", "Aufgestellt"), ("AR_GEPRUEFT", "Vom Aufsichtsrat geprüft"), ("VORGESCHLAGEN", "Vorgeschlagen"),
    ("FESTGESTELLT", "Festgestellt"), ("BESCHLOSSEN", "Beschlossen"), ("GEBUCHT", "Gebucht"),
    ("ABGERECHNET", "Mitglieder abgerechnet"), ("AUSGEZAHLT", "Ausgezahlt"), ("ARCHIVIERT", "Archiviert"),
)


def _liste(**kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("row_actions", [])
    kwargs.setdefault("row_route", None)
    actions = kwargs.pop("actions", [])
    return build_stamm_list_screen(actions=[*actions, _EXPORT], **kwargs)


def _datum_feld(label: str) -> dict[str, Any]:
    return {"key": "datum", "label": label, "type": "date", "required": True}


def _zahl_feld(key: str, label: str, hilfe: str, *, pflicht: bool = False) -> dict[str, Any]:
    return {"key": key, "label": label, "type": "number", "required": pflicht, "helpText": hilfe}


def _schritt(key: str, label: str, *, gefahr: str = "moderate", felder: list[dict[str, Any]] | None = None,
             agent: bool = False, kind: str = "secondary", begruendung: bool = False) -> dict[str, Any]:
    aktion: dict[str, Any] = {
        "key": key, "label": label, "kind": kind, "dangerLevel": gefahr, "permission": f"{_RECHT}.{key}",
        "zone": "header", "commandEndpoint": f"{_LAUF}/{{entity_id}}/actions/{key}", "method": "POST",
        "requiresConfirmation": gefahr != "safe", "requiresIdempotencyKey": True,
        "auditReasonRequired": begruendung, "humanApprovalRequired": gefahr in {"high", "critical"},
    }
    if not agent:
        aktion["forbiddenForAgents"] = True
    if felder:
        aktion["inputFields"] = felder
    return aktion


_DECKUNG = [
    {"key": f"deckung_{feld}", "label": label, "type": "number", "section": "Deckung des Bilanzverlusts",
     "helpText": "Betrag in EUR; die Summe der Deckungsarten ist genau der Bilanzverlust."}
    for feld, label in (("vortrag", "Vortrag auf neue Rechnung"), ("andere_ruecklagen", "Andere Ergebnisrücklagen"),
                        ("gesetzliche_ruecklage", "Gesetzliche Rücklage"), ("kapitalruecklage", "Kapitalrücklage"),
                        ("geschaeftsguthaben", "Abschreibung auf Geschäftsguthaben"))
]

LAUF_SCHRITTE: list[dict[str, Any]] = [
    _schritt("berechnen", "Berechnen", gefahr="low", agent=True, kind="primary", felder=[
        _zahl_feld("rueckverguetung", "Vorgesehene Rückvergütung", "Von Vorstand und Aufsichtsrat vorgesehen (EUR)."),
        _zahl_feld("dividendensatz", "Dividendensatz", "z. B. 0.04 für 4 %; leer = keine Dividende."),
        _zahl_feld("weitere_gesetzliche", "Weitere Zuführung gesetzliche Rücklage", "Über die Mindestzuführung hinaus."),
        _zahl_feld("weitere_andere", "Weitere Zuführung andere Ergebnisrücklagen", "Über die Mindestzuführung hinaus."),
    ]),
    _schritt("pruefen", "Fachlich prüfen"),
    _schritt("rueckverguetung_beschliessen", "Rückvergütung beschließen", felder=[_datum_feld("Beschlussdatum")]),
    _schritt("rueckverguetung_buchen", "Rückvergütung buchen", gefahr="high"),
    _schritt("rueckverguetung_nachweisen", "Rückvergütungsbuchung nachweisen", felder=[
        {"key": "journal_entry_id", "label": "Beleg der Buchung", "type": "text", "required": True,
         "helpText": "Gebuchter Beleg mit Haben auf der Rückvergütungsverbindlichkeit."}]),
    _schritt("aufstellen", "Abschluss aufstellen"),
    _schritt("aufsichtsrat_pruefen", "Prüfung durch den Aufsichtsrat"),
    _schritt("vorschlagen", "Vorschlag an die Generalversammlung"),
    _schritt("feststellen", "Abschluss feststellen", felder=[_datum_feld("Datum der Generalversammlung")]),
    _schritt("beschliessen", "Verwendung beschließen", gefahr="high", felder=[
        _datum_feld("Beschlussdatum"),
        _zahl_feld("dividendensatz", "Dividendensatz", "z. B. 0.04 für 4 %; leer = keine Dividende."),
        _zahl_feld("weitere_gesetzliche", "Weitere Zuführung gesetzliche Rücklage", "Über die Mindestzuführung hinaus."),
        _zahl_feld("weitere_andere", "Weitere Zuführung andere Ergebnisrücklagen", "Über die Mindestzuführung hinaus."),
    ]),
    _schritt("verlustdeckung_beschliessen", "Verlustdeckung beschließen", gefahr="high",
             felder=[_datum_feld("Beschlussdatum"), *_DECKUNG]),
    _schritt("buchen", "Verwendung buchen", gefahr="high"),
    _schritt("mitglieder_abrechnen", "Mitglieder abrechnen"),
    _schritt("auszahlen", "Auszahlen", gefahr="critical", begruendung=True, felder=[_datum_feld("Auszahlungsdatum")]),
    _schritt("archivieren", "Archivieren"),
]


def build_genossenschaft_ergebnisverwendung() -> dict[str, Any]:
    definition = build_stamm_object_page(
        screen_id="genossenschaft/ergebnisverwendung", domain="finance", title="Ergebnisverwendung",
        subtitle="Lauf eines Geschäftsjahres: Vorschlag, Beschlüsse, Buchung und Mitgliederabrechnung",
        identity_field="geschaeftsjahr",
        data_sources=[
            stamm_entity_source(f"{_LAUF}/{{entity_id}}"),
            stamm_tab_source("verwendungsrechnung", f"{_LAUF}/{{entity_id}}/verwendungsrechnung"),
            stamm_tab_source("kontrollen", f"{_LAUF}/{{entity_id}}/kontrollen"),
            stamm_tab_source("abrechnungen", f"{_LAUF}/{{entity_id}}/abrechnungen", page_size=100),
            stamm_tab_source("protokoll", f"{_LAUF}/{{entity_id}}/protokoll", page_size=100),
        ],
        tabs=[
            stamm_kopf_tab([
                {"key": "geschaeftsjahr", "label": "Geschäftsjahr", "type": "number", "readOnly": True},
                {"key": "status", "label": "Stand", "type": "text", "readOnly": True},
                {"key": "profil_version", "label": "Satzungsversion", "type": "number", "readOnly": True},
                {"key": "rueckverguetung_journal_nr", "label": "Beleg Rückvergütung", "type": "text", "readOnly": True},
                {"key": "vorweg_journal_nr", "label": "Beleg Vorwegzuweisung", "type": "text", "readOnly": True},
                {"key": "beschluss_journal_nr", "label": "Beleg Verwendung", "type": "text", "readOnly": True},
                {"key": "angelegt_von", "label": "Angelegt von", "type": "text", "readOnly": True},
                {"key": "geaendert_am", "label": "Geändert am", "type": "datetime", "readOnly": True},
            ], label="Lauf"),
            stamm_lazy_table_tab(key="verwendungsrechnung", label="Verwendungsrechnung", server_pagination=False,
                                 columns=[text("posten", "Posten", "primary"), betrag("vorschlag", "Vorschlag", summe=False),
                                          betrag("beschluss", "Beschluss", summe=False)]),
            stamm_lazy_table_tab(key="kontrollen", label="Kontrollen", server_pagination=False,
                                 columns=[text("name", "Kontrolle", "primary"), janein("erfuellt", "Erfüllt", "primary"),
                                          text("hinweis", "Hinweis")]),
            stamm_lazy_table_tab(key="abrechnungen", label="Mitgliederabrechnung", server_pagination=False,
                                 columns=[text("mitglieds_id", "Mitglied", "primary"), text("art", "Art", "primary"),
                                          datum("zufluss_datum", "Zufluss"), betrag("brutto", "Brutto"),
                                          betrag("kapitalertragsteuer", "KapESt"),
                                          betrag("solidaritaetszuschlag", "SolZ"), betrag("kirchensteuer", "KiSt"),
                                          betrag("zuschreibung", "Zuschreibung"), betrag("auszahlung", "Auszahlung"),
                                          text("hinweis", "Hinweis", "tertiary")]),
            stamm_lazy_table_tab(key="protokoll", label="Protokoll", server_pagination=False,
                                 columns=[datum("zeitpunkt", "Zeitpunkt", "primary"), text("aktion", "Schritt", "primary"),
                                          text("nach_status", "Neuer Stand"), text("akteur", "Durch"),
                                          text("bemerkung", "Bemerkung", "tertiary")]),
        ],
        edit_permission=f"{_RECHT}.bearbeiten",
        workflow={"processKey": "genossenschaft.ergebnisverwendung", "statusField": "status",
                  "phases": [{"key": k, "label": label} for k, label in PHASEN]},
        business_purpose=("Ergebnisverwendung der Genossenschaft nach Satzung und GenG: Vorschlag mit Kontrollen, "
                          "Vier-Augen-Pruefung, Organbeschluesse, Buchung, Mitgliederabrechnung und Auszahlung."),
        example_prompts=["Wie steht die Ergebnisverwendung {entity_id}?",
                         "Welche Kontrollen des Vorschlags {entity_id} sind nicht erfuellt?",
                         "Wie hoch ist die Dividende im Beschluss {entity_id}?"],
        test_id="screen-genossenschaft/ergebnisverwendung",
        sensitive_fields=["abrechnungen"],
        summary=[{"key": "geschaeftsjahr", "label": "Geschäftsjahr", "value": None, "kind": "identity"},
                 {"key": "status", "label": "Stand", "value": None, "kind": "status"}],
        extra_actions=LAUF_SCHRITTE,
        table_profile="financial",
        bundle_group="genossenschaft",
    )
    # Ein Lauf wird nicht bearbeitet, sondern Schritt fuer Schritt fortgeschrieben.
    definition["actions"] = [a for a in definition["actions"] if a["key"] != "edit"]
    definition["agentContract"]["testSelectors"]["primaryAction"] = "[data-testid='action-berechnen']"
    definition["noProcessChainReason"] = ("Kein Beleg einer Belegkette: der Lauf erzeugt Buchungen im Hauptbuch und "
                                          "Bewegungen im Mitglieder-Nebenbuch; sein Stand steht im ProcessBand.")
    return definition


def build_genossenschaft_ergebnisverwendung_liste() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/ergebnisverwendung-liste", domain="finance", bundle="genossenschaft",
        title="Ergebnisverwendung", subtitle="Läufe je Geschäftsjahr mit Stand und Satzungsversion",
        endpoint=_LAUF, row_route="/genossenschaft/ergebnisverwendung/{geschaeftsjahr}",
        columns=[jahr("geschaeftsjahr", "Geschäftsjahr", "primary"), status(),
                 zahl("profil_version", "Satzungsversion"), text("angelegt_von", "Angelegt von", "tertiary"),
                 datum("geaendert_am", "Geändert am")],
        actions=[{
            "key": "anlegen", "label": "Lauf anlegen", "kind": "primary", "dangerLevel": "low",
            "permission": f"{_RECHT}.anlegen", "commandEndpoint": f"{_LAUF}/actions/anlegen",
            "method": "POST", "requiresConfirmation": False, "requiresIdempotencyKey": True, "forbiddenForAgents": True,
            "inputFields": [{"key": "geschaeftsjahr", "label": "Geschäftsjahr", "type": "number", "required": True,
                             "helpText": "Das Geschäftsjahr nach FIBU (bei abweichendem Jahr das Jahr des Beginns)."}],
        }],
        purpose="Laeufe der Ergebnisverwendung finden und einen neuen Lauf fuer ein Geschaeftsjahr anlegen.",
        prompts=["Welche Ergebnisverwendung ist noch nicht gebucht?", "Wie steht der Lauf fuer das letzte Jahr?"],
        no_workflow="Liste der Laeufe; die Schritte laufen in der Maske des Laufs.",
    )


def build_genossenschaft_satzungsprofile() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/satzungsprofile", domain="finance", bundle="genossenschaft",
        title="Satzungsprofile", subtitle="Versionen der Satzungsregeln zur Ergebnisverwendung mit Gültigkeit",
        endpoint=f"{_BASIS}/satzungsprofile",
        columns=[zahl("version", "Version", "primary"), datum("gueltig_ab", "Gültig ab", "primary"),
                 datum("beschluss_datum", "Beschlossen am"), text("beschluss_organ", "Organ"),
                 text("quelle", "Quelle", "primary"), text("erfasst_von", "Erfasst von", "tertiary")],
        actions=[{
            "key": "referenzprofil_uebernehmen", "label": "Referenzprofil übernehmen", "kind": "secondary",
            "dangerLevel": "moderate", "permission": f"{_RECHT}.satzung", "commandEndpoint": f"{_BASIS}/satzungsprofile",
            "method": "POST", "requiresConfirmation": True, "forbiddenForAgents": True,
            "inputFields": [
                {"key": "gueltig_ab", "label": "Gültig ab", "type": "date", "required": True},
                {"key": "quelle", "label": "Quelle", "type": "text", "required": True,
                 "helpText": "Satzungsfassung bzw. Beschluss, aus dem die Regeln stammen."},
                {"key": "beschluss_datum", "label": "Beschlossen am", "type": "date"},
                {"key": "beschluss_organ", "label": "Organ", "type": "select",
                 "options": [{"value": "GENERAL_ASSEMBLY", "label": "Generalversammlung"},
                             {"value": "BOARD_AND_SUPERVISORY_BOARD", "label": "Vorstand und Aufsichtsrat"}]},
                {"key": "referenzprofil_uebernehmen", "label": "Referenzprofil Agrar-eG ausdrücklich übernehmen",
                 "type": "boolean", "required": True},
            ],
        }],
        purpose="Pruefen, welche Satzungsregeln ab wann gelten; eine neue Fassung ist eine neue Version.",
        prompts=["Welches Satzungsprofil gilt heute?", "Seit wann gilt die Version 2?"],
        no_workflow="Versionsliste; eine Satzungsaenderung ist eine neue Version mit Gueltigkeit.",
    )


def build_genossenschaft_kontenrollen() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/kontenrollen", domain="finance", bundle="genossenschaft",
        title="Kontenrollen", subtitle="Sachkonten der Ergebnisverwendung je Mandant",
        endpoint=f"{_BASIS}/kontenrollen",
        columns=[text("bezeichnung", "Rolle", "primary"), text("kontoart", "Kontoart"),
                 text("account_number", "Sachkonto", "primary"), text("rolle", "Schlüssel", "tertiary")],
        row_actions=[{
            "key": "zuordnen", "label": "Konto zuordnen", "dangerLevel": "moderate", "permission": f"{_RECHT}.kontenrolle",
            "commandEndpoint": f"{_BASIS}/kontenrollen/{{entity_id}}", "method": "PUT", "requiresConfirmation": False,
            "forbiddenForAgents": True,
            "inputFields": [{"key": "account_number", "label": "Sachkonto", "type": "text", "required": True}],
        }],
        purpose="Jeder Rolle der Ergebnisverwendung (Ruecklagen, Vortraege, Verbindlichkeiten) ihr Sachkonto zuordnen.",
        prompts=["Welche Kontenrollen sind noch ohne Konto?"],
        no_workflow="Zuordnungsliste; ohne die Pflichtrollen rechnet kein Lauf.",
    )


def build_genossenschaft_nebenbuch() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/nebenbuch", domain="finance", bundle="genossenschaft",
        title="Mitglieder-Nebenbuch", subtitle="Geschäftsguthaben je Mitglied zum heutigen Tag",
        endpoint=f"{_BASIS}/nebenbuch/konten",
        columns=[text("mitglieds_nr", "Mitgliedsnr.", "primary"), text("name", "Name", "primary"),
                 zahl("anteile", "Anteile"), betrag("soll", "Soll"), betrag("guthaben", "Geschäftsguthaben"),
                 betrag("offene_einzahlung", "Offene Einzahlung"), betrag("verlustminderung", "Verlustminderung")],
        row_actions=[{
            "key": "steuerprofil", "label": "Steuerprofil ab Datum", "dangerLevel": "moderate",
            "permission": f"{_RECHT}.steuerprofil", "commandEndpoint": f"{_BASIS}/nebenbuch/steuerprofile/{{entity_id}}",
            "method": "POST", "requiresConfirmation": False, "forbiddenForAgents": True,
            "inputFields": [
                {"key": "gueltig_ab", "label": "Gültig ab", "type": "date", "required": True},
                {"key": "kirchensteuersatz", "label": "Kirchensteuer", "type": "select", "required": True,
                 "options": [{"value": "0", "label": "keine"}, {"value": "0.08", "label": "8 %"},
                             {"value": "0.09", "label": "9 %"}]},
                {"key": "freistellungsauftrag", "label": "Freistellungsauftrag (EUR)", "type": "number"},
                {"key": "nv_bescheinigung_bis", "label": "NV-Bescheinigung bis", "type": "date"},
                {"key": "kirchensteuermerkmal_abgefragt", "label": "Kirchensteuermerkmal abgefragt",
                 "type": "boolean"},
            ],
        }],
        purpose="Geschaeftsguthaben, offene Einzahlungen und Verlustminderungen je Mitglied pruefen; Steuerprofile "
                "fuer die Kapitalertragsteuer pflegen.",
        prompts=["Wie hoch ist das Geschaeftsguthaben von Mitglied 1001?", "Welche Mitglieder haben offene Einzahlungen?"],
        no_workflow="Nebenbuch; geschrieben wird es von Anteilsbewegungen und der Ergebnisverwendung.",
    )


def build_genossenschaft_nebenbuch_abstimmung() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/nebenbuch-abstimmung", domain="finance", bundle="genossenschaft",
        title="Abstimmung Nebenbuch", subtitle="Geschäftsguthaben im Nebenbuch gegen das Hauptbuch je Stichtag",
        endpoint=f"{_BASIS}/nebenbuch/abstimmungen",
        columns=[datum("stichtag", "Stichtag", "primary"), text("anlass", "Anlass"),
                 betrag("nebenbuch", "Nebenbuch", summe=False), betrag("hauptbuch", "Hauptbuch", summe=False),
                 betrag("differenz", "Differenz", summe=False), janein("abgestimmt", "Abgestimmt", "primary")],
        purpose="Pruefen, ob Nebenbuch und Hauptbuch zu jedem Geschaeftsjahresende und heute uebereinstimmen.",
        prompts=["Stimmt das Nebenbuch zum letzten Jahresende mit dem Hauptbuch?"],
        no_workflow="Abstimmungsliste; eine Differenz klaert die Finanzbuchhaltung.",
    )


CLUSTER_GENOSSENSCHAFT_SCREEN_BUILDERS: dict[str, Any] = {
    "genossenschaft/ergebnisverwendung": build_genossenschaft_ergebnisverwendung,
    "genossenschaft/ergebnisverwendung-liste": build_genossenschaft_ergebnisverwendung_liste,
    "genossenschaft/satzungsprofile": build_genossenschaft_satzungsprofile,
    "genossenschaft/kontenrollen": build_genossenschaft_kontenrollen,
    "genossenschaft/nebenbuch": build_genossenschaft_nebenbuch,
    "genossenschaft/nebenbuch-abstimmung": build_genossenschaft_nebenbuch_abstimmung,
}
