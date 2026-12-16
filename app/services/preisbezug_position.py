"""Preisbezug der Belegposition mit Stammdaten (Spec preisbezug-saatguteinheiten-20261210, PR 2).

Verbindet den Rechenkern ``app/core/preisbezug.py`` mit dem Stamm:

* **Kalkulationspreisbezug** des Artikels: ``articles.preiseinheit_abweichend``, sonst die Preiseinheit seiner
  Mengeneinheitengruppe (PR 1). Ohne beides hat der Artikel keinen Kalkulationsbezug - dann wird nichts normiert.
* **Umrechnung** wie ueberall: global fuer Masse/Volumen, Gebinde-Mengeneinheiten ueber ``gebinde_aufloesung``
  (Faktorherkunft, Artikelfaktoren). Kein zweiter Gebindeweg, kein Ersatzfaktor.
* **Abbild an der Position** (``document_items.preisbezug``): Originalpreis, normierter Preis, Faktor, Rechenweg,
  Version. Es wird bei jedem Schreiben der Positionen neu gerechnet, solange der Beleg bearbeitbar ist; ab der Buchung
  sperrt die Datenbank (Trigger wie bei ``gebinde_berechnung``). Spaetere Stammdatenaenderungen wirken nur auf neue
  Belege (Spec 1.7).
* **Tatsaechlicher Einstand** einer Warenposition: normierter EK (Rabatt eingerechnet) plus die ihr zugeordneten
  D-Positionen mit Behandlung ``anschaffungsnebenkosten`` (Abrechnungsmodell A-D, ``bezug_position``) - dieselbe
  Zuordnung, mit der ``app/finance/rohertrag_vorgang.py`` rechnet. Eigenstaendige Dienstleistungen zaehlen nicht.

Ein fehlender Bezug sperrt nie den Beleg: das Abbild sagt dann, warum nicht normiert wurde (Hinweis statt Sperre).
"""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.agrar_units import UnitKind, art, globaler_faktor, normalisiere
from app.core.gebinde_rechnung import GebindeNichtRechenbar, Gebindetyp
from app.core.preisbezug import (
    PREISBEZUG_VERSION,
    Einstand,
    Herkunft,
    Nebenkosten,
    Preis,
    PreisbezugNichtRechenbar,
    einstandspreis,
    normiere,
)
from app.services.gebinde_aufloesung import MengeneinheitUnbekannt, berechne_position

#: Tiefe der Gebindeleiter (Palette -> Big Bag -> Sack -> kg); ein Ring in der Pflege bricht hier ab.
_MAX_STUFEN = 6


class StammUmrechnung:
    """Umrechnung im Kontext eines Artikels nach dem Mengeneinheitenstamm des Mandanten (``faktor(quelle, ziel)``)."""

    def __init__(self, db: Session, tenant_id: str, artikel_id: Optional[str], stichtag: Optional[date] = None) -> None:
        """``stichtag``: Tag, dessen Artikelfaktoren gelten (Belegdatum); ohne Angabe heute (ADR Punkt 9)."""
        self.db, self.tenant_id, self.artikel_id, self.stichtag = db, tenant_id, artikel_id, stichtag
        self._cache: dict[str, Optional[tuple[Decimal, str]]] = {}

    def _gebinde(self, einheit: str) -> Optional[str]:
        """Kuerzel einer aktiven Gebinde-Mengeneinheit, die ``einheit`` meint - oder ``None``."""
        zeilen = self.db.execute(text(
            "SELECT einheit_kuerzel, gebindetyp FROM domain_shared.artikel_mengeneinheiten "
            "WHERE tenant_id = :t AND aktiv AND lower(einheit_kuerzel) = lower(:k)"),
            {"t": self.tenant_id, "k": einheit}).mappings().all()
        exakt = [z for z in zeilen if z["einheit_kuerzel"] == einheit]
        treffer = exakt or (zeilen if len(zeilen) == 1 else [])  # kg/KG nebeneinander: nicht raten
        if len(treffer) != 1 or int(treffer[0]["gebindetyp"] or 0) == Gebindetyp.KEIN_GEBINDE:
            return None
        return str(treffer[0]["einheit_kuerzel"])

    def _in_grund(self, einheit: str, tiefe: int = 0) -> Optional[tuple[Decimal, str]]:
        """Eine ``einheit`` als (Menge, Grundeinheit): Masse/Volumen bleiben, Gebinde laufen die Leiter hinunter,
        Zaehleinheiten ohne Gebinde (EH, Stueck) sind ihre eigene Grundeinheit."""
        if tiefe > _MAX_STUFEN:
            return None
        if einheit in self._cache:
            return self._cache[einheit]
        ergebnis: Optional[tuple[Decimal, str]]
        if art(einheit) in (UnitKind.MASSE, UnitKind.VOLUMEN):
            ergebnis = (Decimal(1), normalisiere(einheit))
        else:
            kuerzel = self._gebinde(einheit)
            if kuerzel is None:
                ergebnis = (Decimal(1), normalisiere(einheit))
            else:
                try:
                    rechnung = berechne_position(self.db, self.tenant_id, kuerzel, Decimal(1),
                                                 artikel_id=self.artikel_id, stichtag=self.stichtag)
                except (GebindeNichtRechenbar, MengeneinheitUnbekannt):
                    ergebnis = None
                else:
                    weiter = self._in_grund(str(rechnung.ergebniseinheit or ""), tiefe + 1) \
                        if rechnung.ergebniseinheit else None
                    ergebnis = None if weiter is None else (Decimal(rechnung.ergebnis) * weiter[0], weiter[1])
        self._cache[einheit] = ergebnis
        return ergebnis

    def faktor(self, quelle: str, ziel: str) -> Optional[Decimal]:
        direkt = globaler_faktor(quelle, ziel)
        if direkt is not None:
            return direkt
        q, z = self._in_grund(quelle), self._in_grund(ziel)
        if q is None or z is None:
            return None
        if q[1] == z[1]:
            return q[0] / z[0]
        zwischen = globaler_faktor(q[1], z[1])
        return None if zwischen is None else q[0] * zwischen / z[0]


