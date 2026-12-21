"""Pflanzenschutz-Fristen und ihre Wirkung im Verkaufsbeleg (ADR artikelvarianten-katalogquellen-20261215, 23; K2).

Ein Artikel ist ein Pflanzenschutzmittel, wenn er eine aktive BVL-Kennnummer traegt (``artikel_kennungen``, A1).
Zulassungsende und Aufbrauchfrist kommen aus dem BVL-Katalog (``katalog_eintraege``, K1), Abverkaufsfrist und
Widerruf aus ``psm_fristen`` (erfasst aus Bescheid). Daraus je Stichtag eine Stufe:

* ``ok``        - zugelassen, Fristende mehr als 60 Tage entfernt;
* ``hinweis``   - Fristende (Zulassungsende oder Abverkaufsfrist) in hoechstens 60 Tagen, oder in der Abverkaufsfrist;
* ``klaerfall`` - Zulassung abgelaufen ohne erfasste Abverkaufsfrist, oder Kennnummer nicht im BVL-Katalog:
                  nicht gesperrt, aber zu klaeren (Frist erfassen);
* ``sperre``    - Abverkaufsfrist abgelaufen, oder widerrufen ohne Abverkaufsfrist: der Verkauf eines nicht mehr
                  verkehrsfaehigen Mittels ist unzulaessig.

Die drei Fristen sind getrennt (Art. 46 VO (EG) 1107/2009):

* **Zulassungsende** (BVL) - bis dahin ist das Mittel verkehrsfaehig;
* **Abverkaufsfrist** - danach darf der Handel nicht mehr abgeben (``sperre``);
* **Aufbrauchfrist** - betrifft nur die Anwendung beim Landwirt; sie sperrt keinen Verkauf und erscheint nur als
  Hinweis in der Meldung.

Massgeblich ist der Tag der Abgabe (Inverkehrbringen), nicht der Tag der Rechnung: Eine Rechnungsposition, die aus
einer freigegebenen Lieferscheinposition stammt, wird zum Lieferdatum geprueft - eine nachtraegliche Rechnung ueber
eine rechtmaessige Lieferung sperrt nicht, auch wenn die Frist inzwischen abgelaufen ist. Ohne Lieferung (Direktrechnung)
gilt das Rechnungsdatum.

Im Beleg sperrt die Stufe ``sperre`` die Freigabe von Auftrag, Lieferschein, Rechnung und Kassenbon; ein Angebot
bekommt nur den Hinweis. Gutschriften und Retouren pruefen nicht (Ruecknahme bleibt moeglich).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import ValidationFailedError

VORLAUF_TAGE = 60
SPERRENDE_BELEGE = ("sales_order", "sales_delivery", "sales_invoice", "pos_receipt")
HINWEIS_BELEGE = ("sales_offer",)
QUELLEN = ("bvl", "bescheid", "manuell")
# Belege, deren Positionen eine Abgabe bezeugen: eine freigegebene Lieferung ist zu ihrem Datum geprueft worden.
ABGABE_BELEGE = ("sales_delivery", "pos_receipt")
# Nach der Freigabe (Status ``open`` und folgende) ist die Lieferung erfolgt; Entwurf und Storno bezeugen keine Abgabe.
KEINE_ABGABE_STATUS = ("draft", "cancelled", "reversed")

_SQL_KATALOG = (
    "SELECT bezeichnung, gueltig_bis, status, daten->>'aufbrauchfrist' AS aufbrauchfrist "
    "FROM domain_shared.katalog_eintraege WHERE tenant_id = :t AND quelle = 'bvl_psm' AND eintragstyp = 'psm_mittel' "
    "AND externe_id = :k AND NOT synthetisch ORDER BY aktualisiert_am DESC LIMIT 1")
_SQL_POSITIONEN = (
    "SELECT i.line_number, i.article_number, COALESCE(i.article_id, a.id) AS artikel_id, "
    "q.doc_type AS quelle_typ, q.doc_number AS quelle_nr, q.document_date AS quelle_datum, q.status AS quelle_status "
    "FROM domain_docflow.document_items i "
    "LEFT JOIN domain_inventory.articles a ON a.tenant_id = i.tenant_id AND a.article_number = i.article_number "
    "LEFT JOIN domain_docflow.document_items qi ON qi.tenant_id = i.tenant_id AND qi.id = i.source_line_id "
    "LEFT JOIN domain_docflow.document_headers q ON q.tenant_id = qi.tenant_id AND q.id = qi.header_id "
    "WHERE i.header_id = :id AND i.tenant_id = :t ORDER BY i.line_number")
# Erneute Zulassung (PSM-API-Erlaeuterungen 3.1/3.21): eine neue Generation derselben Kenn-Nummer (Teil vor dem
# Bindestrich) loest die abgelaufene ab; die alte steht dann mit "Zeitablauf; erneute Zulassung" in MITTEL_ABGELAUFEN.
_SQL_NACHFOLGER = (
    "SELECT externe_id, gueltig_bis FROM domain_shared.katalog_eintraege WHERE tenant_id = :t AND quelle = 'bvl_psm' "
    "AND eintragstyp = 'psm_mittel' AND NOT synthetisch AND externe_id <> :k AND split_part(externe_id, '-', 1) = :basis "
    "AND (gueltig_bis IS NULL OR gueltig_bis >= :tag) ORDER BY gueltig_bis DESC NULLS FIRST LIMIT 1")
_SQL_FRIST = ("SELECT kennnummer, abverkauf_bis, aufbrauch_bis, widerrufen_am, quelle, fundstelle, bemerkung, "
              "erfasst_von, erfasst_am FROM domain_shared.psm_fristen WHERE tenant_id = :t AND kennnummer = :k")


def _datum(wert: object) -> Optional[date]:
    from app.services.katalog.provider_bvl_psm import bvl_datum

    if isinstance(wert, datetime):
        return wert.astimezone(ZoneInfo("Europe/Berlin")).date() if wert.tzinfo else wert.date()
    if isinstance(wert, date):
        return wert
    return bvl_datum(wert)


def stufe(stichtag: date, zulassung_bis: Optional[date], abverkauf_bis: Optional[date],
          widerrufen_am: Optional[date], im_katalog: bool = True) -> tuple[str, str]:
    """Stufe und Meldung aus den Fristen - ohne Datenbank, damit die Regel fuer sich pruefbar ist."""
    def nah(ende: date) -> bool:
        return (ende - stichtag).days <= VORLAUF_TAGE

    if widerrufen_am is not None and widerrufen_am <= stichtag:
        if abverkauf_bis is None:
            return "sperre", f"Zulassung am {widerrufen_am:%d.%m.%Y} widerrufen, keine Abverkaufsfrist"
        if stichtag > abverkauf_bis:
            return "sperre", f"widerrufen; Abverkaufsfrist am {abverkauf_bis:%d.%m.%Y} abgelaufen"
        return "hinweis", f"widerrufen; Abverkauf nur noch bis {abverkauf_bis:%d.%m.%Y}"
    if zulassung_bis is None:
        # Eine erfasste Abverkaufsfrist gilt auch ohne Zulassungsende aus dem Katalog - der Bescheid geht vor.
        if abverkauf_bis is not None and stichtag > abverkauf_bis:
            return "sperre", f"Abverkaufsfrist am {abverkauf_bis:%d.%m.%Y} abgelaufen"
        if abverkauf_bis is not None:
            return "hinweis", f"Abverkauf nur noch bis {abverkauf_bis:%d.%m.%Y}; Zulassungsende nicht im BVL-Katalog"
        if not im_katalog:
            return "klaerfall", "BVL-Kennnummer nicht im BVL-Katalog (Import pruefen)"
        return "ok", "zugelassen (ohne Zulassungsende)"
    if stichtag <= zulassung_bis:
        if nah(zulassung_bis):
            return "hinweis", f"Zulassung endet am {zulassung_bis:%d.%m.%Y}"
        return "ok", f"zugelassen bis {zulassung_bis:%d.%m.%Y}"
    if abverkauf_bis is None:
        return "klaerfall", f"Zulassung am {zulassung_bis:%d.%m.%Y} abgelaufen, Abverkaufsfrist nicht erfasst"
    if stichtag > abverkauf_bis:
        return "sperre", f"Abverkaufsfrist am {abverkauf_bis:%d.%m.%Y} abgelaufen"
    return "hinweis", f"Zulassung abgelaufen; Abverkauf nur noch bis {abverkauf_bis:%d.%m.%Y}"


def _aufbrauch_hinweis(meldung: str, art: str, aufbrauch_bis: Optional[date]) -> str:
    """Die Aufbrauchfrist sperrt nie; bei abgelaufener Zulassung steht sie als Anwenderhinweis in der Meldung."""
    if aufbrauch_bis is None or art == "ok":
        return meldung
    return f"{meldung}; Aufbrauch durch Anwender bis {aufbrauch_bis:%d.%m.%Y}"


def bewertung(db: Session, tenant_id: str, artikel_id: str, stichtag: Optional[date] = None
              ) -> Optional[dict[str, Any]]:
    """Fristen und Stufe eines Artikels; ``None``, wenn der Artikel keine BVL-Kennnummer traegt."""
    from app.services.artikel_kennungen import kennung_von

    stichtag = stichtag or business_today()
    kennr = kennung_von(db, tenant_id, artikel_id, "bvl_kennnummer", stichtag)
    if kennr is None:
        return None
    katalog = db.execute(text(_SQL_KATALOG), {"t": tenant_id, "k": kennr}).mappings().first()
    frist = db.execute(text(_SQL_FRIST), {"t": tenant_id, "k": kennr}).mappings().first()
    zulassung_bis = katalog["gueltig_bis"] if katalog else None
    abverkauf_bis = frist["abverkauf_bis"] if frist else None
    widerrufen_am = frist["widerrufen_am"] if frist else None
    aufbrauch_bis = (frist["aufbrauch_bis"] if frist and frist["aufbrauch_bis"] else
                     _datum(katalog["aufbrauchfrist"]) if katalog else None)
    art, meldung = stufe(stichtag, zulassung_bis, abverkauf_bis, widerrufen_am, im_katalog=katalog is not None)
    nachfolger = None
    if art in ("klaerfall", "sperre") and widerrufen_am is None and "-" in kennr:
        nachfolger = db.execute(text(_SQL_NACHFOLGER), {"t": tenant_id, "k": kennr, "basis": kennr.split("-", 1)[0],
                                                         "tag": stichtag}).mappings().first()
    if nachfolger is not None:
        art = "hinweis"
        meldung = (f"erneut zugelassen als {nachfolger['externe_id']}"
                   + (f" bis {nachfolger['gueltig_bis']:%d.%m.%Y}" if nachfolger["gueltig_bis"] else "")
                   + "; Kennnummer am Artikel aktualisieren")
    meldung = _aufbrauch_hinweis(meldung, art, aufbrauch_bis)
    return {"artikel_id": artikel_id, "kennnummer": kennr, "mittel": katalog["bezeichnung"] if katalog else None,
            "zulassung_bis": zulassung_bis, "abverkauf_bis": abverkauf_bis, "aufbrauch_bis": aufbrauch_bis,
            "widerrufen_am": widerrufen_am, "frist_quelle": frist["quelle"] if frist else None,
            "stichtag": stichtag, "stufe": art, "meldung": meldung}


def beleg_pruefen(db: Session, tenant_id: str, doc_id: str) -> list[dict[str, Any]]:
    """Stufe je Position eines Verkaufsbelegs zum Abgabetag; Positionen ohne Pflanzenschutzmittel fehlen.

    Abgabetag ist das Belegdatum - ausser bei einer Rechnungsposition aus einer freigegebenen Lieferung: dann das
    Lieferdatum (``abgabe_aus``), denn verkauft wurde mit der Lieferung.
    """
    kopf = db.execute(text("SELECT doc_type, document_date FROM domain_docflow.document_headers "
                           "WHERE id = :id AND tenant_id = :t"), {"id": doc_id, "t": tenant_id}).mappings().first()
    if kopf is None or kopf["doc_type"] not in SPERRENDE_BELEGE + HINWEIS_BELEGE:
        return []
    belegdatum = _datum(kopf["document_date"]) or business_today()
    zeilen = db.execute(text(_SQL_POSITIONEN), {"id": doc_id, "t": tenant_id}).mappings().all()
    ergebnis = []
    for zeile in zeilen:
        if zeile["artikel_id"] is None:
            continue
        stichtag, abgabe_aus = belegdatum, None
        if (kopf["doc_type"] == "sales_invoice" and zeile["quelle_typ"] in ABGABE_BELEGE
                and zeile["quelle_status"] not in KEINE_ABGABE_STATUS and _datum(zeile["quelle_datum"])):
            stichtag = _datum(zeile["quelle_datum"])
            abgabe_aus = zeile["quelle_nr"]
        b = bewertung(db, tenant_id, zeile["artikel_id"], stichtag)
        if b is None:
            continue
        if abgabe_aus:
            b = {**b, "meldung": f"{b['meldung']} (geliefert mit {abgabe_aus} am {stichtag:%d.%m.%Y})"}
        if b["stufe"] == "sperre" and kopf["doc_type"] in HINWEIS_BELEGE:
            b = {**b, "stufe": "hinweis", "meldung": b["meldung"] + " (im Auftrag gesperrt)"}
        ergebnis.append({"position": zeile["line_number"], "artikelnummer": zeile["article_number"],
                         "abgabe_aus": abgabe_aus, **b})
    return ergebnis


def freigabe_pruefen(db: Session, tenant_id: str, doc_id: str) -> None:
    """Sperrt die Freigabe, wenn eine Position ein nicht mehr verkehrsfaehiges Mittel enthaelt."""
    gesperrt = [z for z in beleg_pruefen(db, tenant_id, doc_id) if z["stufe"] == "sperre"]
    if gesperrt:
        raise ValidationFailedError("Pflanzenschutzmittel nicht mehr verkehrsfaehig: " + "; ".join(
            f"Pos. {z['position']} {z['artikelnummer']} ({z['kennnummer']}): {z['meldung']}" for z in gesperrt))


def frist_erfassen(db: Session, tenant_id: str, kennnummer: str, akteur: str, *, quelle: str,
                   abverkauf_bis: Optional[date] = None, aufbrauch_bis: Optional[date] = None,
                   widerrufen_am: Optional[date] = None, fundstelle: Optional[str] = None,
                   bemerkung: Optional[str] = None) -> dict[str, Any]:
    """Legt die Fristen einer Kennnummer an oder ersetzt sie (Erfassung aus Widerrufs- oder Ablaufbescheid)."""
    kennnummer = (kennnummer or "").strip()
    if not kennnummer:
        raise ValidationFailedError("Kennnummer fehlt.")
    if quelle not in QUELLEN:
        raise ValidationFailedError(f"Unbekannte Quelle {quelle!r}. Erlaubt: {', '.join(QUELLEN)}")
    if abverkauf_bis is None and aufbrauch_bis is None and widerrufen_am is None:
        raise ValidationFailedError("Mindestens eine Frist oder der Widerruf ist anzugeben.")
    if abverkauf_bis and aufbrauch_bis and aufbrauch_bis < abverkauf_bis:
        raise ValidationFailedError("Die Aufbrauchfrist endet vor der Abverkaufsfrist.")
    if quelle == "bescheid" and not (fundstelle or "").strip():
        raise ValidationFailedError("Bei Quelle Bescheid ist die Fundstelle (Aktenzeichen oder Link) anzugeben.")
    db.execute(text(
        "INSERT INTO domain_shared.psm_fristen (tenant_id, kennnummer, abverkauf_bis, aufbrauch_bis, widerrufen_am, "
        "quelle, fundstelle, bemerkung, erfasst_von) VALUES (:t, :k, :ab, :auf, :wid, :q, :f, :b, :von) "
        "ON CONFLICT ON CONSTRAINT uq_psm_fristen DO UPDATE SET abverkauf_bis = EXCLUDED.abverkauf_bis, "
        "aufbrauch_bis = EXCLUDED.aufbrauch_bis, widerrufen_am = EXCLUDED.widerrufen_am, quelle = EXCLUDED.quelle, "
        "fundstelle = EXCLUDED.fundstelle, bemerkung = EXCLUDED.bemerkung, erfasst_von = EXCLUDED.erfasst_von, "
        "erfasst_am = now()"),
        {"t": tenant_id, "k": kennnummer, "ab": abverkauf_bis, "auf": aufbrauch_bis, "wid": widerrufen_am,
         "q": quelle, "f": (fundstelle or "").strip() or None, "b": bemerkung, "von": akteur})
    return dict(db.execute(text(_SQL_FRIST), {"t": tenant_id, "k": kennnummer}).mappings().one())


def fristen(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(
        "SELECT f.kennnummer, f.abverkauf_bis, f.aufbrauch_bis, f.widerrufen_am, f.quelle, f.fundstelle, f.bemerkung, "
        "f.erfasst_von, f.erfasst_am, k.bezeichnung AS mittel, k.gueltig_bis AS zulassung_bis, "
        "f.kennnummer AS id FROM domain_shared.psm_fristen f LEFT JOIN domain_shared.katalog_eintraege k "
        "ON k.tenant_id = f.tenant_id AND k.quelle = 'bvl_psm' AND k.eintragstyp = 'psm_mittel' "
        "AND k.externe_id = f.kennnummer AND NOT k.synthetisch WHERE f.tenant_id = :t ORDER BY f.kennnummer"),
        {"t": tenant_id}).mappings()]


def faellige(db: Session, tenant_id: str, stichtag: Optional[date] = None) -> list[dict[str, Any]]:
    """Artikel mit BVL-Kennnummer, deren Stufe nicht ``ok`` ist - die Arbeitsliste der Stammdatenpflege."""
    stichtag = stichtag or business_today()
    artikel = db.execute(text(
        "SELECT DISTINCT a.id, a.article_number, a.name FROM domain_inventory.artikel_kennungen k "
        "JOIN domain_inventory.articles a ON a.id = k.artikel_id AND a.tenant_id = k.tenant_id "
        "WHERE k.tenant_id = :t AND k.typ = 'bvl_kennnummer' AND a.is_active ORDER BY a.article_number"),
        {"t": tenant_id}).mappings().all()
    ergebnis = []
    for a in artikel:
        b = bewertung(db, tenant_id, a["id"], stichtag)
        if b and b["stufe"] != "ok":
            ergebnis.append({"id": a["id"], "artikelnummer": a["article_number"], "artikel": a["name"], **b})
    return ergebnis


__all__ = ["bewertung", "beleg_pruefen", "freigabe_pruefen", "frist_erfassen", "fristen", "faellige", "stufe",
           "VORLAUF_TAGE"]
