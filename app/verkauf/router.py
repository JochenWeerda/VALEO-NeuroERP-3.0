"""
FastAPI Router fuer den L3-Kundenstamm ``public.kunden`` (Verkauf).

CR-01 (26.12.2026): Jeder Weg ist an den Mandanten aus dem Token gebunden. Bis dahin listete, las, aenderte und
loeschte dieser Router Kunden aller Mandanten; die Tabelle trug keinen Mandanten. Ein fremder Kunde ist 404, auch
fuer Ansprechpartner; eine Kundennummer ist systemweit eindeutig (Anlage einer vergebenen Nummer: 409).

28.12.2026: ``/full`` und ``/profil`` entfallen mit den elf leeren Untertabellen (Profil, Versand, Lieferung/Zahlung,
Datenschutz, Genossenschaft, Freitext, E-Mail-Verteiler, Betriebsgemeinschaften, CpD-Konten, Rabatte, Preise); diese
Fachwege fuehrt der Geschaeftspartner im Kundenstamm (``business_partner_*``, Pflege ``kunden_stamm_pflege``).
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.verkauf import models, schemas

router = APIRouter()


def _kunde(db: Session, tenant_id: str, kunden_nr: str, *optionen) -> models.Kunde:
    """Aktiver Kunde des Mandanten - sonst 404 (auch fuer einen fremden)."""
    kunde = db.query(models.Kunde).options(*optionen).filter(
        models.Kunde.kunden_nr == kunden_nr,
        models.Kunde.tenant_id == tenant_id,
        models.Kunde.geloescht == False,  # noqa: E712 - SQL-Vergleich
    ).first()
    if not kunde:
        raise HTTPException(status_code=404, detail="Kunde nicht gefunden")
    return kunde


@router.get("/kunden", response_model=List[schemas.KundeResponse])
async def list_kunden(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Kunden des Mandanten"""
    return db.query(models.Kunde).filter(
        models.Kunde.tenant_id == tenant_id,
        models.Kunde.geloescht == False,  # noqa: E712 - SQL-Vergleich
    ).order_by(models.Kunde.kunden_nr).offset(skip).limit(limit).all()


@router.get("/kunden/{kunden_nr}", response_model=schemas.KundeResponse)
async def get_kunde(kunden_nr: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    """Kunde abrufen"""
    return _kunde(db, tenant_id, kunden_nr)


@router.post("/kunden", response_model=schemas.KundeResponse, dependencies=SCHREIBEN["VERKAUF"])
async def create_kunde(kunde_data: schemas.KundeCreate, db: Session = Depends(get_db),
                       tenant_id: str = Depends(get_tenant_id)):
    """Neuen Kunden im Mandanten anlegen"""
    # Die Kundennummer ist systemweit eindeutig (Primaerschluessel); ob sie einem fremden Mandanten gehoert, verraet
    # die Antwort nicht.
    if db.get(models.Kunde, kunde_data.kunden_nr) is not None:
        raise HTTPException(status_code=409, detail="Kundennummer ist bereits vergeben")
    kunde = models.Kunde(**kunde_data.model_dump(), tenant_id=tenant_id)
    db.add(kunde)
    db.commit()
    db.refresh(kunde)
    return kunde


@router.put("/kunden/{kunden_nr}", response_model=schemas.KundeResponse, dependencies=SCHREIBEN["VERKAUF"])
async def update_kunde(
    kunden_nr: str,
    kunde_data: schemas.KundeUpdate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Kunde aktualisieren"""
    kunde = _kunde(db, tenant_id, kunden_nr)
    for field, value in kunde_data.model_dump(exclude_unset=True).items():
        if field not in ("kunden_nr", "tenant_id"):
            setattr(kunde, field, value)
    db.commit()
    db.refresh(kunde)
    return kunde


@router.delete("/kunden/{kunden_nr}", dependencies=SCHREIBEN["VERKAUF"])
async def delete_kunde(kunden_nr: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    """Kunde loeschen (Soft Delete)"""
    kunde = _kunde(db, tenant_id, kunden_nr)
    kunde.geloescht = True
    db.commit()
    return {"message": "Kunde gelöscht"}


# Untertabellen-Routes: nur ueber einen Kunden des Mandanten

@router.get("/kunden/{kunden_nr}/ansprechpartner", response_model=List[schemas.KundenAnsprechpartnerResponse])
async def list_ansprechpartner(kunden_nr: str, db: Session = Depends(get_db),
                               tenant_id: str = Depends(get_tenant_id)):
    """Ansprechpartner eines Kunden"""
    _kunde(db, tenant_id, kunden_nr)
    return db.query(models.KundenAnsprechpartner).filter(
        models.KundenAnsprechpartner.kunden_nr == kunden_nr
    ).all()


@router.post("/kunden/{kunden_nr}/ansprechpartner", response_model=schemas.KundenAnsprechpartnerResponse,
             dependencies=SCHREIBEN["VERKAUF"])
async def create_ansprechpartner(
    kunden_nr: str,
    ansprechpartner_data: schemas.KundenAnsprechpartnerCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Neuen Ansprechpartner erstellen"""
    _kunde(db, tenant_id, kunden_nr)
    ansprechpartner = models.KundenAnsprechpartner(
        kunden_nr=kunden_nr,
        **ansprechpartner_data.model_dump(exclude={'kunden_nr'})
    )
    db.add(ansprechpartner)
    db.commit()
    db.refresh(ansprechpartner)
    return ansprechpartner
