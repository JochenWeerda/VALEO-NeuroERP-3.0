"""Steuerfindung je Position - deterministisch, ohne Datenbank (Vorgabe 03.12.2026, ADR adr-steuerfindung-20261203).

``bestimme(fall, saetze)`` entscheidet aus einem vollstaendig beschriebenen Steuerfall. Was die Entscheidung aendern
wuerde und fehlt, fuehrt zu ``TAX_REVIEW_REQUIRED`` mit Grund - nie zu einem angenommenen Schluessel.

Verhaeltnismaessigkeit (Nutzer 03.12.2026): Der Inlandsfall (Ware bleibt in Deutschland) braucht weder USt-IdNr. noch
Nachweis. Bei Auslandsfaellen ist ein noch ausstehender Nachweis ein **Hinweis mit Wiedervorlage**, keine Sperre;
gesperrt (Pruefbedarf) wird nur, was nachweislich falsch waere oder sich nicht entscheiden laesst.

Bewusst nicht hier: woher die Angaben kommen (Partnerstatus mit Gueltigkeit, VIES-Ergebnis, Nachweise - Wave B/C),
Konten und UStVA-Kennzahlen (Wave D), Snapshot (Wave E).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Callable, Iterable, Literal, Optional

from app.finance.steuerfindung.kategorien import Art, kategorie

EU = frozenset({"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT",
                "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"})

Richtung = Literal["verkauf", "einkauf"]
Leistungsart = Literal["ware", "dienstleistung"]
#: Steuerklasse des Artikels: Regelsatz, ermaessigt (Anlage 2 erfuellt), Nullsatz, unbekannt.
Warenklasse = Literal["regel", "ermaessigt", "null", "unbekannt"]
#: Steuerstatus des Partners am Leistungsdatum.
Partnerstatus = Literal["regel", "pauschal_24", "klein", "unbekannt"]
#: VIES/BZSt-Pruefstatus (Vorgabe Abschnitt 6).
UstIdStatus = Literal["NOT_CHECKED", "VALID", "INVALID", "QUALIFIED_MATCH", "QUALIFIED_MISMATCH",
                      "SERVICE_UNAVAILABLE", "REVIEW_REQUIRED"]
Nachweis = Literal["liegt_vor", "ausstehend", "fehlt"]
Vorsteuerabzug = Literal["voll", "eingeschraenkt", "keiner"]

_GUELTIGE_UST_ID = {"VALID", "QUALIFIED_MATCH"}
_UNGUELTIGE_UST_ID = {"INVALID", "QUALIFIED_MISMATCH"}


@dataclass(frozen=True)
class Steuerfall:
    richtung: Richtung
    leistungsdatum: date
    leistungsart: Leistungsart = "ware"
    warenklasse: Warenklasse = "unbekannt"
    #: Einkauf: vom Lieferanten selbst erzeugtes land- bzw. forstwirtschaftliches Erzeugnis (nicht Handelsware).
    eigenerzeugnis: bool = False
    forstwirtschaftlich: bool = False
    partnerstatus: Partnerstatus = "unbekannt"
    partner_land: str = "DE"
    partner_unternehmer: Optional[bool] = None
    #: Beginn und Ende der Warenbewegung (ISO-Land); Ware ohne Angabe bleibt im Inland.
    abgangsland: str = "DE"
    bestimmungsland: str = "DE"
    ust_id_status: UstIdStatus = "NOT_CHECKED"
    nachweis: Nachweis = "ausstehend"
    vorsteuerabzug: Vorsteuerabzug = "voll"
    #: Ausdruecklicher § 13b-Tatbestand (nie aus dem Partner abgeleitet), z. B. "13b_abs2_nr1".
    rc_tatbestand: Optional[str] = None
    #: Gesondert ermittelte Voraussetzungen des § 13b Abs. 1/5; keine Ableitung aus Warenbewegung oder Auswahl.
    leistungsort_3a_abs2_land: Optional[str] = None
    leistungsempfaenger_qualifiziert: Optional[bool] = None
    #: Baustein ``dreiecksgeschaeft`` (§ 25b) und der Baustein des verknuepften Gegenbelegs (None = nicht gefunden).
    dreieck: Optional[dict[str, Any]] = None
    dreieck_gegenbeleg: Optional[dict[str, Any]] = None
    #: VIES-Status je auslaendischer USt-IdNr. der Dreiecksbeteiligten (fehlt = nicht geprueft).
    dreieck_ust_status: Optional[dict[str, str]] = None


@dataclass(frozen=True)
class Steuerentscheidung:
    kategorie: str
    satz: Optional[Decimal]
    rechtsgrundlage: str
    steuerschuldner: Optional[Literal["leistender", "empfaenger"]]
    vorsteuerabzug: Optional[Vorsteuerabzug]
    begruendung: str
    hinweise: tuple[str, ...] = ()
    wiedervorlage: Optional[str] = None  # z. B. "gelangensnachweis"
    parameter: dict[str, Any] = field(default_factory=dict)

    @property
    def pruefung_noetig(self) -> bool:
        return self.kategorie == "TAX_REVIEW_REQUIRED"


SatzLeser = Callable[[str, date], Optional[Decimal]]


def _parameter(fall: Steuerfall) -> dict[str, Any]:
    pruefmerkmale = {"leistungsort_3a_abs2_land", "leistungsempfaenger_qualifiziert"}
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in fall.__dict__.items()
            if v is not None or k not in pruefmerkmale}


def _pruefen(fall: Steuerfall, grund: str, *hinweise: str) -> Steuerentscheidung:
    return Steuerentscheidung("TAX_REVIEW_REQUIRED", None, "-", None, None, grund, tuple(hinweise),
                              parameter=_parameter(fall))


def _mit_satz(fall: Steuerfall, key: str, saetze: SatzLeser, begruendung: str, *, schuldner="leistender",
              vorsteuer: Optional[Vorsteuerabzug] = None, hinweise: Iterable[str] = (),
              wiedervorlage: Optional[str] = None) -> Steuerentscheidung:
    kat = kategorie(key)
    satz = saetze(kat.satzart, fall.leistungsdatum) if kat.satzart else Decimal("0")
    if satz is None:
        return _pruefen(fall, f"Kein freigegebener Steuersatz '{kat.satzart}' am {fall.leistungsdatum:%d.%m.%Y}.")
    return Steuerentscheidung(key, satz, kat.rechtsgrundlage, schuldner, vorsteuer, begruendung, tuple(hinweise),
                              wiedervorlage, _parameter(fall))


def _inland(fall: Steuerfall, saetze: SatzLeser, begruendung: str, hinweise: Iterable[str] = (),
            vorsteuer: Optional[Vorsteuerabzug] = None) -> Steuerentscheidung:
    key = {"regel": "DE_DOMESTIC_STANDARD", "ermaessigt": "DE_DOMESTIC_REDUCED", "null": "DE_DOMESTIC_ZERO_RATE"}.get(
        fall.warenklasse)
    if key is None:
        return _pruefen(fall, "Steuerklasse des Artikels unbekannt - Regel- oder ermaessigter Satz nicht entscheidbar.")
    return _mit_satz(fall, key, saetze, begruendung, hinweise=hinweise, vorsteuer=vorsteuer)


def bestimme(fall: Steuerfall, saetze: SatzLeser) -> Steuerentscheidung:
    """Steuerentscheidung fuer eine Position."""
    if fall.dreieck:
        return _dreieck(fall, saetze)
    if fall.rc_tatbestand:
        return _reverse_charge(fall, saetze)
    if fall.richtung == "verkauf":
        return _verkauf(fall, saetze)
    return _einkauf(fall, saetze)


def _dreieck(fall: Steuerfall, saetze: SatzLeser) -> Steuerentscheidung:
    """§ 25b UStG je Rolle - fehlende oder verletzte Voraussetzungen ergeben eine Klaerung, nie eine Umdeutung."""
    from dataclasses import replace

    from app.finance.steuerfindung import dreieck as d

    angaben = fall.dreieck or {}
    rolle, ziel = angaben.get("rolle"), fall.bestimmungsland.upper()
    if rolle == "erster_lieferer" and fall.richtung == "verkauf":
        # Nur wenn die erste Lieferung die bewegte ist (§ 3 Abs. 6a UStG), ist sie eine regulaere ig. Lieferung.
        transport = angaben.get("transport_durch")
        if not transport:
            return _pruefen(fall, "Dreiecksgeschaeft (erster Lieferer): Transportveranlasser fehlt - Zuordnung der "
                                  "bewegten Lieferung offen.")
        if transport not in ("erster_lieferer", "erster_abnehmer_als_abnehmer"):
            return _pruefen(fall, "Dreiecksgeschaeft (erster Lieferer): die eigene Lieferung ist nicht die bewegte - "
                                  "ruhende Lieferung im Abgangsland, Reihengeschaeft einzeln beurteilen.")
        return _verkauf(replace(fall, dreieck=None), saetze)
    if (rolle, fall.richtung) not in (("erster_abnehmer", "verkauf"), ("erster_abnehmer", "einkauf"),
                                      ("letzter_abnehmer", "einkauf")):
        return _pruefen(fall, f"Dreiecksgeschaeft: Rolle {rolle or 'fehlt'} passt nicht zur Richtung {fall.richtung}.")
    fehlend, verletzt = d.voraussetzungen(angaben, fall.abgangsland, ziel, EU, fall.dreieck_gegenbeleg,
                                          fall.dreieck_ust_status)
    if verletzt:
        return _pruefen(fall, "§ 25b UStG nicht anwendbar - Reihengeschaeft einzeln beurteilen: " + "; ".join(verletzt),
                        *(f"Ausserdem fehlt: {f}" for f in fehlend))
    if fehlend:
        return _pruefen(fall, "Dreiecksgeschaeft: Sachverhalt unvollstaendig - " + ", ".join(fehlend) + ".")
    if rolle == "erster_abnehmer" and fall.richtung == "verkauf":
        return _mit_satz(fall, "EU_TRIANGULAR_INTERMEDIARY_SALE", saetze,
                         f"Lieferung des ersten Abnehmers im Dreiecksgeschaeft nach {ziel}; Steuer schuldet der letzte "
                         "Abnehmer.", schuldner="empfaenger",
                         hinweise=(f"Rechnungspflicht § 14a Abs. 7 UStG: '{d.HINWEIS_DREIECK}', "
                                   f"'{d.HINWEIS_STEUERSCHULDNER}', USt-IdNrn. erster und letzter Abnehmer; "
                                   "kein Steuerausweis.", "Zusammenfassende Meldung: Dreiecksgeschaeft."))
    if fall.richtung == "einkauf" and rolle == "erster_abnehmer":
        vorlaeufig = d.einkauf_endgueltig(fall.dreieck_gegenbeleg)
        if vorlaeufig:
            # Entwurf und endgueltige Qualifikation getrennt: ohne wirksame Steuerverlagerung kein § 25b Abs. 3.
            return _pruefen(fall, "Einkauf des ersten Abnehmers nur vorlaeufig als Dreiecksgeschaeft: " + vorlaeufig
                            + ". Ohne wirksame Steuerverlagerung entsteht Erwerbsteuer (§ 3d UStG).")
        return _mit_satz(fall, "EU_TRIANGULAR_INTERMEDIARY_PURCHASE", saetze,
                         "Einkauf des ersten Abnehmers: der innergemeinschaftliche Erwerb gilt als besteuert - keine "
                         "Erwerbsteuer.", schuldner=None)
    if ziel != "DE":
        return _pruefen(fall, f"Dreiecksgeschaeft als letzter Abnehmer mit Bestimmungsland {ziel}: nicht im Inland.")
    satzart = {"regel": "regel", "ermaessigt": "ermaessigt"}.get(fall.warenklasse)
    satz = saetze(satzart, fall.leistungsdatum) if satzart else None
    if satz is None:
        return _pruefen(fall, "Dreiecksgeschaeft (letzter Abnehmer): Steuersatz des Liefergegenstands nicht bestimmbar.")
    return Steuerentscheidung("EU_TRIANGULAR_FINAL_CUSTOMER", satz, kategorie("EU_TRIANGULAR_FINAL_CUSTOMER").rechtsgrundlage,
                              "empfaenger", fall.vorsteuerabzug,
                              "Letzter Abnehmer im Dreiecksgeschaeft: Steuer schuldet der Empfaenger (§ 25b Abs. 2).",
                              parameter=_parameter(fall))


def _reverse_charge(fall: Steuerfall, saetze: SatzLeser) -> Steuerentscheidung:
    """Ein Auswahlwert allein bestaetigt keinen § 13b-Tatbestand."""
    if fall.rc_tatbestand != "13b_abs1" or fall.richtung != "einkauf":
        return _pruefen(fall, "§ 13b: Voraussetzungen des gewaehlten Tatbestands einzeln pruefen.")
    partner_land = fall.partner_land.upper()
    if (fall.leistungsart != "dienstleistung" or partner_land not in EU or partner_land == "DE"
            or fall.partner_unternehmer is not True
            or (fall.leistungsort_3a_abs2_land or "").upper() != "DE"
            or fall.leistungsempfaenger_qualifiziert is not True):
        return _pruefen(fall, "§ 13b Abs. 1: Art und Ort der Leistung sowie die Voraussetzungen auf Lieferanten- "
                              "und Empfaengerseite pruefen.")
    key = "EU_REVERSE_CHARGE_SERVICES"
    satzart = {"regel": "regel", "ermaessigt": "ermaessigt"}.get(fall.warenklasse)
    satz = saetze(satzart, fall.leistungsdatum) if satzart else None
    if satz is None:
        return _pruefen(fall, "Reverse Charge: Steuersatz der Leistung nicht bestimmbar.")
    return Steuerentscheidung(key, satz, kategorie(key).rechtsgrundlage, "empfaenger", fall.vorsteuerabzug,
                              f"Eingangsleistung nach {fall.rc_tatbestand}; Steuer schuldet der Empfaenger.",
                              parameter=_parameter(fall))


def _verkauf(fall: Steuerfall, saetze: SatzLeser) -> Steuerentscheidung:
    abgang, ziel = fall.abgangsland.upper(), fall.bestimmungsland.upper()
    if fall.leistungsart == "dienstleistung":
        if fall.partner_land.upper() == "DE":
            return _inland(fall, saetze, "Sonstige Leistung an einen Empfaenger im Inland.")
        if fall.partner_unternehmer and fall.partner_land.upper() in EU:
            return _mit_satz(fall, "NON_TAXABLE_IN_GERMANY", saetze,
                             "Sonstige Leistung an einen Unternehmer im EU-Ausland: Leistungsort beim Empfaenger "
                             "(§ 3a Abs. 2 UStG).", schuldner=None,
                             hinweise=("Rechnungshinweis: Steuerschuldnerschaft des Leistungsempfaengers; ZM-pflichtig.",))
        return _pruefen(fall, "Leistungsort der sonstigen Leistung ins Ausland nicht ohne Einzelpruefung bestimmbar.")
    if abgang != "DE":
        if ziel != "DE":
            return _mit_satz(fall, "NON_TAXABLE_IN_GERMANY", saetze,
                             f"Warenbewegung {abgang} -> {ziel} beruehrt Deutschland nicht.", schuldner=None,
                             hinweise=_dreieck_moeglich(abgang, ziel, fall.partner_land))
        return _pruefen(fall, f"Lieferung mit Warenbewegung {abgang} -> DE: Lieferort und Einfuhr pruefen.")
    if ziel == "DE":
        # Inlandsfall: Partnerland und Partnerstatus spielen keine Rolle (auch nicht beim NL-Kunden ohne Bewegung).
        return _inland(fall, saetze, "Ware bleibt im Inland.")
    if ziel in EU:
        return _ig_lieferung(fall, saetze, ziel)
    return _mit_satz(fall, "THIRD_COUNTRY_EXPORT", saetze, f"Ausfuhr nach {ziel}.", schuldner=None,
                     hinweise=_nachweis_hinweis(fall, "Ausfuhrnachweis (Ausgangsvermerk/MRN)"),
                     wiedervorlage="ausfuhrnachweis" if fall.nachweis != "liegt_vor" else None)


def _ig_lieferung(fall: Steuerfall, saetze: SatzLeser, ziel: str) -> Steuerentscheidung:
    if fall.partner_unternehmer is False:
        return _inland(fall, saetze, f"Lieferung nach {ziel} an einen Nichtunternehmer: in Deutschland steuerpflichtig "
                                     "(Fernverkauf-Schwellen gesondert pruefen).")
    if fall.ust_id_status in _UNGUELTIGE_UST_ID:
        # Nachweislich keine gueltige USt-IdNr.: Steuerfreiheit waere falsch.
        return _inland(fall, saetze, "Keine gueltige auslaendische USt-IdNr. - Steuerfreiheit nach § 6a UStG entfaellt.",
                       hinweise=(f"USt-IdNr.-Pruefung: {fall.ust_id_status}.",))
    if fall.ust_id_status not in _GUELTIGE_UST_ID or fall.partner_unternehmer is None:
        # Nicht pruefbar (z. B. VIES-Ausfall) fuehrt weder zur Steuerfreiheit noch automatisch zu deutscher Steuer.
        return _pruefen(fall, f"Innergemeinschaftliche Lieferung nach {ziel}: USt-IdNr.-Status {fall.ust_id_status} - "
                              "Steuerfreiheit nicht entscheidbar.", "Pruefung der USt-IdNr. wiederholen.")
    return _mit_satz(fall, "EU_INTRA_COMMUNITY_SUPPLY", saetze, f"Innergemeinschaftliche Lieferung nach {ziel}.",
                     schuldner=None, hinweise=(*_nachweis_hinweis(fall, "Gelangensnachweis"),
                                               "Zusammenfassende Meldung.",
                                               *_dreieck_moeglich("DE", ziel, fall.partner_land)),
                     wiedervorlage="gelangensnachweis" if fall.nachweis != "liegt_vor" else None)


def _dreieck_moeglich(abgang: str, ziel: str, partner_land: Optional[str]) -> tuple[str, ...]:
    """Erkennung statt Pflichtfeld (Vorgabe 14.12.2026): Deutet die Warenbewegung auf ein Dreiecksgeschaeft, ein Hinweis.

    Drei Beteiligte in drei EU-Staaten - Ware von einem anderen EU-Staat in einen dritten, oder aus Deutschland an einen
    Kunden, dessen Land nicht das Bestimmungsland ist. Entschieden wird erst mit dem Baustein (``dreieck.py``)."""
    partner = (partner_land or "").upper()
    # Drei Unternehmer in drei Staaten: wir (DE), der Kunde (nicht DE) und der Staat, aus dem oder in den die Ware geht.
    if not (abgang in EU and ziel in EU and abgang != ziel and partner in EU and partner != "DE"
            and len({abgang, ziel, partner, "DE"}) >= 3):
        return ()
    return (f"Moeglicherweise Dreiecksgeschaeft (§ 25b UStG): Ware {abgang} -> {ziel}, Kunde in {partner}. Trifft es "
            "zu, die Angaben unter \"Weitere Angaben - Dreiecksgeschaeft\" erfassen.",)


def _nachweis_hinweis(fall: Steuerfall, was: str) -> tuple[str, ...]:
    if fall.nachweis == "liegt_vor":
        return ()
    return (f"{was} {'ausstehend' if fall.nachweis == 'ausstehend' else 'fehlt'} - Wiedervorlage mit Frist.",)


def _einkauf(fall: Steuerfall, saetze: SatzLeser) -> Steuerentscheidung:
    abgang, ziel = fall.abgangsland.upper(), fall.bestimmungsland.upper()
    if fall.leistungsart == "dienstleistung":
        if fall.partner_land.upper() == "DE":
            return _inland(fall, saetze, "Eingangsleistung eines inlaendischen Unternehmers.", vorsteuer=fall.vorsteuerabzug)
        return _pruefen(fall, "Sonstige Leistung aus dem Ausland: § 13b-Tatbestand angeben.")
    if ziel != "DE":
        return _pruefen(fall, f"Einkauf mit Bestimmungsland {ziel}: Lieferort pruefen.")
    if abgang != "DE":
        if abgang in EU:
            if fall.partner_unternehmer is False:
                return _pruefen(fall, f"Erwerb aus {abgang} von einem Nichtunternehmer.")
            key = {"regel": "EU_INTRA_COMMUNITY_ACQUISITION_STANDARD",
                   "ermaessigt": "EU_INTRA_COMMUNITY_ACQUISITION_REDUCED"}.get(fall.warenklasse)
            if key is None:
                return _pruefen(fall, "Innergemeinschaftlicher Erwerb: deutscher Satz der Ware nicht bestimmbar.")
            return _mit_satz(fall, key, saetze, f"Innergemeinschaftlicher Erwerb aus {abgang} zum deutschen Satz; "
                                                "Erwerbsteuer und Vorsteuer getrennt.",
                             schuldner="empfaenger", vorsteuer=fall.vorsteuerabzug)
        return _mit_satz(fall, "THIRD_COUNTRY_IMPORT", saetze, f"Einfuhr aus {abgang}: Einfuhrumsatzsteuer ueber den Zoll.",
                         schuldner=None, vorsteuer=fall.vorsteuerabzug,
                         hinweise=("Zollbeleg erfassen; EUSt getrennt von Erwerbsteuer.",))
    # Inland
    if fall.partnerstatus == "klein":
        return _mit_satz(fall, "DE_SMALL_BUSINESS", saetze, "Lieferant ist Kleinunternehmer (§ 19 UStG).",
                         schuldner=None, vorsteuer="keiner")
    if fall.partnerstatus == "pauschal_24":
        if not fall.eigenerzeugnis:
            return _inland(fall, saetze, "Lieferant pauschaliert, liefert aber Handelsware: § 24 nicht anwendbar.",
                           hinweise=("Durchschnittssatz nur fuer selbst erzeugte Erzeugnisse.",),
                           vorsteuer=fall.vorsteuerabzug)
        key = "DE_FORESTRY_FLAT_RATE" if fall.forstwirtschaftlich else "DE_AGRICULTURE_FLAT_RATE"
        return _mit_satz(fall, key, saetze, "Selbst erzeugtes Erzeugnis eines pauschalierenden Landwirts (§ 24 UStG).",
                         vorsteuer=fall.vorsteuerabzug)
    if fall.partnerstatus == "unbekannt" and fall.eigenerzeugnis:
        return _pruefen(fall, "Eigenerzeugnis eines Landwirts mit unbekanntem Steuerstatus: § 24 oder Regelsatz "
                              "nicht entscheidbar.", "Steuerstatus des Lieferanten bestaetigen lassen.")
    return _inland(fall, saetze, "Inlandseinkauf beim regelbesteuerten Lieferanten.", vorsteuer=fall.vorsteuerabzug)


def status_am(stati: Iterable[tuple[str, date, Optional[date]]], am: date) -> Partnerstatus:
    """Steuerstatus eines Partners am Datum aus (Status, gueltig_von, gueltig_bis); ohne gueltigen Eintrag unbekannt."""
    passend = [s for s in stati if s[1] <= am and (s[2] is None or s[2] >= am)]
    return max(passend, key=lambda s: s[1])[0] if passend else "unbekannt"  # type: ignore[return-value]


__all__ = ["Art", "Steuerentscheidung", "Steuerfall", "bestimme", "status_am"]
