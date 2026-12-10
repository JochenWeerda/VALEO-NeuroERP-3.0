"""Rohertrag je Vorgang (Z2d-4, 08.12.2026): erwartet, vorlaeufig, endgueltig - je Vorgang, Artikel, Kontrakt, Kunde,
Lieferant. Projektion aus Belegen und Buchungen (``app/finance/rohertrag_vorgang.py``)."""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth.finance_roles import finance_read
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/fibu/rohertrag-vorgaenge", tags=["FIBU - Rohertrag je Vorgang"])


class RohertragGruppe(BaseModel):
    id: str
    schluessel: Optional[str] = None
    positionen: int
    vk_auftrag: Decimal
    ek_bestellung: Decimal
    erwartet: Decimal
    vorlaeufig: Decimal
    endgueltig: Decimal
    aktuell: Decimal
    nebenkosten: Decimal = Decimal("0.00")      # aktivierungsfaehig, im Wareneinsatz enthalten (Modell A-D)
    dienstleistungen: Decimal = Decimal("0.00")  # eigenstaendige Leistungen, nicht im Rohertrag
    offene_staende: int
    klaerungen: int


@router.get("", response_model=list[RohertragGruppe], summary="Rohertrag je Vorgang, Artikel, Kontrakt, Kunde, Lieferant",
            dependencies=[Depends(finance_read)])
def rohertrag_vorgaenge(
    gruppe: str = Query("vorgang", pattern="^(vorgang|artikel|kontrakt|kunde|lieferant)$"),
    von: Optional[date] = Query(None, description="Auftragsdatum ab"),
    bis: Optional[date] = Query(None, description="Auftragsdatum bis"),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> list[RohertragGruppe]:
    from app.core.exceptions import ValidationFailedError
    from app.finance.rohertrag_vorgang import gruppiert

    try:
        zeilen = gruppiert(db, tenant_id, gruppe, von=von.isoformat() if von else None,
                           bis=bis.isoformat() if bis else None)
    except ValidationFailedError as fehler:
        raise HTTPException(422, fehler.detail) from fehler
    return [RohertragGruppe(id=f"{gruppe}:{z['schluessel']}", **{**z, "schluessel": None if z["schluessel"] is None
                                                                 else str(z["schluessel"])}) for z in zeilen]
