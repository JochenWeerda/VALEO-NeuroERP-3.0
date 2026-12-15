"""Belegvertrag: die eine Form, in der eine Belegmaske einen Beleg liest (BELEG-010).

Die Belegmaske kennt keinen Speicher. Jede belegfuehrende Domaene liefert ihre Belege in dieser Form; die
Variante je Belegart sagt, was die Form fuer diese Belegart enthaelt. Hier steht keine Fachlogik: keine
Steuerberechnung, keine Buchung, kein Statuswechsel.

Drei Dinge gehoeren zum Vertrag:

* die Form (``Beleg`` mit Kopf, Partner, Positionen, Summen, Buchungsstand, Kette, Dokumenten, Historie, Aktionen),
* die Varianten (``BELEGARTEN``): Bezeichnung, Partnerrolle, Steuerrichtung, mit oder ohne Preise, Folgebelege,
* die Abbildung der bisherigen Feldnamen der Beleg-ScreenDefinitions auf den Vertrag (``ABBILDUNG``).

Preise: Eine Variante ohne Preise (Lieferschein, Wareneingang) traegt weder Preisfelder noch Summen. Dasselbe
gilt fuer jeden Beleg, dessen Leser kein Preisrecht hat (``preise_sichtbar`` falsch) — der Server liefert die
Felder dann nicht aus, statt sie nur auszublenden (``ohne_preise``).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

VERTRAGSVERSION = "1.0"

STATUS: tuple[str, ...] = ("draft", "open", "confirmed", "released", "completed", "posted", "reversed", "cancelled")

# Felder einer Position, die nur mit Preisrecht und nur in Varianten mit Preisen ausgeliefert werden.
PREISFELDER: tuple[str, ...] = (
    "einzelpreis", "rabatt_prozent", "steuerschluessel", "steuersatz", "netto", "steuer", "brutto", "aufwandskonto",
)

# Fachliche Sonderteile: Bausteine, die eine Variante einhaengt. Sie gehoeren nicht zum Grundgeruest.
BAUSTEINE: dict[str, str] = {
    "lieferung": "Liefer- und Ladetermine, Versandart, Incoterms, Lieferadresse, Selbstabholung, Fahrzeug",
    "warenbewegung": "Abgangs- und Bestimmungsland der Ware (Steuerfindung)",
    "einfuhr": "Zollanmeldung (MRN) und Einfuhrumsatzsteuer",
    "dreiecksgeschaeft": "Innergemeinschaftliches Dreiecksgeschaeft (§ 25b UStG): Rolle, USt-IdNrn., Transport, Gegenbeleg",
    "zahlung": "Zahlungsbedingung, Faelligkeit, Skonto, Fremdwaehrung",
    "abrechnung": "Anzahlungs- oder Schlussrechnung mit den verrechneten Anzahlungsrechnungen",
    "lieferabschluss": "Schlussabrechnung zur Lieferung: Restmenge (Feuchte, Besatz, Gewicht) wird abgeschlossen",
    "texte": "Betreff, Kopf- und Fusstext, Notizen",
    "kontakt": "Ansprechpartner beim Partner",
    "organisation": "Niederlassung, Kostenstelle, Kommission, Vertreter, Bediener",
    "referenzen": "Eigene und fremde Referenzangaben",
    "kontierung": "Kreditoren- bzw. Debitorenkonto des Partners",
    "gebinde": "Gebindemenge und -einheit, Preiseinheit, Gewicht",
    "lager": "Lager, Halle, Fach",
    "kontrakt": "Bezug auf einen Kontrakt",
    "bestellfall": "Bestellfall mit Bedarfs-, Mindest- und Hoechstmengen",
    "einkauf": "Artikelnummer des Lieferanten",
}


# Felder der Kopfbausteine (BELEG-052: was die alten Belegseiten pflegten, muss die Belegmaske tragen). Schluessel in
# der flachen Maskenform: ``<baustein>__<feld>``. Ein Baustein ohne Eintrag hier ist (noch) kein Kopfbaustein.
BAUSTEIN_FELDER: dict[str, tuple[tuple[str, str, str], ...]] = {
    "texte": (("betreff", "Betreff", "text"), ("kopftext", "Kopftext", "textarea"),
              ("fusstext", "Fusstext", "textarea"), ("notiz", "Interne Notiz", "textarea")),
    "kontakt": (("ansprechpartner", "Ansprechpartner", "text"), ("telefon", "Telefon", "text"),
                ("email", "E-Mail", "text")),
    # Abladestelle = Anschrift des Geschaeftspartners (Auswahl); den Adresstext schreibt der Server beim Speichern
    # (app/services/beleg_abladestellen.py). Freitext bleibt fuer Abweichungen, z. B. Direktlieferung.
    # Versandart und Incoterm sind feste Listen (BAUSTEIN_AUSWAHL), keine Freitexte.
    "lieferung": (("liefertermin", "Liefertermin", "date"), ("versandart", "Versandart", "select"),
                  ("abladestelle", "Abladestelle", "lookup"), ("lieferadresse", "Lieferadresse", "textarea"),
                  ("incoterm", "Incoterm", "select"), ("selbstabholung", "Selbstabholung", "boolean")),
    # Warenbewegung fuer die Steuerfindung (leer = Inland); die Anschrift allein entscheidet nie (Vorgabe 03.12.2026).
    "warenbewegung": (("abgangsland", "Abgangsland", "select"), ("bestimmungsland", "Bestimmungsland", "select")),
    # Dreiecksgeschaeft (§ 25b UStG, Vorgabe 06.12.2026): Rolle, tatsaechlich verwendete USt-IdNrn., Transport und
    # Gegenbeleg; Ja/Nein als Auswahl, damit "nicht beantwortet" nie als "erfuellt" gilt (app/finance/steuerfindung/dreieck.py).
    "dreiecksgeschaeft": (("rolle", "Rolle im Dreiecksgeschaeft", "select"),
                          ("ust_id_erster_lieferer", "USt-IdNr. erster Lieferer", "text"),
                          ("ust_id_erster_abnehmer", "USt-IdNr. erster Abnehmer (verwendet)", "text"),
                          ("ust_id_letzter_abnehmer", "USt-IdNr. letzter Abnehmer", "text"),
                          ("transport_durch", "Befoerderung/Versendung durch", "select"),
                          ("unmittelbarer_warenfluss", "Unmittelbarer Warenfluss zum letzten Abnehmer", "select"),
                          ("ansaessig_im_bestimmungsland", "Erster Abnehmer im Bestimmungsland ansaessig", "select"),
                          ("gegenbeleg", "Verknuepfter Einkauf/Verkauf (Belegnummer)", "text")),
    # Einfuhr aus dem Drittland: Einfuhrumsatzsteuer kommt ueber den Zoll, getrennt von Erwerbsteuer und Rechnung
    # (Vorgabe 03.12.2026 Abschnitt 7; UStVA Kz 62 fuer die abziehbare EUSt).
    "einfuhr": (("zoll_mrn", "Zollanmeldung (MRN)", "text"), ("zollanmeldung_am", "Zollanmeldung am", "date"),
                ("eust_betrag", "Einfuhrumsatzsteuer (EUR)", "number"), ("eust_abziehbar", "EUSt abziehbar", "boolean")),
    # Zahlungsbedingung aus dem Stamm; Skonto, Faelligkeit und Zahlungstext fuellt der Server daraus
    # (app/services/beleg_kopfauswahl.py) - der Zahlungstext ist nie Eingabe.
    "zahlung": (("zahlungsbedingung", "Zahlungsbedingung", "lookup"), ("faellig_am", "Faellig am", "date"),
                ("skonto_prozent", "Skonto %", "number"), ("skonto_tage", "Skonto-Tage", "number"),
                ("zahlungstext", "Zahlungstext", "textarea")),
    "referenzen": (("eigene_referenz", "Eigene Referenz", "text"), ("fremde_referenz", "Fremde Referenz", "text")),
    # Anzahlung und Schlussrechnung (§ 13 Abs. 1 Nr. 1 a Satz 4, § 14 Abs. 5 UStG): steuerfreie EU-Lieferungen und
    # Dreiecksgeschaefte erscheinen erst mit der Ausfuehrung in Kz 41/42 und ZM (app/finance/steuerfindung/anzahlung.py).
    "abrechnung": (("rechnungsart", "Rechnungsart", "select"),
                   ("anzahlungsrechnungen", "Verrechnete Anzahlungsrechnungen", "text")),
    # Z2c (08.12.2026): Eingangsrechnung/Gutschrift schliesst die Lieferung ab - nicht berechnete Restmenge ist Abzug.
    "lieferabschluss": (("schlussabrechnung", "Schlussabrechnung zur Lieferung", "select"),
                        ("abzugsgrund", "Grund des Mengenabzugs", "text")),
    # Ziellager des Wareneingangs (Kennung oder Lagercode): die Freigabe bucht den Zugang dorthin.
    "lager": (("lager", "Lager", "lookup"),),
    # Wer bearbeitet, traegt das System aus der Anmeldung ein (Bediener) - kein Eingabefeld fuer den eigenen Namen.
    # Niederlassung, Kostenstelle und Vertreter sind Auswahl aus dem Stamm (beleg_kopfauswahl); den Vertreter schlaegt
    # der Stamm des Partners vor (Vorgabe 14.12.2026, Belegeinstieg wie L3).
    "organisation": (("niederlassung", "Niederlassung", "lookup"), ("kostenstelle", "Kostenstelle", "lookup"),
                     ("kommission", "Kommission", "text"), ("vertreter", "Vertreter", "lookup"),
                     ("bediener", "Bediener", "text")),
    # Direktlieferung = Bestellfall plus Kundenanschrift im Baustein Lieferung; Innovation = Probebestellung eines
    # neuen Artikels, die Nachschau (GET /einkauf/innovationen) bewertet den Abverkauf ab der ersten Lieferung.
    "bestellfall": (("bestellfall", "Bestellfall", "select"), ("hinweis", "Hinweis zum Bestellfall", "text")),
}

#: Laender der Warenbewegung (ISO 3166): Inland, EU, haeufige Drittlaender.
LAENDER: tuple[tuple[str, str], ...] = (
    ("DE", "Deutschland"), ("AT", "Oesterreich"), ("BE", "Belgien"), ("BG", "Bulgarien"), ("CY", "Zypern"),
    ("CZ", "Tschechien"), ("DK", "Daenemark"), ("EE", "Estland"), ("ES", "Spanien"), ("FI", "Finnland"),
    ("FR", "Frankreich"), ("GR", "Griechenland"), ("HR", "Kroatien"), ("HU", "Ungarn"), ("IE", "Irland"),
    ("IT", "Italien"), ("LT", "Litauen"), ("LU", "Luxemburg"), ("LV", "Lettland"), ("MT", "Malta"),
    ("NL", "Niederlande"), ("PL", "Polen"), ("PT", "Portugal"), ("RO", "Rumaenien"), ("SE", "Schweden"),
    ("SI", "Slowenien"), ("SK", "Slowakei"), ("CH", "Schweiz"), ("GB", "Vereinigtes Koenigreich"),
    ("NO", "Norwegen"), ("UA", "Ukraine"), ("RS", "Serbien"), ("TR", "Tuerkei"), ("US", "Vereinigte Staaten"),
    ("CN", "China"),
)

# Auswahlwerte der Bausteinfelder vom Typ select: (Wert, Anzeige).
BAUSTEIN_AUSWAHL: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {
    ("bestellfall", "bestellfall"): (("bestand_abgleich", "Lagerbestand auffuellen"),
                                     ("direktlieferung", "Direktlieferung an den Kunden"),
                                     ("innovation", "Probebestellung neuer Artikel")),
    ("lieferung", "versandart"): (("eigener_lkw", "Eigener LKW"), ("spedition", "Spedition"),
                                  ("paketdienst", "Paketdienst"), ("abholung", "Abholung durch den Kunden"),
                                  ("direkt", "Direktlieferung durch den Lieferanten")),
    ("dreiecksgeschaeft", "rolle"): (("erster_abnehmer", "Erster Abnehmer (mittlerer Unternehmer)"),
                                     ("letzter_abnehmer", "Letzter Abnehmer"), ("erster_lieferer", "Erster Lieferer")),
    ("dreiecksgeschaeft", "transport_durch"): (
        ("erster_lieferer", "Erster Lieferer"),
        ("erster_abnehmer_als_abnehmer", "Erster Abnehmer als Abnehmer"),
        ("erster_abnehmer_als_lieferer", "Erster Abnehmer als Lieferer"),
        ("letzter_abnehmer", "Letzter Abnehmer (Abholung)")),
    ("abrechnung", "rechnungsart"): (("anzahlungsrechnung", "Anzahlungsrechnung"),
                                     ("schlussrechnung", "Schlussrechnung")),
    ("lieferabschluss", "schlussabrechnung"): (("ja", "Ja - Restmenge abschliessen"), ("nein", "Nein")),
    ("dreiecksgeschaeft", "unmittelbarer_warenfluss"): (("ja", "Ja"), ("nein", "Nein")),
    ("dreiecksgeschaeft", "ansaessig_im_bestimmungsland"): (("ja", "Ja"), ("nein", "Nein")),
    ("warenbewegung", "abgangsland"): LAENDER,
    ("warenbewegung", "bestimmungsland"): LAENDER,
    # Incoterms 2020 (ICC).
    ("lieferung", "incoterm"): tuple((k, f"{k} - {t}") for k, t in (
        ("EXW", "Ab Werk"), ("FCA", "Frei Frachtfuehrer"), ("CPT", "Frachtfrei"), ("CIP", "Frachtfrei versichert"),
        ("DAP", "Geliefert benannter Ort"), ("DPU", "Geliefert benannter Ort entladen"),
        ("DDP", "Geliefert verzollt"), ("FAS", "Frei Laengsseite Schiff"), ("FOB", "Frei an Bord"),
        ("CFR", "Kosten und Fracht"), ("CIF", "Kosten, Versicherung und Fracht"))),
}

#: Systembaustein ``umrechnung`` (fremde Waehrung, bei der Freigabe geschrieben: app/services/beleg_umrechnung.py);
#: nie Eingabe, in der Maske nur lesbar.
UMRECHNUNG_FELDER: tuple[tuple[str, str, str], ...] = (
    ("angabe", "Umrechnungskurs", "text"), ("netto_eur", "Netto in EUR", "currency"),
    ("steuer_eur", "Steuer in EUR", "currency"), ("brutto_eur", "Brutto in EUR", "currency"))

#: Belegwaehrungen (ISO 4217): Auswahl in der Maske, beim Speichern geprueft (docflow_schemas).
WAEHRUNGEN: tuple[tuple[str, str], ...] = (
    ("EUR", "Euro"), ("USD", "US-Dollar"), ("GBP", "Britisches Pfund"), ("CHF", "Schweizer Franken"),
    ("DKK", "Daenische Krone"), ("PLN", "Polnischer Zloty"), ("CZK", "Tschechische Krone"),
    ("SEK", "Schwedische Krone"), ("NOK", "Norwegische Krone"), ("HUF", "Forint"),
)


def pruefe_waehrung(wert: str | None) -> str | None:
    """Gross geschrieben und aus WAEHRUNGEN - sonst ValueError (Pruefgrund statt stiller Uebernahme)."""
    if wert is None:
        return None
    code = wert.strip().upper()
    if code not in {c for c, _n in WAEHRUNGEN}:
        raise ValueError(f"Waehrung {wert} ist nicht zugelassen ({', '.join(c for c, _n in WAEHRUNGEN)}).")
    return code


#: Felder, die das System fuellt - in der Maske nur lesbar.
BAUSTEIN_SYSTEMFELDER: frozenset[tuple[str, str]] = frozenset({("zahlung", "zahlungstext"),
                                                                ("organisation", "bediener")})

# Kopfbausteine je Belegart (Reihenfolge = Reihenfolge in der Maske).
KOPFBAUSTEINE: dict[str, tuple[str, ...]] = {
    "sales_offer": ("organisation", "texte", "kontakt", "lieferung", "warenbewegung", "zahlung", "referenzen"),
    "sales_order": ("organisation", "texte", "kontakt", "lieferung", "warenbewegung", "dreiecksgeschaeft", "zahlung", "referenzen"),
    "sales_delivery": ("organisation", "texte", "kontakt", "lieferung", "warenbewegung", "referenzen"),
    "sales_invoice": ("organisation", "texte", "warenbewegung", "dreiecksgeschaeft", "abrechnung", "zahlung",
                      "referenzen"),
    "sales_credit_memo": ("organisation", "texte", "warenbewegung", "referenzen"),
    "purchase_order": ("organisation", "bestellfall", "texte", "kontakt", "lieferung", "warenbewegung", "dreiecksgeschaeft", "zahlung",
                       "referenzen"),
    "goods_receipt": ("organisation", "lager", "texte", "lieferung", "warenbewegung", "einfuhr", "referenzen"),
    "purchase_invoice": ("organisation", "texte", "warenbewegung", "dreiecksgeschaeft", "einfuhr", "lieferabschluss",
                         "zahlung", "referenzen"),
    "purchase_credit_memo": ("organisation", "texte", "warenbewegung", "referenzen"),
}

TRENNER = "__"


def pruefe_kopfbausteine(belegart: str, werte: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Normalisiert und prueft Kopfbausteine: nur die der Belegart, nur bekannte Felder, Leeres faellt weg.

    Unbekanntes wird abgelehnt (ValueError), nicht still verworfen - sonst verschwaende eine Eingabe unbemerkt.
    """
    erlaubt = KOPFBAUSTEINE.get(belegart, ())
    ergebnis: dict[str, dict[str, Any]] = {}
    for name, inhalt in (werte or {}).items():
        if name not in erlaubt:
            raise ValueError(f"Baustein {name} gehoert nicht zur Belegart {belegart}.")
        if not isinstance(inhalt, dict):
            raise ValueError(f"Baustein {name} braucht Felder.")
        felder = {f for f, _l, _t in BAUSTEIN_FELDER[name]}
        fremd = set(inhalt) - felder
        if fremd:
            raise ValueError(f"Baustein {name} kennt {', '.join(sorted(fremd))} nicht.")
        sauber = {k: v for k, v in inhalt.items() if v not in (None, "")}
        for feld, wert in sauber.items():
            auswahl = BAUSTEIN_AUSWAHL.get((name, feld))
            if auswahl and wert not in {w for w, _a in auswahl}:
                raise ValueError(f"{name}.{feld}: {wert} ist kein zulaessiger Wert.")
        if sauber:
            ergebnis[name] = sauber
    return ergebnis


