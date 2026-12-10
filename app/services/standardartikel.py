"""Standardartikel als Vorschlag bei der Ersteinrichtung (Nutzervorgabe 10.12.2026).

Ein Landhandel arbeitet ab dem ersten Tag mit denselben Nicht-Waren-Positionen: Leistungen an den Landwirt
(Trocknung, Lagergeld, Fracht, Wiegen, Reinigung, ...), Pfand fuer Transporthilfsmittel, Lohnarbeiten und freie
Positionen. Der Katalog unten schlaegt sie vor; die Einrichtung waehlt an oder ab und darf Nummer, Bezeichnung,
Einheit und Steuerschluessel vor der Uebernahme aendern. Uebernommen werden **normale Artikel** - danach in der
Artikelmaske frei bearbeitbar.

Die ``standardrolle`` am Artikel ist der feste Bezug fuer die Fachlogik (z. B. die Ernteabrechnung sucht
``ernte.trocknung``), damit eine geaenderte Artikelnummer oder Bezeichnung nichts bricht. Eine Rolle gibt es je
Mandant hoechstens einmal.

Steuer: Die Vorschlaege tragen nur Schluessel fuer **eigenstaendige** Leistungen und Lieferungen (19 %, Freiposition
7 %). Nebenleistungen zu einer Warenlieferung (Zustellpauschale, Mindermengenzuschlag) teilen den Satz der
Hauptleistung und stehen deshalb bewusst nicht im Katalog - das entscheidet die Steuerfindung am Beleg.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.core.uuid7 import uuid7


@dataclass(frozen=True)
class Vorschlag:
    rolle: str
    artikel_nr: str
    bezeichnung: str
    gruppe: str
    einheit: str
    steuerschluessel_verkauf: str
    vorausgewaehlt: bool
    hinweis: str = ""
    steuerschluessel_einkauf: Optional[str] = None
    warengruppe: str = "Leistungen"


ERNTE = "Erfassung und Ernte"
LAGER = "Lager und Aufbereitung"
PFAND = "Pfand und Transporthilfsmittel"
LOHN = "Lohnarbeiten"
FREI = "Freie Positionen"

KATALOG: tuple[Vorschlag, ...] = (
    # Leistungen an den Landwirt in der Ernteabrechnung (Kategorie D) - die Erntefreigabe verlangt sie.
    Vorschlag("ernte.trocknung", "LEISTUNG-TROCKNUNG", "Trocknung", ERNTE, "dt", "3", True,
              "Pflicht fuer die Ernteabrechnung, wenn Trocknungskosten anfallen"),
    Vorschlag("ernte.lagergeld", "LEISTUNG-LAGERGELD", "Lagergeld", ERNTE, "dt", "3", True,
              "Pflicht fuer die Ernteabrechnung, wenn Lagergeld berechnet wird"),
    Vorschlag("ernte.fracht", "LEISTUNG-FRACHT", "Fracht / Abholung", ERNTE, "dt", "3", True,
              "Pflicht fuer die Ernteabrechnung, wenn Fracht abgezogen wird"),
    Vorschlag("ernte.wiegen", "LEISTUNG-WIEGEN", "Wiegegebuehr", ERNTE, "Stk", "3", True,
              "Pflicht fuer die Ernteabrechnung, wenn Wiegegebuehren anfallen"),
    Vorschlag("ernte.analyse", "LEISTUNG-ANALYSE", "Probenahme und Analyse", ERNTE, "Stk", "3", True),
    # Lager und Aufbereitung
    Vorschlag("lager.reinigung", "LEISTUNG-REINIGUNG", "Reinigung / Aufbereitung", LAGER, "dt", "3", True),
    Vorschlag("lager.umschlag", "LEISTUNG-UMSCHLAG", "Ein- und Auslagerung / Umschlag", LAGER, "dt", "3", True),
    Vorschlag("lager.vorratsschutz", "LEISTUNG-VORRATSSCHUTZ", "Vorratsschutz / Begasung", LAGER, "dt", "3", False),
    Vorschlag("lager.saatgutaufbereitung", "LEISTUNG-SAATGUTAUFBEREITUNG", "Saatgutaufbereitung (Nachbau)", LAGER,
              "dt", "3", False, "Nur bei Aufbereitung von Nachbausaatgut"),
    Vorschlag("lager.beizen", "LEISTUNG-BEIZEN", "Beizen", LAGER, "dt", "3", False),
    Vorschlag("lager.lohnmischen", "LEISTUNG-LOHNMISCHEN", "Mahlen und Mischen (Lohnmischung)", LAGER, "dt", "3",
              False, "Nur mit eigener Mahl- und Mischanlage"),
    # Pfand: Transporthilfsmittel sind eine eigenstaendige Lieferung (19 %), kein Teil der Ware.
    Vorschlag("pfand.europalette", "PFAND-EUROPALETTE", "Pfand Europalette", PFAND, "Stk", "3", True,
              "Transporthilfsmittel - eigenstaendige Lieferung", steuerschluessel_einkauf="9", warengruppe="Pfand"),
    Vorschlag("pfand.gitterbox", "PFAND-GITTERBOX", "Pfand Gitterbox", PFAND, "Stk", "3", True,
              "Transporthilfsmittel - eigenstaendige Lieferung", steuerschluessel_einkauf="9", warengruppe="Pfand"),
    # Lohnarbeiten (nur fuer Betriebe mit Lohnunternehmen)
    Vorschlag("lohn.maehdrusch", "LOHN-MAEHDRUSCH", "Maehdrusch", LOHN, "ha", "3", False),
    Vorschlag("lohn.duengerausbringung", "LOHN-DUENGER", "Duengerausbringung", LOHN, "ha", "3", False),
    Vorschlag("lohn.kalkausbringung", "LOHN-KALK", "Kalkausbringung", LOHN, "ha", "3", False),
    Vorschlag("lohn.pflanzenschutz", "LOHN-PFLANZENSCHUTZ", "Pflanzenschutz-Ausbringung", LOHN, "ha", "3", False),
    Vorschlag("lohn.guelle", "LOHN-GUELLE", "Guelleausbringung", LOHN, "m3", "3", False),
    # Freie Positionen fuer Einmaliges, das keinen eigenen Artikel lohnt
    Vorschlag("frei.19", "DIV-19", "Diverses 19 %", FREI, "Stk", "3", True, warengruppe="Diverses"),
    Vorschlag("frei.7", "DIV-7", "Diverses 7 %", FREI, "Stk", "2", True, warengruppe="Diverses"),
)
_NACH_ROLLE = {v.rolle: v for v in KATALOG}
_AENDERBAR = ("artikel_nr", "bezeichnung", "einheit", "steuerschluessel_verkauf")


def vorschlaege(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """Der Katalog mit dem Stand des Mandanten: ``vorhanden`` = die Rolle ist schon einem Artikel zugeordnet."""
    belegt = {str(r): str(nr) for r, nr in db.execute(text(
        "SELECT standardrolle, article_number FROM domain_inventory.articles "
        "WHERE tenant_id = :t AND standardrolle IS NOT NULL AND deleted_at IS NULL"), {"t": tenant_id}).all()}
    return [{**asdict(v), "vorhanden": v.rolle in belegt, "artikel_nr_vorhanden": belegt.get(v.rolle)}
            for v in KATALOG]


def _satz(db: Session, tenant_id: str, code: Optional[str], richtung: str):
    if not code:
        return None
    from app.finance.steuerschluessel import Steuerklaerung, satz_des_schluessels

    try:
        return satz_des_schluessels(db, tenant_id, code, richtung)
    except Steuerklaerung as exc:
        raise ValidationFailedError(f"Steuerschluessel {code} ist beim Mandanten nicht eingerichtet ({exc}) - "
                                    "zuerst den Kontenrahmen einrichten.") from exc


def uebernehme(db: Session, tenant_id: str, auswahl: Iterable[dict[str, Any]]) -> dict[str, list[str]]:
    """Legt die ausgewaehlten Vorschlaege als Artikel an (ohne Commit). Wiederholbar.

    ``auswahl``: je Eintrag ``rolle`` und optional geaenderte ``artikel_nr``, ``bezeichnung``, ``einheit``,
    ``steuerschluessel_verkauf``. Eine Rolle, die schon einem Artikel gehoert, bleibt unberuehrt; eine
    Artikelnummer, die ein anderer Artikel traegt, wird nicht ueberschrieben (Klaerung: andere Nummer waehlen).
    """
    eintraege = list(auswahl)
    unbekannt = [e.get("rolle") for e in eintraege if e.get("rolle") not in _NACH_ROLLE]
    if unbekannt:
        raise ValidationFailedError(f"Unbekannte Vorschlaege: {', '.join(map(str, unbekannt))}")
    bericht: dict[str, list[str]] = {"angelegt": [], "vorhanden": [], "nummer_belegt": []}
    stand = {v["rolle"]: v for v in vorschlaege(db, tenant_id)}
    for e in eintraege:
        v = _NACH_ROLLE[e["rolle"]]
        werte = {k: (str(e[k]).strip() if e.get(k) not in (None, "") else getattr(v, k)) for k in _AENDERBAR}
        if not werte["artikel_nr"] or not werte["bezeichnung"]:
            raise ValidationFailedError(f"{v.rolle}: Artikelnummer und Bezeichnung duerfen nicht leer sein")
        if stand[v.rolle]["vorhanden"]:
            bericht["vorhanden"].append(v.rolle)
            continue
        if db.execute(text("SELECT 1 FROM domain_inventory.articles WHERE tenant_id = :t AND article_number = :nr"),
                      {"t": tenant_id, "nr": werte["artikel_nr"]}).first():
            bericht["nummer_belegt"].append(f"{v.rolle}: {werte['artikel_nr']}")
            continue
        satz = _satz(db, tenant_id, werte["steuerschluessel_verkauf"], "verkauf")
        _satz(db, tenant_id, v.steuerschluessel_einkauf, "einkauf")
        db.execute(text(
            "INSERT INTO domain_inventory.articles (id, tenant_id, article_number, name, unit, category, warengruppe, "
            " lagerartikel, steuerschluessel_verkauf, steuerschluessel_einkauf, mehrwertsteuer_prozent, "
            " standardrolle, is_active, created_at, updated_at) "
            "VALUES (:id, :t, :nr, :name, :einheit, 'service', :wg, false, :stv, :ste, :satz, :rolle, true, now(), now())"),
            {"id": str(uuid7()), "t": tenant_id, "nr": werte["artikel_nr"], "name": werte["bezeichnung"],
             "einheit": werte["einheit"], "wg": v.warengruppe, "stv": werte["steuerschluessel_verkauf"],
             "ste": v.steuerschluessel_einkauf, "satz": satz, "rolle": v.rolle})
        bericht["angelegt"].append(v.rolle)
    return bericht


def vorauswahl() -> list[dict[str, Any]]:
    """Die vorausgewaehlten Vorschlaege unveraendert - fuer die Einrichtung ohne Eingriff."""
    return [{"rolle": v.rolle} for v in KATALOG if v.vorausgewaehlt]
