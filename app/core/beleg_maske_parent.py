"""BelegMaskeParent — gemeinsame Schablone fuer alle Belege (BELEG-020 + Vererbung).

Taxonomie: ``docs/architecture/uix/beleg-maskenfamilie-vererbung.md`` §2.
Alle 9 kanonischen Belegvarianten (sales/purchase + offer/order/delivery/invoice/credit_memo)
erben von dieser Parent-Schablone:

* Layout: ``transaction`` mit sticky Header/Footer, Register-Tabs (kopf/positionen/kette/dokumente/historie).
* Kopf: Beleg-Nr., Status, Belegdatum, Partner (Kunde/Lieferant je Variante).
* Positionen: Mengen immer; Preisspalten nur wenn Variante.mit_preisen.
* Summen: nur in preisenden Varianten.
* Belegkette: Navigation zu Vorgängern/Nachfolgern aus Variante.folgebelege.
* ProcessBand: Stand eines Vorgangs (Phasen, eine nächste Aktion, Blocker) — getrennt von ProcessRibbon.
* ProcessRibbon: Navigation der Belegfolge (DocFlow-Konvertierung) — nur in ProcessRibbon-Renderer, nicht im Band-Label.
* Aktionen: aus Belegkommandos, ``enabledWhen`` am Server-Feld aktion_<key>.

Strikte Trennung:
  - ProcessBand: Vorgangsstand anzeigen (welche Phasen, was ist nächste Aktion, was blockt).
    Label zeigt nur Phasennamen, nicht interne Prozessschlüssel.
  - ProcessRibbon: Belegketten-Navigation (über folgebelege-Liste und ConvertAction).
    Ribbons navigieren zu Zielmasken; Phasen und Blocker sind nicht Navigationsziele.

Kinder müssen nicht überschreiben:
  - Floorplan, Density, contextRail.
  - Reiter-Gerüst und deren Reihenfolge.
  - Kopf-/Positions-Basis (Layout-Parität/Gewohnheits-Prinzip).
  - DocFlow Create/Update (centralisiert).
  - Theme / Meridian (global).

Kinder können/müssen überschreiben:
  - Bezeichner (Partner-Label, Kopf-Feldtexte, Reiter-Labels).
  - Preisspalten wenn mit_preisen.
  - Summenblock wenn bucht.
  - Erlaubte Aktionen / Folgebelege.
  - testId/agentContract-Texte je Belegart.

Kandidaten (noch nicht in BELEGARTEN):
  - purchase_rfq (Anfrage), purchase_offer (Lieferantenangebot), debit_memo (Belastungsanzeige).
  Definition sauberer erst nach Variantenvertrag + Kettenprofil.
"""
from __future__ import annotations

from typing import Any

from app.core.belegkommandos import BELEGKOMMANDOS, Belegkommando
from app.core.belegvertrag import BELEGARTEN, WAEHRUNGEN, Belegvariante


# ── Konstanten ──────────────────────────────────────────────────────────────

REITER: tuple[str, ...] = ("kopf", "positionen", "kette", "dokumente", "historie")

# Margenkontrolle direkt in Angebot und Auftrag (Spec preisbezug-saatguteinheiten-20261210, Regel 4): eigenes Register
# hinter den Positionen; ohne Fachrolle liefert der Weg nur einen Hinweis (app/api/v1/endpoints/margenkontrolle.py).
MARGE_BELEGARTEN: frozenset[str] = frozenset({"sales_offer", "sales_order"})


def reiter(belegart: str) -> tuple[str, ...]:
    """Register der Belegart in Maskenreihenfolge."""
    if belegart in MARGE_BELEGARTEN:
        return ("kopf", "positionen", "marge", "kette", "dokumente", "historie")
    return REITER
"""Unveraenderliche Register-Tabs in der Belegmaske (Vererbung)."""

_PARTNER_LABEL = {"kunde": "Kunde", "lieferant": "Lieferant"}
_RISIKO_MAPPING = {"R1": "safe", "R2": "safe", "R3": "moderate", "R4": "critical"}


# ── Hilfsfunktionen ────────────────────────────────────────────────────────

def screen_id(belegart: str) -> str:
    """Screen-ID (Familie) fuer eine Belegart: 'sales_invoice' -> 'beleg/sales-invoice'."""
    return f"beleg/{belegart.replace('_', '-')}"


def zustandsfeld(aktion_key: str) -> str:
    """Das Kopffeld, das der Server setzt, um zu sagen, ob eine Aktion gerade moeglich ist.
    Maske prueft ``enabledWhen: zustandsfeld(key)`` - der Server liefert true/false."""
    return "aktion_" + aktion_key.replace(":", "_")


def _pfad(belegart: str, rest: str = "") -> str:
    """API-Endpoint-Template fuer einen Belegart-Pfad."""
    return f"/api/v1/belege/{belegart}/{{entity_id}}{rest}"


def _spalte(key: str, label: str, **mehr: Any) -> dict[str, Any]:
    """Helper fuer Spaltendeklaration (Positionen/Kette/Dokumente/Historie)."""
    return {"key": key, "label": label, **mehr}


# ── Positions-Spalten-Builder ──────────────────────────────────────────────

def beleg_positionsspalten(variante: Belegvariante) -> list[dict[str, Any]]:
    """Spalten der Positionen-Tabelle.

    Mengen-Spalten (pos_nr, artikel_nr, bezeichnung, menge, einheit, charge, gewicht_kg)
    sind immer enthalten. Preisspalten (einzelpreis, rabatt, steuerschluessel, netto)
    nur wenn variante.mit_preisen. Offen-Spalte nur wenn Folgebelege.
    """
    spalten = [
        _spalte("pos_nr", "Pos.", width=50, sortable=True),
        _spalte("artikel_nr", "Artikel-Nr.", width=120, filterable=True),
        _spalte("bezeichnung", "Bezeichnung", width=220, filterable=True),
        _spalte("menge", "Menge", numeric=True, sortable=True, renderKind="number"),
        _spalte("einheit", "Einheit", width=70),
        _spalte("charge", "Charge", width=120),
        _spalte("gewicht_kg", "Gewicht kg", numeric=True, renderKind="number"),
        _spalte("kontrakt", "Kontrakt", width=120),
        _spalte("lagerplatz", "Lager", width=100),
    ]
    if variante.folgebelege:
        spalten.append(_spalte("menge_offen", "Offen", numeric=True, renderKind="number"))
    if variante.mit_preisen:
        spalten += [
            _spalte("einzelpreis", "Einzelpreis", numeric=True, renderKind="currency"),
            _spalte("rabatt_prozent", "Rabatt %", numeric=True, renderKind="number"),
            _spalte("steuerschluessel", "Steuerschlüssel", width=110),
            _spalte("netto", "Netto", numeric=True, renderKind="currency"),
        ]
        if variante.richtung == "einkauf":
            spalten.append(_spalte("aufwandskonto", "Aufwandskonto", width=110))
    return spalten


