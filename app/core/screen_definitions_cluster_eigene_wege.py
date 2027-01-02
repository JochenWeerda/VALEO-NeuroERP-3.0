"""Studio-Listen auf ihrem eigenen Leseweg (Masken-Cluster Batch 6, 03.11.2026).

Diese Platzhalter lasen schon den richtigen Weg, zeigten aber nur id/name/status/updated_at. Spalten folgen dem
Response-Model. Datensparsam: personenbezogene Bankdaten (IBAN) der Mitglieder stehen nicht in der Liste.
"""
from __future__ import annotations

from typing import Any

from app.core.cluster_spalten import betrag, datum, jahr, janein, menge, status, text, zahl
from app.core.stamm_list_parent import build_stamm_list_screen, stamm_list_export_action

_EXPORT = stamm_list_export_action()


def _liste(row_actions: list[dict[str, Any]] | None = None, **kwargs: Any) -> dict[str, Any]:
    return build_stamm_list_screen(actions=[_EXPORT], row_actions=row_actions or [], row_route=None, **kwargs)


def build_etiketten_druckauftraege() -> dict[str, Any]:
    return _liste(
        screen_id="etiketten/drucken", domain="lager", bundle="lager", title="Etikettendruck",
        subtitle="Druckauftraege je Charge mit Drucker, Uebermittlung und Fehlern",
        endpoint="/api/v1/etiketten/druckauftrag",
        columns=[text("auftrags_nr", "Auftrag", "primary"), text("chargen_id", "Charge", "primary"),
                 text("artikel", "Artikel"), menge("menge", "Menge", prioritaet="secondary"),
                 zahl("anzahl_etiketten", "Etiketten"), text("drucker_name", "Drucker"), status(),
                 text("uebermittlung", "Übermittlung", "tertiary"), datum("gedruckt_am", "Gedruckt am"),
                 text("fehler", "Fehler", "tertiary")],
        purpose="Pruefen, welche Etiketten gedruckt sind und wo ein Druck haengt.",
        prompts=["Welche Druckauftraege sind fehlgeschlagen?", "Sind die Etiketten fuer Charge 4711 gedruckt?"],
        no_workflow="Auswertungsliste; Druck und Wiederholung in der Etikettenmaske.",
    )


def build_genossenschaft_mitglieder() -> dict[str, Any]:
    return _liste(
        screen_id="genossenschaft/mitglieder", domain="platform", bundle="genossenschaft", title="Mitglieder",
        subtitle="Genossenschaftsmitglieder mit Anteilen und Geschaeftsguthaben",
        endpoint="/api/v1/genossenschaft/mitglieder",
        columns=[text("mitglieds_nr", "Mitgliedsnr.", "primary"), text("name", "Name", "primary"),
                 datum("eintrittsdatum", "Eintritt"), datum("austrittsdatum", "Austritt"),
                 zahl("genossenschaftsanteile", "Anteile", "primary"), betrag("anteilswert_eur", "Anteilswert", summe=False),
                 betrag("geschaeftsguthaben_eur", "Geschäftsguthaben"), status()],
        purpose="Mitglieder, ihre Anteile und das Geschaeftsguthaben pruefen.",
        prompts=["Wie hoch ist das gesamte Geschaeftsguthaben?", "Welche Mitglieder sind zum Jahresende ausgetreten?"],
        no_workflow="Mitgliederliste; Ein- und Austritt in der Mitgliedermaske.",
    )


def build_kontrakte_kontraktklassen() -> dict[str, Any]:
    return _liste(
        screen_id="kontrakte/kontraktklassen", domain="agrar", bundle="kontrakte", title="Kontraktklassen",
        subtitle="Vorlagen fuer Kontrakte: Variante, Paritaet und Incoterm",
        endpoint="/api/v1/kontrakt-klassen",
        columns=[text("name", "Klasse", "primary"), text("variante", "Variante", "primary"),
                 text("incoterm_ort", "Incoterm-Ort"), text("beschreibung", "Beschreibung", "tertiary"),
                 datum("created_at", "Angelegt", "tertiary")],
        purpose="Kontraktklassen und ihre Lieferbedingungen pruefen.",
        prompts=["Welche Kontraktklassen gibt es fuer frei Haus?"],
        no_workflow="Stammdatenliste ohne eigenen Ablauf.",
    )


def build_logistik_frachtbriefe() -> dict[str, Any]:
    return _liste(
        screen_id="logistik/frachtbriefe", domain="logistics", bundle="logistik", title="Frachtbriefe",
        subtitle="Frachtbriefe mit Fahrzeug, Absender, Empfaenger und Tour",
        endpoint="/api/v1/logistik/frachtbriefe", table_profile="inventory",
        columns=[text("nummer", "Frachtbrief", "primary"), datum("datum", "Datum", "primary"),
                 text("kennzeichen", "Kennzeichen"), text("artikel", "Artikel"),
                 menge("menge", "Menge", prioritaet="secondary"), text("absender", "Absender"),
                 text("empfaenger", "Empfänger", "primary"), status(), text("lieferschein_ref", "Lieferschein", "tertiary")],
        purpose="Frachtbriefe finden und pruefen, welche zu einer Tour gehoeren.",
        prompts=["Welche Frachtbriefe sind heute offen?", "Zu welcher Tour gehoert Frachtbrief FB-1001?"],
        no_workflow="Belegliste; Erstellung in der Verladung.",
        # LO-06 (25.12.2026): Frachtbrief als PDF fuer Fahrer, Spediteur und Empfaenger.
        row_actions=[{"key": "drucken", "label": "Frachtbrief drucken", "dangerLevel": "safe",
                      "permission": "logistik.frachtbrief.read", "localEffect": "download",
                      "download": {"endpoint": "/api/v1/logistik/frachtbriefe/{entity_id}/druck", "contentField": "pdf",
                                   "filenameField": "dateiname", "mediaType": "application/pdf",
                                   "contentEncoding": "base64"}}],
    )


