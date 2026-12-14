"""Saatgut nach EH an Artikel, Partie und Belegposition (Spec preisbezug-saatguteinheiten-20261210, PR 4).

Verbindet den Rechenkern ``app/core/saatgut_einheiten.py`` mit dem Stamm:

* **Deklaration** des Artikels: ``articles.saatgut_koerner_je_eh`` und ``saatgut_kornbezug`` (physisch oder
  garantiert keimfaehig). Es gibt sie nur bei einem Artikel, dessen Bestand in EH gefuehrt wird (Mengeneinheitengruppe
  mit Bestandseinheit EH) - eine EH hat keine globale Kornzahl, sie haengt an Artikel, Zuechter und Verpackung.
* **Partie**: die Charge der Position (``inventory_lots``) mit gemessenem Nettogewicht je EH, Tausendkorngewicht und
  Keimfaehigkeit; fehlen TKG oder Keimfaehigkeit an der Charge, gelten die Werte der verbundenen Saatgutpartie.
  Gemessenes Netto hat Vorrang. EH -> kg gilt nur fuer diese Partie, nie fuer den Artikel (Regel 6).
* **Gebinde** (Sack, Big Bag, Palette) laufen ueber den Mengeneinheitenstamm wie beim Preisbezug
  (``StammUmrechnung``) - kein zweiter Gebindeweg.
* **Abbild an der Position** (``document_items.saatgut``): Menge in der Bestandseinheit, EH, Gewicht ergaenzend,
  garantiert keimfaehige Koerner, Partie und Rechenweg. Neu gerechnet, solange der Beleg bearbeitbar ist; ab der
  Buchung sperrt die Datenbank (Regel 7).

Bei klassischem Z-Saatgetreide (Bestand in kg, ohne Deklaration) ist die Menge das Gewicht; Kornzahl, TKG und
Keimfaehigkeit sind dafuer nicht noetig. Ein fehlender Wert sperrt nie den Beleg: das Abbild nennt, was fehlt.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.agrar_units import ArtikelEinheiten, normalisiere
from app.core.saatgut_einheiten import Kornbezug, SaatgutEH, saatgutmenge
from app.services.preisbezug_position import StammUmrechnung

SAATGUT_VERSION = "saatgut-1"
_EH = "einheit"


def _zahl(wert: Optional[Decimal]) -> Optional[str]:
    return None if wert is None else format(Decimal(wert).normalize(), "f")


# ── Stamm ──────────────────────────────────────────────────────────────────

def bestandseinheit_der_gruppe(db: Session, tenant_id: str, gruppe_id: Optional[str]) -> Optional[str]:
    if not gruppe_id:
        return None
    return db.execute(text(
        "SELECT bestand_einheit FROM domain_shared.artikel_mengeneinheitengruppen WHERE id = :g AND tenant_id = :t"),
        {"g": gruppe_id, "t": tenant_id}).scalar()


def deklaration_pruefen(db: Session, tenant_id: str, gruppe_id: Optional[str], koerner_je_eh: Optional[int],
                        kornbezug: Optional[str]) -> tuple[Optional[int], Optional[str]]:
    """Kornzahl je EH und Kornbezug: beide oder keiner, nur bei Bestand in EH. Liefert die gespeicherten Werte."""
    bezug = (kornbezug or "").strip().lower() or None
    if koerner_je_eh is None and bezug is None:
        return None, None
    if koerner_je_eh is None or bezug is None:
        raise HTTPException(status_code=422, detail="Kornzahl je EH und Kornbezug gehoeren zusammen (beide oder keiner).")
    if bezug not in {k.value for k in Kornbezug}:
        raise HTTPException(status_code=422, detail=f"Kornbezug {kornbezug} ist weder physisch noch keimfaehig.")
    if koerner_je_eh <= 0:
        raise HTTPException(status_code=422, detail="Kornzahl je EH muss positiv sein.")
    einheit = bestandseinheit_der_gruppe(db, tenant_id, gruppe_id)
    if einheit is None or normalisiere(einheit) != _EH:
        raise HTTPException(status_code=422, detail=(
            "Eine Kornzahl je EH gibt es nur bei Bestand in EH (Mengeneinheitengruppe mit Bestandseinheit EH)."))
    return koerner_je_eh, bezug


@dataclass(frozen=True)
class SaatgutArtikel:
    artikel_id: str
    bestandseinheit: str
    deklaration: Optional[SaatgutEH]


def saatgut_artikel(db: Session, tenant_id: str, artikel: Optional[str]) -> Optional[SaatgutArtikel]:
    """Artikel zur Nummer oder ID mit Bestandseinheit seiner Gruppe; ``None`` ohne Artikel oder ohne Gruppe."""
    if not (artikel or "").strip():
        return None
    zeile = db.execute(text(
        "SELECT a.id::text AS id, g.bestand_einheit, a.saatgut_koerner_je_eh, a.saatgut_kornbezug "
        "FROM domain_inventory.articles a JOIN domain_shared.artikel_mengeneinheitengruppen g "
        "  ON g.id = a.mengeneinheitengruppe_id AND g.tenant_id = a.tenant_id "
        "WHERE a.tenant_id = :t AND a.deleted_at IS NULL AND (a.article_number = :a OR a.id::text = :a) "
        "ORDER BY (a.article_number = :a) DESC LIMIT 1"), {"t": tenant_id, "a": str(artikel).strip()}).mappings().first()
    if zeile is None or not zeile["bestand_einheit"]:
        return None
    deklaration = (SaatgutEH(int(zeile["saatgut_koerner_je_eh"]), Kornbezug(zeile["saatgut_kornbezug"]))
                   if zeile["saatgut_koerner_je_eh"] else None)
    return SaatgutArtikel(zeile["id"], str(zeile["bestand_einheit"]), deklaration)


@dataclass(frozen=True)
class Partie:
    charge: str
    tkg_gramm: Optional[Decimal]
    keimfaehigkeit_prozent: Optional[Decimal]
    netto_kg_je_eh: Optional[Decimal]
    saatgut_partie: Optional[str]


def partie_der_position(db: Session, tenant_id: str, artikel_id: str, batch_id: Optional[str],
                        charge: Optional[str]) -> Optional[Partie]:
    """Charge der Position (per ID oder Chargennummer am Artikel) mit Werten, ergaenzt aus der Saatgutpartie."""
    if not (batch_id or charge):
        return None
    zeile = db.execute(text(
        "SELECT l.lot_number, l.netto_kg_je_eh, coalesce(l.tkg_gramm, p.tkg_gramm) AS tkg_gramm, "
        "       coalesce(l.keimfaehigkeit_prozent, p.keimfaehigkeit_prozent) AS keimfaehigkeit_prozent, "
        "       p.partie_nr "
        "FROM domain_inventory.inventory_lots l "
        "LEFT JOIN domain_agrar.saatgut_partien p ON p.id = l.saatgut_partie_id AND p.tenant_id = l.tenant_id "
        "WHERE l.tenant_id = :t AND l.article_id = :a AND (l.id = :b OR (:c <> '' AND l.lot_number = :c)) "
        "ORDER BY (l.id = :b) DESC LIMIT 1"),
        {"t": tenant_id, "a": artikel_id, "b": batch_id or "", "c": (charge or "").strip()}).mappings().first()
    if zeile is None:
        return None
    return Partie(str(zeile["lot_number"]).strip(), zeile["tkg_gramm"], zeile["keimfaehigkeit_prozent"],
                  zeile["netto_kg_je_eh"], zeile["partie_nr"])


def neueste_partie(db: Session, tenant_id: str, artikel_id: str) -> Optional[Partie]:
    """Juengste Charge des Artikels mit Partiewerten (Netto je EH oder TKG), Bestand vor leer.

    Vorbelegung fuer die Saatgutberatung, wenn keine Partie genannt ist: verbundene Daten werden vorbelegt,
    die Beratung nennt die Partie, damit niemand raten muss, woher das Gewicht kommt.
    """
    zeile = db.execute(text(
        "SELECT l.lot_number FROM domain_inventory.inventory_lots l "
        "LEFT JOIN domain_agrar.saatgut_partien p ON p.id = l.saatgut_partie_id AND p.tenant_id = l.tenant_id "
        "WHERE l.tenant_id = :t AND l.article_id = :a "
        "  AND (l.netto_kg_je_eh IS NOT NULL OR coalesce(l.tkg_gramm, p.tkg_gramm) IS NOT NULL) "
        "ORDER BY (coalesce(l.current_qty, 0) > 0) DESC, l.received_at DESC NULLS LAST, l.created_at DESC NULLS LAST "
        "LIMIT 1"), {"t": tenant_id, "a": artikel_id}).scalar()
    return None if zeile is None else partie_der_position(db, tenant_id, artikel_id, None, str(zeile))


# ── Position ───────────────────────────────────────────────────────────────

def _ohne(grund: str) -> dict[str, Any]:
    return {"version": SAATGUT_VERSION, "grund": grund}


def abbild_der_position(db: Session, tenant_id: str, pos: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Saatgutabbild einer Position - ``None``, wenn der Artikel kein Saatgut nach EH oder Gewicht mit Partie ist."""
    artikel = saatgut_artikel(db, tenant_id, pos.get("article_number"))
    if artikel is None:
        return None
    basis = normalisiere(artikel.bestandseinheit)
    partie = partie_der_position(db, tenant_id, artikel.artikel_id, pos.get("batch_id"), pos.get("charge"))
    if artikel.deklaration is None and (basis == _EH or partie is None):
        return None  # weder EH-Saatgut noch Partie mit Saatgutwerten: kein Saatgutfall
    if pos.get("quantity") is None or not (pos.get("unit") or "").strip():
        return _ohne("Position ohne Menge oder Einheit")
    menge, einheit = Decimal(str(pos["quantity"])), str(pos["unit"]).strip()
    faktor = StammUmrechnung(db, tenant_id, artikel.artikel_id).faktor(einheit, artikel.bestandseinheit)
    if faktor is None:
        return _ohne(f"{einheit} laesst sich nicht in die Bestandseinheit {artikel.bestandseinheit} umrechnen "
                     "(Gebindefaktor fehlt)")
    bestand = menge * faktor
    try:
        ergebnis = saatgutmenge(
            ArtikelEinheiten(basis_einheit=basis), bestand, basis, deklaration=artikel.deklaration,
            charge=partie.charge if partie else None,
            tkg_gramm=partie.tkg_gramm if partie else None,
            keimfaehigkeit_prozent=partie.keimfaehigkeit_prozent if partie else None,
            netto_kg_je_eh=partie.netto_kg_je_eh if partie else None)
    except ValueError as fehler:
        return _ohne(str(fehler))
    abbild: dict[str, Any] = {
        "version": SAATGUT_VERSION,
        "bestandseinheit": artikel.bestandseinheit,
        "menge": _zahl(menge), "einheit": einheit, "faktor": _zahl(faktor),
        "eh": _zahl(ergebnis.eh),
        "kg": _zahl(ergebnis.kg),
        "dt": _zahl(None if ergebnis.kg is None else ergebnis.kg / 100),
        "garantierte_keimfaehige_koerner": _zahl(ergebnis.garantierte_keimfaehige_koerner),
    }
    if artikel.deklaration is not None:
        abbild["deklaration"] = {"koerner_je_eh": artikel.deklaration.koerner_je_eh,
                                 "kornbezug": artikel.deklaration.bezug.value}
    if partie is not None:
        abbild["partie"] = {"charge": partie.charge, "saatgutpartie": partie.saatgut_partie,
                            "tkg_gramm": _zahl(partie.tkg_gramm),
                            "keimfaehigkeit_prozent": _zahl(partie.keimfaehigkeit_prozent),
                            "netto_kg_je_eh": _zahl(partie.netto_kg_je_eh)}
    if basis == _EH and ergebnis.kg is None:  # EH bleibt fuehrend; das Gewicht ergaenzt nur (Regel 6)
        abbild["hinweis"] = "Gewicht offen: " + (
            "die Position nennt keine Partie (Charge)." if partie is None else
            "die Partie nennt weder Nettogewicht je EH noch TKG"
            + (" mit Keimfaehigkeit." if artikel.deklaration and artikel.deklaration.bezug == Kornbezug.KEIMFAEHIG
               else "."))
    return abbild


