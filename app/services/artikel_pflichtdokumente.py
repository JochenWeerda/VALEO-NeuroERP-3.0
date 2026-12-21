"""Pflichtdokumente des Artikels und ihre Beilage zu Belegen (ADR artikelvarianten-katalogquellen-20261215, Punkt 31).

Sicherheitsdatenblatt, Gebrauchsanleitung, Kennzeichnung, Anwendungsbestimmungen und Gefahrgutangaben muss der
Anwender mit der Ware ohnehin bekommen. Sie liegen je Artikel als PDF unveraendert in
``domain_inventory.artikel_pflichtdokumente`` (Pruefsumme und Unveraenderlichkeit haelt die Datenbank) und gehen beim
Versand eines Belegs mit, dessen Positionen den Artikel tragen:

* je Artikel und Dokumentart laeuft eine Fassung; eine neue Fassung beendet die laufende am Vortag ihres Beginns;
* beigelegt wird die Fassung, die am Belegdatum gilt und deren ``beilage_belegarten`` die Belegart nennt;
* dieselbe Datei geht je Mail nur einmal mit (Pruefsumme), auch wenn mehrere Positionen sie tragen.

Logos und Werbematerial der Hersteller sind keine Pflichtdokumente und gehoeren nicht hierher (Punkt 31).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError

ARTEN = {"sicherheitsdatenblatt": "Sicherheitsdatenblatt", "gebrauchsanleitung": "Gebrauchsanleitung",
         "kennzeichnung": "Kennzeichnung", "anwendungsbestimmungen": "Anwendungsbestimmungen",
         "gefahrgut": "Gefahrgutangaben"}
#: Belegarten, denen ein Pflichtdokument beiliegen kann - die Ware geht an den Kunden.
BELEGARTEN = ("sales_offer", "sales_order", "sales_delivery", "sales_invoice", "sales_credit_memo")
_BELEGART_ANZEIGE = {"sales_offer": "Angebot", "sales_order": "Auftrag", "sales_delivery": "Lieferschein",
                     "sales_invoice": "Rechnung", "sales_credit_memo": "Gutschrift"}
MAX_BYTES = 10 * 1024 * 1024
#: Hoechstsumme der Beilagen je Mail (Belegdruck kommt hinzu); darueber wird nicht versandt statt gekuerzt.
MAX_BEILAGEN_BYTES = 20 * 1024 * 1024

_SPALTEN = ("id, artikel_id, dokumentart, bezeichnung, fassung, dateiname, groesse, sha256, gueltig_ab, gueltig_bis, "
            "beilage_belegarten, quelle, angelegt_von, angelegt_am")
_SQL_LISTE = ("SELECT " + _SPALTEN + " FROM domain_inventory.artikel_pflichtdokumente WHERE tenant_id = :t "
              "AND artikel_id = :a ORDER BY dokumentart, gueltig_ab DESC")
_SQL_LAUFEND = ("SELECT id, gueltig_ab FROM domain_inventory.artikel_pflichtdokumente WHERE tenant_id = :t "
                "AND artikel_id = :a AND dokumentart = :art AND gueltig_bis IS NULL FOR UPDATE")
_SQL_EINFUEGEN = (
    "INSERT INTO domain_inventory.artikel_pflichtdokumente (tenant_id, artikel_id, dokumentart, bezeichnung, fassung, "
    "dateiname, inhalt, groesse, sha256, gueltig_ab, beilage_belegarten, quelle, angelegt_von) VALUES (:t, :a, :art, "
    ":bez, :fassung, :name, :inhalt, :groesse, :s, :ab, :arten, :quelle, :akteur) RETURNING " + _SPALTEN)
_SQL_BEENDEN = ("UPDATE domain_inventory.artikel_pflichtdokumente SET gueltig_bis = :bis WHERE tenant_id = :t "
                "AND id = :id RETURNING " + _SPALTEN)
_SQL_BEILAGEN = (
    "SELECT d.id, a.article_number, d.dokumentart, d.dateiname, d.groesse, d.sha256 "
    "FROM domain_inventory.artikel_pflichtdokumente d JOIN domain_inventory.articles a "
    "ON a.id = d.artikel_id AND a.tenant_id = d.tenant_id "
    "WHERE d.tenant_id = :t AND a.article_number = ANY(:nummern) AND :belegart = ANY(d.beilage_belegarten) "
    "AND d.gueltig_ab <= :datum AND (d.gueltig_bis IS NULL OR d.gueltig_bis >= :datum) "
    "ORDER BY a.article_number, d.dokumentart")


@dataclass(frozen=True)
class Beilage:
    id: str
    artikel_nr: str
    dokumentart: str
    dateiname: str
    groesse: int
    sha256: str

    @property
    def anhangname(self) -> str:
        return f"{self.artikel_nr}_{self.dateiname}".replace("/", "-")


def _artikel(db: Session, tenant_id: str, artikel_id: str) -> None:
    if not db.execute(text("SELECT 1 FROM domain_inventory.articles WHERE tenant_id = :t AND id = :a"),
                      {"t": tenant_id, "a": artikel_id}).first():
        raise EntityNotFoundError("Artikel", artikel_id)


def _zeile(z: Any) -> dict[str, Any]:
    zeile = dict(z)
    zeile["dokumentart_anzeige"] = ARTEN.get(zeile["dokumentart"], zeile["dokumentart"])
    zeile["beilage_belegarten"] = list(zeile.get("beilage_belegarten") or [])
    zeile["beilage_anzeige"] = ", ".join(_BELEGART_ANZEIGE.get(b, b) for b in zeile["beilage_belegarten"])
    return zeile


def liste(db: Session, tenant_id: str, artikel_id: str) -> list[dict[str, Any]]:
    _artikel(db, tenant_id, artikel_id)
    return [_zeile(z) for z in db.execute(text(_SQL_LISTE), {"t": tenant_id, "a": artikel_id}).mappings()]


def _belegarten(werte: Optional[Iterable[str]]) -> list[str]:
    arten = list(dict.fromkeys(werte or ["sales_delivery"]))
    falsch = [b for b in arten if b not in BELEGARTEN]
    if falsch:
        raise ValidationFailedError(f"Beilage nur zu Verkaufsbelegen, nicht zu {', '.join(falsch)}.")
    if not arten:
        raise ValidationFailedError("Mindestens eine Belegart, der das Dokument beiliegt.")
    return arten


def hinterlegen(db: Session, tenant_id: str, artikel_id: str, dokumentart: str, inhalt: bytes, dateiname: str,
                akteur: str, *, bezeichnung: Optional[str] = None, fassung: Optional[str] = None,
                gueltig_ab: Optional[date] = None, beilage_belegarten: Optional[Iterable[str]] = None,
                quelle: Optional[str] = None) -> dict[str, Any]:
    """Neue Fassung hinterlegen; die laufende derselben Dokumentart endet am Vortag."""
    _artikel(db, tenant_id, artikel_id)
    if dokumentart not in ARTEN:
        raise ValidationFailedError(f"Unbekannte Dokumentart {dokumentart!r}. Erlaubt: {', '.join(ARTEN)}")
    if not inhalt.startswith(b"%PDF-"):
        raise ValidationFailedError("Pflichtdokumente werden als PDF hinterlegt.")
    if len(inhalt) > MAX_BYTES:
        raise ValidationFailedError("Das Dokument ist groesser als 10 MB.")
    name = (dateiname or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name.lower().endswith(".pdf") or len(name) > 255 or name == ".pdf":
        raise ValidationFailedError("Dateiname mit Endung .pdf angeben.")
    beginn = gueltig_ab or business_today()
    arten = _belegarten(beilage_belegarten)
    pruefsumme = hashlib.sha256(inhalt).hexdigest()
    if db.execute(text("SELECT 1 FROM domain_inventory.artikel_pflichtdokumente WHERE tenant_id = :t "
                       "AND artikel_id = :a AND dokumentart = :art AND sha256 = :s"),
                  {"t": tenant_id, "a": artikel_id, "art": dokumentart, "s": pruefsumme}).first():
        raise ValidationFailedError(f"Diese Datei ist als {ARTEN[dokumentart]} schon hinterlegt.")
    laufend = db.execute(text(_SQL_LAUFEND), {"t": tenant_id, "a": artikel_id, "art": dokumentart}).first()
    if laufend is not None:
        if laufend.gueltig_ab >= beginn:
            raise ValidationFailedError(
                f"Die laufende Fassung gilt ab {laufend.gueltig_ab:%d.%m.%Y}; die neue muss spaeter beginnen.")
        db.execute(text("UPDATE domain_inventory.artikel_pflichtdokumente SET gueltig_bis = :bis "
                        "WHERE tenant_id = :t AND id = :id"),
                   {"t": tenant_id, "id": laufend.id, "bis": beginn - timedelta(days=1)})
    try:
        with db.begin_nested():
            neu = db.execute(text(_SQL_EINFUEGEN),
                {"t": tenant_id, "a": artikel_id, "art": dokumentart,
                 "bez": (bezeichnung or "").strip() or ARTEN[dokumentart], "fassung": (fassung or "").strip() or None,
                 "name": name, "inhalt": inhalt, "groesse": len(inhalt), "s": pruefsumme, "ab": beginn,
                 "arten": arten, "quelle": (quelle or "").strip() or None, "akteur": akteur}).mappings().one()
    except IntegrityError as exc:
        raise ValidationFailedError(f"Pflichtdokument nicht gespeichert: {exc.orig}") from exc
    return _zeile(neu)


def beenden(db: Session, tenant_id: str, artikel_id: str, dokumentart: str,
            gueltig_bis: Optional[date] = None) -> dict[str, Any]:
    """Laufende Fassung beenden (z. B. Artikel ohne SDB-Pflicht); die Datei bleibt fuer versandte Belege erhalten."""
    _artikel(db, tenant_id, artikel_id)
    laufend = db.execute(text(_SQL_LAUFEND), {"t": tenant_id, "a": artikel_id, "art": dokumentart}).first()
    if laufend is None:
        raise ValidationFailedError(f"Keine laufende Fassung {ARTEN.get(dokumentart, dokumentart)} am Artikel.")
    ende = gueltig_bis or business_today()
    if ende < laufend.gueltig_ab:
        raise ValidationFailedError(f"Die Fassung beginnt erst am {laufend.gueltig_ab:%d.%m.%Y}.")
    zeile = db.execute(text(_SQL_BEENDEN),
                       {"t": tenant_id, "id": laufend.id, "bis": ende}).mappings().one()
    return _zeile(zeile)


def inhalt(db: Session, tenant_id: str, artikel_id: str, dokument_id: str) -> tuple[str, bytes]:
    zeile = db.execute(text("SELECT dateiname, inhalt FROM domain_inventory.artikel_pflichtdokumente "
                            "WHERE tenant_id = :t AND artikel_id = :a AND id = :id"),
                       {"t": tenant_id, "a": artikel_id, "id": dokument_id}).first()
    if zeile is None:
        raise EntityNotFoundError("Pflichtdokument", dokument_id)
    return zeile.dateiname, bytes(zeile.inhalt)


def beilagen(db: Session, tenant_id: str, belegart: str, belegdatum: date,
             artikelnummern: Iterable[str]) -> list[Beilage]:
    """Am Belegdatum geltende Pflichtdokumente der Positionsartikel, je Datei einmal."""
    nummern = sorted({n for n in artikelnummern if n})
    if belegart not in BELEGARTEN or not nummern:
        return []
    gesehen: set[str] = set()
    ergebnis: list[Beilage] = []
    for z in db.execute(text(_SQL_BEILAGEN), {"t": tenant_id, "nummern": nummern, "belegart": belegart,
                                              "datum": belegdatum}).mappings():
        if z["sha256"] in gesehen:
            continue
        gesehen.add(z["sha256"])
        ergebnis.append(Beilage(id=z["id"], artikel_nr=z["article_number"], dokumentart=z["dokumentart"],
                                dateiname=z["dateiname"], groesse=z["groesse"], sha256=z["sha256"]))
    return ergebnis


def beilagen_pruefen(beilagen_: list[Beilage]) -> Optional[str]:
    """Meldung, wenn die Beilagen zu gross fuer eine Mail sind - dann wird nicht ohne sie versandt."""
    summe = sum(b.groesse for b in beilagen_)
    if summe > MAX_BEILAGEN_BYTES:
        return (f"Pflichtdokumente zusammen {summe / 1048576:.1f} MB, hoechstens "
                f"{MAX_BEILAGEN_BYTES // 1048576} MB je Mail; Beleg teilen oder Dokumente verkleinern.")
    return None


def anhaenge(db: Session, tenant_id: str, beilagen_: list[Beilage]) -> list[tuple[str, bytes, str]]:
    """Dateien der Beilagen unveraendert als Mailanhaenge; die Pruefsumme wird vor dem Versand nachgerechnet."""
    if not beilagen_:
        return []
    zeilen = {z.id: bytes(z.inhalt) for z in db.execute(text(
        "SELECT id, inhalt FROM domain_inventory.artikel_pflichtdokumente WHERE tenant_id = :t AND id = ANY(:ids)"),
        {"t": tenant_id, "ids": [b.id for b in beilagen_]})}
    ergebnis = []
    for b in beilagen_:
        daten = zeilen.get(b.id)
        if daten is None or hashlib.sha256(daten).hexdigest() != b.sha256:
            raise ValidationFailedError(f"Pflichtdokument {b.anhangname} ist nicht lesbar oder veraendert.")
        ergebnis.append((b.anhangname, daten, "application/pdf"))
    return ergebnis
