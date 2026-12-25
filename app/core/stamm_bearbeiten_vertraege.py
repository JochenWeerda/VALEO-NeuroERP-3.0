"""Bearbeiten-Vertraege der Stamm-ObjectPages (02.12.2026, Ratsche ``aktionen_nicht_deklariert``).

``build_stamm_object_page`` legte bis hierhin auf jeder Objektseite eine Aktion "Bearbeiten" an. Ohne
Kommando-Endpunkt fuehrt der Detail-Renderer sie ins Leere: kein Bearbeitungsmodus, kein Schreibweg. Diese
Tabelle entscheidet je Maske, was der Knopf ehrlich tun kann:

``BEARBEITEN_WEGE``
    Der Entity-Endpunkt der Maske ist die fachlich richtige Ressource und hat einen Aenderungsweg, der die
    genannten Felder annimmt. Geprueft gegen die OpenAPI (Feld steht im Request-Schema, kein Pflichtfeld fehlt)
    und gegen den Handler: Teilaktualisierung (``exclude_unset`` bzw. nur gesetzte Werte) oder - bei einem PUT,
    der den ganzen Datensatz ersetzt - die Maske liefert alle Felder des Schemas.
``NUR_LESEN``
    Kein ehrlicher Aenderungsweg aus dieser Maske. Der Knopf entfaellt; der Grund steht hier, damit die
    Luecke sichtbar bleibt, statt hinter einem toten Knopf zu verschwinden.

Neue Objektseiten deklarieren ihre Bearbeiten-Aktion im Builder selbst (``edit_action_overrides``); diese
Tabelle ist die Bestandsentscheidung und waechst nicht.
"""
from __future__ import annotations

from typing import Any

#: Grund, wenn die Maske Platzhalterfelder (``bezeichnung``/``status`` bzw. ``id``/``name``/``status``) an einer
#: Ressource zeigt, die diese Felder nicht hat oder fachfremd ist (z. B. Systemeinstellungen auf ``/articles``).
PLATZHALTER = ("Die Maske zeigt Platzhalterfelder, die die angebundene Ressource so nicht fuehrt; "
               "Bearbeiten erst mit echtem Feldvertrag.")
KEIN_AENDERUNGSWEG = "Die angebundene Ressource hat keinen Aenderungsweg (nur Lesen)."
AUS_BUCHUNGEN = "Menge und Status entstehen aus Buchungen bzw. der Waage und werden hier nicht von Hand geaendert."
VOLLERSATZ = ("Der Aenderungsweg ersetzt den ganzen Datensatz und verlangt Felder, die diese Maske nicht fuehrt; "
              "Bearbeiten erst mit vollstaendigem Feldvertrag.")
FREMDER_DIENST = ("Die Felder der Maske passen nicht zum Aenderungsweg der Ressource; "
                  "Bearbeiten erst mit abgestimmtem Feldvertrag.")

