"""Saatzucht: Saatgutpartien mit Aufbereitung, Anerkennung und Etikett (Schritt S1b, 17.12.2026).

Zugang zum Dienst ``app.services.saatgut_partien``. Ohne Speicher-Rueckfall: scheitert die Datenbank, scheitert die
Anfrage - eine Anlage meldet nie Erfolg, den es nicht gibt, und keine Liste zeigt Partien eines anderen Mandanten.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.saatzucht_schemas import SaatzuchtOut
from app.auth.bereich_roles import SCHREIBEN
from app.core.business_time import business_today
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import saatgut_partien

router = APIRouter(prefix="/saatzucht", tags=["saatzucht", "agrar", "saatgut"])

Status = Literal["ANBAU", "ERNTE", "AUFBEREITUNG", "ANERKANNT", "ABGELEHNT", "VERKAUFT", "GESPERRT"]
Kategorie = Literal["BS", "VS", "Z1", "Z2", "Z3", "ZA", "Z", "ST", "HS", "BH"]
_FEHLER = {404: {"description": "Partie unbekannt"}, 409: {"description": "Fachlich abgelehnt"}}


class SaatgutPartieCreate(BaseModel):
    partie_nr: Optional[str] = Field(None, max_length=60, description="Ohne Angabe SZ-JJJJ-NNNNN")
    sorte_bezeichnung: str = Field(..., max_length=120)
    art_code: str = Field(..., max_length=60, description="z. B. WW, WG, Triticum aestivum L.")
    z_stufe: Kategorie
    vermehrungsbetrieb: str = Field(..., max_length=200)
    anbauflaeche_ha: Decimal = Field(..., ge=0)
    saatgutmenge_kg: Decimal = Field(..., ge=0)
    keimfaehigkeit_prozent: Optional[Decimal] = Field(None, ge=0, le=100)
    sortenreinheit_prozent: Optional[Decimal] = Field(None, ge=0, le=100)
    tkg_gramm: Optional[Decimal] = Field(None, gt=0)
    status: Status = "ANBAU"


class SaatgutPartieOut(BaseModel):
    id: str
    partie_nr: str
    sorte_bezeichnung: str
    art_code: str
    z_stufe: str
    vermehrungsbetrieb: str
    anbauflaeche_ha: Decimal
    saatgutmenge_kg: Decimal
    keimfaehigkeit_prozent: Optional[Decimal] = None
    sortenreinheit_prozent: Optional[Decimal] = None
    tkg_gramm: Optional[Decimal] = None
    anerkennungsnr: Optional[str] = None
    anerkennungsdatum: Optional[date] = None
    status: str
    erstellt_am: Optional[datetime] = None


class SaatgutPartieUpdate(BaseModel):
    status: Optional[Status] = None
    keimfaehigkeit_prozent: Optional[Decimal] = Field(None, ge=0, le=100)
    sortenreinheit_prozent: Optional[Decimal] = Field(None, ge=0, le=100)
    tkg_gramm: Optional[Decimal] = Field(None, gt=0)
    saatgutmenge_kg: Optional[Decimal] = Field(None, ge=0)


class AnerkennungIn(BaseModel):
    anerkennungsnr: str = Field(..., min_length=1, max_length=60)
    anerkennungsdatum: Optional[date] = Field(None, description="Ohne Angabe heute; nie in der Zukunft")


class SaatgutEtikett(BaseModel):
    partie_nr: str
    sorte: str
    art_code: str
    z_stufe: str
    anerkennungsnr: Optional[str]
    netto_kg: Decimal
    los_nr: str
    druckdatum: date


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail="Partie nicht gefunden")
    return HTTPException(status_code=409, detail=str(getattr(exc, "detail", exc)))


@router.get("/partien", response_model=list[SaatgutPartieOut], summary="Partien auflisten")
def list_partien(art_code: Optional[str] = Query(default=None), z_stufe: Optional[str] = Query(default=None),
                 status: Optional[str] = Query(default=None), db: Session = Depends(get_db),
                 tenant_id: str = Depends(get_tenant_id)) -> list[dict]:
    return saatgut_partien.liste(db, tenant_id, art=art_code, kategorie=z_stufe, status=status)


@router.post("/partien", response_model=SaatgutPartieOut, status_code=201, summary="Partie anlegen",
             dependencies=SCHREIBEN["AGRAR"], responses={409: _FEHLER[409]})
def create_partie(payload: SaatgutPartieCreate, db: Session = Depends(get_db),
                  tenant_id: str = Depends(get_tenant_id)) -> dict:
    try:
        zeile = saatgut_partien.anlegen(db, tenant_id, **payload.model_dump())
    except ValidationFailedError as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.get("/partien/{id}", response_model=SaatgutPartieOut, summary="Partie abrufen", responses={404: _FEHLER[404]})
def get_partie(id: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> dict:
    try:
        return saatgut_partien.lesen(db, tenant_id, id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc


@router.patch("/partien/{id}", response_model=SaatgutPartieOut, summary="Status und Laborwerte aendern",
              dependencies=SCHREIBEN["AGRAR"], responses=_FEHLER)
def update_partie(id: str, payload: SaatgutPartieUpdate, db: Session = Depends(get_db),
                  tenant_id: str = Depends(get_tenant_id)) -> dict:
    try:
        zeile = saatgut_partien.aendern(db, tenant_id, id, **payload.model_dump(exclude_none=True))
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/partien/{id}/anerkennung", response_model=SaatgutPartieOut, summary="Anerkennung festhalten",
             dependencies=SCHREIBEN["AGRAR"], responses=_FEHLER)
def anerkennung(id: str, body: AnerkennungIn, db: Session = Depends(get_db),
                tenant_id: str = Depends(get_tenant_id)) -> dict:
    try:
        zeile = saatgut_partien.anerkennen(db, tenant_id, id, body.anerkennungsnr, body.anerkennungsdatum)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/partien/{id}/etikett", response_model=SaatgutEtikett, summary="Etikettdaten der Partie",
             dependencies=SCHREIBEN["AGRAR"], responses={404: _FEHLER[404]})
def etikett(id: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> dict:
    partie = get_partie(id, db, tenant_id)
    heute = business_today()
    return {"partie_nr": partie["partie_nr"], "sorte": partie["sorte_bezeichnung"], "art_code": partie["art_code"],
            "z_stufe": partie["z_stufe"], "anerkennungsnr": partie["anerkennungsnr"],
            "netto_kg": partie["saatgutmenge_kg"], "los_nr": f"{partie['partie_nr']}-{heute.strftime('%y%m')}",
            "druckdatum": heute}


@router.get("/partien/{id}/kontrollprotokoll", response_model=SaatzuchtOut, summary="Kontrollprotokoll",
            responses={404: _FEHLER[404]})
def kontrollprotokoll(id: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> dict:
    """Interne Vorpruefung gegen den Richtwert 85 % Keimfaehigkeit; die Anerkennung entscheidet die Behoerde."""
    partie = get_partie(id, db, tenant_id)
    keim = partie["keimfaehigkeit_prozent"]
    return {"partie_nr": partie["partie_nr"], "keimtest_ergebnis": keim,
            "sortenreinheit": partie["sortenreinheit_prozent"], "tkg": partie["tkg_gramm"],
            "bewertung": "BESTANDEN" if keim is not None and keim >= 85 else "NICHT BESTANDEN",
            "protokoll_nr": f"QC-{id[:8]}"}


@router.get("/statistik", response_model=SaatzuchtOut, summary="Statistik")
def statistik(db: Session = Depends(get_db), tenant_id: str = Depends(get_tenant_id)) -> dict:
    return saatgut_partien.statistik(db, tenant_id)
