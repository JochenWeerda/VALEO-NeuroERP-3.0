"""Studio-Listen Futtermittel/Produktion aus vorhandenen Lesewegen (Masken-Cluster Batch 3, 03.11.2026).

Vorher batch15-Platzhalter auf ``/futtermittel/qs/haccp-plaene`` bzw. ``/futter/chargen`` mit
id/name/status/updated_at. Mengen liefert das Backend in t (``verfuegbar_t``, ``menge_t``); angezeigt wird in dt,
der Handelsgroesse des Landhandels (agrar_units).
"""
from __future__ import annotations

from typing import Any

from app.core.cluster_spalten import betrag, datum, janein, menge, status, text, zahl
from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_export_action, stamm_list_neu_action

_EXPORT = stamm_list_export_action()


def build_futter_einzel_liste() -> dict[str, Any]:
    return build_stamm_list_screen(
        screen_id="futter/einzel/liste", domain="futtermittel", bundle="futtermittel", table_profile="inventory",
        title="Einzelfuttermittel", subtitle="Einzelfuttermittel mit Naehrstoffen, Zertifikaten und Bestand",
        endpoint="/api/v1/futter/einzelfuttermittel", row_route="/futter/einzel/{id}",
        columns=[text("artikel_nummer", "Artikelnr.", "primary"), text("name", "Bezeichnung", "primary"),
                 text("art", "Art"), text("lieferant", "Lieferant"),
                 zahl("protein", "Rohprotein %"), zahl("energie", "Energie"), zahl("trockensubstanz", "TS %", "tertiary"),
                 janein("qs_milch", "QS-Milch"), janein("gmp_plus", "GMP+"), janein("bio_zertifiziert", "Bio"),
                 menge("verfuegbar_t", "Verfügbar", einheit="t", anzeige="dt", summe=True),
                 betrag("preis_pro_t", "Preis je dt", summe=False, prioritaet="secondary", je="t", anzeige_je="dt"), janein("aktiv", "Aktiv")],
        actions=[stamm_list_neu_action("Neues Einzelfuttermittel", "/futter/einzel/neu"), _EXPORT], row_actions=[],
        purpose="Einzelfuttermittel nach Naehrstoff, Zertifikat und verfuegbarer Menge finden.",
        prompts=["Welche Einzelfuttermittel sind GMP+-zertifiziert?", "Wie viel Sojaschrot ist verfuegbar?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf; Pflege in der Objektmaske.",
    )


def _statuswechsel(key: str, label: str, ziel: str, von: list[str], gefahr: str) -> dict[str, Any]:
    """Zeilenaktion fuer einen Statuswechsel des Produktionsauftrags (PATCH .../status)."""
    return {"key": key, "label": label, "dangerLevel": gefahr, "permission": f"produktion.auftrag.{key}",
            "requiresConfirmation": gefahr != "safe",
            "commandEndpoint": "/api/v1/produktion/mischfutter/auftrag/{entity_id}/status", "method": "PATCH",
            "visibleWhen": {"field": "status", "values": von},
            "inputFields": [{"key": "status", "label": "Status", "type": "text", "required": True,
                             "defaultValue": ziel}]}


def build_produktion_mischfutter_produktion() -> dict[str, Any]:
    return build_stamm_list_screen(
        screen_id="produktion/mischfutter-produktion", domain="futtermittel", bundle="produktion",
        table_profile="inventory",
        title="Mischfutter-Produktion", subtitle="Produktionsauftraege mit Rezept, Menge, Charge und Bestandsabzug",
        endpoint="/api/v1/produktion/mischfutter/auftraege", row_route=None,
        columns=[text("rezept_name", "Rezept", "primary"), menge("menge_t", "Menge", einheit="t", anzeige="dt", summe=True),
                 status(), text("chargen_id", "Chargen-Nr."), janein("bestands_abzug_erfolgt", "Bestand abgebucht"),
                 text("fibu_journal_ref", "FiBu-Buchung", "tertiary"), datum("created_at", "Angelegt")],
        # PM-04 (25.12.2026): vorher nur lesend - Auftrag anlegen, freigeben (Komponentenabzug), starten, fertig melden
        # (Charge und Fertigwarenzugang) und stornieren laufen jetzt ueber die Liste.
        actions=[
            {"key": "anlegen", "label": "Produktionsauftrag anlegen", "kind": "primary", "dangerLevel": "safe",
             "zone": "header", "permission": "produktion.auftrag.create",
             "commandEndpoint": "/api/v1/produktion/mischfutter/auftrag", "method": "POST",
             "inputFields": [
                 {"key": "rezept_id", "label": "Rezept", "type": "select", "required": True,
                  "optionsSource": {"endpoint": "/api/v1/produktion/mischfutter/rezepte", "valueKey": "id",
                                    "labelKey": "name"}},
                 {"key": "menge_t", "label": "Menge (t)", "type": "number", "required": True, "min": 0},
                 {"key": "chargen_id", "label": "Chargen-Nr. (leer = fortlaufend)", "type": "text"},
                 {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"}]},
            _EXPORT,
        ],
        row_actions=[
            _statuswechsel("freigeben", "Freigeben (Komponenten abbuchen)", "freigegeben", ["erstellt"], "moderate"),
            _statuswechsel("starten", "Produktion starten", "in_produktion", ["freigegeben"], "safe"),
            _statuswechsel("fertig", "Fertig melden (Charge, Lagerzugang)", "fertig", ["in_produktion"], "moderate"),
            _statuswechsel("stornieren", "Stornieren", "storniert", ["erstellt", "freigegeben"], "moderate"),
        ],
        purpose="Produktionsauftraege anlegen, freigeben, fertig melden und verfolgen: Was ist produziert, abgebucht "
                "und gebucht?",
        prompts=["Welche Auftraege sind noch nicht vom Bestand abgebucht?", "Wie viel Milchviehfutter lief diese Woche?"],
        no_workflow="Der Auftrag fuehrt seinen Status selbst (erstellt, freigegeben, in_produktion, fertig, storniert).",
    )


CLUSTER_FUTTER_SCREEN_BUILDERS: dict[str, Any] = {
    "futter/einzel/liste": build_futter_einzel_liste,
    "produktion/mischfutter-produktion": build_produktion_mischfutter_produktion,
}
