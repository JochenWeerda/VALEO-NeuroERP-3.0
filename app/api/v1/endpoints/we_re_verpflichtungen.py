"""Liste ‚geliefert, nicht berechnet' (Z2d, 08.12.2026): WE/RE-Positionen aus bestaetigten Streckenlieferungen.

Gebuchte und teilverrechnete Positionen (Wareneinsatz an WE/RE ist gebucht, die Eingangsrechnung fehlt noch) sowie
Klaerungen (keine belastbare Bewertung oder keine freigegebene Kontierung - sichtbar, aber ungebucht).
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.auth.finance_roles import finance_read
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/fibu/we-re", tags=["FIBU - WE/RE"])


class WeRePosition(BaseModel):
    id: str
    lieferung_id: str
    lieferung_nr: str
    bestellung_id: Optional[str] = None
    kontrakt_nr: Optional[str] = None
    lieferant_id: Optional[str] = None
    artikel_nr: str
    liefer_datum: date
    menge: Decimal
    einheit: str
    preis: Optional[Decimal] = None
    preisquelle: str
    preisherkunft: Optional[str] = None
    regelversion: str
    betrag: Optional[Decimal] = None
    verrechnet: Decimal
    offen: Decimal
    status: str
    klaerung_grund: Optional[str] = None
    journal_entry_id: Optional[str] = None
    erfasst_von: str
    alter_tage: int


@router.get("/offen", response_model=list[WeRePosition], summary="Geliefert, nicht berechnet",
            dependencies=[Depends(finance_read)])
def geliefert_nicht_berechnet(
    lieferant_id: Optional[str] = Query(None),
    bis: Optional[date] = Query(None, description="Lieferdatum bis (Stichtag, z. B. Periodenende)"),
    status: Optional[str] = Query(None, pattern="^(gebucht|teilverrechnet|klaerung)$"),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> list[WeRePosition]:
    from app.finance.we_re import offene_positionen

    return [WeRePosition.model_validate(z) for z in offene_positionen(db, tenant_id, lieferant_id=lieferant_id,
                                                                       bis=bis, status=status)]
