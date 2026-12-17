"""PSM-Abgabe mit Sachkundepruefung (Paragraf 23 Abs. 1 PflSchG; Schritt P1, Auftrag 17.12.2026).

Mittel, die nur fuer die berufliche Anwendung zugelassen sind, gibt der Handel nur an Erwerber mit
Sachkundenachweis ab; er laesst sich den Nachweis vorlegen und dokumentiert seine Entscheidung nachvollziehbar
(Leitlinie der Laender zur Abgabe von Profi-PSM, 11/2015):

* Register je Kunde: sachkundige Person des Betriebs oder ein Dienstleister (Lohnunternehmer) mit Vorlage, Pruefer,
  Ausweis gesehen; Stammkunden legen spaetestens nach drei Jahren erneut vor (``wiedervorlage_am``).
* Vorlage am Tresen: ohne Registereintrag (Barverkauf, Erstkauf) wird die Vorlage am Beleg erfasst.
* Abholer: der Erwerber selbst, Angehoerige/Mitarbeiter auf dem Betrieb, ein Beauftragter (Vollmacht) oder
  Zustellung durch Bote/Paketdienst (Nachweis vor der Auslieferung = vor der Freigabe des Lieferscheins).

Ob ein Mittel "nur beruflich" ist, sagt der PSM-Stamm (A4a): Abpackungen mit ``nichtberufliche_anwender = 'J'`` sind
auch fuer nichtberufliche Anwender zugelassen. Ohne solche Abpackung - oder ohne BVL-Datenstand - verlangt die
Abgabe den Nachweis (im Zweifel pruefen). Die Freigabe von Lieferschein, Bon und Rechnung (ohne vorausgehende
Lieferung) sperrt ohne Nachweis; Angebot und Auftrag zeigen den Hinweis.
"""
from __future__ import annotations

import hashlib
from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError

SPERRENDE_BELEGE = ("sales_delivery", "pos_receipt", "sales_invoice")
HINWEIS_BELEGE = ("sales_offer", "sales_order")
ROLLEN = ("betrieb", "dienstleister")
ABHOLER = ("erwerber", "angehoerige_mitarbeiter", "beauftragter", "zustellung")
MAX_KOPIE = 10 * 1024 * 1024

_SQL_KOPF = ("SELECT id, doc_type, status, customer_id, document_date FROM domain_docflow.document_headers "
             "WHERE id = :id AND tenant_id = :t")
_SQL_POSITIONEN = (
    "SELECT i.line_number, i.article_number, COALESCE(i.article_id, a.id) AS artikel_id, q.doc_type AS quelle_typ, "
    "q.status AS quelle_status FROM domain_docflow.document_items i "
    "LEFT JOIN domain_inventory.articles a ON a.tenant_id = i.tenant_id AND a.article_number = i.article_number "
    "LEFT JOIN domain_docflow.document_items qi ON qi.tenant_id = i.tenant_id AND qi.id = i.source_line_id "
    "LEFT JOIN domain_docflow.document_headers q ON q.tenant_id = qi.tenant_id AND q.id = qi.header_id "
    "WHERE i.header_id = :id AND i.tenant_id = :t ORDER BY i.line_number")
_SQL_NICHTBERUFLICH = (
    "SELECT bool_or(daten->>'nichtberufliche_anwender' = 'J') FROM domain_agrar.psm_saetze "
    "WHERE tenant_id = :t AND NOT synthetisch AND tabelle = 'mittel_abpackung' AND kennr = :k AND bis_stand_id IS NULL")
_SPALTEN = ("id, customer_id, rolle, inhaber_name, dienstleister_firma, nachweis_nr, ausstellende_stelle, vorgelegt_am, "
            "ausweis_geprueft, geprueft_von, wiedervorlage_am, kopie IS NOT NULL AS kopie_vorhanden, beendet_am, "
            "beendet_grund, angelegt_am")
