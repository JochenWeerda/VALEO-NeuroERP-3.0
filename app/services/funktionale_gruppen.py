"""Funktionale Gruppen des Artikels (ADR artikelmodell-20261210 Punkt 3; Plan 15.12.2026, Paket 2.2).

Getrennt von der Warengruppe der Hierarchie ordnet jede Gruppenart (Kontenfindung, Rabatt, Statistik, Kalkulation,
Qualitaet, Disposition) einen Artikel hoechstens einer Gruppe zu. Als erste liest die Kontierung ihre Gruppe hier:
``kontierungsregeln_agrar.artikelgruppe`` und ``lager_kontenzuordnung.artikelgruppe`` nennen den Schluessel der
**Kontenfindungsgruppe**, nicht mehr den Freitext ``articles.warengruppe``.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

GRUPPENARTEN = ("kontenfindung", "rabatt", "statistik", "kalkulation", "qualitaet", "disposition")
KONTENFINDUNG = "kontenfindung"

#: Schluessel der Kontenfindungsgruppe des Artikels ``a`` als Teilabfrage (Kontierungs-SQL ueber ``articles a``).
KONTENFINDUNGSGRUPPE_VON_A = (
    "(SELECT g.schluessel FROM domain_inventory.artikel_funktionale_gruppen z "
    "JOIN domain_shared.funktionale_gruppen g ON g.id = z.gruppe_id AND g.tenant_id = z.tenant_id "
    "WHERE z.tenant_id = a.tenant_id AND z.artikel_id = a.id AND z.gruppenart = 'kontenfindung')"
)


def _art(gruppenart: str) -> str:
    if gruppenart not in GRUPPENARTEN:
        raise ValidationFailedError(f"Unbekannte Gruppenart {gruppenart!r}. Erlaubt: {', '.join(GRUPPENARTEN)}")
    return gruppenart


def liste(db: Session, tenant_id: str, gruppenart: Optional[str] = None, nur_aktive: bool = False
          ) -> list[dict[str, Any]]:
    return [dict(z) for z in db.execute(text(
        "SELECT id, gruppenart, schluessel, bezeichnung, aktiv FROM domain_shared.funktionale_gruppen "
        "WHERE tenant_id = :t AND (CAST(:art AS text) IS NULL OR gruppenart = :art) AND (aktiv OR NOT :nur_aktive) "
        "ORDER BY gruppenart, schluessel"),
        {"t": tenant_id, "art": _art(gruppenart) if gruppenart else None, "nur_aktive": nur_aktive}).mappings()]


def anlegen(db: Session, tenant_id: str, gruppenart: str, schluessel: str, bezeichnung: Optional[str] = None
            ) -> dict[str, Any]:
    schluessel = (schluessel or "").strip()
    if not schluessel:
        raise ValidationFailedError("Schluessel der Gruppe fehlt.")
    zeile = db.execute(text(
        "INSERT INTO domain_shared.funktionale_gruppen (tenant_id, gruppenart, schluessel, bezeichnung) "
        "VALUES (:t, :art, :s, :b) ON CONFLICT ON CONSTRAINT uq_funktionale_gruppen_schluessel DO NOTHING "
        "RETURNING id, gruppenart, schluessel, bezeichnung, aktiv"),
        {"t": tenant_id, "art": _art(gruppenart), "s": schluessel, "b": (bezeichnung or schluessel).strip()}
    ).mappings().first()
    if zeile is None:
        raise ValidationFailedError(f"Die Gruppe {schluessel} gibt es in dieser Gruppenart schon.")
    return dict(zeile)


def sicherstellen(db: Session, tenant_id: str, gruppenart: str, schluessel: str) -> None:
    """Legt die Gruppe an, wenn es sie nicht gibt (Einrichtung, z. B. Standardartikel); eine inaktive bleibt inaktiv."""
    db.execute(text(
        "INSERT INTO domain_shared.funktionale_gruppen (tenant_id, gruppenart, schluessel, bezeichnung) "
        "VALUES (:t, :art, :s, :s) ON CONFLICT ON CONSTRAINT uq_funktionale_gruppen_schluessel DO NOTHING"),
        {"t": tenant_id, "art": _art(gruppenart), "s": schluessel.strip()})


def gruppe_pruefen(db: Session, tenant_id: str, gruppenart: str, schluessel: str) -> str:
    """Id der aktiven Gruppe zum Schluessel - sonst ein Fehler, der den Schluessel nennt."""
    gruppe_id = db.execute(text(
        "SELECT id FROM domain_shared.funktionale_gruppen WHERE tenant_id = :t AND gruppenart = :art "
        "AND schluessel = :s AND aktiv"), {"t": tenant_id, "art": _art(gruppenart), "s": (schluessel or "").strip()}
    ).scalar_one_or_none()
    if gruppe_id is None:
        raise ValidationFailedError(f"Gruppe {schluessel!r} ({gruppenart}) ist nicht angelegt oder inaktiv.")
    return str(gruppe_id)


def zuordnen(db: Session, tenant_id: str, artikel_id: str, gruppenart: str, schluessel: Optional[str]) -> None:
    """Ordnet den Artikel der Gruppe zu; ``None`` oder leer hebt die Zuordnung dieser Gruppenart auf."""
    if not (schluessel or "").strip():
        db.execute(text("DELETE FROM domain_inventory.artikel_funktionale_gruppen "
                        "WHERE tenant_id = :t AND artikel_id = :a AND gruppenart = :art"),
                   {"t": tenant_id, "a": artikel_id, "art": _art(gruppenart)})
        return
    gruppe_id = gruppe_pruefen(db, tenant_id, gruppenart, schluessel)
    db.execute(text(
        "INSERT INTO domain_inventory.artikel_funktionale_gruppen (tenant_id, artikel_id, gruppenart, gruppe_id) "
        "VALUES (:t, :a, :art, :g) ON CONFLICT ON CONSTRAINT pk_artikel_funktionale_gruppen "
        "DO UPDATE SET gruppe_id = EXCLUDED.gruppe_id"), {"t": tenant_id, "a": artikel_id, "art": gruppenart, "g": gruppe_id})


def gruppen_des_artikels(db: Session, tenant_id: str, artikel_id: str) -> dict[str, str]:
    """Schluessel je Gruppenart, z. B. ``{"kontenfindung": "Saatgut"}``."""
    return {art: schluessel for art, schluessel in db.execute(text(
        "SELECT z.gruppenart, g.schluessel FROM domain_inventory.artikel_funktionale_gruppen z "
        "JOIN domain_shared.funktionale_gruppen g ON g.id = z.gruppe_id AND g.tenant_id = z.tenant_id "
        "WHERE z.tenant_id = :t AND z.artikel_id = :a"), {"t": tenant_id, "a": artikel_id}).all()}


def kontenfindungsgruppe(db: Session, tenant_id: str, artikel_id: str) -> Optional[str]:
    return gruppen_des_artikels(db, tenant_id, artikel_id).get(KONTENFINDUNG)
