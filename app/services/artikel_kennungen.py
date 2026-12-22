"""Kennungen des Artikels (ADR artikelvarianten-katalogquellen-20261215, Punkt 8; Schritt A1).

Je Artikel beliebig viele Kennungen: GTIN/EAN (mehrere je Artikel und je Verpackungseinheit), Herstellernummer,
BVL-Kennnummer (Pflanzenschutz), STV-Zahlencode (Sorte), Sonstige. Eine GTIN gehoert im Mandanten genau einem
Artikel; die Pruefziffer prueft schon dieser Dienst verstaendlich, die Datenbank haelt dieselbe Regel
(``domain_inventory.gtin_gueltig``). Eine Kennung wird nicht geloescht, sondern mit ``gueltig_bis`` beendet - Belege
und Scans der Vergangenheit bleiben nachvollziehbar.

``artikel_zu_code`` ist die eine Suche nach einem Code (Scanner, Artikelsuche, Belegerfassung): aktive Kennungen
aller Typen, dann die Artikelnummer.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError

TYPEN = ("gtin", "herstellernummer", "bvl_kennnummer", "stv_zahlencode", "sonstige")
TYP_ANZEIGE = {"gtin": "GTIN/EAN", "herstellernummer": "Herstellernummer", "bvl_kennnummer": "BVL-Kennnummer",
               "stv_zahlencode": "STV-Zahlencode", "sonstige": "Sonstige"}

_SPALTEN = ("id, artikel_id, typ, code, mengeneinheit, aussteller_nr, hauptkennung, gueltig_ab, gueltig_bis, "
            "bemerkung, angelegt_von, angelegt_am")
_SQL_LISTE = ("SELECT " + _SPALTEN + " FROM domain_inventory.artikel_kennungen WHERE tenant_id = :t "
              "AND artikel_id = :a ORDER BY typ, hauptkennung DESC, code")
_SQL_EINE = "SELECT " + _SPALTEN + " FROM domain_inventory.artikel_kennungen WHERE tenant_id = :t AND id = :id"
_AKTIV = "(gueltig_ab IS NULL OR gueltig_ab <= :heute) AND (gueltig_bis IS NULL OR gueltig_bis >= :heute)"
_SQL_CODE = ("SELECT artikel_id, typ, mengeneinheit FROM domain_inventory.artikel_kennungen "
             "WHERE tenant_id = :t AND code = :c AND " + _AKTIV
             + " ORDER BY (typ = 'gtin') DESC, hauptkennung DESC, id LIMIT 1")

_SQL_KENNUNG = ("SELECT code FROM domain_inventory.artikel_kennungen WHERE tenant_id = :t AND artikel_id = :a "
                "AND typ = :typ AND " + _AKTIV + " ORDER BY hauptkennung DESC, angelegt_am, id LIMIT 1")


def gtin_gueltig(code: str) -> bool:
    """GTIN-8/12/13/14 mit Pruefziffer (Modulo 10, Gewichte 3 und 1 von rechts)."""
    if not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return False
    ziffern = [int(z) for z in code.zfill(14)]
    summe = sum(z * (3 if i % 2 == 0 else 1) for i, z in enumerate(ziffern[:13]))
    return (10 - summe % 10) % 10 == ziffern[13]


def _artikel(db: Session, tenant_id: str, artikel_id: str) -> None:
    if not db.execute(text("SELECT 1 FROM domain_inventory.articles WHERE tenant_id = :t AND id = :a"),
                      {"t": tenant_id, "a": artikel_id}).first():
        raise EntityNotFoundError("Artikel", artikel_id)


def liste(db: Session, tenant_id: str, artikel_id: str) -> list[dict[str, Any]]:
    _artikel(db, tenant_id, artikel_id)
    return [dict(z) for z in db.execute(text(_SQL_LISTE), {"t": tenant_id, "a": artikel_id}).mappings()]


def anlegen(db: Session, tenant_id: str, artikel_id: str, typ: str, code: str, akteur: str, *,
            mengeneinheit: Optional[str] = None, aussteller_nr: Optional[str] = None, hauptkennung: bool = False,
            gueltig_ab: Optional[date] = None, gueltig_bis: Optional[date] = None,
            bemerkung: Optional[str] = None) -> dict[str, Any]:
    _artikel(db, tenant_id, artikel_id)
    if typ not in TYPEN:
        raise ValidationFailedError(f"Unbekannte Kennungsart {typ!r}. Erlaubt: {', '.join(TYPEN)}")
    code = "".join((code or "").split()) if typ == "gtin" else (code or "").strip()
    if not code:
        raise ValidationFailedError("Die Kennung ist leer.")
    formen = [code]
    if typ == "gtin":
        from app.services.scancode import gtin_formen, lesen

        # Mit dem Handscanner erfasst: Strichcode, GS1-Datenmatrix oder QR-Code (GS1 Digital Link). Gespeichert wird
        # die GTIN darin, ein eingetippter Strichcode so, wie er auf der Ware steht.
        scan = lesen(code)
        if scan.gtin is None:
            raise ValidationFailedError(f"{code} ist keine gueltige GTIN (8, 12, 13 oder 14 Ziffern mit Pruefziffer).")
        formen = gtin_formen(scan.gtin)
        code = code if code in formen else formen[-1]
    if hauptkennung and typ != "gtin":
        raise ValidationFailedError("Haupt-GTIN kann nur eine GTIN sein.")
    if gueltig_ab and gueltig_bis and gueltig_bis < gueltig_ab:
        raise ValidationFailedError("Gueltig bis liegt vor gueltig ab.")
    if typ == "gtin":
        fremd = db.execute(text(
            "SELECT a.article_number FROM domain_inventory.artikel_kennungen k JOIN domain_inventory.articles a "
            "ON a.id = k.artikel_id AND a.tenant_id = k.tenant_id WHERE k.tenant_id = :t AND k.typ = 'gtin' "
            "AND k.code = ANY(:formen) LIMIT 1"), {"t": tenant_id, "formen": formen}).scalar()
        if fremd is not None:
            raise ValidationFailedError(f"Die GTIN {code} ist schon dem Artikel {fremd} zugeordnet.")
    if hauptkennung:
        db.execute(text("UPDATE domain_inventory.artikel_kennungen SET hauptkennung = false "
                        "WHERE tenant_id = :t AND artikel_id = :a AND hauptkennung"), {"t": tenant_id, "a": artikel_id})
    elif typ == "gtin" and not db.execute(text(
            "SELECT 1 FROM domain_inventory.artikel_kennungen WHERE tenant_id = :t AND artikel_id = :a "
            "AND hauptkennung"), {"t": tenant_id, "a": artikel_id}).first():
        hauptkennung = True  # die erste GTIN eines Artikels ist seine Haupt-GTIN
    try:
        with db.begin_nested():
            neu = db.execute(text(
                "INSERT INTO domain_inventory.artikel_kennungen (tenant_id, artikel_id, typ, code, mengeneinheit, "
                "aussteller_nr, hauptkennung, gueltig_ab, gueltig_bis, bemerkung, angelegt_von) "
                "VALUES (:t, :a, :typ, :c, :me, :aus, :haupt, :ab, :bis, :bem, :von) RETURNING id"),
                {"t": tenant_id, "a": artikel_id, "typ": typ, "c": code, "me": (mengeneinheit or "").strip() or None,
                 "aus": (aussteller_nr or "").strip() or None, "haupt": hauptkennung, "ab": gueltig_ab,
                 "bis": gueltig_bis, "bem": bemerkung, "von": akteur}).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError(f"Die Kennung {code} ({TYP_ANZEIGE[typ]}) gibt es am Artikel schon.") from exc
    return dict(db.execute(text(_SQL_EINE), {"t": tenant_id, "id": neu}).mappings().one())


def beenden(db: Session, tenant_id: str, kennung_id: str, gueltig_bis: Optional[date] = None) -> dict[str, Any]:
    """Beendet eine Kennung zum Stichtag (Standard: heute); eine beendete Haupt-GTIN gibt die Hauptrolle ab."""
    zeile = db.execute(text(_SQL_EINE), {"t": tenant_id, "id": kennung_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Kennung", kennung_id)
    bis = gueltig_bis or business_today()
    if zeile["gueltig_ab"] and bis < zeile["gueltig_ab"]:
        raise ValidationFailedError("Das Ende liegt vor dem Beginn der Kennung.")
    if zeile["gueltig_bis"] is not None and zeile["gueltig_bis"] <= bis:
        raise ValidationFailedError("Die Kennung ist zu diesem Tag schon beendet.")
    db.execute(text("UPDATE domain_inventory.artikel_kennungen SET gueltig_bis = :bis, hauptkennung = false "
                    "WHERE tenant_id = :t AND id = :id"), {"bis": bis, "t": tenant_id, "id": kennung_id})
    return dict(db.execute(text(_SQL_EINE), {"t": tenant_id, "id": kennung_id}).mappings().one())


def artikel_zu_code(db: Session, tenant_id: str, code: str, stichtag: Optional[date] = None
                    ) -> Optional[dict[str, Any]]:
    """Artikel zu einem gescannten oder eingegebenen Code: aktive Kennung (GTIN zuerst), sonst die Artikelnummer.

    Der Code darf ein Strichcode, ein GS1-Code (Datenmatrix, GS1-128) oder ein QR-Code als GS1 Digital Link sein
    (``scancode.lesen``); gesucht wird die GTIN in allen gaengigen Laengen, dann der Code selbst.
    Liefert ``artikel_id``, ``typ`` (``artikelnummer`` beim Nummerntreffer), ``mengeneinheit`` (Verpackungs-GTIN) und
    ``charge`` (aus dem Code, sonst ``None``).
    """
    from app.services.scancode import lesen  # liest GTIN mit gtin_gueltig aus diesem Modul

    scan = lesen(code)
    if not scan.kandidaten:
        return None
    heute = stichtag or business_today()
    for kandidat in scan.kandidaten:
        treffer = db.execute(text(_SQL_CODE), {"t": tenant_id, "c": kandidat, "heute": heute}).mappings().first()
        if treffer is not None:
            return {**dict(treffer), "charge": scan.charge}
    artikel_id = db.execute(text("SELECT id FROM domain_inventory.articles WHERE tenant_id = :t "
                                 "AND article_number = :c"), {"t": tenant_id, "c": scan.kandidaten[-1]}).scalar()
    return {"artikel_id": artikel_id, "typ": "artikelnummer", "mengeneinheit": None, "charge": None} if artikel_id else None


def kennung_von(db: Session, tenant_id: str, artikel_id: str, typ: str, stichtag: Optional[date] = None
                ) -> Optional[str]:
    """Erste aktive Kennung eines Typs am Artikel (z. B. die BVL-Kennnummer fuer die Pflanzenschutz-Fristen)."""
    return db.execute(text(_SQL_KENNUNG),
        {"t": tenant_id, "a": artikel_id, "typ": typ, "heute": stichtag or business_today()}).scalar()