# ── Kopf-Felder-Builder ────────────────────────────────────────────────────

def beleg_kopffelder(variante: Belegvariante) -> list[dict[str, Any]]:
    """Kopf-Felder: Beleg-Nr., Status, Datum, Partner, Preissummen, Buchungsstand, Aktionshinweise.

    Child kann diese Liste erweitern oder anpassen, aber die Basis ist vertragsgerecht.
    """
    def feld(key: str, label: str, typ: str = "text") -> dict[str, Any]:
        return {"key": key, "label": label, "type": typ, "readOnly": True}

    partner = _PARTNER_LABEL[variante.partnerrolle]
    felder = [
        feld("beleg_nr", f"{variante.bezeichnung} Nr."),
        feld("status", "Status"),
        feld("belegdatum", "Belegdatum", "date"),
        feld("partner_nummer", f"{partner}-Nr."),
        feld("partner_name", partner),
    ]
    if variante.mit_preisen:
        felder += [
            feld("waehrung", "Währung"),
            feld("netto", "Netto", "currency"),
            feld("steuer", "Vorsteuer" if variante.richtung == "einkauf" else "Umsatzsteuer", "currency"),
            feld("brutto", "Brutto", "currency"),
        ]
        # Fremde Waehrung: bei der Freigabe festgehaltene Umrechnung in Euro (app/services/beleg_umrechnung.py).
        from app.core.belegvertrag import UMRECHNUNG_FELDER

        felder += [feld(f"umrechnung__{key}", label, typ) for key, label, typ in UMRECHNUNG_FELDER]
        # Steuerfindung je Position (app/finance/steuerfindung/beleg.py): nur Abweichungen und Pruefbedarf.
        felder.append(feld("steuerhinweise", "Hinweise der Steuerfindung", "textarea"))
    if variante.bucht:
        felder += [
            feld("buchungsstand", "Buchung"),
            feld("buchungsgrund", "Hinweis zur Buchung"),
        ]
    for eingabe in beleg_kopfbaustein_felder(variante):
        felder.append({**eingabe, "readOnly": True})
    felder.append(feld("aktionshinweis", "Hinweise zu Aktionen", "textarea"))
    return felder


def beleg_kopfbaustein_felder(variante: Belegvariante) -> list[dict[str, Any]]:
    """Felder der Kopfbausteine der Belegart (BELEG-052): was die alten Belegseiten pflegten, pflegt die Variante."""
    from app.core.belegvertrag import (BAUSTEIN_AUSWAHL, BAUSTEIN_FELDER, BAUSTEIN_SYSTEMFELDER, BAUSTEINE,
                                       KOPFBAUSTEINE, TRENNER)

    felder: list[dict[str, Any]] = []
    for name in KOPFBAUSTEINE.get(variante.belegart, ()):
        for feld_key, label, typ in BAUSTEIN_FELDER[name]:
            eingabe = {"key": f"{name}{TRENNER}{feld_key}", "label": label, "type": typ,
                       "helpText": f"{name.capitalize()}: {BAUSTEINE[name]}"}
            if (name, feld_key) in BAUSTEIN_AUSWAHL:
                eingabe["options"] = [{"value": w, "label": a} for w, a in BAUSTEIN_AUSWAHL[(name, feld_key)]]
            if (name, feld_key) in BAUSTEIN_SYSTEMFELDER:
                eingabe["readOnly"] = True
            if typ == "lookup" and (name, feld_key) != ("lieferung", "abladestelle"):
                # Auswahl aus dem Stamm (app/services/beleg_kopfauswahl.py); ohne Eingabe zeigt das Feld beim
                # Anklicken die ersten Eintraege.
                eingabe.update({"lookupEndpoint": f"/api/v1/belege/{variante.belegart}/kopfauswahl/{name}/{feld_key}",
                                "minSearchChars": 1, "suggestOnFocus": True})
            if (name, feld_key) == ("lieferung", "abladestelle"):
                # Anschriften des Partners, zuletzt benutzte zuerst; Schnellanlage legt eine Lieferanschrift an.
                pfad = f"/api/v1/belege/{variante.belegart}/abladestellen?partner={{partner}}"
                eingabe.update({"lookupEndpoint": pfad, "minSearchChars": 1, "suggestOnFocus": True, "createEndpoint": pfad,
                                "createLabel": "Neue Abladestelle",
                                "createFields": [{"key": k, "label": lbl, "type": "text", **({"required": True} if req else {})}
                                                 for k, lbl, req in (("name_1", "Name", True), ("street", "Strasse", True),
                                                                     ("house_number", "Hausnummer", False),
                                                                     ("postal_code", "PLZ", True), ("city", "Ort", True),
                                                                     ("country", "Land", False))]})
            felder.append(eingabe)
    return felder


def _rc_tatbestaende() -> tuple[tuple[str, str], ...]:
    from app.finance.steuerfindung.kategorien import RC_TATBESTAENDE

    return RC_TATBESTAENDE


def _positionsauswahl(variante: Belegvariante, key: str, label: str, feld: str, bezug: str = "") -> dict[str, Any]:
    """Positionsfeld als Auswahl; Vorschlaege beim Anklicken, Platzhalter im Weg fuellt die Zeile."""
    return {"key": key, "label": label, "type": "lookup", "minSearchChars": 1, "suggestOnFocus": True,
            "lookupEndpoint": f"/api/v1/belege/{variante.belegart}/positionsauswahl/{feld}{bezug}"}


# ── Tabellen-Helper (Kette, Dokumente, Historie) ───────────────────────────

