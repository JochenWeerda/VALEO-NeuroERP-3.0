"""Kasse (Barverkauf) als Fachoberflaeche im Universal-Runtime (ADR kasse-neuaufbau-20261221, K2)."""
from __future__ import annotations

from typing import Any

_WEG = "/api/v1/pos/verkauf"
_KASSENTAG = "/api/v1/pos/kassentag"
_RECHT = "pos.verkauf.write"


def _befehl(key: str, label: str, weg: str, felder: list[tuple[str, str, bool]], *, method: str = "POST",
            primary: bool = False, basis: str = _WEG) -> dict[str, Any]:
    return {
        "key": key, "label": label, "kind": "primary" if primary else "secondary", "zone": "header",
        "dangerLevel": "moderate", "permission": _RECHT, "commandEndpoint": f"{basis}{weg}", "method": method,
        # Kassiert wird nur von einer angemeldeten Person; die TSE-Signatur ist nicht zuruecknehmbar.
        "forbiddenForAgents": True, "surfaceOnly": True,
        "inputFields": [{"key": k, "label": titel, "type": "text", "required": pflicht} for k, titel, pflicht in felder],
    }


def build_pos_terminal() -> dict[str, Any]:
    bon = ("bon_id", "Bon", True)
    return {
        "schemaVersion": 1,
        "id": "pos/terminal",
        "domain": "pos",
        "mode": "cockpit",
        "title": "Kasse",
        "subtitle": "Barverkauf mit TSE-Signatur",
        "adapter": {"type": "native", "sourceId": "pos/terminal", "temporary": False},
        "layout": {"floorplan": "cockpit", "density": "touch", "contextRail": "workflow", "tableProfile": "document"},
        "dataSources": [
            {"key": "offene", "endpoint": f"{_WEG}/offene", "pageSize": 100, "staleTimeMs": 5_000},
            {"key": "kassentag", "endpoint": _KASSENTAG, "pageSize": 1, "staleTimeMs": 15_000},
            {"key": "kacheln", "endpoint": f"{_WEG}/kacheln", "pageSize": 24, "staleTimeMs": 15_000},
        ],
        "fields": [
            {"key": "nummer", "label": "Bonnummer", "type": "text", "readOnly": True},
            {"key": "gesamt", "label": "Gesamtbetrag", "type": "number", "readOnly": True},
            {"key": "rueckgeld", "label": "Rückgeld", "type": "number", "readOnly": True},
        ],
        "actions": [
            _befehl("bon_beginnen", "Bon beginnen", "", [("positionen", "Positionen", True), ("kunde_id", "Kunde", False)]),
            _befehl("positionen_setzen", "Positionen ändern", "/{bon_id}/positionen",
                    [bon, ("positionen", "Positionen", True)], method="PUT"),
            _befehl("kunde_setzen", "Kunde zuordnen", "/{bon_id}/kunde", [bon, ("kunde_id", "Kunde", False)], method="PUT"),
            _befehl("sachkunde_vorlage", "Sachkundenachweis erfassen", "/{bon_id}/sachkunde-vorlage", [
                bon, ("inhaber_name", "Name im Nachweis", True), ("nachweis_nr", "Nachweis-Nr.", True),
                ("ausstellende_stelle", "Ausstellende Stelle", True)]),
            _befehl("bon_parken", "Bon parken", "/{bon_id}/parken", [bon, ("notiz", "Notiz", False)]),
            _befehl("bon_abbrechen", "Bon abbrechen", "/{bon_id}/abbrechen", [bon, ("grund", "Grund", True)]),
            _befehl("bon_abschliessen", "Bezahlen", "/{bon_id}/abschliessen",
                    [bon, ("zahlungen", "Zahlungen", True), ("gegeben", "Bar erhalten", False)], primary=True),
            _befehl("ruecknahme_buchen", "Rückgabe oder Storno buchen", "/{bon_id}/ruecknahme", [
                bon, ("art", "Art", True), ("grund", "Grund", True), ("positionen", "Positionen", False),
                ("erstattung", "Erstattung", False)]),
            _befehl("ruecknahme_fortsetzen", "Rücknahme abschließen", "/{bon_id}/ruecknahme-fortsetzen", [bon]),
            _befehl("kasse_oeffnen", "Kasse öffnen", "/oeffnen", [("anfangsbestand", "Anfangsbestand", False)],
                    basis=_KASSENTAG),
            _befehl("kassenbewegung_buchen", "Einlage oder Entnahme buchen", "/bewegungen", [
                ("art", "Art", True), ("zweck", "Zweck", True), ("betrag", "Betrag", True), ("grund", "Grund", True)],
                    basis=_KASSENTAG),
            _befehl("kassenbewegung_signieren", "Signatur nachholen", "/bewegungen/{bewegung_id}/signieren",
                    [("bewegung_id", "Kassenbewegung", True)], basis=_KASSENTAG),
            _befehl("kassentag_abschliessen", "Tagesabschluss", "/abschliessen", [
                ("gezaehlt", "Gezähltes Bargeld", True), ("karte_abgerechnet", "Kassenschnitt Karte", False),
                ("begruendung", "Begründung der Differenz", False)], basis=_KASSENTAG),
        ],
        "specialized": {"type": "pos_workbench", "id": "pos/terminal"},
        "noWorkflowReason": "Der Bon wird in einem Zug kassiert; Parken und Abbruch sind Zustände des Bons.",
        "noProcessChainReason": "Der Barverkauf hat keinen Vor- oder Folgebeleg; der Tagesabschluss bucht den Erlös.",
        "performance": {"initialPayloadBudgetKb": 180, "requiresLazyTabs": True, "requiresVirtualTables": False,
                        "lookupMinChars": 2, "bundleGroup": "pos"},
        "agentContract": {
            "businessPurpose": "Ware am Tresen bar oder mit Karte verkaufen, signierten Bon ausgeben.",
            "examplePrompts": ["Öffne die Kasse.", "Zeige geparkte Bons."],
            "sensitiveFields": [],
            "forbiddenAgentTasks": ["Kassieren, zurücknehmen oder Bon abbrechen ohne angemeldete Person"],
            "testSelectors": {"screenRoot": "[data-testid='screen-pos/terminal']"},
        },
    }


