"""Saatgutpartien: Anlage, Aufbereitung, Anerkennung, Sperre (Schritt S1b, 17.12.2026).

Bisher lagen Partien in einem Stub mit Speicher-Rueckfall: scheiterte die Datenbank, meldete die Anlage trotzdem 201
und die Liste las einen prozessweiten Zwischenspeicher - mit den Partien aller Mandanten. Die Anerkennung liess sich
mit leerer Nummer setzen und jederzeit ueberschreiben. Jetzt fuehrt allein die Datenbank (Regeln und Trigger in
``saatgut_partie_anerkennung_20261217``); dieser Dienst prueft fachlich vorab und meldet klar.

Die Anerkennungsnummer ist die kennzeichnende Nummer anerkannten Saatguts in der Aufzeichnung nach SaatAufzV
(``app.services.saatgut_aufzeichnungen``) - sie bleibt deshalb, wie sie erteilt wurde.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError

STATUS = ("ANBAU", "ERNTE", "AUFBEREITUNG", "ANERKANNT", "ABGELEHNT", "VERKAUFT", "GESPERRT")
#: Kategorien nach Saatgutverkehrsrecht: Vorstufen-, Basis-, Z-Saatgut (Z1-Z3, ZA), Standard-, Handels-, Behelfssaatgut.
KATEGORIEN = ("BS", "VS", "Z1", "Z2", "Z3", "ZA", "Z", "ST", "HS", "BH")
#: Status, die ueber "Aendern" gesetzt werden duerfen; ANERKANNT nur ueber die Anerkennung.
_AENDERBAR = tuple(s for s in STATUS if s != "ANERKANNT")
#: Nach der Anerkennung geht es nur noch zu Verkauf oder Sperre.
_NACH_ANERKENNUNG = ("ANERKANNT", "VERKAUFT", "GESPERRT")
_NICHT_ANERKENNBAR = ("ANERKANNT", "ABGELEHNT", "VERKAUFT", "GESPERRT")
_WERTE = ("keimfaehigkeit_prozent", "sortenreinheit_prozent", "tkg_gramm", "saatgutmenge_kg")
MAX_ZEILEN = 500

_SPALTEN = ("id, partie_nr, sorte_bezeichnung, art_code, z_stufe, vermehrungsbetrieb, anbauflaeche_ha, "
            "saatgutmenge_kg, keimfaehigkeit_prozent, sortenreinheit_prozent, tkg_gramm, anerkennungsnr, "
            "anerkennungsdatum, status, erstellt_am")
_SQL_LISTE = ("SELECT " + _SPALTEN + " FROM domain_agrar.saatgut_partien WHERE tenant_id = :t "  # nosec B608
              "AND (CAST(:art AS text) IS NULL OR art_code = :art) "
              "AND (CAST(:kategorie AS text) IS NULL OR z_stufe = :kategorie) "
              "AND (CAST(:status AS text) IS NULL OR status = :status) "
              "ORDER BY erstellt_am DESC, partie_nr LIMIT :limit")
_SQL_EINE = "SELECT " + _SPALTEN + " FROM domain_agrar.saatgut_partien WHERE tenant_id = :t AND id = :id"  # nosec B608
_SQL_SPERRE_NUMMER = "SELECT pg_advisory_xact_lock(hashtext(:t || '/saatgut_partie_nr'))"
_SQL_LETZTE_NUMMER = ("SELECT max(substring(partie_nr FROM '^SZ-[0-9]{4}-([0-9]+)$')::int) "
                      "FROM domain_agrar.saatgut_partien WHERE tenant_id = :t AND partie_nr LIKE :muster")
_SQL_EINFUEGEN = (
    "INSERT INTO domain_agrar.saatgut_partien (id, tenant_id, partie_nr, sorte_bezeichnung, art_code, z_stufe, "
    "vermehrungsbetrieb, anbauflaeche_ha, saatgutmenge_kg, keimfaehigkeit_prozent, sortenreinheit_prozent, tkg_gramm, "
    "status, erstellt_am) VALUES (gen_random_uuid()::text, :t, :nr, :sorte, :art, :kategorie, :betrieb, :ha, :kg, "
    ":keim, :rein, :tkg, :status, now()) RETURNING id")
_SQL_AENDERN = ("UPDATE domain_agrar.saatgut_partien SET status = :status, keimfaehigkeit_prozent = :keim, "
                "sortenreinheit_prozent = :rein, tkg_gramm = :tkg, saatgutmenge_kg = :kg "
                "WHERE tenant_id = :t AND id = :id")
_SQL_ANERKENNEN = ("UPDATE domain_agrar.saatgut_partien SET anerkennungsnr = :nr, anerkennungsdatum = :datum, "
                   "status = 'ANERKANNT' WHERE tenant_id = :t AND id = :id AND anerkennungsnr IS NULL")
_SQL_STATISTIK = ("SELECT count(*) AS partien, coalesce(sum(saatgutmenge_kg), 0) AS kg, "
                  "coalesce(sum(anbauflaeche_ha), 0) AS ha FROM domain_agrar.saatgut_partien WHERE tenant_id = :t")
_SQL_JE_KATEGORIE = ("SELECT z_stufe, count(*) AS n FROM domain_agrar.saatgut_partien WHERE tenant_id = :t "
                     "GROUP BY z_stufe ORDER BY z_stufe")


def _text(wert: Optional[str], name: str, laenge: int = 120) -> str:
    wert = (wert or "").strip()
    if not wert:
        raise ValidationFailedError(f"{name} fehlt.")
    if len(wert) > laenge:
        raise ValidationFailedError(f"{name} ist laenger als {laenge} Zeichen.")
    return wert


def _prozent(wert: Optional[Decimal], name: str) -> Optional[Decimal]:
    if wert is not None and not Decimal(0) <= wert <= Decimal(100):
        raise ValidationFailedError(f"{name} liegt nicht zwischen 0 und 100 %.")
    return wert


def _nicht_negativ(wert: Optional[Decimal], name: str) -> Optional[Decimal]:
    if wert is not None and wert < 0:
        raise ValidationFailedError(f"{name} ist negativ.")
    return wert


def liste(db: Session, tenant_id: str, *, art: Optional[str] = None, kategorie: Optional[str] = None,
          status: Optional[str] = None, limit: int = MAX_ZEILEN) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_LISTE), {
        "t": tenant_id, "art": art, "kategorie": kategorie, "status": status,
        "limit": max(1, min(limit, MAX_ZEILEN))}).mappings()]


def lesen(db: Session, tenant_id: str, partie_id: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_EINE), {"t": tenant_id, "id": partie_id}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Saatgutpartie", partie_id)
    return dict(zeile)


def _naechste_nummer(db: Session, tenant_id: str) -> str:
    """SZ-JJJJ-NNNNN je Mandant und Jahr; die Sperre haelt zwei gleichzeitige Anlagen auseinander."""
    jahr = business_today().year
    db.execute(text(_SQL_SPERRE_NUMMER), {"t": tenant_id})
    letzte = db.execute(text(_SQL_LETZTE_NUMMER), {"t": tenant_id, "muster": f"SZ-{jahr}-%"}).scalar() or 0
    return f"SZ-{jahr}-{letzte + 1:05d}"


def anlegen(db: Session, tenant_id: str, *, sorte_bezeichnung: str, art_code: str, z_stufe: str,
            vermehrungsbetrieb: str, anbauflaeche_ha: Decimal, saatgutmenge_kg: Decimal,
            partie_nr: Optional[str] = None, keimfaehigkeit_prozent: Optional[Decimal] = None,
            sortenreinheit_prozent: Optional[Decimal] = None, tkg_gramm: Optional[Decimal] = None,
            status: str = "ANBAU") -> dict[str, Any]:
    if z_stufe not in KATEGORIEN:
        raise ValidationFailedError(f"Unbekannte Kategorie {z_stufe!r}. Erlaubt: {', '.join(KATEGORIEN)}")
    if status not in _AENDERBAR:
        raise ValidationFailedError("Eine Partie beginnt nicht anerkannt; die Anerkennung wird eigens erfasst."
                                    if status == "ANERKANNT" else f"Unbekannter Status {status!r}.")
    if tkg_gramm is not None and tkg_gramm <= 0:
        raise ValidationFailedError("TKG muss groesser als 0 sein.")
    werte = {
        "t": tenant_id, "sorte": _text(sorte_bezeichnung, "Sortenbezeichnung"), "art": _text(art_code, "Art", 60),
        "kategorie": z_stufe, "betrieb": _text(vermehrungsbetrieb, "Vermehrungsbetrieb", 200),
        "ha": _nicht_negativ(anbauflaeche_ha, "Anbauflaeche"), "kg": _nicht_negativ(saatgutmenge_kg, "Saatgutmenge"),
        "keim": _prozent(keimfaehigkeit_prozent, "Keimfaehigkeit"),
        "rein": _prozent(sortenreinheit_prozent, "Sortenreinheit"), "tkg": tkg_gramm, "status": status,
        "nr": _text(partie_nr, "Partienummer", 60) if partie_nr else _naechste_nummer(db, tenant_id),
    }
    try:
        with db.begin_nested():
            neu = db.execute(text(_SQL_EINFUEGEN), werte).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError(f"Partienummer {werte['nr']} ist bereits vergeben.") from exc
    return lesen(db, tenant_id, neu)


def aendern(db: Session, tenant_id: str, partie_id: str, **aenderung: Any) -> dict[str, Any]:
    """Status und Laborwerte; Sorte, Art, Kategorie und Anerkennung nicht."""
    unbekannt = set(aenderung) - {"status", *_WERTE}
    if unbekannt:
        raise ValidationFailedError(f"Nicht aenderbar: {', '.join(sorted(unbekannt))}")
    alt = lesen(db, tenant_id, partie_id)
    neu = {**{k: alt[k] for k in ("status", *_WERTE)}, **{k: v for k, v in aenderung.items() if v is not None}}
    if neu["status"] != alt["status"]:
        if neu["status"] not in _AENDERBAR:
            raise ValidationFailedError("ANERKANNT setzt nur die Anerkennung." if neu["status"] == "ANERKANNT"
                                       else f"Unbekannter Status {neu['status']!r}.")
        if alt["anerkennungsnr"] and neu["status"] not in _NACH_ANERKENNUNG:
            raise ValidationFailedError("Eine anerkannte Partie wird nur noch verkauft oder gesperrt.")
    if neu["tkg_gramm"] is not None and neu["tkg_gramm"] <= 0:
        raise ValidationFailedError("TKG muss groesser als 0 sein.")
    db.execute(text(_SQL_AENDERN), {
        "t": tenant_id, "id": partie_id, "status": neu["status"],
        "keim": _prozent(neu["keimfaehigkeit_prozent"], "Keimfaehigkeit"),
        "rein": _prozent(neu["sortenreinheit_prozent"], "Sortenreinheit"), "tkg": neu["tkg_gramm"],
        "kg": _nicht_negativ(neu["saatgutmenge_kg"], "Saatgutmenge")})
    return lesen(db, tenant_id, partie_id)


def anerkennen(db: Session, tenant_id: str, partie_id: str, anerkennungsnr: str,
               anerkennungsdatum: Optional[date] = None) -> dict[str, Any]:
    """Erteilte Anerkennung der Anerkennungsstelle festhalten - einmal, mit Nummer und Datum."""
    alt = lesen(db, tenant_id, partie_id)
    if alt["anerkennungsnr"]:
        raise ValidationFailedError(f"Die Partie ist bereits anerkannt ({alt['anerkennungsnr']}).")
    if alt["status"] in _NICHT_ANERKENNBAR:
        raise ValidationFailedError(f"Eine Partie im Status {alt['status']} wird nicht anerkannt.")
    tag = anerkennungsdatum or business_today()
    if tag > business_today():
        raise ValidationFailedError("Das Anerkennungsdatum liegt in der Zukunft.")
    db.execute(text(_SQL_ANERKENNEN), {"t": tenant_id, "id": partie_id, "datum": tag,
                                       "nr": _text(anerkennungsnr, "Anerkennungsnummer", 60)})
    return lesen(db, tenant_id, partie_id)


def statistik(db: Session, tenant_id: str) -> dict[str, Any]:
    summe = db.execute(text(_SQL_STATISTIK), {"t": tenant_id}).mappings().one()
    return {"total_partien": int(summe["partien"]), "total_kg": float(summe["kg"]), "total_ha": float(summe["ha"]),
            "nach_z_stufe": {z["z_stufe"]: int(z["n"]) for z in db.execute(
                text(_SQL_JE_KATEGORIE), {"t": tenant_id}).mappings()}}