def beleg_kette_tab() -> dict[str, Any]:
    """Belegketten-Register: Vorgaenger und Nachfolger (Read-only)."""
    return {
        "key": "kette",
        "label": "Belegkette",
        "lazy": True,
        "keepAlive": False,
        "tables": [{
            "key": "kette",
            "label": "Belegkette",
            "dataSourceKey": "kette",
            "serverPagination": True,
            "pageSize": 25,
            "virtualized": True,
            "rowHeight": 52,
            "columns": [
                _spalte("richtung", "Richtung", width=110, filterable=True),
                _spalte("bezeichnung", "Belegart", width=160, filterable=True),
                _spalte("beleg_nr", "Beleg-Nr.", width=160),
                _spalte("status", "Status", width=110),
                _spalte("menge", "Menge", numeric=True, renderKind="number"),
            ],
        }],
    }


def beleg_marge_tab() -> dict[str, Any]:
    """Marge je Position und Summe: Einstand, VK, Rohertrag, Spanne im Kalkulationspreisbezug (nur mit Recht)."""
    return {
        "key": "marge",
        "label": "Marge",
        "lazy": True,
        "keepAlive": False,
        "tables": [{
            "key": "marge",
            "label": "Marge je Position",
            "dataSourceKey": "marge",
            "serverPagination": False,
            "pageSize": 50,
            "virtualized": True,
            "rowHeight": 44,
            "columns": [
                _spalte("zeile", "Pos.", numeric=True, width=60),
                _spalte("artikel_nr", "Artikel", width=120, filterable=True),
                _spalte("bezeichnung", "Bezeichnung", width=220, filterable=True),
                _spalte("menge", "Menge", numeric=True, renderKind="number", width=100),
                _spalte("einheit", "Bezug", width=90),
                _spalte("einstand", "Einstand", numeric=True, width=110),
                _spalte("vk", "VK", numeric=True, width=110),
                _spalte("rohertrag", "Rohertrag", numeric=True, width=110),
                _spalte("spanne_prozent", "Spanne %", numeric=True, width=90),
                _spalte("hinweis", "Hinweis", width=260),
            ],
        }],
    }


def beleg_dokumente_tab() -> dict[str, Any]:
    """Dokumente-Register: eingescannte/hochgeladene Belege."""
    return {
        "key": "dokumente",
        "label": "Dokumente",
        "lazy": True,
        "keepAlive": False,
        "tables": [{
            "key": "dokumente",
            "label": "Dokumente",
            "dataSourceKey": "dokumente",
            "serverPagination": True,
            "pageSize": 25,
            "virtualized": True,
            "rowHeight": 52,
            "columns": [
                _spalte("datum", "Datum", sortable=True, renderKind="date", width=110),
                _spalte("art", "Art", width=90, filterable=True),
                _spalte("bezeichnung", "Bezeichnung", width=240, filterable=True),
                _spalte("version", "Version", numeric=True, width=80),
                _spalte("stand", "Stand", width=120),
            ],
        }],
    }


def beleg_historie_tab() -> dict[str, Any]:
    """Historie-Register: Statusuebergaenge und Auditpfad."""
    return {
        "key": "historie",
        "label": "Verlauf",
        "lazy": True,
        "keepAlive": False,
        "tables": [{
            "key": "historie",
            "label": "Verlauf",
            "dataSourceKey": "historie",
            "serverPagination": True,
            "pageSize": 25,
            "virtualized": True,
            "rowHeight": 52,
            "columns": [
                _spalte("zeitpunkt", "Zeitpunkt", sortable=True, renderKind="datetime", width=160),
                _spalte("von_status", "Von", width=110),
                _spalte("nach_status", "Nach", width=110, filterable=True),
                _spalte("kommando", "Aktion", width=130),
                _spalte("akteur", "Durch", width=160),
                _spalte("grund", "Grund", width=260),
            ],
        }],
    }


# ── Datensquellen-Builder ──────────────────────────────────────────────────

def beleg_data_sources(belegart: str) -> list[dict[str, Any]]:
    """Zentrale Datensquellen fuer einen Beleg (alle Kinder gleich; Marge nur in Angebot und Auftrag)."""
    marge = ([{"key": "marge", "endpoint": "/api/v1/margenkontrolle/belege/{entity_id}/marge/zeilen", "pageSize": 50}]
             if belegart in MARGE_BELEGARTEN else [])
    return [
        {"key": "entity", "endpoint": _pfad(belegart, "/kopf")},
        {"key": "positionen", "endpoint": _pfad(belegart, "/tabs/positionen"), "pageSize": 50},
        *marge,
        {"key": "kette", "endpoint": _pfad(belegart, "/tabs/kette"), "pageSize": 25},
        {"key": "dokumente", "endpoint": _pfad(belegart, "/tabs/dokumente"), "pageSize": 25},
        {"key": "historie", "endpoint": _pfad(belegart, "/tabs/historie"), "pageSize": 25},
    ]


# ── Aktionen-Builder ────────────────────────────────────────────────────────

def _aktion(
    key: str,
    label: str,
    kommando: Belegkommando,
    *,
    kind: str = "secondary",
    **mehr: Any,
) -> dict[str, Any]:
    """Einzelne Belegaktion aus Kommando, mit enabledWhen, Permission, Bestätigung."""
    return {
        "key": key,
        "label": label,
        "kind": kind,
        "enabledWhen": zustandsfeld(key),
        "dangerLevel": _RISIKO_MAPPING[kommando.risiko],
        "requiresConfirmation": kommando.freigabe_noetig,
        "permission": f"belege.{kommando.recht}",
        "commandEndpoint": f"/api/v1{kommando.pfad}".replace("{doc_id}", "{entity_id}"),
        "method": kommando.methode,
        "kommando": kommando.name,
        "commandBinding": {
            "adapter": "docflow.v1",
            "command": kommando.name.removeprefix("docflow."),
            "preview": kommando.name == "docflow.convert",
        },
        "forbiddenForAgents": True,  # MCP-WRITE-014: keine schreibende Freischaltung per SD
        "auditReasonRequired": kommando.name == "docflow.reverse",
        **mehr,
    }


