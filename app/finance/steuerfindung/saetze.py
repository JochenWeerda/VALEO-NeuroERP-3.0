"""Versionierte Steuersaetze (``domain_erp.steuersaetze``) - Leser fuer die Steuerfindung.

Nur freigegebene Saetze zaehlen. Gibt es fuer Satzart und Datum keinen, liefert der Leser ``None``; die Steuerfindung
meldet dann Pruefbedarf statt einen Satz anzunehmen.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

SatzLeser = Callable[[str, date], Optional[Decimal]]


def satz(db: Session, tenant_id: str, satzart: str, am: date, land: str = "DE") -> Optional[Decimal]:
    wert = db.execute(text(
        "SELECT satz FROM domain_erp.steuersaetze WHERE tenant_id = :t AND land = :land AND satzart = :art "
        "AND freigabe = 'freigegeben' AND gueltig_von <= :am AND (gueltig_bis IS NULL OR gueltig_bis >= :am) "
        "ORDER BY gueltig_von DESC LIMIT 1"), {"t": tenant_id, "land": land, "art": satzart, "am": am}).scalar()
    return Decimal(str(wert)) if wert is not None else None


def leser(db: Session, tenant_id: str) -> SatzLeser:
    """Satzleser eines Mandanten fuer ``engine.bestimme``."""
    return lambda satzart, am: satz(db, tenant_id, satzart, am)


def richte_steuersaetze_ein(db: Session, tenant_id: str) -> int:
    """Legt die in der Vorgabe bestaetigten Saetze fuer einen Mandanten an (Bestehendes bleibt); liefert die Anzahl."""
    anzahl = 0
    for satzart, wert, von, grundlage in SAAT:
        anzahl += db.execute(text(
            "INSERT INTO domain_erp.steuersaetze (tenant_id, satzart, satz, gueltig_von, rechtsgrundlage, quelle, "
            "freigabe) VALUES (:t, :art, :satz, :von, :grundlage, 'Vorgabe Steuerfindung 03.12.2026', 'freigegeben') "
            "ON CONFLICT DO NOTHING"),
            {"t": tenant_id, "art": satzart, "satz": Decimal(wert), "von": date.fromisoformat(von),
             "grundlage": grundlage}).rowcount
    return anzahl


#: Bestaetigte Saetze (Vorgabe 03.12.2026) - gleiche Werte wie die Migration steuersaetze_20261203 (Test prueft das).
SAAT = (
    ("regel", "19", "2007-01-01", "§ 12 Abs. 1 UStG"),
    ("ermaessigt", "7", "1983-07-01", "§ 12 Abs. 2 UStG, Anlage 2"),
    ("null", "0", "2023-01-01", "§ 12 Abs. 3 UStG"),
    ("pauschal_24", "7.8", "2025-01-01", "§ 24 Abs. 1 Satz 1 Nr. 3 UStG"),
    ("forst_24", "5.5", "2025-01-01", "§ 24 Abs. 1 Satz 1 Nr. 1 UStG"),
)