def kalkulationsbezug(db: Session, tenant_id: str, artikel: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """(Artikel-ID, Kalkulationspreiseinheit) zur Artikelnummer oder -ID; Einheit ``None`` ohne Bezug."""
    if not (artikel or "").strip():
        return None, None
    zeile = db.execute(text(
        "SELECT a.id::text AS id, coalesce(nullif(btrim(a.preiseinheit_abweichend), ''), g.preis_einheit) AS einheit "
        "FROM domain_inventory.articles a LEFT JOIN domain_shared.artikel_mengeneinheitengruppen g "
        "  ON g.id = a.mengeneinheitengruppe_id AND g.tenant_id = a.tenant_id "
        "WHERE a.tenant_id = :t AND a.deleted_at IS NULL AND (a.article_number = :a OR a.id::text = :a) "
        "ORDER BY (a.article_number = :a) DESC LIMIT 1"), {"t": tenant_id, "a": str(artikel).strip()}).mappings().first()
    if zeile is None:
        return None, None
    return zeile["id"], (zeile["einheit"] or None)


def _ohne(grund: str) -> dict[str, Any]:
    return {"version": PREISBEZUG_VERSION, "kalkulation": None, "grund": grund}


def preis_der_position(pos: dict[str, Any], *, rabatt: bool) -> Optional[Preis]:
    if pos.get("unit_price") is None or not (pos.get("unit") or "").strip():
        return None
    betrag = Decimal(str(pos["unit_price"]))
    if rabatt and pos.get("discount_percent"):
        betrag = betrag * (Decimal(100) - Decimal(str(pos["discount_percent"]))) / Decimal(100)
    return Preis(betrag, str(pos["unit"]).strip(), Decimal(str(pos.get("price_unit_quantity") or 1)))


def abbild_der_position(db: Session, tenant_id: str, pos: dict[str, Any],
                        stichtag: Optional[date] = None) -> Optional[dict[str, Any]]:
    """Preisbezugsabbild einer Position (Listenpreis vor Rabatt, wie am Beleg) - ``None`` ohne Artikel."""
    artikel_id, einheit = kalkulationsbezug(db, tenant_id, pos.get("article_number"))
    if artikel_id is None:
        return None
    if einheit is None:
        return _ohne("Artikel ohne Kalkulationspreisbezug (Mengeneinheitengruppe oder abweichende Preiseinheit fehlt)")
    preis = preis_der_position(pos, rabatt=False)
    if preis is None:
        return _ohne("Position ohne Preis oder Einheit")
    try:
        return normiere(preis, einheit, StammUmrechnung(db, tenant_id, artikel_id, stichtag)).abbild()
    except PreisbezugNichtRechenbar as fehler:
        return _ohne(str(fehler))


def belegtag(db: Session, tenant_id: str, header_id: str) -> Optional[date]:
    """Belegdatum als Kalendertag in deutscher Zeit - der Tag, dessen Umrechnungen der Beleg nutzt."""
    wert = db.execute(text("SELECT document_date FROM domain_docflow.document_headers WHERE id = :h AND tenant_id = :t"),
                      {"h": header_id, "t": tenant_id}).scalar()
    if isinstance(wert, datetime):
        return wert.astimezone(ZoneInfo("Europe/Berlin")).date() if wert.tzinfo else wert.date()
    return wert if isinstance(wert, date) else None


def schreibe_preisbezug(db: Session, tenant_id: str, header_id: str) -> int:
    """Abbilder aller Positionen eines bearbeitbaren Belegs neu rechnen; liefert die Zahl geaenderter Positionen.

    Ein gebuchter Beleg wird nicht angefasst (die Datenbank wuerde es ablehnen). Unveraenderte Abbilder werden nicht
    geschrieben, damit eine Wiederholung keine Aenderung erzeugt.
    """
    if db.execute(text("SELECT domain_docflow.gebinde_position_gebucht(:h, :t)"),
                  {"h": header_id, "t": tenant_id}).scalar():
        return 0
    zeilen = db.execute(text(
        "SELECT id, article_number, unit, unit_price, price_unit_quantity, discount_percent, preisbezug "
        "FROM domain_docflow.document_items WHERE tenant_id = :t AND header_id = :h"),
        {"t": tenant_id, "h": header_id}).mappings().all()
    stichtag = belegtag(db, tenant_id, header_id)
    geaendert = 0
    for zeile in zeilen:
        neu = abbild_der_position(db, tenant_id, dict(zeile), stichtag)
        if neu == zeile["preisbezug"]:
            continue
        db.execute(text("UPDATE domain_docflow.document_items SET preisbezug = CAST(:j AS jsonb) "
                        "WHERE id = :id AND tenant_id = :t"),
                   {"j": None if neu is None else json.dumps(neu), "id": zeile["id"], "t": tenant_id})
        geaendert += 1
    return geaendert


def einstand_der_position(db: Session, tenant_id: str, position_id: str) -> Einstand:
    """Tatsaechlicher Einstandspreis einer Warenposition im Kalkulationsbezug ihres Artikels.

    Grundlage ist der Nettopreis der Position (Rabatt eingerechnet) und die ihr zugeordneten Anschaffungsnebenkosten
    desselben Belegs. ``PreisbezugNichtRechenbar``, wenn Artikel, Bezug oder Faktor fehlen.
    """
    pos = db.execute(text(
        "SELECT id, header_id, article_number, quantity, unit, unit_price, price_unit_quantity, discount_percent "
        "FROM domain_docflow.document_items WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": position_id}).mappings().first()
    if pos is None:
        raise PreisbezugNichtRechenbar(f"Belegposition {position_id} gibt es in diesem Mandanten nicht.")
    artikel_id, einheit = kalkulationsbezug(db, tenant_id, pos["article_number"])
    if einheit is None:
        raise PreisbezugNichtRechenbar(
            f"Position {position_id}: Artikel {pos['article_number'] or '(ohne)'} hat keinen Kalkulationspreisbezug.")
    preis = preis_der_position(dict(pos), rabatt=True)
    if preis is None:
        raise PreisbezugNichtRechenbar(f"Position {position_id} hat keinen Preis.")
    profil = StammUmrechnung(db, tenant_id, artikel_id, belegtag(db, tenant_id, pos["header_id"]))
    nebenkosten = [
        Nebenkosten(str(z["art"] or "nebenkosten"), Herkunft.TATSAECHLICH, pauschal=Decimal(str(z["betrag"])))
        for z in db.execute(text(
            "SELECT coalesce(nullif(metadata->>'standardrolle', ''), nullif(description, ''), article_number) AS art, "
            "line_total_net AS betrag FROM domain_docflow.document_items "
            "WHERE tenant_id = :t AND header_id = :h AND metadata->>'kategorie' = 'D' "
            "AND metadata->>'behandlung' = 'anschaffungsnebenkosten' AND metadata->>'bezug_position' = :p "
            "AND line_total_net IS NOT NULL ORDER BY line_number"),
            {"t": tenant_id, "h": pos["header_id"], "p": str(position_id)}).mappings()]
    menge = None
    if nebenkosten:
        faktor = profil.faktor(str(pos["unit"]), einheit)
        if faktor is None:
            raise PreisbezugNichtRechenbar(
                f"Position {position_id}: Menge in {pos['unit']} laesst sich nicht in {einheit} umrechnen.")
        menge = Decimal(str(pos["quantity"] or 0)) * faktor
    return einstandspreis(preis, einheit, nebenkosten, menge=menge, profil=profil)