def _gutschrift_aktionen(belegart: str) -> list[dict[str, Any]]:
    """Einwaende gegen eine Gutschrift (Selbstfakturierung, 15.12.2026). Der Kopf schaltet sie nur an einer gebuchten
    Gutschrift frei (``enabledWhen``); an einer gewoehnlichen Eingangsrechnung bleiben sie gesperrt."""
    grund = {"key": "grund", "label": "Begründung", "type": "textarea", "required": True}
    eintraege = (
        ("widerspruch", "Widerspruch erfassen", "gutschrift.widerspruch", [
            {**grund, "helpText": "Der Lieferant widerspricht der Gutschrift (§ 14 Abs. 2 Satz 3 UStG): Sie verliert "
                                  "ihre Wirkung als Rechnung, die Vorsteuer ist zu korrigieren."}]),
        ("vorsteuerkorrektur", "Vorsteuerkorrektur buchen", "gutschrift.vorsteuerkorrektur", [
            {"key": "gegenkonto", "label": "Gegenkonto", "type": "text", "required": True,
             "helpText": "z. B. Forderung an den Lieferanten bis zur korrekten Rechnung; kein Vorsteuerkonto."}]),
        ("beanstanden", "Beanstanden", "gutschrift.beanstanden", [
            {"key": "anlass", "label": "Anlass", "type": "select", "required": True,
             "options": [{"value": "menge", "label": "Menge"}, {"value": "qualitaet", "label": "Qualität"},
                         {"value": "betrag", "label": "Betrag"}, {"value": "sonstiges", "label": "Sonstiges"}]},
            grund,
            {"key": "betrag", "label": "Beanstandeter Betrag (EUR)", "type": "number"}]),
        ("beanstandung_klaeren", "Beanstandung klären", "gutschrift.beanstandung_klaeren", [
            {"key": "entscheidung", "label": "Entscheidung", "type": "select", "required": True,
             "options": [{"value": "anerkannt", "label": "Anerkannt (Korrektur folgt als eigener Beleg)"},
                         {"value": "abgelehnt", "label": "Abgelehnt"}]},
            {"key": "ergebnis", "label": "Ergebnis", "type": "textarea", "required": True}]),
    )
    return [{
        "key": key, "label": label, "kind": "secondary", "enabledWhen": zustandsfeld(key),
        "dangerLevel": _RISIKO_MAPPING[BELEGKOMMANDOS[kommando].risiko], "requiresConfirmation": True,
        "permission": f"belege.{BELEGKOMMANDOS[kommando].recht}",
        "commandEndpoint": _pfad(belegart, f"/actions/{key}"), "method": "POST", "kommando": kommando,
        "forbiddenForAgents": True, "inputFields": felder,
    } for key, label, kommando, felder in eintraege]