_SQL_LISTE = ("SELECT n." + _SPALTEN.replace(", ", ", n.") + ", c.company_name AS kunde, "  # nosec B608
              "c.customer_number AS kundennr FROM domain_agrar.psm_sachkundenachweise n "
              "LEFT JOIN domain_crm.customers c ON c.id = n.customer_id AND c.tenant_id = n.tenant_id "
              "WHERE n.tenant_id = :t AND (CAST(:kunde AS text) IS NULL OR n.customer_id = :kunde) "
              "ORDER BY n.beendet_am IS NOT NULL, n.wiedervorlage_am, n.inhaber_name")
_SQL_GUELTIG = ("SELECT " + _SPALTEN + " FROM domain_agrar.psm_sachkundenachweise WHERE tenant_id = :t "  # nosec B608
                "AND customer_id = :kunde AND beendet_am IS NULL AND vorgelegt_am <= :tag AND wiedervorlage_am >= :tag "
                "ORDER BY rolle = 'betrieb' DESC, vorgelegt_am DESC LIMIT 1")
_SQL_EINFUEGEN = (
    "INSERT INTO domain_agrar.psm_sachkundenachweise (tenant_id, customer_id, rolle, inhaber_name, "
    "dienstleister_firma, nachweis_nr, ausstellende_stelle, vorgelegt_am, ausweis_geprueft, geprueft_von, kopie, "
    "kopie_sha256) VALUES (:t, :kunde, :rolle, :name, :firma, :nr, :stelle, :am, :ausweis, :von, :kopie, :sha) "
    "RETURNING id")
_SQL_BEENDEN = ("UPDATE domain_agrar.psm_sachkundenachweise SET beendet_am = :am, beendet_grund = :grund "
                "WHERE id = :id AND tenant_id = :t AND beendet_am IS NULL RETURNING id")
_SQL_KOPIE = ("SELECT kopie, nachweis_nr FROM domain_agrar.psm_sachkundenachweise WHERE id = :id AND tenant_id = :t "
              "AND kopie IS NOT NULL")
_SQL_PRUEFUNG = ("SELECT id, grundlage, nachweis_id, inhaber_name, nachweis_nr, ausstellende_stelle, ausweis_geprueft, "
                 "abholer, vollmacht_geprueft, kennnummern, geprueft_von, geprueft_am "
                 "FROM domain_agrar.psm_abgabepruefungen WHERE tenant_id = :t AND header_id = :id")
_SQL_PRUEFUNG_EINFUEGEN = (
    "INSERT INTO domain_agrar.psm_abgabepruefungen (tenant_id, header_id, grundlage, nachweis_id, inhaber_name, "
    "nachweis_nr, ausstellende_stelle, ausweis_geprueft, abholer, vollmacht_geprueft, kennnummern, geprueft_von) "
    "VALUES (:t, :id, :grundlage, :nachweis, :name, :nr, :stelle, :ausweis, :abholer, :vollmacht, :kennr, :von)")
_SQL_KUNDE = "SELECT 1 FROM domain_crm.customers WHERE id = :kunde AND tenant_id = :t"


def _text(wert: Optional[str], feld: str, laenge: int) -> str:
    wert = (wert or "").strip()
    if not wert:
        raise ValidationFailedError(f"{feld} fehlt.")
    if len(wert) > laenge:
        raise ValidationFailedError(f"{feld} ist laenger als {laenge} Zeichen.")
    return wert


def nur_beruflich(db: Session, tenant_id: str, kennr: str) -> bool:
    """Wahr, wenn keine Abpackung des Mittels fuer nichtberufliche Anwender zugelassen ist (oder Daten fehlen)."""
    return not bool(db.execute(text(_SQL_NICHTBERUFLICH), {"t": tenant_id, "k": kennr}).scalar())