#: Maske -> (Methode, Endpunkt, editierbare Felder). Felder werden aus den Tabs der Maske uebernommen.
BEARBEITEN_WEGE: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "agrar/duenger": ("PATCH", "/api/v1/agrar/duenger/{entity_id}",
                      ("name", "typ", "n_gehalt", "p_gehalt", "k_gehalt")),
    "agrar/saatgut": ("PATCH", "/api/v1/agrar/saatgut/{entity_id}",
                      ("name", "sorte", "art", "zulassungsnummer", "tkm")),
    "crm/betriebsprofil": ("PUT", "/api/v1/crm/betriebsprofile/{entity_id}",
                           ("name", "vvvo_nr", "betriebsform", "flaeche_ha", "tierbestand", "contact_id", "notes")),
    "artikel/zoll-intrastat": ("PUT", "/api/v1/intrastat/meldungen/{entity_id}",
                               ("cn8_warennummer", "ursprungsland", "bestimmungsland", "statistischer_wert_eur",
                                "nettomasse_kg", "menge", "mengeneinheit", "geschaeftsvorgang_code")),
    "fibu/anlage": ("PATCH", "/api/v1/finance/asset-accounting/assets/{entity_id}", ("description",)),
    "finance/bank-account": ("PUT", "/api/v1/finance/bank-accounts/{entity_id}", ("iban", "bank_name", "currency")),
    "futtermittel/einzelfuttermittel/stamm/new": (
        "PUT", "/api/v1/futter/einzelfuttermittel/{entity_id}",
        ("artikel_nummer", "name", "art", "herkunft", "lieferant", "protein", "energie", "faser", "fett", "asche",
         "trockensubstanz", "verfuegbar_t", "min_bestand_t", "preis_pro_t", "gvo_status", "qs_milch", "gmp_plus",
         "bio_zertifiziert", "einheit")),
    "futtermittel/mischfuttermittel/stamm/new": (
        "PUT", "/api/v1/futter/mischfuttermittel/{entity_id}",
        ("produkt_code", "name", "tierart", "leistungsstufe", "protein", "energie", "beschreibung")),
    "transporte/fahrer-detail": ("PATCH", "/api/v1/transporte/fahrer/{entity_id}",
                                 ("name", "vorname", "telefon", "email", "fuehrerschein",
                                  "fuehrerschein_gueltig_bis", "status")),
    "lager/article-stock": ("PUT", "/api/v1/articles/{entity_id}", ("name",)),
    # PUT ersetzt den Datensatz (Position bestimmt die Rolle): alle fuenf Felder, vorbelegt aus der Antwort.
    "personal/mitarbeiter": ("PUT", "/api/v1/personal/mitarbeiter/{entity_id}",
                             ("name", "email", "abteilung", "position", "status")),
    "personal/mitarbeiter/neu": ("PUT", "/api/v1/personal/mitarbeiter/{entity_id}",
                                 ("name", "email", "abteilung", "position", "status")),
    "service/anfrage": ("PUT", "/api/v1/service/anfragen/{entity_id}", ("status", "prioritaet", "kunde")),
}

#: Felder, die eine Maske nicht als Tab-Feld zeigt, der Aenderungsweg aber braucht.
ZUSATZFELDER: dict[str, dict[str, Any]] = {
    "position": {"key": "position", "label": "Position", "type": "text"},
}