def kopfbausteine_aus_flach(werte: dict[str, Any]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Trennt flache Maskenfelder ``<baustein>__<feld>`` vom Rest: (uebrige Felder, Bausteine)."""
    rest: dict[str, Any] = {}
    bausteine: dict[str, dict[str, Any]] = {}
    for key, wert in werte.items():
        if isinstance(key, str) and TRENNER in key:
            name, feld = key.split(TRENNER, 1)
            bausteine.setdefault(name, {})[feld] = wert
        else:
            rest[key] = wert
    return rest, bausteine


def kopfbausteine_flach(bausteine: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    return {f"{name}{TRENNER}{feld}": wert for name, inhalt in (bausteine or {}).items() for feld, wert in inhalt.items()}


class _Teil(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Partner(_Teil):
    rolle: Literal["kunde", "lieferant"]
    nummer: str | None = None
    name: str | None = None
    # Kennung im Beleg (customer_id/supplier_id): Bezug fuer Vorbelegung und letzte Preise in der Maske.
    kennung: str | None = None


class Belegposition(_Teil):
    pos_nr: int
    artikel_nr: str
    bezeichnung: str | None = None
    menge: Decimal
    einheit: str | None = None
    charge: str | None = None
    # Gewicht ergaenzend zur Menge (Saatgut nach EH: aus dem Abbild der Position, Partie entscheidet; sonst leer).
    gewicht_kg: Decimal | None = None
    kontrakt: str | None = None
    lagerplatz: str | None = None
    # In Folgebelege uebernommene und noch offene Menge (nur Belegarten mit Folgebeleg).
    menge_uebernommen: Decimal | None = None
    menge_offen: Decimal | None = None
    # Preisfelder (siehe PREISFELDER).
    einzelpreis: Decimal | None = None
    rabatt_prozent: Decimal | None = None
    steuerschluessel: str | None = None
    steuersatz: Decimal | None = None
    netto: Decimal | None = None
    steuer: Decimal | None = None
    brutto: Decimal | None = None
    aufwandskonto: str | None = None
    bausteine: dict[str, dict[str, Any]] = Field(default_factory=dict)


class Steuergruppe(_Teil):
    steuerschluessel: str | None = None
    steuersatz: Decimal
    netto: Decimal
    steuer: Decimal


class Summen(_Teil):
    netto: Decimal
    steuer: Decimal
    brutto: Decimal
    steuergruppen: list[Steuergruppe] = Field(default_factory=list)


class Buchung(_Teil):
    """Buchungsstand, gespeist von Finance."""

    stand: Literal["nicht_gebucht", "gebucht", "storniert", "pruefen"] = "nicht_gebucht"
    journal_id: str | None = None
    grund: str | None = None


class Kettenglied(_Teil):
    richtung: Literal["vorgaenger", "nachfolger"]
    belegart: str
    beleg_id: str
    beleg_nr: str
    status: str | None = None
    menge: Decimal | None = None


class Belegdokument(_Teil):
    dokument_id: str
    bezeichnung: str
    art: str | None = None
    datum: datetime | None = None
    version: int | None = None
    # Freigabestand des Anhangs (entwurf, freigegeben …), nicht des Belegs.
    stand: str | None = None
    aktuell: bool = True


class Historieneintrag(_Teil):
    zeitpunkt: datetime
    von_status: str | None = None
    nach_status: str
    kommando: str | None = None
    akteur: str | None = None
    grund: str | None = None


class Freigabestand(_Teil):
    """Eine Freigabe durch eine zweite Person (APPROVAL-001) — angefragt, erteilt, verbraucht …"""

    freigabe_id: str
    aktion: Literal["post", "reverse"]
    risiko: Literal["R3", "R4"]
    stand: Literal["angefragt", "erteilt", "abgelehnt", "verbraucht", "abgelaufen", "ungueltig"]
    betrag: Decimal | None = None
    grund: str | None = None
    angefragt_von: str
    angefragt_am: datetime
    entschieden_von: str | None = None
    entschieden_am: datetime | None = None
    gueltig_bis: datetime


class Belegaktion(_Teil):
    """Was der Leser mit diesem Beleg jetzt tun darf — vom Server entschieden, nicht von der Maske."""

    key: str
    bezeichnung: str
    erlaubt: bool = True
    grund: str | None = None
    folgebelegart: str | None = None
    # Die Fachaktion dahinter. Maske, MCP-Werkzeug und Kommandozeile rufen dieselbe auf.
    kommando: str | None = None
    freigabe_noetig: bool = False
    approval_id: str | None = None  # konkrete offene Freigabe, vom Server gebunden
    # Eine Auffaelligkeit, die die Aktion nicht sperrt: Sie wird ausgefuehrt und im Pruefkorb vermerkt.
    hinweis: str | None = None


class Beleg(_Teil):
    vertragsversion: str = VERTRAGSVERSION
    beleg_id: str
    belegart: str
    beleg_nr: str
    status: str
    belegdatum: date
    buchungsdatum: date | None = None
    waehrung: str = "EUR"
    version: int = 1
    preise_sichtbar: bool = True
    partner: Partner | None = None
    positionen: list[Belegposition] = Field(default_factory=list)
    summen: Summen | None = None
    buchung: Buchung = Field(default_factory=Buchung)
    kette: list[Kettenglied] = Field(default_factory=list)
    dokumente: list[Belegdokument] = Field(default_factory=list)
    historie: list[Historieneintrag] = Field(default_factory=list)
    aktionen: list[Belegaktion] = Field(default_factory=list)
    freigaben: list[Freigabestand] = Field(default_factory=list)
    druck_anzahl: int = Field(0, ge=0, description="Wie oft der Beleg gedruckt wurde (Druckvermerk, GoBD).")
    gutschriftsverfahren: bool = Field(False, description="Gutschrift im Sinne des § 14 Abs. 2 Satz 2 UStG "
                                       "(Selbstfakturierung): der Leistungsempfaenger rechnet ab.")
    bausteine: dict[str, dict[str, Any]] = Field(default_factory=dict)


@dataclass(frozen=True)
class Belegvariante:
    belegart: str
    bezeichnung: str
    partnerrolle: str
    richtung: str  # Steuerrichtung: "verkauf" oder "einkauf"
    mit_preisen: bool
    bucht: bool  # Finance bucht diese Belegart
    folgebelege: tuple[str, ...] = ()


BELEGARTEN: dict[str, Belegvariante] = {
    v.belegart: v
    for v in (
        Belegvariante("sales_offer", "Angebot", "kunde", "verkauf", True, False, ("sales_order",)),
        Belegvariante("sales_order", "Auftrag", "kunde", "verkauf", True, False,
                      ("sales_delivery", "sales_invoice", "purchase_order")),
        Belegvariante("sales_delivery", "Lieferschein", "kunde", "verkauf", False, False, ("sales_invoice",)),
        Belegvariante("sales_invoice", "Rechnung", "kunde", "verkauf", True, True, ("sales_credit_memo",)),
        Belegvariante("sales_credit_memo", "Gutschrift", "kunde", "verkauf", True, True),
        Belegvariante("purchase_order", "Bestellung", "lieferant", "einkauf", True, False,
                      ("goods_receipt", "purchase_invoice")),
        Belegvariante("goods_receipt", "Wareneingang", "lieferant", "einkauf", False, False, ("purchase_invoice",)),
        Belegvariante("purchase_invoice", "Eingangsrechnung", "lieferant", "einkauf", True, True,
                      ("purchase_credit_memo",)),
        Belegvariante("purchase_credit_memo", "Einkaufsgutschrift", "lieferant", "einkauf", True, True),
    )
}


def ohne_preise(beleg: Beleg) -> Beleg:
    """Derselbe Beleg ohne Preisfelder und Summen — fuer Leser ohne Preisrecht und Varianten ohne Preise."""
    leer = {feld: None for feld in PREISFELDER}
    return beleg.model_copy(update={
        "preise_sichtbar": False,
        "summen": None,
        "positionen": [p.model_copy(update=leer) for p in beleg.positionen],
    })


def pruefe(beleg: Beleg) -> list[str]:
    """Verstoesse eines Belegs gegen den Vertrag seiner Variante. Leere Liste = vertragsgerecht."""
    variante = BELEGARTEN.get(beleg.belegart)
    if variante is None:
        return [f"Belegart {beleg.belegart!r} hat keine Variante."]
    fehler: list[str] = []
    if beleg.status not in STATUS:
        fehler.append(f"Status {beleg.status!r} ist kein Belegstand.")
    if beleg.partner is not None and beleg.partner.rolle != variante.partnerrolle:
        fehler.append(f"{variante.bezeichnung} verlangt die Partnerrolle {variante.partnerrolle!r}.")
    nummern = [p.pos_nr for p in beleg.positionen]
    if len(nummern) != len(set(nummern)):
        fehler.append("Positionsnummern sind nicht eindeutig.")
    for name in list(beleg.bausteine) + [b for p in beleg.positionen for b in p.bausteine]:
        if name not in BAUSTEINE:
            fehler.append(f"Baustein {name!r} ist nicht bekannt.")

    if variante.mit_preisen and beleg.preise_sichtbar:
        fehler += _pruefe_preise(beleg)
    else:
        warum = "ohne Preisrecht" if variante.mit_preisen else f"in der Variante {variante.bezeichnung}"
        if beleg.summen is not None:
            fehler.append(f"Summen duerfen {warum} nicht ausgeliefert werden.")
        for p in beleg.positionen:
            gesetzt = [f for f in PREISFELDER if getattr(p, f) is not None]
            if gesetzt:
                fehler.append(f"Position {p.pos_nr}: {', '.join(gesetzt)} duerfen {warum} nicht ausgeliefert werden.")
        if not variante.mit_preisen and beleg.preise_sichtbar:
            fehler.append(f"{variante.bezeichnung} traegt keine Preise; preise_sichtbar muss falsch sein.")

    if not variante.bucht and beleg.buchung.stand != "nicht_gebucht":
        fehler.append(f"{variante.bezeichnung} wird nicht gebucht.")
    if beleg.buchung.stand in ("gebucht", "storniert") and not beleg.buchung.journal_id:
        fehler.append("Gebucht ohne Journalbezug.")
    if beleg.buchung.stand == "pruefen" and not beleg.buchung.grund:
        fehler.append("Pruefvermerk ohne Grund.")

    for glied in beleg.kette:
        if glied.richtung == "nachfolger" and glied.belegart not in variante.folgebelege:
            fehler.append(f"{glied.belegart!r} ist kein Folgebeleg von {variante.bezeichnung}.")
        if glied.richtung == "vorgaenger":
            vor = BELEGARTEN.get(glied.belegart)
            if vor is None or beleg.belegart not in vor.folgebelege:
                fehler.append(f"{glied.belegart!r} ist kein Vorgaenger von {variante.bezeichnung}.")
    for aktion in beleg.aktionen:
        if aktion.freigabe_noetig and not variante.bucht:
            fehler.append(f"Aktion {aktion.key!r}: {variante.bezeichnung} wird nicht gebucht und braucht keine Freigabe.")
        if aktion.folgebelegart and aktion.folgebelegart not in variante.folgebelege:
            fehler.append(f"Aktion {aktion.key!r}: {aktion.folgebelegart!r} ist kein Folgebeleg von {variante.bezeichnung}.")
        if not aktion.erlaubt and not aktion.grund:
            fehler.append(f"Aktion {aktion.key!r} ist gesperrt, nennt aber keinen Grund.")
    return fehler


def _pruefe_preise(beleg: Beleg) -> list[str]:
    fehler: list[str] = []
    if beleg.summen is None:
        return ["Summen fehlen."]
    for p in beleg.positionen:
        fehlt = [f for f in ("einzelpreis", "netto", "steuer", "brutto") if getattr(p, f) is None]
        if fehlt:
            fehler.append(f"Position {p.pos_nr}: {', '.join(fehlt)} fehlt.")
    if fehler:
        return fehler
    for feld in ("netto", "steuer", "brutto"):
        aus_positionen = sum((getattr(p, feld) for p in beleg.positionen), Decimal("0"))
        if aus_positionen != getattr(beleg.summen, feld):
            fehler.append(f"Summe {feld} {getattr(beleg.summen, feld)} weicht von den Positionen ab ({aus_positionen}).")
    if beleg.summen.netto + beleg.summen.steuer != beleg.summen.brutto:
        fehler.append("Netto und Steuer ergeben nicht Brutto.")
    return fehler


# ── Abbildung der bisherigen Feldnamen ────────────────────────────────────────
# Je Beleg-ScreenDefinition: Feld im Reiter ``kopf`` bzw. Spalte der Tabelle ``positionen`` -> Ziel im Vertrag.
# Ziel ist ein Pfad im Vertrag (``partner.name``, ``positionen[].menge``, ``kette[].beleg_nr``) oder
# ``baustein:<name>`` fuer einen fachlichen Sonderteil.

_KUNDE = {"customer_name": "partner.name", "customer_number": "partner.nummer"}

ABBILDUNG: dict[str, dict[str, dict[str, str]]] = {
}

_LISTEN: dict[str, type[BaseModel]] = {
    "positionen": Belegposition, "kette": Kettenglied, "dokumente": Belegdokument,
    "historie": Historieneintrag, "aktionen": Belegaktion, "freigaben": Freigabestand,
}
_TEILE: dict[str, type[BaseModel]] = {"partner": Partner, "summen": Summen, "buchung": Buchung}


def ziel_ist_gueltig(ziel: str) -> bool:
    """Ob ein Ziel der Abbildung im Vertrag existiert."""
    if ziel.startswith("baustein:"):
        return ziel.split(":", 1)[1] in BAUSTEINE
    kopf, _, rest = ziel.partition(".")
    if kopf.endswith("[]"):
        modell = _LISTEN.get(kopf[:-2])
        return modell is not None and rest in modell.model_fields
    if rest:
        modell = _TEILE.get(kopf)
        return modell is not None and rest in modell.model_fields
    return kopf in Beleg.model_fields