def beleg_aktionen(variante: Belegvariante) -> list[dict[str, Any]]:
    """Alle erlaubten Aktionen fuer eine Belegvariante.

    Basis: Bearbeiten, Freigeben, Buchen (wenn bucht), Umwandeln (wenn Folgebelege),
    Stornieren, Freigabe-Anfragen und -Entscheidungen.
    """
    zeilenfelder = [
        # Auswahl statt Freitext (Nutzervorgabe 02.12.2026): Suche nach Suchbegriff/Nummer/Name; die Wahl fuellt
        # Bezeichnung, Einheit, Steuerschluessel, Charge (FEFO) und Preis vor und zeigt den letzten Preis des Partners.
        {"key": "article_number", "label": "Artikel", "type": "lookup", "required": True, "minSearchChars": 2,
         # Mit Partner: seine Artikel zuerst, ohne Eingabe nur diese (wie L3 "nur Kunden-Artikel", Vorgabe 14.12.2026).
         "lookupEndpoint": f"/api/v1/belege/{variante.belegart}/artikel-auswahl?partner={{partner}}",
         "fillEndpoint": f"/api/v1/belege/{variante.belegart}/artikel-vorbelegung"},
        {"key": "description", "label": "Bezeichnung", "type": "text"},
        {"key": "quantity", "label": "Menge", "type": "number", "required": True},
        # Auswahl statt Freitext (Nutzervorgabe 03.12.2026, app/services/beleg_positionsauswahl.py): {article_number}
        # und {partner} setzt die Zeile ein - Chargen des Artikels, Kontrakte des Partners.
        _positionsauswahl(variante, "unit", "Einheit", "einheit", "?artikel={article_number}"),
        _positionsauswahl(variante, "charge", "Charge", "charge", "?artikel={article_number}"),
        _positionsauswahl(variante, "lagerplatz", "Lager", "lagerplatz"),
        _positionsauswahl(variante, "contract_ref", "Kontrakt", "kontrakt", "?partner={partner}"),
    ]
    if variante.mit_preisen:
        zeilenfelder += [
            {"key": "unit_price", "label": "Einzelpreis", "type": "currency", "required": True},
            {"key": "discount_percent", "label": "Rabatt %", "type": "number"},
            _positionsauswahl(variante, "tax_code", "Steuerschluessel", "steuerschluessel"),
            # § 13b nur mit ausdruecklichem Tatbestand (Steuerfindung), nie aus dem Partner abgeleitet.
            {"key": "rc_tatbestand", "label": "§ 13b-Tatbestand", "type": "select",
             "options": [{"value": k, "label": label} for k, label in _rc_tatbestaende()]},
            {"key": "tax_rate", "label": "Steuersatz %", "type": "number"},
        ]
        if variante.richtung == "einkauf":
            zeilenfelder.append({"key": "expense_account", "label": "Aufwandskonto", "type": "text"})

    liste: list[dict[str, Any]] = [
        _aktion(
            "bearbeiten",
            "Beleg bearbeiten",
            BELEGKOMMANDOS["docflow.update"],
            inputFields=[
                {"key": "document_date", "label": "Belegdatum", "type": "date", "required": True},
                {"key": "currency", "label": "Waehrung", "type": "select", "required": True,
                 "options": [{"value": c, "label": f"{c} - {n}"} for c, n in WAEHRUNGEN]},
                {"key": "source_ref", "label": "Externe Referenz", "type": "text"},
                *beleg_kopfbaustein_felder(variante),
                {
                    "key": "items",
                    "label": "Positionen",
                    "type": "table",
                    "required": True,
                    "rowFields": zeilenfelder,
                    "tableEditing": {"allowAdd": True, "allowDelete": True, "maxRows": 200},
                },
            ],
        ),
        _aktion("freigeben", "Freigeben", BELEGKOMMANDOS["docflow.release"]),
    ]
    if variante.belegart in {"sales_delivery", "pos_receipt", "sales_invoice"}:
        # Sachkunde des Erwerbers (Paragraf 23 Abs. 1 PflSchG, P1): Vorlage am Tresen, wenn kein Registereintrag gilt.
        liste.append({**_aktion("sachkunde_vorlage", "Sachkunde-Vorlage erfassen",
                                BELEGKOMMANDOS["psm.sachkunde_vorlage"]),
                      "inputFields": [
                          {"key": "inhaber_name", "label": "Sachkundige Person", "type": "text", "required": True},
                          {"key": "nachweis_nr", "label": "Nachweis-Nr.", "type": "text", "required": True},
                          {"key": "ausstellende_stelle", "label": "Ausstellende Stelle", "type": "text",
                           "required": True},
                          {"key": "ausweis_geprueft", "label": "Ausweis geprueft", "type": "boolean",
                           "required": True},
                          {"key": "abholer", "label": "Abholer", "type": "select", "required": True, "options": [
                              {"value": "erwerber", "label": "Erwerber selbst"},
                              {"value": "angehoerige_mitarbeiter", "label": "Angehoerige/Mitarbeiter des Betriebs"},
                              {"value": "beauftragter", "label": "Beauftragter mit Vollmacht"},
                              {"value": "zustellung", "label": "Zustellung (Bote, Paketdienst)"}]},
                          {"key": "vollmacht_geprueft", "label": "Vollmacht geprueft", "type": "boolean",
                           "helpText": "Pflicht, wenn ein Beauftragter abholt."}]})
    if variante.belegart == "sales_order":
        liste.append(_aktion("bestaetigen", "Auftrag bestätigen", BELEGKOMMANDOS["docflow.confirm"]))
    if variante.belegart == "goods_receipt":
        # Einlagern bucht den Zugang ins Lager und schliesst den Wareneingang ab (BELEG-052 Phase 3b).
        liste.append({**_aktion("einlagern", "Einlagern", BELEGKOMMANDOS["docflow.store"]),
                      "inputFields": [{"key": "lager", "label": "Ziellager (Kennung oder Lagercode)", "type": "text",
                                       "required": True}]})
        # Direktlieferung (Strecke): bestaetigen bucht Wareneinsatz an WE/RE, kein Lagerzugang (Z2d, 08.12.2026).
        liste.append({**_aktion("strecke_bestaetigen", "Streckenlieferung bestätigen",
                                BELEGKOMMANDOS["docflow.strecke_bestaetigen"]),
                      "inputFields": [{"key": "liefer_datum", "label": "Lieferdatum laut Liefer-/Wiegenachweis",
                                       "type": "date"}]})
    if variante.belegart in {"purchase_invoice", "sales_invoice"}:
        quelle = "Wareneingang" if variante.belegart == "purchase_invoice" else "Lieferschein"
        liste.append({**_aktion("quelle_uebernehmen", f"{quelle} übernehmen",
                                BELEGKOMMANDOS["docflow.quelle_uebernehmen"]),
                      "inputFields": [{"key": "quelle", "label": f"{quelle} (Belegnummer)", "type": "text",
                                       "required": True,
                                       "helpText": "Gleicher Partner; uebernommen wird die offene Restmenge."}]})
    if variante.belegart in {"purchase_invoice", "purchase_credit_memo"}:
        liste.append({**_aktion("positionen_korrigieren", "Preis/Menge laut Rechnung",
                                BELEGKOMMANDOS["docflow.position_korrigieren"]),
                      "inputFields": [
                          {"key": "positionen", "label": "Positionen", "type": "table", "required": True,
                           "rowFields": [
                               {"key": "line_number", "label": "Position", "type": "number", "readOnly": True},
                               {"key": "article_number", "label": "Artikel", "type": "text", "readOnly": True},
                               {"key": "unit", "label": "Einheit", "type": "text", "readOnly": True},
                               {"key": "quantity", "label": "Menge laut Rechnung", "type": "number", "required": True},
                               {"key": "unit_price", "label": "Preis laut Rechnung", "type": "number",
                                "required": True}],
                           "tableEditing": {"allowAdd": False, "allowDelete": False, "maxRows": 200}},
                          {"key": "grund", "label": "Grund", "type": "text", "required": True}]})
    if variante.belegart == "purchase_invoice":
        liste.extend(_gutschrift_aktionen(variante.belegart))
    if variante.bucht:
        liste.append(_aktion("buchen", "Buchen", BELEGKOMMANDOS["docflow.post"]))
    for folgeart in variante.folgebelege:
        liste.append(
            _aktion(
                f"umwandeln:{folgeart}",
                f"{BELEGARTEN[folgeart].bezeichnung} erstellen",
                BELEGKOMMANDOS["docflow.convert"],
                folgebelegart=folgeart,
                inputFields=[{
                    "key": "quantities_by_source_item_id", "label": "Zu uebernehmende Positionen",
                    "type": "table", "required": True,
                    "helpText": "Menge je Position eintragen. Null uebernimmt nichts. Restmengen werden vor Ausfuehrung erneut geprueft.",
                    "rowFields": [
                        {"key": "line_number", "label": "Position", "type": "number", "readOnly": True},
                        {"key": "article_number", "label": "Artikel", "type": "text", "readOnly": True},
                        {"key": "description", "label": "Bezeichnung", "type": "text", "readOnly": True},
                        {"key": "unit", "label": "Einheit", "type": "text", "readOnly": True},
                        {"key": "remaining_quantity", "label": "Restmenge", "type": "number", "readOnly": True},
                        {"key": "quantity", "label": "Uebernahmemenge", "type": "number", "required": True},
                    ],
                    "tableEditing": {"allowAdd": False, "allowDelete": False, "maxRows": 200},
                }, *([{"key": "supplier_id", "label": "Lieferant der Direktlieferung (Kennung)", "type": "text",
                       "required": True}] if variante.belegart == "sales_order" and folgeart == "purchase_order" else [])],
                commandBinding={
                    "adapter": "docflow.v1",
                    "command": "convert",
                    "preview": True,
                    "defaults": {"target_doc_type": folgeart},
                },
            )
        )
    liste.append(_aktion("stornieren", "Stornieren", BELEGKOMMANDOS["docflow.reverse"]))

    for fachaktion in (("post", "reverse") if variante.bucht else ("reverse",)):
        recht = "buchen" if fachaktion == "post" else "stornieren"
        freigaberecht = "freigeben" if fachaktion == "post" else "freigeben_erhoeht"
        bezug = "Buchung" if fachaktion == "post" else "Storno"
        liste.append(
            _aktion(
                f"freigabe_anfordern:{fachaktion}",
                f"{bezug}: Freigabe anfragen",
                BELEGKOMMANDOS["docflow.approval_request"],
                permission=f"belege.{recht}",
                commandBinding={
                    "adapter": "docflow.v1",
                    "command": "approval_request",
                    "preview": False,
                    "defaults": {"action": fachaktion},
                },
                inputFields=[{"key": "reason", "label": "Grund der Anfrage", "type": "textarea"}],
            )
        )
        for erteilt, verb in ((True, "erteilen"), (False, "ablehnen")):
            state_action = f"freigabe_erteilen:{fachaktion}"
            liste.append(
                _aktion(
                    f"freigabe_{verb}:{fachaktion}",
                    f"{bezug}: Freigabe {verb}",
                    BELEGKOMMANDOS["docflow.approval_decide"],
                    permission=f"belege.{freigaberecht}",
                    enabledWhen=zustandsfeld(state_action),
                    requiresConfirmation=True,
                    # Eine Freigabeentscheidung bindet (Vier-Augen); die alte Maske fuehrte sie als moderate (3B).
                    dangerLevel="moderate",
                    commandBinding={
                        "adapter": "docflow.v1",
                        "command": "approval_decide",
                        "preview": False,
                        "stateAction": state_action,
                        "defaults": {"granted": erteilt, "action": fachaktion},
                    },
                    inputFields=[{"key": "note", "label": "Pruefvermerk", "type": "textarea", "required": True}],
                )
            )

    # Versenden (BELEG-052 Stufe 2b): PDF per E-Mail an den Partner, eigener Kommandoweg (kein DocFlow-Kommando).
    eingaben: list[dict[str, Any]] = [
        {"key": "empfaenger", "label": "Empfänger (E-Mail)", "type": "text",
         "helpText": "Leer = Adresse aus dem Partnerstamm."},
        {"key": "nachricht", "label": "Nachricht", "type": "textarea"},
    ]
    if variante.belegart == "purchase_order":
        # Versandwege der Bestellung (Fachrest 3B): Fax/EDI ueber den Lieferantenstamm, Portal = Lieferantenportal.
        eingaben.insert(0, {"key": "kanal", "label": "Versandweg", "type": "select", "defaultValue": "email",
                            "options": [{"value": "email", "label": "E-Mail"}, {"value": "fax", "label": "Fax"},
                                        {"value": "edi", "label": "EDI (ORDERS)"}, {"value": "post", "label": "Post"},
                                        {"value": "portal", "label": "Im Lieferantenportal veroeffentlichen"}]})
        eingaben[1] = {**eingaben[1], "label": "Empfänger (E-Mail oder Faxnummer)"}
    liste.append({
        "key": "versenden", "label": "Versenden" if variante.belegart == "purchase_order" else "Per E-Mail versenden",
        "kind": "secondary", "dangerLevel": "moderate",
        "permission": "belege.ausstellen", "commandEndpoint": f"/api/v1/belege/{variante.belegart}/{{entity_id}}/actions/versenden",
        "method": "POST", "requiresConfirmation": True, "forbiddenForAgents": True,
        "inputFields": eingaben,
    })
    if variante.belegart in ("sales_invoice", "sales_credit_memo", "purchase_invoice"):
        # E-Rechnung (XRechnung, GoBD-Archiv): erst erzeugen und archivieren, dann das archivierte Original laden.
        # Eingangsrechnung: nur die Gutschrift im Gutschriftsverfahren (389) - der Kopf schaltet sie nur dort frei.
        gutschrift = variante.belegart == "purchase_invoice"
        liste.append({
            "key": "erechnung", "label": "E-Rechnung (XRechnung)", "kind": "secondary", "dangerLevel": "moderate",
            "permission": "belege.ausstellen", "localEffect": "download",
            "commandEndpoint": f"/api/v1/belege/{variante.belegart}/{{entity_id}}/actions/erechnung", "method": "POST",
            "download": {"endpoint": f"/api/v1/belege/{variante.belegart}/{{entity_id}}/erechnung", "contentField": "xml",
                         "filenameField": "dateiname", "mediaType": "application/xml", "contentEncoding": "base64"},
            **({"enabledWhen": zustandsfeld("erechnung"), "kommando": "gutschrift.erechnung"} if gutschrift else {}),
        })
    # Belegdruck (BELEG-052 Stufe 2b): PDF aus dem Belegvertrag, ein Leseweg ohne Schreibwirkung.
    liste.append({
        "key": "drucken", "label": "Drucken", "kind": "secondary", "dangerLevel": "safe",
        "permission": "belege.bearbeiten", "localEffect": "download",
        # Druckvermerk (GoBD): zuerst das Kommando (zaehlt, Nachdruck mit Begruendung), dann das PDF.
        "commandEndpoint": _pfad(variante.belegart, "/actions/drucken"), "method": "POST",
        "enabledWhen": zustandsfeld("drucken"),
        "kommando": "docflow.record_print",
        "inputFields": [{"key": "grund", "label": "Begründung (Pflicht beim Nachdruck)", "type": "text"}],
        "download": {"endpoint": _pfad(variante.belegart, "/druck"), "contentField": "pdf",
                     "filenameField": "dateiname", "mediaType": "application/pdf", "contentEncoding": "base64"},
    })

    haupt = "buchen" if variante.bucht else (f"umwandeln:{variante.folgebelege[0]}" if variante.folgebelege else "freigeben")
    for aktion in liste:
        if aktion["key"] == haupt:
            aktion["kind"] = "primary"
    return liste