def profi_positionen(db: Session, tenant_id: str, doc_id: str) -> tuple[Optional[dict[str, Any]], list[dict]]:
    """(Belegkopf, Positionen mit Mitteln nur fuer die berufliche Anwendung) - Rechnungspositionen aus einer
    freigegebenen Lieferung fehlen: die Abgabe wurde bei der Lieferung geprueft."""
    from app.services.artikel_kennungen import kennung_von

    kopf = db.execute(text(_SQL_KOPF), {"id": doc_id, "t": tenant_id}).mappings().first()
    if kopf is None or kopf["doc_type"] not in SPERRENDE_BELEGE + HINWEIS_BELEGE:
        return (dict(kopf) if kopf else None), []
    positionen = []
    for z in db.execute(text(_SQL_POSITIONEN), {"id": doc_id, "t": tenant_id}).mappings():
        if z["artikel_id"] is None:
            continue
        if (kopf["doc_type"] == "sales_invoice" and z["quelle_typ"] in ("sales_delivery", "pos_receipt")
                and z["quelle_status"] not in ("draft", "cancelled", "reversed")):
            continue
        kennr = kennung_von(db, tenant_id, z["artikel_id"], "bvl_kennnummer")
        if kennr and nur_beruflich(db, tenant_id, kennr):
            positionen.append({"position": z["line_number"], "artikelnummer": z["article_number"], "kennnummer": kennr})
    return dict(kopf), positionen


# ── Register ──────────────────────────────────────────────────────────────────

def _status(zeile: dict[str, Any], heute: date) -> str:
    if zeile["beendet_am"]:
        return "beendet"
    if zeile["wiedervorlage_am"] < heute:
        return "wiedervorlage"
    return "gueltig"


def _vorlage_pruefen(rolle: str, vorgelegt_am: date, ausweis_geprueft: bool, dienstleister_firma: Optional[str],
                     kopie: Optional[bytes]) -> Optional[str]:
    """Fachliche Pruefung einer Vorlage; liefert die bereinigte Firma des Dienstleisters."""
    if rolle not in ROLLEN:
        raise ValidationFailedError(f"Unbekannte Rolle {rolle!r}. Erlaubt: {', '.join(ROLLEN)}")
    if vorgelegt_am > business_today():
        raise ValidationFailedError("Die Vorlage liegt in der Zukunft.")
    if not ausweis_geprueft:
        raise ValidationFailedError("Bei der Vorlage ist der Ausweis zu pruefen (Identitaet des Inhabers).")
    firma = (dienstleister_firma or "").strip() or None
    if (rolle == "dienstleister") != (firma is not None):
        raise ValidationFailedError("Die Firma des Dienstleisters gehoert genau zur Rolle Dienstleister.")
    if kopie is not None and (not kopie.startswith(b"%PDF-") or not 5 <= len(kopie) <= MAX_KOPIE):
        raise ValidationFailedError("Die Kopie muss ein PDF bis 10 MB sein.")
    return firma


def liste(db: Session, tenant_id: str, customer_id: Optional[str] = None) -> list[dict[str, Any]]:
    heute = business_today()
    zeilen = []
    for z in db.execute(text(_SQL_LISTE), {"t": tenant_id, "kunde": customer_id}).mappings():
        z = dict(z)
        z["status"] = _status(z, heute)
        zeilen.append(z)
    return zeilen


