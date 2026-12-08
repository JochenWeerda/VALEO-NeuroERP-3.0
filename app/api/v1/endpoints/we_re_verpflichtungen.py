"""Liste ‚geliefert, nicht berechnet' (Z2d, 08.12.2026): WE/RE-Positionen aus bestaetigten Streckenlieferungen.

Gebuchte und teilverrechnete Positionen (Wareneinsatz an WE/RE ist gebucht, die Eingangsrechnung fehlt noch) sowie
Klaerungen (keine belastbare Bewertung oder keine freigegebene Kontierung - sichtbar, aber ungebucht).
"""
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth.finance_roles import finance_read, finance_write
from app.core.database import get_db
from app.auth.deps import get_current_user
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


class WeReVergleich(BaseModel):
    schluessel: Optional[str] = None
    nebenbuch: Decimal
    hauptbuch: Decimal
    differenz: Decimal


class WeReAbstimmung(BaseModel):
    stichtag: date
    je_konto: list[WeReVergleich]
    je_lieferant: list[WeReVergleich]
    nebenbuch: Decimal
    hauptbuch: Decimal
    differenz: Decimal
    klaerungen: int
    rechnungen_ohne_kreditoren_op: list[str]
    abgestimmt: bool


class KlaerungAufloesen(BaseModel):
    buchungsdatum: Optional[date] = None


class KlaerungAufgeloest(BaseModel):
    position_id: str
    journal_entry_id: str
    betrag: Decimal
    preisquelle: str


@router.get("/abstimmung", response_model=WeReAbstimmung, summary="Abstimmung WE/RE zum Stichtag",
            dependencies=[Depends(finance_read)])
def we_re_abstimmung(
    stichtag: Optional[date] = Query(None, description="Stichtag (z. B. 31.12.); leer = heute"),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> WeReAbstimmung:
    from app.finance.we_re import abstimmung

    return WeReAbstimmung.model_validate(abstimmung(db, tenant_id, stichtag))


@router.post("/{position_id}/klaerung-aufloesen", response_model=KlaerungAufgeloest,
             summary="Klaerung nach ergaenzter Kontierung oder Preisfeststellung aufloesen",
             dependencies=[Depends(finance_write)])
def klaerung_aufloesen(
    position_id: str,
    payload: KlaerungAufloesen,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
    nutzer: dict = Depends(get_current_user),
) -> KlaerungAufgeloest:
    from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
    from app.finance.we_re import klaerung_aufloesen as aufloesen

    wer = str((nutzer or {}).get("sub") or "").strip()
    if not wer:  # gebucht wird nur mit einer Person aus der Anmeldung
        raise HTTPException(403, "Buchung nur mit angemeldeter Person.")
    try:
        ergebnis = aufloesen(db, tenant_id, position_id, wer, payload.buchungsdatum)
    except EntityNotFoundError as fehlt:
        db.rollback()
        raise HTTPException(404, fehlt.detail) from fehlt
    except (ConflictError, ValidationFailedError) as abgelehnt:
        db.rollback()
        raise HTTPException(409, abgelehnt.detail) from abgelehnt
    db.commit()
    return KlaerungAufgeloest.model_validate(ergebnis)