# ── Layout (Meridian + Floorplan) ───────────────────────────────────────────

_DEFAULT_NO_WORKFLOW_REASON = (
    "Der Stand des Belegs wird vom Server-Status Kopf:status gespeist."
)

_PRODUCTION_NO_WORKFLOW_REASON = (
    "Der Stand des Belegs und die naechste moegliche Aktion kommen je Beleg vom Server "
    "(aktionen des Belegvertrags); die Maske fuehrt keinen eigenen Ablauf."
)


def _default_beleg_workflow(belegart: str, *, bucht: bool) -> dict[str, Any]:
    """FSX-030 ProcessBand: statische Phasen; aktueller Stand kommt aus WorkflowState."""
    phases: list[dict[str, str]] = [
        {"key": "ERFASST", "label": "Erfasst"},
        {"key": "FREIGEGEBEN", "label": "Freigegeben"},
    ]
    if bucht:
        phases.append({"key": "GEBUCHT", "label": "Gebucht"})
    return {
        "processKey": f"beleg.{belegart}",
        "documentType": belegart,
        "phases": phases,
    }


def beleg_meridian_layout_extras(variante: Belegvariante) -> dict[str, Any]:
    """Meridian-Profil fuer Belegmasken (density, contextRail, tableProfile).

    Wird erst mit dem naechsten ``document_screen_versions``-Release materialisiert;
    der produktive Builder nutzt ``meridian_profile=False``, bis die Registry nachzieht.
    """
    return {
        "density": "compact",
        "contextRail": "workflow",
        "tableProfile": "financial" if variante.mit_preisen else "standard",
    }