NUR_LESEN: dict[str, str] = {
    **{sid: PLATZHALTER for sid in (
        "admin/backup-restore", "admin/berechtigungen-matrix", "admin/system-einstellungen",
        "agrar/ernte-annahme-abrechnung", "agrar/maschinen/formular", "agrar/partie-historie",
        "agrar/pflanzenschutz-rechner", "agrar/saatgut/abrechnung", "agrar/saatgut/formular",
        "agrar/saatgut/royalties", "agrar/schlaege/bodenprobe", "agrar/schlaege/duengung", "agrar/schlaege/ernte",
        "agrar/schlaege/formular", "agrar/schlaege/pflanzenschutz", "agrar/schlaege/saat", "agrar/sorten-vermehrung",
        "aktien/dividenden", "aktien/hauptversammlung", "aktien/mitglieder", "aktien/stimmrechte",
        "aktien/zeichnungen", "annahme/erfassung", "annahme/muster", "annahme/rohwaren-annahme",
        "annahme/voranmeldung", "annahme/waage-1", "annahme/waage-2", "annahme/wartezeit", "artikel/stuecklisten",
        "artikel/umrechnungen", "personal/schulung-neu", "service/anfrage-detail",
        "service/anfrage/neu", "stammdaten/artikel-stoffstrom", "stammdaten/artikelbestandteile",
        "stammdaten/betriebsstaetten", "stammdaten/hausbanken",
        "stammdaten/mengeneinheiten", "verkauf/auftraege/neu", "verkauf/kunde-neu", "verkauf/kunden-stamm",
        "verkauf/kunden-stamm-enhanced",
    )},
    **{sid: KEIN_AENDERUNGSWEG for sid in (
        "admin/tankstelle-evb", "admin/workflow-editor", "admin/zeitachsen-editor",
        "agrar/lieferschein-erstellen",
        "agrar/wiegeschein-detail", "analysis/what-if-simulator", "annahme/labor", "annahme/silo-zuweisung",
        "annahme/trocknung", "annahme/wiegeschein", "auswertungen/abfrage-generator",
        "auswertungen/agrarmarkt-bericht", "auswertungen/deckungsbeitraege", "auswertungen/erntebilanz",
        "auswertungen/kundenumsatz", "auswertungen/lagerumschlag", "auswertungen/lieferantenbewertung",
        "auswertungen/rohertrag", "fibu/abschluss-checklist", "fibu/abschluss-checklist-detail",
        "fibu/geschaeftsjahre", "fibu/op-skonto-auszifferung", "fibu/stammdaten", "fibu/zahlungsmeldungen",
        "finance/bank-stamm", "lager/massebilanz", "lager/permanente-inventur", "preise/individualpreise",
        "preise/rabattgruppen", "preise/zu-abschlaggruppen", "produktion/rezepturgruppe",
        "produktion/rezepturgruppen", "qualitaet/labor-detail", "rezepte/rezept", "silo/silo",
        "stammdaten/individuelle-artikelnummern", "verkauf/dauerauftraege",
    )},
    "lager/charge": AUS_BUCHUNGEN,
    "waage/wiegeschein": AUS_BUCHUNGEN,
    "crm/vertreter": VOLLERSATZ,
    "futter/einzel": VOLLERSATZ,
    "futter/misch": VOLLERSATZ,
    "agrar/kontrakt-detail": FREMDER_DIENST,
    # Amtlicher BVL-Stamm (A4b): aendert sich nur durch den Import eines Datenstands.
    "agrar/psm": "Amtlicher Referenzbestand des BVL; aendert sich nur durch den Import eines Datenstands.",
    "crm/lieferant": FREMDER_DIENST,
    "verkauf/kunde": FREMDER_DIENST,
    # futtermittel/einzelfuttermittel deklariert seinen Weg im Builder (gefuehrte Revision mit Begruendung).
}


def _tab_felder(tabs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    felder: dict[str, dict[str, Any]] = {}

    def lauf(knoten: Any) -> None:
        if isinstance(knoten, dict):
            for feld in knoten.get("fields") or []:
                if isinstance(feld, dict) and feld.get("key"):
                    felder.setdefault(feld["key"], feld)
            for wert in knoten.values():
                if isinstance(wert, (list, dict)):
                    lauf(wert)
        elif isinstance(knoten, list):
            for wert in knoten:
                lauf(wert)

    lauf(tabs)
    return felder


def bearbeiten_vertrag(screen_id: str, tabs: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str | None]:
    """(Overrides fuer die Bearbeiten-Aktion, Grund fuer "nur lesen") - hoechstens eines von beiden."""
    if screen_id in NUR_LESEN:
        return None, NUR_LESEN[screen_id]
    weg = BEARBEITEN_WEGE.get(screen_id)
    if weg is None:
        return None, None
    methode, endpunkt, schluessel = weg
    vorhanden = _tab_felder(tabs)
    input_fields = []
    for key in schluessel:
        feld = vorhanden.get(key) or ZUSATZFELDER.get(key)
        if feld is None:
            raise ValueError(f"{screen_id}: Bearbeiten-Feld {key!r} fehlt in Maske und Zusatzfeldern")
        input_fields.append({k: v for k, v in feld.items() if k != "readOnly"})
    return {
        "commandEndpoint": endpunkt,
        "method": methode,
        "forbiddenForAgents": True,
        "responseAdapter": "resource.v1",
        "inputPrefill": "entity",
        "inputFields": input_fields,
    }, None