def schreibe_saatgut(db: Session, tenant_id: str, header_id: str) -> int:
    """Saatgutabbilder aller Positionen eines bearbeitbaren Belegs neu rechnen; Zahl der geaenderten Positionen.

    Ein gebuchter Beleg wird nicht angefasst (die Datenbank wuerde es ablehnen); unveraenderte Abbilder werden nicht
    geschrieben, damit eine Wiederholung nichts aendert.
    """
    if db.execute(text("SELECT domain_docflow.gebinde_position_gebucht(:h, :t)"),
                  {"h": header_id, "t": tenant_id}).scalar():
        return 0
    zeilen = db.execute(text(
        "SELECT id, article_number, quantity, unit, batch_id, charge, saatgut FROM domain_docflow.document_items "
        "WHERE tenant_id = :t AND header_id = :h"), {"t": tenant_id, "h": header_id}).mappings().all()
    geaendert = 0
    for zeile in zeilen:
        neu = abbild_der_position(db, tenant_id, dict(zeile))
        if neu == zeile["saatgut"]:
            continue
        db.execute(text("UPDATE domain_docflow.document_items SET saatgut = CAST(:j AS jsonb) "
                        "WHERE id = :id AND tenant_id = :t"),
                   {"j": None if neu is None else json.dumps(neu), "id": zeile["id"], "t": tenant_id})
        geaendert += 1
    return geaendert