def beleg_layout(
    variante: Belegvariante,
    *,
    meridian_profile: bool = False,
    register_tabs: bool = False,
) -> dict[str, Any]:
    """Floorplan und Meridian-Metadaten fuer Beleg-Detailmasken."""
    layout: dict[str, Any] = {
        "preferredMode": "desktopDense",
        "mobileMode": "mobileStack",
        "touchTargetPx": 44,
        "floorplan": "transaction",
        "sectionNavigation": "anchors",
        "summaryPlacement": "footer",
        # ProcessBand/Status nach den Eingaben (UX004): Status folgt den Feldern,
        # aus denen er abgeleitet wird — nicht davor.
        "statusPlacement": "afterFields",
        "stickyHeader": True,
        "stickyFooter": True,
    }
    if register_tabs:
        layout["registerTabs"] = True
    if meridian_profile:
        layout.update(beleg_meridian_layout_extras(variante))
    return layout


def beleg_interaction() -> dict[str, Any]:
    return {"enterMovesFocus": True}


def beleg_performance(bereich: str) -> dict[str, Any]:
    return {
        "initialPayloadBudgetKb": 48,
        "requiresLazyTabs": True,
        "requiresVirtualTables": True,
        "lookupMinChars": 2,
        "bundleGroup": bereich,
    }


# ── Parent-Konstruktor ──────────────────────────────────────────────────────

