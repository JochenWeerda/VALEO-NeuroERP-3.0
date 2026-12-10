"""Standardrollen: Dienstleistungsartikel, ueber die die Fachlogik Systemfunktionen aufloest (Vorgabe 10.12.2026).

Ueberarbeitet nach der Wettbewerbsanalyse (AMIC A.eins, Business Central, POINT AGRAR21): Die Ersteinrichtung
liefert **kein Warensortiment**. Konkrete Waren entstehen aus Import, Katalog, Vorlage oder Kopie. Was die
Ersteinrichtung hier vorschlaegt, sind nur die Dienstleistungen, die Fachlogik eindeutig finden muss - Fracht,
Maut, Energiezuschlag, Siloblasgebuehr, Trocknung, Reinigung, Lagergeld, Verwiegung, Umschlag, Mahlen, Mischen,
Labor, Verpackung.

Je Rolle zwei Wege: einen **Vorschlag uebernehmen** (vor der Uebernahme Nummer, Bezeichnung, Einheit und
Steuerschluessel aenderbar) oder einen **vorhandenen Artikel zuordnen**. Danach ist es ein normaler Artikel der
Artikelmaske. Die ``standardrolle`` ist der einzige Bezug der Fachlogik (die Ernteabrechnung sucht ``trocknung``),
nie Nummer oder Bezeichnung. Eine Rolle gibt es je Mandant hoechstens einmal, ein Artikel traegt hoechstens eine.

Standardrollen sind keine Warengruppen und kein Ersatz fuer Produktspezifikationen. Keine Kunstartikel fuer
Mengenabzuege, Umsatzsteuer, Skonto oder Buchungskorrekturen - dafuer gibt es kanonische Fachlogik.

Steuer: Der Vorschlag traegt 19 % (eigenstaendige Leistung). Rollen mit ``nebenleistung`` (Fracht, Maut,
Energiezuschlag, Siloblasgebuehr, Verpackung) teilen als Zuschlag zu einer Warenlieferung den Satz der Ware; das
entscheidet die Steuerfindung am Beleg, nicht der Artikel.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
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
    nebenleistung: bool = False
    steuerschluessel_einkauf: Optional[str] = None
    warengruppe: str = "Dienstleistungen"


ERNTE = "Erfassung, Lager und Aufbereitung"
LOGISTIK = "Logistik und Zuschlaege"
PRODUKTION = "Produktion"
_ERS = "Die Ernteabrechnung verlangt die Rolle, sobald diese Leistung anfaellt"
_NEBEN = "Als Zuschlag zur Warenlieferung folgt die Steuer der Ware"

KATALOG: tuple[Vorschlag, ...] = (
    Vorschlag("trocknung", "LEISTUNG-TROCKNUNG", "Trocknung", ERNTE, "dt", "3", True, _ERS),
    Vorschlag("reinigung", "LEISTUNG-REINIGUNG", "Reinigung", ERNTE, "dt", "3", True),
    Vorschlag("lagergeld", "LEISTUNG-LAGERGELD", "Lagergeld", ERNTE, "dt", "3", True, _ERS),
    Vorschlag("verwiegung", "LEISTUNG-VERWIEGUNG", "Verwiegung", ERNTE, "Stk", "3", True, _ERS),
    Vorschlag("umschlag", "LEISTUNG-UMSCHLAG", "Umschlag", ERNTE, "dt", "3", False),
    Vorschlag("labor", "LEISTUNG-LABOR", "Laboruntersuchung", ERNTE, "Stk", "3", False),
    Vorschlag("fracht", "LEISTUNG-FRACHT", "Fracht", LOGISTIK, "dt", "3", True, f"{_ERS}. {_NEBEN}.", True),
    Vorschlag("maut", "LEISTUNG-MAUT", "Mautzuschlag", LOGISTIK, "Stk", "3", False, _NEBEN, True),
    Vorschlag("energiezuschlag", "LEISTUNG-ENERGIE", "Energiekostenzuschlag", LOGISTIK, "Stk", "3", False, _NEBEN,
              True),
    Vorschlag("siloblasgebuehr", "LEISTUNG-SILOBLASEN", "Siloblasgebuehr", LOGISTIK, "Stk", "3", False, _NEBEN, True),
    Vorschlag("mahlen", "LEISTUNG-MAHLEN", "Mahlkosten", PRODUKTION, "dt", "3", False),
    Vorschlag("mischen", "LEISTUNG-MISCHEN", "Mischkosten", PRODUKTION, "dt", "3", False),
    Vorschlag("verpackung", "LEISTUNG-VERPACKUNG", "Verpackungskosten", PRODUKTION, "Stk", "3", False, _NEBEN, True),
)
_NACH_ROLLE = {v.rolle: v for v in KATALOG}
_AENDERBAR = ("artikel_nr", "bezeichnung", "einheit", "steuerschluessel_verkauf")


def vorschlaege(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """Der Katalog mit dem Stand des Mandanten: ``vorhanden`` = die Rolle ist schon einem Artikel zugeordnet."""
    belegt = {str(r): str(nr) for r, nr in db.execute(text(
        "SELECT standardrolle, article_number FROM domain_inventory.articles "
        "WHERE tenant_id = :t AND standardrolle IS NOT NULL AND deleted_at IS NULL"), {"t": tenant_id}).all()}
    return [{**asdict(v), "id": v.rolle, "vorhanden": v.rolle in belegt, "artikel_nr_vorhanden": belegt.get(v.rolle),
             "stand": "zugeordnet" if v.rolle in belegt else "offen",
             "empfehlung": "empfohlen" if v.vorausgewaehlt else "optional"}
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
        raise ValidationFailedError(f"Unbekannte Standardrolle: {', '.join(map(str, unbekannt))}")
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


def _rolle(rolle: str) -> Vorschlag:
    if rolle not in _NACH_ROLLE:
        raise ValidationFailedError(f"Unbekannte Standardrolle: {rolle}")
    return _NACH_ROLLE[rolle]


def ordne_zu(db: Session, tenant_id: str, rolle: str, artikel_nr: str) -> dict[str, str]:
    """Ordnet einen vorhandenen, lebenden Artikel der Rolle zu (ohne Commit). Nichts sonst am Artikel aendert sich."""
    _rolle(rolle)
    artikel = db.execute(text(
        "SELECT id, standardrolle FROM domain_inventory.articles WHERE tenant_id = :t AND article_number = :nr "
        "AND deleted_at IS NULL FOR UPDATE"), {"t": tenant_id, "nr": (artikel_nr or "").strip()}).first()
    if artikel is None:
        raise EntityNotFoundError("Artikel", artikel_nr)
    if artikel.standardrolle == rolle:
        return {"rolle": rolle, "artikel_nr": artikel_nr, "stand": "schon zugeordnet"}
    if artikel.standardrolle:
        raise ConflictError(f"Artikel {artikel_nr} traegt schon die Rolle {artikel.standardrolle}")
    vorher = db.execute(text(
        "SELECT article_number FROM domain_inventory.articles WHERE tenant_id = :t AND standardrolle = :r "
        "AND deleted_at IS NULL"), {"t": tenant_id, "r": rolle}).scalar()
    if vorher:
        raise ConflictError(f"Die Rolle {rolle} gehoert schon Artikel {vorher} - dort zuerst die Zuordnung loesen")
    db.execute(text("UPDATE domain_inventory.articles SET standardrolle = :r, updated_at = now() WHERE id = :id"),
               {"r": rolle, "id": artikel.id})
    return {"rolle": rolle, "artikel_nr": artikel_nr, "stand": "zugeordnet"}


def loese(db: Session, tenant_id: str, rolle: str) -> dict[str, Optional[str]]:
    """Loest die Zuordnung der Rolle (ohne Commit). Der Artikel bleibt, wie er ist; Belege sind nicht betroffen."""
    _rolle(rolle)
    nr = db.execute(text(
        "UPDATE domain_inventory.articles SET standardrolle = NULL, updated_at = now() "
        "WHERE tenant_id = :t AND standardrolle = :r AND deleted_at IS NULL RETURNING article_number"),
        {"t": tenant_id, "r": rolle}).scalar()
    return {"rolle": rolle, "artikel_nr": nr, "stand": "geloest" if nr else "war nicht zugeordnet"}


def zusammenfassung(bericht: dict[str, list[str]]) -> str:
    teile = [f"{len(bericht['angelegt'])} angelegt"]
    if bericht["vorhanden"]:
        teile.append(f"{len(bericht['vorhanden'])} schon vorhanden")
    if bericht["nummer_belegt"]:
        teile.append("Nummer belegt: " + "; ".join(bericht["nummer_belegt"]))
    return ", ".join(teile)


def vorauswahl() -> list[dict[str, Any]]:
    """Die vorausgewaehlten Vorschlaege unveraendert - fuer die Einrichtung ohne Eingriff."""
    return [{"rolle": v.rolle} for v in KATALOG if v.vorausgewaehlt]