def hinterlegen(db: Session, tenant_id: str, customer_id: str, akteur: str, *, rolle: str, inhaber_name: str,
                nachweis_nr: str, ausstellende_stelle: str, vorgelegt_am: date, ausweis_geprueft: bool,
                dienstleister_firma: Optional[str] = None, kopie: Optional[bytes] = None) -> dict[str, Any]:
    """Neue Vorlage eines Sachkundenachweises; eine laufende Vorlage derselben Nummer wird damit abgeloest."""
    firma = _vorlage_pruefen(rolle, vorgelegt_am, ausweis_geprueft, dienstleister_firma, kopie)
    if db.execute(text(_SQL_KUNDE), {"kunde": customer_id, "t": tenant_id}).first() is None:
        raise EntityNotFoundError("Kunde", customer_id)
    nr = _text(nachweis_nr, "Nachweisnummer", 60)
    for alt in liste(db, tenant_id, customer_id):
        if alt["nachweis_nr"] == nr and alt["beendet_am"] is None:
            beenden(db, tenant_id, alt["id"], "Erneut vorgelegt", vorgelegt_am)
    try:
        neu = db.execute(text(_SQL_EINFUEGEN), {
            "t": tenant_id, "kunde": customer_id, "rolle": rolle, "name": _text(inhaber_name, "Name", 200),
            "firma": firma, "nr": nr, "stelle": _text(ausstellende_stelle, "Ausstellende Stelle", 200),
            "am": vorgelegt_am, "ausweis": ausweis_geprueft, "von": _text(akteur, "Pruefer", 120), "kopie": kopie,
            "sha": hashlib.sha256(kopie).hexdigest() if kopie is not None else None}).scalar_one()
    except IntegrityError as exc:
        raise ValidationFailedError("Der Sachkundenachweis liess sich nicht hinterlegen.") from exc
    return next(z for z in liste(db, tenant_id, customer_id) if z["id"] == neu)


def beenden(db: Session, tenant_id: str, nachweis_id: str, grund: str, am: Optional[date] = None) -> None:
    """Beendet einen Eintrag (Nachweis entzogen, Person ausgeschieden, erneut vorgelegt)."""
    if db.execute(text(_SQL_BEENDEN), {"id": nachweis_id, "t": tenant_id, "am": am or business_today(),
                                       "grund": _text(grund, "Grund", 300)}).first() is None:
        raise EntityNotFoundError("Laufender Sachkundenachweis", nachweis_id)


def kopie(db: Session, tenant_id: str, nachweis_id: str) -> tuple[bytes, str]:
    z = db.execute(text(_SQL_KOPIE), {"id": nachweis_id, "t": tenant_id}).first()
    if z is None:
        raise EntityNotFoundError("Kopie des Sachkundenachweises", nachweis_id)
    return bytes(z[0]), f"sachkundenachweis_{z[1]}.pdf"


# ── Beleg ─────────────────────────────────────────────────────────────────────

def beleg_status(db: Session, tenant_id: str, doc_id: str) -> dict[str, Any]:
    """Was die Abgabe verlangt und was vorliegt: Profi-Positionen, gueltiger Registereintrag, erfasste Pruefung."""
    kopf, positionen = profi_positionen(db, tenant_id, doc_id)
    if kopf is None:
        raise EntityNotFoundError("Beleg", doc_id)
    pruefung = db.execute(text(_SQL_PRUEFUNG), {"t": tenant_id, "id": doc_id}).mappings().first()
    tag = kopf["document_date"] if isinstance(kopf["document_date"], date) else business_today()
    eintrag = None
    if kopf["customer_id"]:
        eintrag = db.execute(text(_SQL_GUELTIG), {"t": tenant_id, "kunde": kopf["customer_id"],
                                                  "tag": tag}).mappings().first()
    erforderlich = bool(positionen)
    return {"doc_type": kopf["doc_type"], "status": kopf["status"], "erforderlich": erforderlich,
            "sperrt": erforderlich and kopf["doc_type"] in SPERRENDE_BELEGE,
            "positionen": positionen, "nachweis": dict(eintrag) if eintrag else None,
            "pruefung": dict(pruefung) if pruefung else None,
            "erfuellt": not erforderlich or pruefung is not None or eintrag is not None}