def build_beleg_maske_parent(
    belegart: str,
    *,
    business_purpose: str,
    example_prompts: list[str],
    test_id: str,
    sensitive_fields: list[str] | None = None,
    extra_kopffelder: list[dict[str, Any]] | None = None,
    extra_aktionen: list[dict[str, Any]] | None = None,
    creation: dict[str, Any] | None = None,
    workflow: dict[str, Any] | None = None,
    meridian_profile: bool = False,
    register_tabs: bool = False,
    test_selectors: dict[str, str] | None = None,
    no_workflow_reason: str | None = None,
    no_process_chain_reason: str | None = None,
) -> dict[str, Any]:
    """BelegMaskeParent: ScreenDefinition fuer eine Belegart.

    Belegart muss in BELEGARTEN registriert sein. Die Maske erbt:
    - Floorplan transaction, sticky Header/Footer.
    - Register-Tabs (kopf/positionen/kette/dokumente/historie) — Reihenfolge unveraendert.
    - Kopf-Basis (Beleg-Nr., Status, Partner, Summen wenn mit_preisen, Buchungsstand wenn bucht).
    - Aktionen (Bearbeiten, Freigeben, Buchen, Umwandeln, Stornieren, Freigaben).
    - DataSources fuer alle Tabs.
    - Theme/Meridian (global).

    Child kann:
    - extra_kopffelder: zusaetzliche Felder hinzufuegen (muessen NACH den Basis-Feldern kommen).
    - extra_aktionen: weitere Fachaktionen ergaenzen.
    - business_purpose, example_prompts, test_id, sensitive_fields: Belegart-spezifisch.
    - creation: abweichender Create-Flow (aber Default ist DocFlow).
    - workflow: Prozess-Definition (Default: DocFlow-Phasen + documentType fuer ProcessBand).

    ProcessBand-Invariante: Das Band zeigt den Stand eines *Vorgangs* (Phasen, eine naechste
    Aktion, Blocker). Es erbt von Parent; Child darf nicht eigene Phasendefinition in die
    Maske schreiben. Ohne explizites ``workflow`` liefert der Parent die Standard-Phasen
    (Erfasst → Freigegeben → ggf. Gebucht) und ``documentType``.

    ProcessRibbon-Invariante: Das Ribbon navigiert die *Belegkette* (Schritt -> Zielmaske).
    Es ist **nicht** Teil des ProcessBand-Labels. Das Ribbon wird vom Renderer aus
    folgebelege + ConvertAction aufgebaut; Phasen-Chevrons sind eine reine Visualisierungssache,
    keine Navigation.
    """
    if belegart not in BELEGARTEN:
        raise ValueError(f"Belegart {belegart!r} hat keine Variante in BELEGARTEN")

    variante = BELEGARTEN[belegart]
    kennung = screen_id(belegart)
    partner = _PARTNER_LABEL[variante.partnerrolle]
    bereich = "einkauf" if variante.richtung == "einkauf" else "sales"

    # Tabs zusammenstellen: kopf, positionen, kette, dokumente, historie.
    kopf_felder = beleg_kopffelder(variante)
    if extra_kopffelder:
        kopf_felder.extend(extra_kopffelder)

    tabs = [
        {
            "key": "kopf",
            "label": f"{variante.bezeichnung} – Kopf",
            "lazy": False,
            "keepAlive": True,
            "dataSourceKey": "entity",
            "fields": kopf_felder,
        },
        {
            "key": "positionen",
            "label": "Positionen",
            "lazy": True,
            "keepAlive": False,
            "tables": [{
                "key": "positionen",
                "label": "Positionen",
                "dataSourceKey": "positionen",
                "serverPagination": True,
                "pageSize": 50,
                "virtualized": True,
                "rowHeight": 52,
                "columns": beleg_positionsspalten(variante),
            }],
        },
        *([beleg_marge_tab()] if belegart in MARGE_BELEGARTEN else []),
        beleg_kette_tab(),
        beleg_dokumente_tab(),
        beleg_historie_tab(),
    ]

    # Aktionen zusammenstellen: Basis + extra.
    aktionen = beleg_aktionen(variante)
    if extra_aktionen:
        aktionen.extend(extra_aktionen)

    # Definition zusammenstellen.
    definition: dict[str, Any] = {
        "schemaVersion": 1,
        "id": kennung,
        "domain": bereich,
        "mode": "detail",
        "title": variante.bezeichnung,
        "subtitle": f"{partner} · {'mit Preisen' if variante.mit_preisen else 'nur Mengen'}",
        "identityField": "beleg_nr",
        "adapter": {"type": "native", "sourceId": kennung, "temporary": False},
        "variant": {
            "of": "beleg",
            "belegart": belegart,
            "partnerrolle": variante.partnerrolle,
            "mitPreisen": variante.mit_preisen,
            "bucht": variante.bucht,
            "folgebelege": list(variante.folgebelege),
        },
        "dataSources": beleg_data_sources(belegart),
        "tabs": tabs,
        "actions": aktionen,
        "agentContract": {
            "businessPurpose": business_purpose,
            "examplePrompts": example_prompts,
            "sensitiveFields": list(sensitive_fields or []),
            "testSelectors": test_selectors
            or {
                "screenRoot": f"[data-testid='{test_id}']",
                "primaryAction": "[data-testid='action-umwandeln' i]",
                "summaryArea": "[data-testid='beleg-kopf']",
            },
        },
        "layout": beleg_layout(variante, meridian_profile=meridian_profile, register_tabs=register_tabs),
        "interaction": beleg_interaction(),
        "performance": beleg_performance(bereich),
    }

    if creation is not None:
        definition["creation"] = creation
    else:
        # Default: DocFlow Create.
        definition["creation"] = {
            "adapter": "docflow.create.v1",
            "endpoint": "/api/v1/docflow/",
            "permission": "belege.bearbeiten",
            "detailRoute": f"/belege/{belegart}/{{entity_id}}",
            # Waehrung ohne Vorgabe: der Server nimmt die des Partners, sonst die Standardwaehrung des Mandanten.
            "defaults": {"items": []},
            # Nutzervorgabe 02.12.2026: beim Oeffnen die naechste Nummer reservieren und zeigen (dieselbe Person:
            # dieselbe Nummer). Die Anlage bindet sie ohne mitgeschickte Nummer; die Freigabe behaelt sie.
            "prefillEndpoint": f"/api/v1/belege/{belegart}/nummer-reservieren",
            # Suche nach Suchbegriff/Nummer/Name/PLZ/Ort/Vertreter; "Neu anlegen" springt in die Stammanlage und kehrt mit dem neuen
            # Partner zurueck (Nutzervorgabe 02.12.2026). Die Zielmaske prueft ihr Anlagerecht selbst.
            "dataSources": [
                {
                    "key": "partner",
                    "endpoint": f"/api/v1/belege/{belegart}/partner-auswahl",
                    "createRoute": "/einkauf/lieferanten/neu" if variante.partnerrolle == "lieferant" else "/crm/kunden/neu",
                    "createLabel": "Neuen Lieferanten anlegen" if variante.partnerrolle == "lieferant"
                    else "Neuen Kunden anlegen",
                }
            ],
            # Die Beleg-Nr. ist reserviert und nur Anzeige (Systemwert, nie Eingabe). Den Kopf
            # (Niederlassung, Vertreter, Bediener, Lieferanschrift, Liefertermin) belegt der Server vor
            # (docflow_create_command._kopf_vorbelegen, Vorgabe 14.12.2026).
            "fields": [
                {"key": "doc_number", "label": "Beleg-Nr. (reserviert)", "type": "text", "readOnly": True},
                {
                    "key": "supplier_id" if variante.partnerrolle == "lieferant" else "customer_id",
                    "label": partner,
                    "type": "lookup",
                    "dataSourceKey": "partner",
                    "required": True,
                    # Wie L3 (Vorgabe 14.12.2026): ein Suchfeld fuer alles, was man vom Partner weiss.
                    "helpText": "Suchbegriff, Nummer, Name, PLZ, Ort oder Vertreter",
                },
                *next(
                    (action["inputFields"] for action in aktionen if action["key"] == "bearbeiten"),
                    [],
                ),
            ],
        }
        # Anordnung wie L3: oben der Partner, darunter sofort die Positionen; der vorbelegte Kopf liegt im zugeklappten
        # Abschnitt "Weitere Angaben" (Ausnahmen wie Dreiecksgeschaeft, abweichende Adresse, Texte). Systemfelder erscheinen
        # nicht. ``fields`` bleibt die vollstaendige Liste der Eingaben.
        partnerfeld = "supplier_id" if variante.partnerrolle == "lieferant" else "customer_id"
        weitere = [feld["key"] for feld in definition["creation"]["fields"]
                   if feld["key"] not in (partnerfeld, "items") and not feld.get("readOnly")]
        definition["creation"]["layout"] = {
            "fields": ["doc_number", partnerfeld],
            "tabs": [{"key": "positionen", "label": "Positionen", "fields": ["items"]},
                     # Zugeklappt: die Ausnahmen oeffnen erst bei Bedarf (Klick, Sprung, Fehler in einem ihrer Felder).
                     {"key": "weitere", "label": "Weitere Angaben", "fields": weitere, "collapsed": True}],
        }

    if workflow is not None:
        definition["workflow"] = workflow
    elif no_workflow_reason is not None:
        definition["noWorkflowReason"] = no_workflow_reason
    else:
        definition["workflow"] = _default_beleg_workflow(belegart, bucht=bool(variante.bucht))

    if no_process_chain_reason:
        definition["noProcessChainReason"] = no_process_chain_reason

    return definition