def build_pos_kundendisplay() -> dict[str, Any]:
    """Kundenanzeige am zweiten Bildschirm (K6b): zeigt, was die Kasse im selben Browser gerade kassiert.

    Sie liest nichts vom Server und schreibt nichts; die Kasse schickt ihr den Stand ueber einen Kanal des Browsers.
    """
    return {
        "schemaVersion": 1,
        "id": "pos/customer-display",
        "domain": "pos",
        "mode": "cockpit",
        "title": "Kundenanzeige",
        "subtitle": "Zweiter Bildschirm der Kasse",
        "adapter": {"type": "native", "sourceId": "pos/customer-display", "temporary": False},
        # Die Leiste bleibt leer: Die Anzeige deckt im eigenen Fenster alles ab, der Kunde sieht nur den Bon.
        "layout": {"floorplan": "cockpit", "density": "touch", "contextRail": "workflow", "tableProfile": "document"},
        "dataSources": [],
        "fields": [
            {"key": "gesamt", "label": "Summe", "type": "number", "readOnly": True},
            {"key": "zu_zahlen", "label": "Zu zahlen", "type": "number", "readOnly": True},
            {"key": "rueckgeld", "label": "Rückgeld", "type": "number", "readOnly": True},
        ],
        "actions": [],
        "specialized": {"type": "pos_workbench", "id": "pos/customer-display"},
        "noWorkflowReason": "Reine Anzeige: Was hier steht, kassiert die Kasse.",
        "noProcessChainReason": "Keine Belege; die Anzeige folgt dem Bon der Kasse.",
        "performance": {"initialPayloadBudgetKb": 60, "requiresLazyTabs": False, "requiresVirtualTables": False,
                        "lookupMinChars": 2, "bundleGroup": "pos"},
        "agentContract": {
            "businessPurpose": "Dem Kunden Positionen, Summe und Rückgeld des laufenden Bons zeigen.",
            "examplePrompts": ["Öffne die Kundenanzeige."],
            "sensitiveFields": [],
            "forbiddenAgentTasks": [],
            "testSelectors": {"screenRoot": "[data-testid='screen-pos/customer-display']"},
        },
    }


POS_WORKBENCH_BUILDERS = {"pos/terminal": build_pos_terminal, "pos/customer-display": build_pos_kundendisplay}