def vorlage_erfassen(db: Session, tenant_id: str, doc_id: str, akteur: str, *, inhaber_name: str, nachweis_nr: str,
                     ausstellende_stelle: str, ausweis_geprueft: bool, abholer: str,
                     vollmacht_geprueft: bool = False) -> dict[str, Any]:
    """Vorlage am Tresen fuer diesen Beleg (Barverkauf, Erstkauf ohne Registereintrag)."""
    status = beleg_status(db, tenant_id, doc_id)
    if not status["erforderlich"]:
        raise ValidationFailedError("Der Beleg enthaelt keine Mittel nur fuer die berufliche Anwendung.")
    if status["pruefung"]:
        raise ValidationFailedError("Fuer diesen Beleg ist die Pruefung bereits erfasst.")
    if not ausweis_geprueft:
        raise ValidationFailedError("Bei der Vorlage ist der Ausweis zu pruefen (Identitaet des Inhabers).")
    if abholer not in ABHOLER:
        raise ValidationFailedError(f"Unbekannter Abholer {abholer!r}. Erlaubt: {', '.join(ABHOLER)}")
    return _pruefung_schreiben(db, tenant_id, doc_id, akteur, status, grundlage="vorlage", nachweis=None,
                               name=inhaber_name, nr=nachweis_nr, stelle=ausstellende_stelle, ausweis=True,
                               abholer=abholer, vollmacht=vollmacht_geprueft)


def _pruefung_schreiben(db: Session, tenant_id: str, doc_id: str, akteur: str, status: dict, *, grundlage: str,
                        nachweis: Optional[str], name: str, nr: str, stelle: str, ausweis: bool,
                        abholer: Optional[str], vollmacht: bool) -> dict[str, Any]:
    if abholer is not None and abholer not in ABHOLER:
        raise ValidationFailedError(f"Unbekannter Abholer {abholer!r}. Erlaubt: {', '.join(ABHOLER)}")
    if abholer == "beauftragter" and not vollmacht:
        raise ValidationFailedError("Ein Beauftragter holt nur mit geprueften Vollmacht ab.")
    kennr = sorted({p["kennnummer"] for p in status["positionen"]})
    db.execute(text(_SQL_PRUEFUNG_EINFUEGEN), {
        "t": tenant_id, "id": doc_id, "grundlage": grundlage, "nachweis": nachweis, "name": _text(name, "Name", 200),
        "nr": _text(nr, "Nachweisnummer", 60), "stelle": _text(stelle, "Ausstellende Stelle", 200),
        "ausweis": ausweis, "abholer": abholer, "vollmacht": vollmacht, "kennr": kennr,
        "von": _text(akteur, "Pruefer", 120)})
    return dict(db.execute(text(_SQL_PRUEFUNG), {"t": tenant_id, "id": doc_id}).mappings().one())


def freigabe_pruefen(db: Session, tenant_id: str, doc_id: str, akteur: str) -> Optional[dict[str, Any]]:
    """Bei der Freigabe: sperrt ohne Nachweis; ein gueltiger Registereintrag wird als Pruefung festgehalten."""
    status = beleg_status(db, tenant_id, doc_id)
    if not status["sperrt"] or status["pruefung"]:
        return status["pruefung"]
    eintrag = status["nachweis"]
    if eintrag is None:
        mittel = "; ".join(f"Pos. {p['position']} {p['artikelnummer']} ({p['kennnummer']})"
                           for p in status["positionen"])
        raise ValidationFailedError(
            "Pflanzenschutzmittel nur fuer die berufliche Anwendung: der Sachkundenachweis des Erwerbers liegt nicht "
            f"vor (Paragraf 23 Abs. 1 PflSchG). {mittel}. Nachweis im Kundenstamm hinterlegen oder die Vorlage am "
            "Beleg erfassen.")
    return _pruefung_schreiben(db, tenant_id, doc_id, akteur, status, grundlage="register", nachweis=eintrag["id"],
                               name=eintrag["inhaber_name"], nr=eintrag["nachweis_nr"],
                               stelle=eintrag["ausstellende_stelle"], ausweis=eintrag["ausweis_geprueft"],
                               abholer=None, vollmacht=False)  # Registerpruefung: Abholer nicht erfasst