def build_logistik_spediteur_rechnungen() -> dict[str, Any]:
    """LO-10 (25.12.2026): Spediteur-Eingangsrechnungen je Tour im Browser erfassen und finden.

    Die Erfassung legt die Rechnung an und einen FiBu-Entwurf Frachtkosten an Verbindlichkeiten mit Vorsteuer;
    gebucht wird in der FiBu nach den Freigaberegeln der Eingangsrechnung.
    """
    anlegen = {
        "key": "anlegen", "label": "Spediteur-Rechnung erfassen", "kind": "primary", "dangerLevel": "moderate",
        "zone": "header", "permission": "logistik.frachtrechnung.create",
        "commandEndpoint": "/api/v1/logistik/freight-cost/carrier-invoice", "method": "POST",
        "inputFields": [
            {"key": "tour_id", "label": "Tour", "type": "select", "required": True,
             "optionsSource": {"endpoint": "/api/v1/logistik/tours", "valueKey": "id", "labelKey": "date"}},
            {"key": "carrier_id", "label": "Spediteur (Lieferanten-Nr.)", "type": "text", "required": True},
            {"key": "invoice_number", "label": "Rechnungs-Nr. des Spediteurs", "type": "text", "required": True},
            {"key": "invoice_date", "label": "Rechnungsdatum", "type": "date", "required": True},
            {"key": "net_amount_eur", "label": "Netto EUR", "type": "number", "required": True},
            {"key": "tax_amount_eur", "label": "Vorsteuer EUR", "type": "number"},
            {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
        ],
    }
    # LO-10 (26.12.2026): ein Beleg ueber mehrere Touren - Sammelrechnung des Spediteurs oder Gutschrift des Mandanten
    abrechnen = {
        "key": "abrechnen", "label": "Sammelabrechnung / Gutschrift", "kind": "secondary", "dangerLevel": "moderate",
        "zone": "header", "permission": "logistik.frachtrechnung.create", "requiresConfirmation": True,
        "commandEndpoint": "/api/v1/logistik/freight-cost/abrechnung", "method": "POST",
        "inputFields": [
            {"key": "belegart", "label": "Belegart", "type": "select", "required": True, "options": [
                {"value": "gutschrift", "label": "Gutschrift an den Spediteur"},
                {"value": "rechnung", "label": "Sammelrechnung des Spediteurs"}]},
            {"key": "carrier_id", "label": "Spediteur (Lieferanten-Nr.)", "type": "text", "required": True},
            {"key": "invoice_number", "label": "Rechnungs-Nr. des Spediteurs", "type": "text",
             "helpText": "Nur bei Sammelrechnung; die Nummer einer Gutschrift vergibt das System."},
            {"key": "invoice_date", "label": "Belegdatum", "type": "date", "required": True},
            {"key": "steuersatz", "label": "Steuersatz %", "type": "number", "required": True},
            {"key": "touren", "label": "Touren", "type": "table", "required": True,
             "helpText": "Jede Tour einmal; eine schon abgerechnete Tour wird abgewiesen.",
             "rowFields": [{"key": "tour_id", "label": "Tour", "type": "text", "required": True},
                           {"key": "net_amount_eur", "label": "Netto EUR", "type": "number", "required": True}],
             "tableEditing": {"allowAdd": True, "allowDelete": True, "maxRows": 200}},
            {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
        ],
    }
    return build_stamm_list_screen(
        screen_id="logistik/spediteur-rechnungen", domain="logistics", bundle="logistik",
        title="Spediteur-Rechnungen", subtitle="Eingangsrechnungen der Spediteure je Tour mit FiBu-Entwurf",
        endpoint="/api/v1/logistik/freight-cost/carrier-invoices", table_profile="inventory",
        columns=[text("invoice_number", "Beleg-Nr.", "primary"), text("belegart", "Belegart", "secondary"),
                 datum("invoice_date", "Datum", "primary"),
                 text("carrier_id", "Spediteur", "primary"), text("tour_id", "Tour", "tertiary"),
                 betrag("net_amount_eur", "Netto EUR", prioritaet="secondary"),
                 betrag("tax_amount_eur", "Vorsteuer EUR", prioritaet="tertiary"),
                 betrag("gross_amount_eur", "Brutto EUR", prioritaet="secondary"), status(),
                 text("fibu_journal_ref", "FiBu-Entwurf", "tertiary")],
        actions=[anlegen, abrechnen, _EXPORT], row_actions=[], row_route=None,
        purpose="Spediteur-Rechnungen zur Tour erfassen, Touren gesammelt oder per Gutschrift abrechnen und sehen, "
                "welche Belege einen Buchungsentwurf haben.",
        prompts=["Erfasse die Rechnung der Spedition Meyer zur Tour von heute.",
                 "Welche Spediteur-Rechnungen haben keinen FiBu-Entwurf?"],
        no_workflow="Belegliste; Buchung und Freigabe in der FiBu.",
    )


def build_logistik_frachttabellen_zuordnungen() -> dict[str, Any]:
    """LO-09 (25.12.2026): welche Frachttabelle fuer Frachtklasse x Frachtgruppe x Versandart gilt.

    Bis dahin nur per API anlegbar; der Server prueft die Tabelle (aktiv, eigener Mandant) und die Gueltigkeit.
    """
    endpoint = "/api/v1/logistik/frachttabellen/zuordnungen"
    anlegen = {
        "key": "anlegen", "label": "Zuordnung anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
        "permission": "logistics:write", "commandEndpoint": endpoint, "method": "POST", "forbiddenForAgents": True,
        "inputFields": [
            {"key": "frachtklasse", "label": "Frachtklasse", "type": "text", "required": True},
            {"key": "frachtgruppe", "label": "Frachtgruppe", "type": "text", "required": True},
            {"key": "versandart", "label": "Versandart (leer = alle)", "type": "text"},
            {"key": "tabelle_nr", "label": "Frachttabelle", "type": "select", "required": True,
             "optionsSource": {"endpoint": "/api/v1/logistik/frachttabellen", "valueKey": "tabelle_nr",
                               "labelKey": "bezeichnung"}},
            {"key": "gueltig_ab", "label": "Gueltig ab", "type": "date"},
            {"key": "gueltig_bis", "label": "Gueltig bis", "type": "date"},
            {"key": "sperre", "label": "Gesperrt", "type": "boolean"},
        ],
    }
    loeschen = {
        "key": "loeschen", "label": "Zuordnung loeschen", "dangerLevel": "critical",
        "permission": "logistics.frachttabelle.delete", "commandEndpoint": endpoint + "/{entity_id}",
        "method": "DELETE", "requiresConfirmation": True, "forbiddenForAgents": True,
    }
    return build_stamm_list_screen(
        screen_id="logistik/frachttabellen-zuordnungen", domain="logistics", bundle="logistik", table_profile="inventory",
        title="Frachttabellen-Zuordnung", subtitle="Frachtklasse x Frachtgruppe x Versandart auf eine Frachttabelle",
        endpoint=endpoint,
        columns=[text("frachtklasse", "Frachtklasse", "primary"), text("frachtgruppe", "Frachtgruppe", "primary"),
                 text("versandart", "Versandart", "secondary"), text("tabelle_nr", "Frachttabelle", "primary"),
                 datum("gueltig_ab", "Gueltig ab", "secondary"), datum("gueltig_bis", "Gueltig bis", "secondary"),
                 janein("sperre", "Gesperrt", "tertiary")],
        actions=[anlegen, _EXPORT], row_actions=[loeschen], row_route=None,
        purpose="Festlegen, welche Frachttabelle (Staffel) fuer eine Frachtklasse und Frachtgruppe gilt.",
        prompts=["Welche Frachttabelle gilt fuer Frachtklasse A und Gruppe Getreide?",
                 "Welche Zuordnungen laufen dieses Jahr aus?"],
        no_workflow="Stammzuordnung ohne eigenen Ablauf; die Frachtermittlung liest sie.",
    )


def build_logistik_frachttarife() -> dict[str, Any]:
    """LO-09 (25.12.2026): Frachttarife der Spediteure anlegen und stornieren - bis dahin nur per API.

    Der Frachtauftrag liest diese Tarife (Fracht ermitteln: Zone, Gewichtsstaffel, Preis je 100 kg, Mindestfracht).
    """
    endpoint = "/api/v1/logistik/freight-tariffs"
    anlegen = {
        "key": "anlegen", "label": "Tarif anlegen", "kind": "primary", "dangerLevel": "safe", "zone": "header",
        "permission": "logistics:write", "commandEndpoint": endpoint, "method": "POST", "forbiddenForAgents": True,
        "inputFields": [
            {"key": "carrier_id", "label": "Spediteur (Lieferanten-Nr.)", "type": "text", "required": True},
            {"key": "zone_from", "label": "Zone von (PLZ-Bereich)", "type": "text"},
            {"key": "zone_to", "label": "Zone nach (PLZ-Bereich)", "type": "text"},
            {"key": "weight_from_kg", "label": "Gewicht ab kg", "type": "number", "required": True},
            {"key": "weight_to_kg", "label": "Gewicht bis kg", "type": "number", "required": True},
            {"key": "price_per_100kg", "label": "Preis je 100 kg EUR", "type": "number", "required": True},
            {"key": "min_charge", "label": "Mindestfracht EUR", "type": "number"},
        ],
    }
    stornieren = {
        "key": "stornieren", "label": "Tarif stornieren", "dangerLevel": "critical",
        "permission": "logistics:write", "commandEndpoint": endpoint + "/{entity_id}/cancel", "method": "POST",
        "requiresConfirmation": True, "forbiddenForAgents": True,
        "inputFields": [{"key": "grund", "label": "Grund", "type": "text", "required": True}],
    }
    return build_stamm_list_screen(
        screen_id="logistik/frachttarife", domain="logistics", bundle="logistik", table_profile="inventory",
        title="Frachttarife", subtitle="Tarife der Spediteure je Zone und Gewichtsstaffel",
        endpoint=endpoint,
        columns=[text("carrier_id", "Spediteur", "primary"), text("zone_from", "Zone von", "secondary"),
                 text("zone_to", "Zone nach", "secondary"), menge("weight_from_kg", "Ab kg", prioritaet="secondary"),
                 menge("weight_to_kg", "Bis kg", prioritaet="secondary"),
                 betrag("price_per_100kg", "EUR je 100 kg", summe=False, prioritaet="primary"),
                 betrag("min_charge", "Mindestfracht EUR", summe=False, prioritaet="tertiary"), status()],
        actions=[anlegen, _EXPORT], row_actions=[stornieren], row_route=None,
        purpose="Frachttarife der Spediteure pflegen, aus denen der Frachtauftrag die Fracht ermittelt.",
        prompts=["Welche Tarife hat die Spedition Meyer?", "Lege einen Tarif fuer Zone 26 nach 49 an."],
        no_workflow="Stammliste; ein stornierter Tarif bleibt sichtbar und wirkt nicht mehr.",
    )


def _streckendruck(dokument: str, label: str) -> dict[str, Any]:
    return {"key": f"drucken_{dokument}", "label": label, "dangerLevel": "safe", "permission": "logistics:read",
            "localEffect": "download",
            "download": {"endpoint": f"/api/v1/strecke/geschaefte/{{entity_id}}/druck/{dokument}", "contentField": "pdf",
                         "filenameField": "dateiname", "mediaType": "application/pdf", "contentEncoding": "base64"}}


def _streckengeschaefte(screen_id: str, title: str, subtitle: str, endpoint: str,
                        row_actions: list[dict[str, Any]] | None = None, purpose: str | None = None) -> dict[str, Any]:
    """KS-14/KS-17 (26.12.2026): Streckengeschaefte mit Nummer ueber die ganze Kette und Margenueberwachung.

    Die Akte entsteht mit der Streckenbestellung zum Verkaufsauftrag. EK, VK und Deckungsbeitrag rechnet der Rohertrag
    je Vorgang (erwartet, vorlaeufig, endgueltig); Fracht Ist kommt aus den Spediteur-Belegen der Tour.
    """
    festlegen = {
        "key": "festlegen", "label": "Strecke festlegen", "dangerLevel": "moderate", "permission": "logistics:write",
        "commandEndpoint": "/api/v1/strecke/geschaefte/{entity_id}/festlegen", "method": "POST",
        "inputFields": [
            {"key": "beladestelle", "label": "Beladestelle", "type": "text"},
            {"key": "entladestelle", "label": "Entladestelle", "type": "text"},
            {"key": "spedition", "label": "Spedition (Lieferanten-Nr.)", "type": "text"},
            {"key": "tour_id", "label": "Tour", "type": "select",
             "optionsSource": {"endpoint": "/api/v1/logistik/tours", "valueKey": "id", "labelKey": "date"}},
            {"key": "fracht_soll_eur", "label": "Fracht Soll EUR", "type": "number"},
            {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
        ],
    }
    return build_stamm_list_screen(
        screen_id=screen_id, domain="logistics", bundle="logistik", table_profile="financial",
        title=title, subtitle=subtitle, endpoint=endpoint,
        columns=[text("nummer", "Strecke-Nr.", "primary"), text("auftrag_nr", "Auftrag", "primary"),
                 datum("auftrag_datum", "Datum", "secondary"), text("kunde", "Kunde", "secondary"),
                 text("lieferant", "Lieferant", "secondary"), text("stand", "Stand", "primary"),
                 betrag("vk_betrag", "VK-Betrag"), betrag("ek_betrag", "EK-Betrag"),
                 betrag("deckungsbeitrag", "DB"), betrag("fracht_soll_eur", "Fracht Soll", prioritaet="secondary"),
                 betrag("fracht_ist_eur", "Fracht Ist", prioritaet="secondary"),
                 betrag("deckungsbeitrag_nach_fracht", "DB nach Fracht"),
                 menge("rest_menge", "Rest-Menge", prioritaet="secondary"),
                 betrag("rest_wert", "Rest-Wert", prioritaet="secondary"), janein("negativ", "Marge negativ", "primary"),
                 text("beladestelle", "Beladestelle", "tertiary"), text("entladestelle", "Entladestelle", "tertiary"),
                 text("spedition", "Spedition", "tertiary")],
        actions=[_EXPORT], row_actions=row_actions if row_actions is not None else [festlegen], row_route=None,
        purpose=purpose or "Streckengeschaefte mit EK, VK, Deckungsbeitrag, Rest und Fracht Soll/Ist ueberwachen.",
        prompts=["Welche Strecken haben eine negative Marge?", "Zeige die Strecke zu Auftrag SO-1001."],
        no_workflow="Akte zur Belegkette; Stand und Betraege kommen aus den Belegen, die Akte aendert keinen Beleg.",
    )


def build_strecke_geschaefte() -> dict[str, Any]:
    return _streckengeschaefte("strecke/geschaefte", "Streckengeschäfte",
                               "Einkaufs- und Verkaufsseite je Strecke mit Deckungsbeitrag",
                               "/api/v1/strecke/geschaefte")


def build_strecke_dokumente_drucken() -> dict[str, Any]:
    """KS-20 (26.12.2026): Streckenbelege drucken - Kundenlieferschein und Ausgangsrechnung der Kette durch den
    Belegdruck, Frachtauftrag an die Spedition aus der Akte. War bis dahin ein Kachel-Cockpit ohne Druck."""
    return _streckengeschaefte(
        "strecke/dokumente-drucken", "Strecken-Dokumente drucken",
        "Lieferung, Rechnung und Frachtauftrag je Strecke", "/api/v1/strecke/geschaefte",
        row_actions=[_streckendruck("lieferung", "Lieferschein drucken"),
                     _streckendruck("rechnung", "Rechnung drucken"),
                     _streckendruck("frachtauftrag", "Frachtauftrag drucken")],
        purpose="Je Strecke Lieferschein, Rechnung und Frachtauftrag an die Spedition als PDF erzeugen.")


def build_strecke_vorlaeufig() -> dict[str, Any]:
    """Bis 26.12.2026 zeigte die Maske Touren (fachfremd); jetzt die noch nicht endgueltig abgerechneten Strecken."""
    return _streckengeschaefte("strecke/vorlaeufig", "Vorläufige Streckengeschäfte",
                               "Strecken, deren Einkaufs- oder Verkaufsseite noch nicht endgueltig berechnet ist",
                               "/api/v1/strecke/geschaefte?stand=offen")


def _pdf_download(endpoint: str) -> dict[str, Any]:
    return {"endpoint": endpoint, "contentField": "pdf", "filenameField": "dateiname", "mediaType": "application/pdf",
            "contentEncoding": "base64"}


_NAWARO = "/api/v1/agrar/nawaro"
_ERNTEJAHR = {"key": "erntejahr", "label": "Erntejahr", "type": "number"}


def _nawaro_uebersicht(screen_id: str, title: str, subtitle: str, *, actions: list[dict[str, Any]],
                       row_actions: list[dict[str, Any]], purpose: str) -> dict[str, Any]:
    return build_stamm_list_screen(
        screen_id=screen_id, domain="agrar", bundle="agrar", title=title, subtitle=subtitle,
        endpoint=f"{_NAWARO}/uebersicht",
        columns=[text("erzeuger_nr", "Erzeuger-Nr.", "primary"), text("erzeuger", "Erzeuger", "primary"),
                 jahr("erntejahr", "Erntejahr", "primary"), text("artikel", "Artikel", "secondary"),
                 text("artikel_name", "Bezeichnung", "tertiary"), zahl("lieferungen", "Lieferungen", "secondary"),
                 menge("menge_dt", "Menge dt", summe=True, prioritaet="primary"),
                 text("herkuenfte", "Herkunft NUTS-2", "secondary")],
        actions=actions, row_actions=row_actions, row_route=None, purpose=purpose,
        prompts=["Wie viel nachhaltigen Raps hat Erzeuger 10001 2026 geliefert?"],
        no_workflow="Auswertung der Ernteannahmen mit Kennzeichen nachhaltige Biomasse; schreibt nichts.",
    )


def build_strecke_nawaro_uebersicht() -> dict[str, Any]:
    """KS-22 (26.12.2026): Uebersicht je Erzeuger, Erntejahr und Artikel - war ein Kachel-Cockpit ohne Daten."""
    return _nawaro_uebersicht("strecke/nawaro-uebersicht", "NaWaRo", "Nachhaltige Biomasse je Erzeuger und Erntejahr",
                              actions=[_EXPORT], row_actions=[],
                              purpose="Nachhaltig angenommene NaWaRo-Mengen je Erzeuger, Erntejahr und Artikel sehen.")


def build_strecke_nawaro_uebersicht_drucken() -> dict[str, Any]:
    """KS-22 (26.12.2026): Uebersicht als PDF - las bis dahin die Frachttarife."""
    drucken = {"key": "drucken", "label": "Übersicht drucken", "kind": "primary", "dangerLevel": "safe",
               "zone": "header", "permission": "agrar.read", "localEffect": "download",
               "download": _pdf_download(f"{_NAWARO}/uebersicht/druck"), "inputFields": [_ERNTEJAHR]}
    return _nawaro_uebersicht("strecke/nawaro-uebersicht-drucken", "NaWaRo-Übersicht drucken",
                              "Mengen je Erzeuger und Erntejahr als PDF", actions=[drucken, _EXPORT], row_actions=[],
                              purpose="Die NaWaRo-Uebersicht eines Erntejahres als PDF drucken.")


def build_strecke_nawaro_ernteerklaerung_drucken() -> dict[str, Any]:
    """KS-22 (26.12.2026): Ernteerklaerung je Erzeuger und Erntejahr als PDF - war ein leeres Cockpit."""
    drucken = {"key": "drucken", "label": "Ernteerklärung drucken", "dangerLevel": "safe", "permission": "agrar.read",
               "localEffect": "download", "download": _pdf_download(f"{_NAWARO}/ernteerklaerung/{{entity_id}}/druck")}
    return _nawaro_uebersicht("strecke/nawaro-ernterklaerung-drucken", "NaWaRo-Ernteerklärung drucken",
                              "Vorlage zur Selbsterklaerung des Erzeugers mit seinen Lieferungen",
                              actions=[_EXPORT], row_actions=[drucken],
                              purpose="Je Erzeuger und Erntejahr die Ernteerklaerung zur nachhaltigen Biomasse drucken.")


def build_strecke_nawaro_lieferungen() -> dict[str, Any]:
    """KS-22 (26.12.2026): nachhaltige Ernteannahmen je Lieferung - las bis dahin die Touren."""
    return build_stamm_list_screen(
        screen_id="strecke/nawaro-lieferungen", domain="agrar", bundle="agrar", title="NaWaRo-Lieferungen",
        subtitle="Ernteannahmen mit Kennzeichen nachhaltige Biomasse", endpoint=f"{_NAWARO}/lieferungen",
        columns=[text("annahme_nr", "Annahme", "primary"), datum("datum", "Datum", "primary"),
                 jahr("erntejahr", "Erntejahr", "secondary"), text("erzeuger_nr", "Erzeuger-Nr.", "secondary"),
                 text("erzeuger", "Erzeuger", "primary"), text("artikel", "Artikel", "secondary"),
                 menge("menge_dt", "Menge dt", summe=True, prioritaet="primary"),
                 text("nuts2", "NUTS-2", "secondary"), text("herkunft_ort", "Herkunft", "tertiary"),
                 text("status", "Stand", "tertiary")],
        actions=[_EXPORT], row_actions=[], row_route=None,
        purpose="Nachhaltig angenommene NaWaRo-Lieferungen mit Herkunft und Nettogewicht finden.",
        prompts=["Welche nachhaltigen Rapslieferungen kamen 2026 aus DE94?"],
        no_workflow="Liste der Ernteannahmen; erfasst und abgerechnet wird in der Ernteannahme.",
    )


def build_nawaro_mitteilung_drucken() -> dict[str, Any]:
    """KS-22 (26.12.2026): gespeicherte Druckmitteilungen ausfuehren - je Erzeuger eine Erntemitteilung als PDF.
    Hatte bis dahin keine eigene Maskendefinition."""
    drucken = {"key": "drucken", "label": "Mitteilung drucken", "dangerLevel": "safe", "permission": "agrar.read",
               "localEffect": "download",
               "download": _pdf_download(f"{_NAWARO}/print-notifications/{{entity_id}}/druck")}
    return build_stamm_list_screen(
        screen_id="nawaro/mitteilung-drucken", domain="agrar", bundle="agrar", title="NaWaRo-Mitteilung drucken",
        subtitle="Druckauftraege: Erntejahr, Artikel, Debitorenbereich", endpoint=f"{_NAWARO}/print-notifications",
        columns=[text("document_name", "Dokument", "primary"), text("harvest_year", "Erntejahr", "primary"),
                 text("article_number", "Artikel", "secondary"), text("debtor_from", "Debitor von", "secondary"),
                 text("debtor_to", "Debitor bis", "secondary"), zahl("copies", "Kopien", "tertiary")],
        actions=[_EXPORT], row_actions=[drucken], row_route=None,
        purpose="Die Erntemitteilung je Erzeuger aus einem gespeicherten Druckauftrag erzeugen.",
        prompts=["Drucke die Raps-Mitteilung 2026 fuer die Debitoren 10000 bis 19999."],
        no_workflow="Druckauftraege werden in der NaWaRo-Erntemeldung gepflegt; hier nur gedruckt.",
    )


def build_produktion_mahlbuchung() -> dict[str, Any]:
    """PM-08 (25.12.2026): Mahlbuchung - eine Rohwarencharge vermahlen, mehrere Erzeugnisse mit Ausbeute buchen.

    Der Server bucht Rohware (Charge oder FIFO), Erzeugnisse mit eigener Fertigcharge und Verpackung in einer
    Transaktion, prueft die Massenbilanz und bewertet die Erzeugnisse zum Durchschnittswert der Einsaetze.
    """
    endpoint = "/api/v1/produktion/mahlbuchungen"
    posten = [{"key": "artikel", "label": "Artikel (Artikel-Nr.)", "type": "text", "required": True},
              {"key": "menge", "label": "Menge", "type": "number", "required": True}]
    buchen = {
        "key": "buchen", "label": "Mahlung buchen", "kind": "primary", "dangerLevel": "moderate", "zone": "header",
        "permission": "produktion.mahlbuchung.create", "commandEndpoint": endpoint, "method": "POST",
        "requiresConfirmation": True,
        "inputFields": [
            {"key": "lager", "label": "Lager (Code)", "type": "text", "required": True},
            {"key": "rohware_artikel", "label": "Verarbeiteter Artikel (Artikel-Nr.)", "type": "text",
             "required": True},
            {"key": "rohware_menge", "label": "Menge Rohware", "type": "number", "required": True},
            {"key": "einheit", "label": "Einheit", "type": "select", "required": True, "options": [
                {"value": "t", "label": "t"}, {"value": "dt", "label": "dt"}, {"value": "kg", "label": "kg"}]},
            {"key": "rohware_charge", "label": "Charge der Rohware", "type": "text",
             "helpText": "Leer: aelteste Chargen mit Bestand zuerst."},
            {"key": "erzeugnisse", "label": "Erzeugnisse (Mehl, Kleie, Nachmehl)", "type": "table", "required": True,
             "helpText": "Menge in der Einheit der Rohware; zusammen hoechstens die Rohware, der Rest ist Schwund.",
             "rowFields": posten, "tableEditing": {"allowAdd": True, "allowDelete": True, "maxRows": 20}},
            {"key": "verpackung", "label": "Verpackung", "type": "table",
             "rowFields": [*posten, {"key": "einheit", "label": "Einheit", "type": "text"}],
             "tableEditing": {"allowAdd": True, "allowDelete": True, "maxRows": 20}},
            {"key": "buchungsdatum", "label": "Buchungsdatum", "type": "date"},
            {"key": "bemerkung", "label": "Bemerkung", "type": "textarea"},
        ],
    }
    stornieren = {
        "key": "stornieren", "label": "Mahlung stornieren", "kind": "danger", "dangerLevel": "critical",
        "zone": "row", "permission": "produktion.mahlbuchung.create", "commandEndpoint": endpoint + "/{entity_id}/storno",
        "method": "POST", "requiresConfirmation": True, "forbiddenForAgents": True,
    }
    return build_stamm_list_screen(
        screen_id="produktion/mahlbuchung", domain="produktion", bundle="produktion", table_profile="inventory",
        title="Mahlbuchung", subtitle="Rohwarencharge vermahlen: Erzeugnisse mit Ausbeute, Verpackung, Schwund",
        endpoint=endpoint,
        columns=[text("nummer", "Mahlbuchung", "primary"), datum("buchungsdatum", "Datum"),
                 menge("rohware_menge", "Rohware", prioritaet="primary"), text("einheit", "Einheit", "secondary"),
                 zahl("erzeugnisse", "Erzeugnisse", "secondary"),
                 zahl("ausbeute_prozent", "Ausbeute %", "primary"),
                 menge("schwund_menge", "Schwund", prioritaet="secondary"), status()],
        actions=[buchen, _EXPORT], row_actions=[stornieren], row_route=None,
        purpose="Mahlungen buchen: verarbeitete Charge ab, Mehl, Kleie und Nachmehl mit Ausbeute zu, Verpackung ab.",
        prompts=["Wie hoch war die Ausbeute der letzten Mahlungen?", "Buche eine Mahlung von 10 t Weizen."],
        no_workflow="Ein Vorgang ist gebucht oder storniert; der Storno bucht alle Bewegungen zurueck.",
    )


def build_schaeden_meldungen() -> dict[str, Any]:
    return _liste(
        screen_id="schaeden/meldung", domain="qualitaet", bundle="schaeden", title="Schadensmeldungen",
        subtitle="Schaeden mit Meldefrist, Versicherung und Regulierung",
        endpoint="/api/v1/schaeden/meldungen",
        columns=[text("meldungsnummer", "Meldung", "primary"), text("art", "Art", "primary"),
                 datum("schadendatum", "Schadendatum"), text("ort", "Ort"), betrag("schadenhoehe", "Schadenhöhe"),
                 betrag("regulierungsbetrag", "Reguliert"), status(), datum("melden_bis", "Melden bis"),
                 janein("frist_ueberschritten", "Frist überschritten", "primary")],
        purpose="Schaeden mit ueberschrittener Meldefrist und offene Regulierungen finden.",
        prompts=["Welche Schaeden sind ueber der Meldefrist?", "Wie hoch ist die offene Schadenssumme?"],
        no_workflow="Meldeliste; Erfassung und Regulierung in der Schadensmaske.",
    )


def build_workflows_supervisor() -> dict[str, Any]:
    return _liste(
        screen_id="workflows/supervisor", domain="platform", bundle="workflows", title="Agentenlaeufe",
        subtitle="Laeufe der Assistenz-Agenten mit Faehigkeit, Status und Beginn",
        endpoint="/api/v1/agents/neuroassist/runs",
        columns=[text("capability_key", "Fähigkeit", "primary"), status(), datum("started_at", "Gestartet", "primary"),
                 text("run_id", "Lauf", "tertiary"), text("correlation_id", "Korrelation", "tertiary")],
        purpose="Pruefen, welche Agentenlaeufe haengen oder fehlgeschlagen sind.",
        prompts=["Welche Agentenlaeufe sind fehlgeschlagen?"],
        no_workflow="Beobachtungsliste; Agenten handeln nur ueber ihre Werkzeuge.",
    )


_LOHN_STATUS = [{"value": "enacted", "label": "verkündet"}, {"value": "transitional", "label": "Übergang"},
                {"value": "unverified", "label": "ungeprüft"}, {"value": "draft", "label": "Entwurf"}]


def build_personal_lohnparameter() -> dict[str, Any]:
    """Lohn- und SV-Parameter (Nutzerentscheidung 01.01.2027): neuer Wert = neue Zeile, gilt nach Freigabe."""
    return build_stamm_list_screen(
        screen_id="personal/lohnparameter", domain="hr", bundle="hr", title="Lohnparameter",
        subtitle="Rechengrößen, Tarif und Beitragssätze mit Gültigkeit, Herkunft und Freigabe",
        endpoint="/api/v1/personal/lohn/parameter", row_route=None,
        columns=[text("schluessel", "Parameter", "primary"), text("block", "Bereich"), zahl("wert", "Wert", "primary"),
                 text("einheit", "Einheit"), datum("gueltig_ab", "Gültig ab", "primary"),
                 datum("gueltig_bis", "Gültig bis"), datum("anwendbar_ab_periode", "Anwendbar ab"),
                 status("status", "Herkunft"), text("szenario", "Szenario"), status("stand", "Stand"),
                 text("quelle_fundstelle", "Fundstelle", "tertiary"), text("erfasst_von", "Erfasst von", "tertiary"),
                 text("freigegeben_von", "Freigegeben von", "tertiary")],
        actions=[_EXPORT, {
            "key": "erfassen", "label": "Wert erfassen", "kind": "primary", "zone": "header",
            "dangerLevel": "moderate", "permission": "admin:all", "command": "personal.lohnparameter.erfassen.v1",
            "commandEndpoint": "/api/v1/personal/lohn/parameter", "method": "POST", "requiresConfirmation": True,
            "forbiddenForAgents": True,
            "inputFields": [
                {"key": "schluessel", "label": "Parameter", "type": "text", "required": True,
                 "helpText": "Schlüssel wie in der Liste, z. B. grundfreibetrag_year"},
                {"key": "wert", "label": "Wert", "type": "number", "required": True},
                {"key": "gueltig_ab", "label": "Gültig ab", "type": "date", "required": True},
                {"key": "gueltig_bis", "label": "Gültig bis", "type": "date"},
                {"key": "anwendbar_ab_periode", "label": "Anwendbar ab (Monatserster)", "type": "date",
                 "helpText": "Leer: Monat des Gültigkeitsbeginns. Später = rückwirkend, braucht eine Grundlage."},
                {"key": "status", "label": "Herkunft", "type": "select", "required": True, "options": _LOHN_STATUS},
                {"key": "szenario", "label": "Szenario", "type": "select", "required": True,
                 "options": [{"value": "verbindlich", "label": "verbindlich"},
                             {"value": "entwurf", "label": "Entwurf (nie abrechenbar)"}]},
                {"key": "quelle_fundstelle", "label": "Fundstelle", "type": "text", "required": True,
                 "helpText": "z. B. BGBl., BMF-Schreiben, Verordnung mit Datum"},
                {"key": "quelle_url", "label": "Quelle (URL)", "type": "text"},
                {"key": "veroeffentlicht_am", "label": "Veröffentlicht am", "type": "date"},
                {"key": "rueckrechnung_grundlage", "label": "Grundlage der Rückrechnung", "type": "text",
                 "helpText": "Nur rückwirkend: z. B. § 41c Abs. 1 EStG, korrigierte Beitragsnachweise"},
                {"key": "ersetzt_id", "label": "Löst Zeile ab", "type": "text",
                 "helpText": "Kennung der bisherigen Zeile desselben Parameters"},
            ],
        }],
        row_actions=[{
            "key": "freigeben", "label": "Freigeben", "dangerLevel": "moderate", "permission": "admin:all",
            "command": "personal.lohnparameter.freigeben.v1",
            "commandEndpoint": "/api/v1/personal/lohn/parameter/{entity_id}/freigeben", "method": "POST",
            "requiresConfirmation": True, "forbiddenForAgents": True,
            "visibleWhen": {"field": "stand", "values": ["offen"]},
        }],
        purpose="Lohnparameter je Gueltigkeit pruefen, neue Werte mit Fundstelle erfassen und im Vier-Augen-Prinzip freigeben.",
        prompts=["Welche Lohnparameter warten auf Freigabe?", "Welche Werte 2027 sind noch ungeprueft?"],
        no_workflow="Stammliste; ein Wert gilt erst nach Freigabe durch eine zweite Person und wird nie geaendert.",
        fetch_limit=500,
    )


def build_personal_dienst_ankuendigungen() -> dict[str, Any]:
    """Geaenderte Lohnparameter, je Mandant zur Kenntnis zu nehmen, bevor der Monat an den Steuerberater geht."""
    return build_stamm_list_screen(
        screen_id="personal/dienst-ankuendigungen", domain="hr", bundle="hr", title="Dienstankündigungen",
        subtitle="Geänderte Lohnparameter mit Gültigkeit, Anwendung und Kenntnisnahme des Mandanten",
        endpoint="/api/v1/dienst-ankuendigungen", row_route=None,
        columns=[text("titel", "Änderung", "primary"), text("text", "Beschreibung", "primary"),
                 zahl("wert_alt", "Bisher"), zahl("wert_neu", "Neu", "primary"), text("einheit", "Einheit"),
                 datum("gueltig_ab", "Gültig ab", "primary"), datum("anwendbar_ab_periode", "Anwendbar ab"),
                 status("stand", "Stand"), text("rueckrechnung_grundlage", "Rückrechnung", "tertiary"),
                 text("quelle_fundstelle", "Fundstelle", "tertiary"),
                 datum("veroeffentlicht_am", "Angekündigt am", "tertiary"),
                 text("zur_kenntnis_von", "Zur Kenntnis genommen von", "tertiary"),
                 datum("zur_kenntnis_am", "Zur Kenntnis genommen am", "tertiary")],
        actions=[_EXPORT],
        row_actions=[{
            "key": "zur_kenntnis_nehmen", "label": "Zur Kenntnis nehmen", "dangerLevel": "safe",
            "permission": "hr:write", "command": "personal.dienst_ankuendigung.kenntnisnahme.v1",
            "commandEndpoint": "/api/v1/dienst-ankuendigungen/{entity_id}/kenntnisnahme", "method": "POST",
            "requiresConfirmation": True, "forbiddenForAgents": True,
            "visibleWhen": {"field": "stand", "values": ["offen"]},
        }],
        purpose="Parameteraenderungen der Plattform pruefen und fuer den Mandanten zur Kenntnis nehmen; "
                "die Uebergabe an den Steuerberater sperrt bis dahin.",
        prompts=["Welche Parameteraenderungen sind noch nicht zur Kenntnis genommen?",
                 "Welche Aenderungen wirken rueckwirkend?"],
        no_workflow="Nachweisliste; eine Kenntnisnahme wird nie geaendert.",
        fetch_limit=500,
    )


def build_personal_dienst_ankuendigung_empfaenger() -> dict[str, Any]:
    """Wer beim Mandanten Dienstankuendigungen per Mail erhaelt: Lohnzustaendige und Steuerberater."""
    return build_stamm_list_screen(
        screen_id="personal/dienst-ankuendigung-empfaenger", domain="hr", bundle="hr",
        title="Empfänger Dienstankündigungen",
        subtitle="Lohnzuständige und Steuerberater, die geänderte Lohnparameter als Sammelmail erhalten",
        endpoint="/api/v1/dienst-ankuendigungen/empfaenger", row_route=None,
        columns=[text("email", "E-Mail", "primary"), text("name", "Name", "primary"),
                 status("funktion", "Funktion"), status("stand", "Stand"),
                 text("angelegt_von", "Eingetragen von", "tertiary"), datum("angelegt_am", "Eingetragen am", "tertiary"),
                 text("beendet_von", "Beendet von", "tertiary"), datum("beendet_am", "Beendet am", "tertiary")],
        actions=[_EXPORT, {
            "key": "eintragen", "label": "Empfänger eintragen", "kind": "primary", "zone": "header",
            "dangerLevel": "safe", "permission": "hr:write", "command": "personal.dienst_ankuendigung.empfaenger.v1",
            "commandEndpoint": "/api/v1/dienst-ankuendigungen/empfaenger", "method": "POST",
            "requiresConfirmation": True, "forbiddenForAgents": True,
            "inputFields": [
                {"key": "email", "label": "E-Mail", "type": "text", "required": True},
                {"key": "name", "label": "Name", "type": "text"},
                {"key": "funktion", "label": "Funktion", "type": "select", "required": True,
                 "options": [{"value": "lohn", "label": "Lohnbuchhaltung"},
                             {"value": "steuerberater", "label": "Steuerberater"}]},
            ],
        }],
        row_actions=[{
            "key": "beenden", "label": "Beenden", "dangerLevel": "moderate", "permission": "hr:write",
            "command": "personal.dienst_ankuendigung.empfaenger_beenden.v1",
            "commandEndpoint": "/api/v1/dienst-ankuendigungen/empfaenger/{entity_id}/beenden", "method": "POST",
            "requiresConfirmation": True, "forbiddenForAgents": True,
            "visibleWhen": {"field": "stand", "values": ["aktiv"]},
        }],
        purpose="Festlegen, wer geaenderte Lohnparameter per Mail erhaelt; ein beendeter Empfaenger bleibt mit "
                "seinen Versandnachweisen erhalten.",
        prompts=["Wer erhaelt die Dienstankuendigungen?", "Ist der Steuerberater eingetragen?"],
        no_workflow="Stammliste; Empfaenger werden beendet, nie geloescht.",
        fetch_limit=500,
    )


def build_personal_dienst_ankuendigung_versand() -> dict[str, Any]:
    """Nachweis jeder Zustellung und jedes Fehlschlags einer Dienstankuendigung je Empfaenger."""
    return build_stamm_list_screen(
        screen_id="personal/dienst-ankuendigung-versand", domain="hr", bundle="hr",
        title="Versand Dienstankündigungen",
        subtitle="Zustellversuche je Empfänger: versendet mit Nachrichtenkennung oder fehlgeschlagen mit Grund",
        endpoint="/api/v1/dienst-ankuendigungen/versand", row_route=None,
        columns=[datum("versucht_am", "Versucht am", "primary"), status("status", "Ergebnis"),
                 text("email", "Empfänger", "primary"), status("funktion", "Funktion"), text("titel", "Änderung"),
                 text("fehler", "Grund", "tertiary"), text("message_id", "Nachrichtenkennung", "tertiary")],
        actions=[_EXPORT],
        row_actions=[],
        purpose="Pruefen, ob Lohnzustaendige und Steuerberater die Parameteraenderungen erhalten haben.",
        prompts=["Welche Dienstankuendigungen konnten nicht zugestellt werden?"],
        no_workflow="Nachweisliste; Versuche werden nie geaendert.",
        fetch_limit=500,
    )


CLUSTER_EIGENE_WEGE_SCREEN_BUILDERS: dict[str, Any] = {
    "personal/lohnparameter": build_personal_lohnparameter,
    "personal/dienst-ankuendigungen": build_personal_dienst_ankuendigungen,
    "personal/dienst-ankuendigung-empfaenger": build_personal_dienst_ankuendigung_empfaenger,
    "personal/dienst-ankuendigung-versand": build_personal_dienst_ankuendigung_versand,
    "etiketten/drucken": build_etiketten_druckauftraege,
    "genossenschaft/mitglieder": build_genossenschaft_mitglieder,
    "kontrakte/kontraktklassen": build_kontrakte_kontraktklassen,
    "logistik/frachtbriefe": build_logistik_frachtbriefe,
    "logistik/spediteur-rechnungen": build_logistik_spediteur_rechnungen,
    "strecke/geschaefte": build_strecke_geschaefte,
    "strecke/vorlaeufig": build_strecke_vorlaeufig,
    "strecke/dokumente-drucken": build_strecke_dokumente_drucken,
    "strecke/nawaro-uebersicht": build_strecke_nawaro_uebersicht,
    "strecke/nawaro-uebersicht-drucken": build_strecke_nawaro_uebersicht_drucken,
    "strecke/nawaro-ernterklaerung-drucken": build_strecke_nawaro_ernteerklaerung_drucken,
    "strecke/nawaro-lieferungen": build_strecke_nawaro_lieferungen,
    "nawaro/mitteilung-drucken": build_nawaro_mitteilung_drucken,
    "logistik/frachttabellen-zuordnungen": build_logistik_frachttabellen_zuordnungen,
    "logistik/frachttarife": build_logistik_frachttarife,
    "produktion/mahlbuchung": build_produktion_mahlbuchung,
    "schaeden/meldung": build_schaeden_meldungen,
    "workflows/supervisor": build_workflows_supervisor,
}
