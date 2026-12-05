"""Nachweise steuerfreier Lieferungen je Beleg verfolgen (Steuer-Wave C2, Vorgabe 03.12.2026 Abschnitte 5 und 7).

- Bei der Freigabe legt die Steuerfindung fuer eine innergemeinschaftliche Lieferung einen offenen
  Gelangensnachweis, fuer eine Ausfuhr einen offenen Ausfuhrnachweis an - mit Frist (Versand + 30 Tage),
  Verantwortlichem (wer freigibt) und Wiedervorlage. Die Rechnung wird nicht gesperrt.
- Status fuer die Steuerfindung: ``liegt_vor``, ``ausstehend`` oder ``fehlt`` (Frist ueberschritten - Steuerfreiheit
  gefaehrdet, Korrektur pruefen). Eine im Register bestaetigte Gelangensbestaetigung
  (``domain_compliance.gelangensbestaetigung``, gleiche Liefer- oder Rechnungsnummer) zaehlt als Nachweis.
- Ein Folgebeleg (Rechnung aus dem Lieferschein) nutzt den Nachweis seines Vorgaengers.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.business_time import business_today
from app.core.exceptions import EntityNotFoundError, ValidationFailedError

FRIST_TAGE = 30
ESKALATION_TAGE = 30  # nach Ablauf der Frist
ARTEN = {"gelangensnachweis": "Gelangensnachweis", "ausfuhrnachweis": "Ausfuhrnachweis (Ausgangsvermerk/MRN)"}


def anlegen(db: Session, tenant_id: str, header: dict[str, Any], art: str, verantwortlich: Optional[str],
            versand: Optional[date] = None) -> None:
    """Offenen Nachweis fuer den Beleg anlegen (je Beleg und Art einmal)."""
    db.execute(text(
        "INSERT INTO domain_compliance.steuernachweise (tenant_id, header_id, beleg_nr, art, frist, verantwortlich) "
        "VALUES (:t, :h, :nr, :art, :frist, :wer) ON CONFLICT (tenant_id, header_id, art) DO NOTHING"),
        {"t": tenant_id, "h": str(header["id"]), "nr": str(header.get("doc_number") or ""), "art": art,
         "frist": (versand or business_today()) + timedelta(days=FRIST_TAGE), "wer": verantwortlich})


def _register_bestaetigt(db: Session, tenant_id: str, nummern: list[str]) -> Optional[date]:
    zeile = db.execute(text(
        "SELECT erhalten_am FROM domain_compliance.gelangensbestaetigung WHERE tenant_id = :t AND status = 'ERHALTEN' "
        "AND (lieferschein_nr = ANY(:nr) OR rechnung_nr = ANY(:nr)) LIMIT 1"), {"t": tenant_id, "nr": nummern}).first()
    if not zeile:
        return None
    wert = zeile[0]
    return wert.date() if hasattr(wert, "date") else wert


def status(db: Session, tenant_id: str, header_id: str, art: str) -> str:
    """``liegt_vor``/``ausstehend``/``fehlt`` fuer den Beleg oder seinen Vorgaenger; ohne Eintrag ``ausstehend``."""
    kette = [header_id] + [r[0] for r in db.execute(text(
        "SELECT from_header_id::text FROM domain_docflow.document_header_links WHERE tenant_id = :t "
        "AND to_header_id::text = :h"), {"t": tenant_id, "h": header_id})]
    zeile = db.execute(text(
        "SELECT id, status, frist, beleg_nr FROM domain_compliance.steuernachweise WHERE tenant_id = :t "
        "AND header_id = ANY(:kette) AND art = :art ORDER BY (status = 'liegt_vor') DESC LIMIT 1"),
        {"t": tenant_id, "kette": kette, "art": art}).mappings().first()
    nummern = [r[0] for r in db.execute(text(
        "SELECT doc_number FROM domain_docflow.document_headers WHERE tenant_id = :t AND id::text = ANY(:kette)"),
        {"t": tenant_id, "kette": kette})]
    if art == "gelangensnachweis" and (zeile is None or zeile["status"] != "liegt_vor"):
        erhalten = _register_bestaetigt(db, tenant_id, nummern)
        if erhalten:
            if zeile is not None:
                db.execute(text("UPDATE domain_compliance.steuernachweise SET status = 'liegt_vor', erhalten_am = :am, "
                                "referenz = coalesce(referenz, 'Register Gelangensbestaetigung') WHERE id = :id"),
                           {"am": erhalten, "id": zeile["id"]})
            return "liegt_vor"
    if zeile is None:
        return "ausstehend"
    if zeile["status"] == "liegt_vor":
        return "liegt_vor"
    return "fehlt" if zeile["frist"] < business_today() else "ausstehend"


def erfassen(db: Session, tenant_id: str, nachweis_id: str, referenz: Optional[str],
             erhalten_am: Optional[date] = None) -> dict[str, Any]:
    """Nachweis liegt vor (z. B. MRN mit Ausgangsvermerk, Gelangensbestaetigung als Dokument)."""
    ref = (referenz or "").strip()
    if not ref or len(ref) > 64:
        raise ValidationFailedError("Eine Belegreferenz mit 1 bis 64 Zeichen ist erforderlich.")
    getroffen = db.execute(text(
        "UPDATE domain_compliance.steuernachweise SET status = 'liegt_vor', referenz = :ref, erhalten_am = :am "
        "WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": nachweis_id, "ref": ref, "am": erhalten_am or business_today()}).rowcount
    if not getroffen:
        raise EntityNotFoundError("Steuernachweis", nachweis_id)
    return {"id": nachweis_id, "status": "liegt_vor"}


def offene(db: Session, tenant_id: str, limit: int = 200) -> list[dict[str, Any]]:
    """Offene Nachweise, ueberfaellige zuerst; ``eskalation`` ab Frist + 30 Tage."""
    heute = business_today()
    zeilen = db.execute(text(
        "SELECT id, header_id, beleg_nr, art, frist, verantwortlich, created_at FROM domain_compliance.steuernachweise "
        "WHERE tenant_id = :t AND status = 'ausstehend' ORDER BY frist"), {"t": tenant_id}).mappings().fetchmany(limit)
    return [{**{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in z.items()},
             "bezeichnung": ARTEN[z["art"]], "ueberfaellig": z["frist"] < heute,
             "eskalation": z["frist"] + timedelta(days=ESKALATION_TAGE) < heute} for z in zeilen]
