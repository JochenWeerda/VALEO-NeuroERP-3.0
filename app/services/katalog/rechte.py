"""Rechteklaerung der Katalogquellen (ADR artikelvarianten-katalogquellen-20261215, Punkte 27-28; Schritt R1).

* Rechtestatus und Einzelrechte je Quelle (= Datensatz) setzt nur die Plattformverwaltung, immer mit Begruendung.
  Das Register fuehrt Datenlizenzen; die Softwarelizenz des Projekts ist davon getrennt und steht hier nie.
* Rechteanfragen an Rechteinhaber (Organisation) mit Wiedervorlage: vorbereitet -> versendet -> erteilt|abgelehnt.
  Versenden setzt die Quelle auf ``permission_requested``; eine Erteilung braucht ein Nachweisdokument im DMS
  (``domain_ops.ops_dokumente`` des Betreibermandanten) und setzt ``permission_granted`` mit den erteilten Rechten;
  eine Ablehnung setzt ``restricted`` (Freischaltungen enden per Trigger).
* Quellenangabe (Punkt 28): Wortlaut der Quelle mit Jahr und Datenstand, dazu Abrufdatum, Lizenz und
  Veraenderungshinweis - fuer Katalogwege, Exporte und Artikelherkunft.

Der Versand einer Anfrage geschieht ausserhalb des Systems durch den Betreiber; das Register haelt nur fest.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.services.katalog.register import quelle as quelle_lesen

STATUS = ("open_data", "permission_required", "permission_requested", "permission_granted", "contract_required",
          "restricted", "revoked")
STATUS_TEXT = {
    "open_data": "Offene Daten", "permission_required": "Zustimmung erforderlich",
    "permission_requested": "Zustimmung angefragt", "permission_granted": "Zustimmung erteilt",
    "contract_required": "Vertrag erforderlich", "restricted": "Eingeschraenkt", "revoked": "Widerrufen",
}
RECHTE = ("kommerziell", "abruf_automatisiert", "speicherung", "verarbeitung", "veraenderung", "weitergabe")
WERTE = ("ja", "nein", "ungeklaert")
KANAELE = ("email", "brief", "formular", "telefon")

_SQL_RECHTE_SETZEN = (
    "UPDATE domain_shared.katalog_quellen SET rechtestatus = :status, kommerziell = :kommerziell, "
    "abruf_automatisiert = :abruf_automatisiert, speicherung = :speicherung, verarbeitung = :verarbeitung, "
    "veraenderung = :veraenderung, weitergabe = :weitergabe, rechtsklaerung = :klaerung, "
    "datenlizenz_kennung = coalesce(:kennung, datenlizenz_kennung), geprueft_am = :heute, aktualisiert_am = now() "
    "WHERE schluessel = :s")
_SQL_STATUS = ("UPDATE domain_shared.katalog_quellen SET rechtestatus = :status, aktualisiert_am = now() "
               "WHERE schluessel = :s")
_ANFRAGE_SPALTEN = (
    "a.id, a.quelle, q.bezeichnung AS quelle_bezeichnung, q.anbieter, q.rechtestatus, a.adressat, a.kanal, "
    "a.gegenstand, a.status, a.versendet_am, a.wiedervorlage_am, a.antwort_am, a.antwort, a.nachweis_mandant, "
    "a.nachweis_dokument_id, a.angelegt_von, a.angelegt_am, a.geaendert_von, a.geaendert_am, "
    "(a.status IN ('vorbereitet', 'versendet') AND a.wiedervorlage_am IS NOT NULL "
    "AND a.wiedervorlage_am <= :heute) AS faellig")
_SQL_ANFRAGEN = (
    "SELECT " + _ANFRAGE_SPALTEN + " FROM domain_shared.katalog_rechteanfragen a "
    "JOIN domain_shared.katalog_quellen q ON q.schluessel = a.quelle "
    "WHERE (NOT CAST(:offen AS boolean) OR a.status IN ('vorbereitet', 'versendet')) "
    "AND (CAST(:quelle AS text) IS NULL OR a.quelle = :quelle) "
    "ORDER BY a.wiedervorlage_am NULLS LAST, a.angelegt_am")
_SQL_ANFRAGE = ("SELECT " + _ANFRAGE_SPALTEN + " FROM domain_shared.katalog_rechteanfragen a "
                "JOIN domain_shared.katalog_quellen q ON q.schluessel = a.quelle WHERE a.id = :id")
_SQL_ANFRAGE_NEU = (
    "INSERT INTO domain_shared.katalog_rechteanfragen (quelle, adressat, kanal, gegenstand, wiedervorlage_am, "
    "angelegt_von) VALUES (:q, :adressat, :kanal, :gegenstand, :wv, :von) RETURNING id")
_SQL_VERSENDET = (
    "UPDATE domain_shared.katalog_rechteanfragen SET status = 'versendet', versendet_am = :am, "
    "wiedervorlage_am = :wv, geaendert_von = :von, geaendert_am = now() WHERE id = :id")
_SQL_BEANTWORTET = (
    "UPDATE domain_shared.katalog_rechteanfragen SET status = :status, antwort_am = :am, antwort = :antwort, "
    "nachweis_mandant = :nm, nachweis_dokument_id = :nd, wiedervorlage_am = NULL, geaendert_von = :von, "
    "geaendert_am = now() WHERE id = :id")
_SQL_DOKUMENT = ("SELECT 1 FROM domain_ops.ops_dokumente WHERE tenant_id = :t AND id = :id "
                 "AND geloescht_am IS NULL")
_SQL_HERKUNFT = (
    "SELECT q.schluessel, q.quellenangabe, q.lizenz, q.datenlizenz_kennung, q.lizenz_fundstelle, q.veraenderung, "
    "l.quelle_stand, l.beendet_am FROM domain_shared.katalog_quellen q "
    "LEFT JOIN domain_shared.katalog_importlaeufe l ON l.id = :lauf AND l.tenant_id = :t WHERE q.schluessel = :s")


def _wert(feld: str, wert: Optional[str]) -> str:
    wert = (wert or "ungeklaert").strip()
    if wert not in WERTE:
        raise ValidationFailedError(f"{feld}: {wert!r} ist nicht ja, nein oder ungeklaert.")
    return wert


def rechte_setzen(db: Session, schluessel: str, status: str, rechte: dict[str, Optional[str]], begruendung: str,
                  akteur: str, datenlizenz_kennung: Optional[str] = None) -> dict[str, Any]:
    """Status und Einzelrechte einer Quelle setzen - Rechtsentscheidung der Plattformverwaltung, mit Begruendung."""
    q = quelle_lesen(db, schluessel)
    if status not in STATUS:
        raise ValidationFailedError(f"Unbekannter Rechtestatus {status!r}. Erlaubt: {', '.join(STATUS)}")
    if not (begruendung or "").strip():
        raise ValidationFailedError("Eine Aenderung der Rechtelage braucht eine Begruendung (Nachweis, Fundstelle).")
    werte = {r: _wert(r, rechte.get(r, q.get(r))) for r in RECHTE}
    if status in ("open_data", "permission_granted") and "nein" in (werte["kommerziell"], werte["speicherung"]):
        raise ValidationFailedError(f"Status {status} widerspricht 'nein' bei kommerzieller Nutzung oder Speicherung.")
    db.execute(text(_SQL_RECHTE_SETZEN), {
        **werte, "status": status, "s": schluessel, "heute": business_today(), "kennung": datenlizenz_kennung,
        "klaerung": f"{begruendung.strip()} ({akteur}, {business_today():%d.%m.%Y})"})
    return quelle_lesen(db, schluessel)


def anfragen(db: Session, offen: bool = False, quelle: Optional[str] = None) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(_SQL_ANFRAGEN), {"offen": offen, "quelle": quelle,
                                                              "heute": business_today()}).mappings()]


def anfrage(db: Session, anfrage_id: str) -> dict[str, Any]:
    zeile = db.execute(text(_SQL_ANFRAGE), {"id": anfrage_id, "heute": business_today()}).mappings().first()
    if zeile is None:
        raise EntityNotFoundError("Rechteanfrage", anfrage_id)
    return dict(zeile)


def anfrage_anlegen(db: Session, schluessel: str, adressat: str, kanal: str, gegenstand: str, akteur: str,
                    wiedervorlage_am: Optional[date] = None) -> dict[str, Any]:
    q = quelle_lesen(db, schluessel)
    if q["rechtestatus"] == "open_data":
        raise ValidationFailedError(f"{q['bezeichnung']}: offene Daten - keine Anfrage noetig.")
    if kanal not in KANAELE:
        raise ValidationFailedError(f"Unbekannter Kanal {kanal!r}. Erlaubt: {', '.join(KANAELE)}")
    if not (adressat or "").strip() or not (gegenstand or "").strip():
        raise ValidationFailedError("Adressat (Organisation) und Gegenstand der Anfrage sind anzugeben.")
    neu = db.execute(text(_SQL_ANFRAGE_NEU), {"q": schluessel, "adressat": adressat.strip(), "kanal": kanal,
                                              "gegenstand": gegenstand.strip(), "wv": wiedervorlage_am,
                                              "von": akteur}).scalar_one()
    return anfrage(db, neu)


def anfrage_versendet(db: Session, anfrage_id: str, akteur: str, versendet_am: Optional[date] = None,
                      wiedervorlage_am: Optional[date] = None) -> dict[str, Any]:
    a = anfrage(db, anfrage_id)
    if a["status"] != "vorbereitet":
        raise ValidationFailedError(f"Die Anfrage ist {a['status']}, nicht vorbereitet.")
    am = versendet_am or business_today()
    wv = wiedervorlage_am or date.fromordinal(am.toordinal() + 28)
    if wv < am:
        raise ValidationFailedError("Die Wiedervorlage liegt vor dem Versand.")
    db.execute(text(_SQL_VERSENDET), {"id": anfrage_id, "am": am, "wv": wv, "von": akteur})
    if a["rechtestatus"] in ("permission_required", "contract_required"):
        db.execute(text(_SQL_STATUS), {"s": a["quelle"], "status": "permission_requested"})
    return anfrage(db, anfrage_id)


def anfrage_beantworten(db: Session, tenant_id: str, anfrage_id: str, akteur: str, *, erteilt: bool, antwort: str,
                        antwort_am: Optional[date] = None, nachweis_dokument_id: Optional[str] = None,
                        rechte: Optional[dict[str, Optional[str]]] = None) -> dict[str, Any]:
    """Antwort festhalten. Erteilt: Nachweis im DMS Pflicht, Quelle -> permission_granted mit den erteilten Rechten.
    Abgelehnt: Quelle -> restricted (bestehende Freischaltungen enden)."""
    a = anfrage(db, anfrage_id)
    if a["status"] != "versendet":
        raise ValidationFailedError(f"Die Anfrage ist {a['status']}, nicht versendet.")
    if not (antwort or "").strip():
        raise ValidationFailedError("Die Antwort (Inhalt, Umfang der Freigabe) ist festzuhalten.")
    if erteilt:
        if not nachweis_dokument_id:
            raise ValidationFailedError("Eine erteilte Freigabe braucht das schriftliche Nachweisdokument im DMS.")
        if not db.execute(text(_SQL_DOKUMENT), {"t": tenant_id, "id": nachweis_dokument_id}).first():
            raise ValidationFailedError(f"Nachweisdokument {nachweis_dokument_id} ist im DMS nicht vorhanden.")
    db.execute(text(_SQL_BEANTWORTET), {
        "id": anfrage_id, "status": "erteilt" if erteilt else "abgelehnt", "am": antwort_am or business_today(),
        "antwort": antwort.strip(), "nm": tenant_id if erteilt else None,
        "nd": nachweis_dokument_id if erteilt else None, "von": akteur})
    begruendung = f"Antwort auf Rechteanfrage {anfrage_id} an {a['adressat']}: {antwort.strip()}"
    if erteilt:
        rechte_setzen(db, a["quelle"], "permission_granted", rechte or {}, begruendung, akteur)
    else:
        rechte_setzen(db, a["quelle"], "restricted", {}, begruendung, akteur)
    return anfrage(db, anfrage_id)


def _tag(wert: Optional[datetime]) -> Optional[date]:
    if wert is None:
        return None
    return wert.astimezone(ZoneInfo("Europe/Berlin")).date() if wert.tzinfo else wert.date()


def herkunft(db: Session, tenant_id: str, schluessel: str, lauf_id: Optional[str]) -> dict[str, Any]:
    """Quellenkennzeichnung eines Katalogeintrags (Punkt 28): Quellenangabe im Wortlaut der Quelle mit Jahr und
    Datenstand, Abrufdatum, Lizenz und Veraenderungshinweis. Normalisierte Felder gelten als veraendert."""
    z = db.execute(text(_SQL_HERKUNFT), {"s": schluessel, "lauf": lauf_id, "t": tenant_id}).mappings().first()
    if z is None:
        raise EntityNotFoundError("Katalogquelle", schluessel)
    abgerufen = _tag(z["beendet_am"])
    stand = z["quelle_stand"] or (f"Abruf {abgerufen:%d.%m.%Y}" if abgerufen else "Stand unbekannt")
    jahr = str(abgerufen.year) if abgerufen else str(business_today().year)
    vorlage = z["quellenangabe"] or f"Quelle: {schluessel} {{jahr}}, {{stand}}"
    return {
        "quelle": schluessel, "quellenangabe": vorlage.replace("{jahr}", jahr).replace("{stand}", stand),
        "datenstand": z["quelle_stand"], "abgerufen_am": abgerufen,
        "lizenz": z["datenlizenz_kennung"] or z["lizenz"], "lizenz_fundstelle": z["lizenz_fundstelle"],
        "veraenderungshinweis": "Daten von VALEO normalisiert (Feldnamen, Datumsformat); Inhalt unveraendert.",
    }


__all__ = ["STATUS", "STATUS_TEXT", "RECHTE", "anfrage", "anfrage_anlegen", "anfrage_beantworten",
           "anfrage_versendet", "anfragen", "herkunft", "rechte_setzen"]
