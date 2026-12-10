"""Tatsaechlicher physischer Schwund als eigene Warenbewegung (Abrechnungsmodell A-D, Nutzerentscheidung 08.12.2026).

Ein kaufmaennischer Mengenabzug (Kategorie B: Feuchte, Besatz, rechnerischer Schwund) aendert den Lagerbestand **nie**.
Tritt physischer Trocknungs-, Reinigungs- oder Lagerschwund tatsaechlich ein (gemessen, gewogen, gezaehlt), wird er hier
als eigene Bewegung (Kategorie A) gebucht - ueber den einen Bestandsbuchungsweg ``WarehouseService.book_stock_movement``
(Lagerplatz, Bestandsbuch und Artikelbestand gemeinsam, idempotent ueber den Buchungsschluessel).
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

ARTEN = {"trocknung": "schwund_trocknung", "reinigung": "schwund_reinigung", "lager": "schwund_lager"}


def buche_schwund(db: Session, tenant_id: str, *, lagerplatz_id: str, artikel_id: str, menge_kg: Decimal, art: str,
                  bezug: str, grund: str, commit: bool = False) -> str:
    """Physischen Schwund buchen. ``bezug`` (z. B. Trocknungspartie, Inventur) macht die Buchung wiederholbar ohne
    Doppelbuchung; ``grund`` dokumentiert Messung/Zaehlung."""
    from app.services.warehouse_service import WarehouseService

    if art not in ARTEN:
        raise ValueError(f"Schwundart {art!r} unbekannt ({', '.join(ARTEN)}).")
    menge = Decimal(str(menge_kg))
    if menge <= 0:
        raise ValueError("Schwundmenge muss positiv sein.")
    if not (bezug or "").strip() or not (grund or "").strip():
        raise ValueError("Schwund braucht Bezug und Grund (Messung, Waage, Zaehlung).")
    return WarehouseService(db, tenant_id).book_stock_movement(
        lagerplatz_id, artikel_id, None, None, -menge, None, ARTEN[art], reference=f"{bezug} - {grund}"[:200],
        commit=commit, buchungsschluessel=f"schwund:{art}:{bezug}")
