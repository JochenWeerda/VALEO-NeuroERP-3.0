"""Belegnummern beim Einstieg reservieren - lueckenlos (Nutzervorgabe 02.12.2026, GoBD).

Die Anlagemaske zeigt beim Oeffnen die naechste Nummer als reserviert. Dieselbe Person bekommt beim erneuten Oeffnen
dieselbe Nummer (24 h). Die Anlage bindet sie an den Entwurf, die Freigabe behaelt sie. Was nicht verbraucht wird
(abgelaufene Reservierung, geloeschter Entwurf), geht in den Pool und wird vor dem Zaehler wieder vergeben - so bleibt
der Nummernkreis ohne Luecke. Tabelle: ``domain_docflow.number_reservations`` (Migration belegnummer_reservierung).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

RESERVIERUNG_GUELTIG = timedelta(hours=24)


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def vom_zaehler(db: Session, tenant_id: str, doc_type: str, year: int) -> tuple[int, str]:
    """Naechste Nummer aus ``number_series`` (Zeile gesperrt); ``(laufende Nummer, Belegnummer)``."""
    from app.services.docflow_service import DOC_PREFIX

    prefix = DOC_PREFIX.get(doc_type, "DOC")
    row = db.execute(text(
        "SELECT id, counter, prefix, width FROM domain_docflow.number_series "
        "WHERE tenant_id = :t AND doc_type = :d AND year = :y FOR UPDATE"),
        {"t": tenant_id, "d": doc_type, "y": year}).mappings().first()
    if not row:
        current, width = 1, 6
        db.execute(text(
            "INSERT INTO domain_docflow.number_series (id, tenant_id, doc_type, year, prefix, counter, width, updated_at) "
            "VALUES (:id, :t, :d, :y, :p, 2, :w, NOW())"),
            {"id": str(uuid4()), "t": tenant_id, "d": doc_type, "y": year, "p": prefix, "w": width})
    else:
        current, width = int(row["counter"]), int(row["width"])
        prefix = row.get("prefix") or prefix
        db.execute(text("UPDATE domain_docflow.number_series SET counter = :c, updated_at = NOW() WHERE id = :id"),
                   {"c": current + 1, "id": row["id"]})
    return current, f"{prefix}-{year}-{str(current).zfill(width)}"


def _ziehe(db: Session, tenant_id: str, doc_type: str, jetzt: datetime) -> dict[str, Any]:
    """Eine unbenutzte Nummer: zuerst die kleinste aus dem Pool, sonst vom Zaehler (neue Zeile, noch ohne Zustand)."""
    frei = db.execute(text(
        "SELECT id, doc_number FROM domain_docflow.number_reservations WHERE tenant_id = :t AND doc_type = :d "
        "AND header_id IS NULL AND reserved_by IS NULL AND vergeben_am IS NULL "
        "ORDER BY year, number LIMIT 1 FOR UPDATE SKIP LOCKED"), {"t": tenant_id, "d": doc_type}).mappings().first()
    if frei:
        return dict(frei)
    from app.core.business_time import business_date_at

    year = business_date_at(jetzt).year
    nummer, doc_number = vom_zaehler(db, tenant_id, doc_type, year)
    zeile = {"id": str(uuid4()), "doc_number": doc_number}
    # Sofort mit Zustand "reserviert durch das System" anlegen, damit sie nicht als frei gilt, bis der Aufrufer sie
    # bindet oder einem Bearbeiter gibt.
    db.execute(text(
        "INSERT INTO domain_docflow.number_reservations (id, tenant_id, doc_type, year, number, doc_number, reserved_by, "
        "reserved_at) VALUES (:id, :t, :d, :y, :n, :dn, 'system', :jetzt)"),
        {"id": zeile["id"], "t": tenant_id, "d": doc_type, "y": year, "n": nummer, "dn": doc_number, "jetzt": jetzt})
    return zeile


def _abgelaufene_freigeben(db: Session, tenant_id: str, doc_type: str, jetzt: datetime) -> None:
    db.execute(text(
        "UPDATE domain_docflow.number_reservations SET reserved_by = NULL WHERE tenant_id = :t AND doc_type = :d "
        "AND header_id IS NULL AND vergeben_am IS NULL AND reserved_by IS NOT NULL AND reserved_at < :grenze"),
        {"t": tenant_id, "d": doc_type, "grenze": jetzt - RESERVIERUNG_GUELTIG})


def reservieren(db: Session, tenant_id: str, doc_type: str, akteur: str,
                jetzt: Optional[datetime] = None) -> dict[str, Any]:
    """Die Nummer fuer die Anlagemaske: dieselbe Person bekommt dieselbe offene Reservierung (verlaengert)."""
    if not (akteur or "").strip():
        raise ValueError("Reservieren braucht einen angemeldeten Bearbeiter.")
    jetzt = jetzt or _jetzt()
    _abgelaufene_freigeben(db, tenant_id, doc_type, jetzt)
    eigene = db.execute(text(
        "SELECT id, doc_number FROM domain_docflow.number_reservations WHERE tenant_id = :t AND doc_type = :d "
        "AND reserved_by = :a AND header_id IS NULL ORDER BY number LIMIT 1 FOR UPDATE"),
        {"t": tenant_id, "d": doc_type, "a": akteur}).mappings().first()
    zeile = dict(eigene) if eigene else _ziehe(db, tenant_id, doc_type, jetzt)
    db.execute(text("UPDATE domain_docflow.number_reservations SET reserved_by = :a, reserved_at = :jetzt WHERE id = :id"),
               {"a": akteur, "jetzt": jetzt, "id": zeile["id"]})
    return {"doc_number": zeile["doc_number"], "reserviert_bis": (jetzt + RESERVIERUNG_GUELTIG).isoformat()}


def nummer_fuer_neuen_beleg(db: Session, tenant_id: str, doc_type: str, akteur: Optional[str],
                            jetzt: Optional[datetime] = None) -> dict[str, Any]:
    """Vor dem Anlegen: die offene Reservierung der Person, sonst eine gezogene Nummer. ``anbinden`` nach dem Insert."""
    jetzt = jetzt or _jetzt()
    if akteur:
        _abgelaufene_freigeben(db, tenant_id, doc_type, jetzt)
        eigene = db.execute(text(
            "SELECT id, doc_number FROM domain_docflow.number_reservations WHERE tenant_id = :t AND doc_type = :d "
            "AND reserved_by = :a AND header_id IS NULL ORDER BY number LIMIT 1 FOR UPDATE"),
            {"t": tenant_id, "d": doc_type, "a": akteur}).mappings().first()
        if eigene:
            return dict(eigene)
    return _ziehe(db, tenant_id, doc_type, jetzt)


def anbinden(db: Session, tenant_id: str, reservierung_id: str, header_id: str) -> None:
    db.execute(text(
        "UPDATE domain_docflow.number_reservations SET header_id = :h, reserved_by = NULL "
        "WHERE tenant_id = :t AND id = :id"), {"h": header_id, "t": tenant_id, "id": reservierung_id})


def gebundene_nummer(db: Session, tenant_id: str, header_id: str) -> Optional[str]:
    return db.execute(text(
        "SELECT doc_number FROM domain_docflow.number_reservations WHERE tenant_id = :t AND header_id = :h"),
        {"t": tenant_id, "h": header_id}).scalar()


def vergeben(db: Session, tenant_id: str, header_id: str, doc_type: str, jetzt: Optional[datetime] = None) -> str:
    """Freigabe: die gebundene Nummer bleibt und gilt als vergeben; ohne Bindung (Altentwurf) wird eine gezogen."""
    jetzt = jetzt or _jetzt()
    nummer = gebundene_nummer(db, tenant_id, header_id)
    if nummer is None:
        zeile = _ziehe(db, tenant_id, doc_type, jetzt)
        anbinden(db, tenant_id, zeile["id"], header_id)
        nummer = zeile["doc_number"]
    db.execute(text(
        "UPDATE domain_docflow.number_reservations SET vergeben_am = :jetzt WHERE tenant_id = :t AND header_id = :h"),
        {"jetzt": jetzt, "t": tenant_id, "h": header_id})
    return nummer


def zurueckgeben(db: Session, tenant_id: str, header_id: str) -> None:
    """Geloeschter Entwurf: seine Nummer geht in den Pool (vergebene Nummern nie)."""
    db.execute(text(
        "UPDATE domain_docflow.number_reservations SET header_id = NULL, reserved_by = NULL "
        "WHERE tenant_id = :t AND header_id = :h AND vergeben_am IS NULL"), {"t": tenant_id, "h": header_id})
