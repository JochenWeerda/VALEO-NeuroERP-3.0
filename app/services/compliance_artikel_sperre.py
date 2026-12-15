"""Artikelsperre - ein Ort fuer den Zustand, einer fuer die Geschichte (Plan 15.12.2026, Paket 2.1).

Vorher gab es zwei Sperr-Engines, die nichts voneinander wussten: ``/compliance/artikel-sperre`` schrieb den Zustand
nach ``domain_shared.artikel_sperren``, ``/compliance/artikel/{id}/sperre`` nur eine Zeile ins Audit
``domain_compliance.compliance_artikel_sperre_audit`` - und kein Beleg fragte eine der beiden. Jetzt:

- **Zustand** ``artikel_sperren`` (eine Zeile je Artikel: Grund, befristet bis, aktiv/aufgehoben),
- **Geschichte** im Audit (jede Sperre, Freigabe, Stornierung mit gepruefter Identitaet),
- beide in derselben Transaktion, ueber diesen Dienst allein.

``articles.is_active`` ist keine Sperre: es heisst "Artikel laeuft aus / nicht mehr fuehren" (Stamm), die Sperre
heisst "vorlaeufig nicht verkaufen/verwenden, mit Grund" (Qualitaet, Recht).
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

SPERRGRUENDE = frozenset({"NACHBAUPFLICHT", "FUTTERMITTELRECHT", "ZULASSUNG_ABGELAUFEN", "MYKOTOXIN", "QUALITAET",
                          "MANUELL"})
SPERRE, FREIGABE, STORNO = "SPERRE", "FREIGABE", "STORNO"

#: Bedingung "Artikel ``a`` ist frei" fuer Abfragen ueber ``domain_inventory.articles a`` (Belegauswahl).
NICHT_GESPERRT = (
    "NOT EXISTS (SELECT 1 FROM domain_shared.artikel_sperren s WHERE s.tenant_id = a.tenant_id "
    "AND s.artikel_id = a.id AND s.status = 'AKTIV' AND (s.gesperrt_bis IS NULL OR s.gesperrt_bis >= CURRENT_DATE))"
)

_AKTIV = """SELECT id, artikel_id, sperrgrund, gesperrt_bis, bemerkung, gesperrt_am
            FROM domain_shared.artikel_sperren
            WHERE tenant_id = :t AND artikel_id = :a AND status = 'AKTIV'
              AND (gesperrt_bis IS NULL OR gesperrt_bis >= CURRENT_DATE)"""


def aktive_sperre(db: Session, tenant_id: str, artikel_id: str) -> Optional[dict[str, Any]]:
    """Die wirksame Sperre des Artikels oder None (abgelaufene Befristung zaehlt nicht)."""
    zeile = db.execute(text(_AKTIV), {"t": tenant_id, "a": artikel_id}).mappings().first()
    return dict(zeile) if zeile else None


def _protokoll(db: Session, tenant_id: str, artikel_id: str, aktion: str, akteur: str, grund: Optional[str],
               nachweis_ref: Optional[str]) -> None:
    db.execute(text(
        "INSERT INTO domain_compliance.compliance_artikel_sperre_audit "
        "(id, artikel_id, tenant_id, aktion, operator, grund, nachweis_ref, created_at) "
        "VALUES (:id, :a, :t, :aktion, :akteur, :grund, :nachweis, clock_timestamp())"),
        {"id": str(uuid.uuid4()), "a": artikel_id, "t": tenant_id, "aktion": aktion, "akteur": akteur,
         "grund": grund, "nachweis": nachweis_ref})


def sperren(db: Session, tenant_id: str, artikel_id: str, *, sperrgrund: str, akteur: str,
            gesperrt_bis: Optional[date] = None, bemerkung: Optional[str] = None,
            nachweis_ref: Optional[str] = None) -> dict[str, Any]:
    """Sperrt den Artikel (oder aendert Grund/Befristung der bestehenden Sperre); schreibt die Geschichte mit."""
    if sperrgrund not in SPERRGRUENDE:
        raise ValidationFailedError(f"Ungueltiger Sperrgrund. Erlaubt: {sorted(SPERRGRUENDE)}")
    if not db.execute(text("SELECT 1 FROM domain_inventory.articles WHERE tenant_id = :t AND id = :a"),
                      {"t": tenant_id, "a": artikel_id}).first():
        raise ValidationFailedError(f"Artikel {artikel_id} ist im Mandanten nicht bekannt.")
    zeile = db.execute(text(
        """INSERT INTO domain_shared.artikel_sperren
             (id, tenant_id, artikel_id, sperrgrund, gesperrt_bis, bemerkung, gesperrt_am, status)
           VALUES (:id, :t, :a, :grund, :bis, :bemerkung, now(), 'AKTIV')
           ON CONFLICT (tenant_id, artikel_id) DO UPDATE SET
             sperrgrund = EXCLUDED.sperrgrund, gesperrt_bis = EXCLUDED.gesperrt_bis,
             bemerkung = EXCLUDED.bemerkung, gesperrt_am = now(), status = 'AKTIV'
           RETURNING id, artikel_id, sperrgrund, gesperrt_bis, bemerkung, gesperrt_am, status"""),
        {"id": str(uuid.uuid4()), "t": tenant_id, "a": artikel_id, "grund": sperrgrund, "bis": gesperrt_bis,
         "bemerkung": bemerkung}).mappings().one()
    _protokoll(db, tenant_id, artikel_id, SPERRE, akteur, f"{sperrgrund}: {bemerkung}" if bemerkung else sperrgrund,
               nachweis_ref)
    return dict(zeile)


def aufheben(db: Session, tenant_id: str, artikel_id: str, *, akteur: str, storno: bool = False,
             bemerkung: Optional[str] = None, nachweis_ref: Optional[str] = None) -> dict[str, Any]:
    """Hebt die wirksame Sperre auf - als Freigabe (Grund entfallen) oder Storno (Sperre war ein Irrtum)."""
    zeile = db.execute(text(
        """UPDATE domain_shared.artikel_sperren SET status = 'AUFGEHOBEN', bemerkung = coalesce(:bemerkung, bemerkung)
           WHERE tenant_id = :t AND artikel_id = :a AND status = 'AKTIV'
             AND (gesperrt_bis IS NULL OR gesperrt_bis >= CURRENT_DATE)
           RETURNING artikel_id, status"""),
        {"t": tenant_id, "a": artikel_id, "bemerkung": bemerkung}).mappings().first()
    if not zeile:
        raise ValidationFailedError(f"Artikel {artikel_id} ist nicht gesperrt.")
    _protokoll(db, tenant_id, artikel_id, STORNO if storno else FREIGABE, akteur, bemerkung, nachweis_ref)
    return dict(zeile)


def geschichte(db: Session, tenant_id: str, artikel_id: str) -> list[dict[str, Any]]:
    """Alle Sperren, Freigaben und Stornierungen des Artikels, aelteste zuerst."""
    return [dict(z) for z in db.execute(text(
        "SELECT id, artikel_id, aktion, operator, grund, nachweis_ref, created_at "
        "FROM domain_compliance.compliance_artikel_sperre_audit WHERE tenant_id = :t AND artikel_id = :a "
        "ORDER BY created_at, id"), {"t": tenant_id, "a": artikel_id}).mappings()]


def liste(db: Session, tenant_id: str, sperrgrund: Optional[str] = None) -> list[dict[str, Any]]:
    """Alle wirksamen Sperren des Mandanten, neueste zuerst."""
    return [dict(z) for z in db.execute(text(
        "SELECT id, artikel_id, sperrgrund, gesperrt_bis, bemerkung, gesperrt_am FROM domain_shared.artikel_sperren "
        "WHERE tenant_id = :t AND status = 'AKTIV' AND (gesperrt_bis IS NULL OR gesperrt_bis >= CURRENT_DATE) "
        "AND (CAST(:grund AS text) IS NULL OR sperrgrund = :grund) ORDER BY gesperrt_am DESC"),
        {"t": tenant_id, "grund": sperrgrund}).mappings()]
