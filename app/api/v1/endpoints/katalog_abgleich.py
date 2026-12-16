"""Katalogabgleich: Dubletten, Aenderungsvorschau, Uebernahme in Artikel, Pruefkorb (ADR Punkte 21, 22, 30; K3b).

Fachlogik in ``app/services/katalog/abgleich.py``. Lesen darf jede Rolle mit Zugang zu den Stammdaten; uebernehmen
und ueber Vorschlaege entscheiden darf die Stammdatenpflege. Die Uebernahme verlangt die Zahl der Aenderungen aus der
bestaetigten Vorschau - so schreibt sie nie etwas anderes, als gezeigt wurde.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import abgleich

router = APIRouter(prefix="/stammdaten/katalog", tags=["Stammdaten - Katalogabgleich"])

Sicherheit = Literal["zugeordnet", "eindeutig", "moeglich", "neu"]
Aktion = Literal["setzen", "vorschlag", "vorrang", "gleich", "hinweis"]
VorschlagStatus = Literal["offen", "uebernommen", "abgelehnt"]


class AbgleichZeileOut(BaseModel):
    id: str
    quelle: str
    eintragstyp: str
    externe_id: str
    bezeichnung: str
    status: str
    synthetisch: bool
    artikelnummer: Optional[str] = None
    artikel: Optional[str] = None
    sicherheit: Sicherheit
    treffer: Optional[str] = None
    anzahl_kandidaten: int
    anzahl_aenderungen: Optional[int] = Field(None, description="Aenderungen laut Vorschau beim sicheren Kandidaten")
    offene_vorschlaege: int


class KandidatOut(BaseModel):
    artikel_id: str
    artikelnummer: Optional[str] = None
    bezeichnung: Optional[str] = None
    sicherheit: Literal["zugeordnet", "eindeutig", "moeglich"]
    treffer: list[str]


class VorschauZeileOut(BaseModel):
    id: str
    feld: str
    ist: Any = None
    soll: Any = None
    aktion: Aktion
    grund: Optional[str] = None


class UebernehmenIn(BaseModel):
    erwartet: int = Field(..., ge=0, description="Zahl der Aenderungen (setzen + vorschlag) laut bestaetigter Vorschau")
    artikelnummer: Optional[str] = Field(None, max_length=50,
                                         description="Zielartikel; leer = der eindeutige Kandidat der Dublettenpruefung")
    artikel_id: Optional[str] = Field(None, max_length=64)


class UebernahmeOut(BaseModel):
    artikel_id: str
    eintrag_id: str
    anzahl_setzen: int
    anzahl_vorschlag: int
    anzahl_gleich: int
    anzahl_vorrang: int
    anzahl_hinweis: int
    aenderungen: list[VorschauZeileOut]


class VorschlagOut(BaseModel):
    id: str
    artikel_id: str
    artikelnummer: Optional[str] = None
    artikel: Optional[str] = None
    feld: str
    ist: Any = None
    soll: Any = None
    grund: str
    quelle: str
    quelle_bezeichnung: str
    katalog_eintrag_id: Optional[str] = None
    externe_id: str
    quelle_stand: Optional[str] = None
    status: VorschlagStatus
    angelegt_am: datetime
    entschieden_von: Optional[str] = None
    entschieden_am: Optional[datetime] = None
    bemerkung: Optional[str] = None


class EntscheidungIn(BaseModel):
    bemerkung: Optional[str] = Field(None, max_length=500)


class AblehnungIn(BaseModel):
    bemerkung: str = Field(..., min_length=3, max_length=500, description="Warum der Katalogwert nicht gilt")


def _fachlich(db: Session, fn: Any, *args: Any, schreibend: bool = False, **kwargs: Any) -> Any:
    try:
        ergebnis = fn(*args, **kwargs)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if schreibend:
        db.commit()
    return ergebnis


@router.get("/abgleich", response_model=list[AbgleichZeileOut],
            summary="Katalogabgleich: Eintraege mit bestem Artikelkandidaten und Zahl der Aenderungen")
def arbeitsliste(quelle: Optional[str] = Query(None, max_length=40), dateiquelle_id: Optional[str] = Query(None),
                 limit: int = Query(50, ge=1, le=200), tenant_id: str = Depends(get_tenant_id),
                 db: Session = Depends(get_db)) -> list[dict]:
    return _fachlich(db, abgleich.arbeitsliste, db, tenant_id, quelle, dateiquelle_id, limit)


@router.get("/eintraege/{eintrag_id}/kandidaten", response_model=list[KandidatOut],
            summary="Dublettenpruefung: vorhandene Artikel zum Katalogeintrag")
def kandidaten(eintrag_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return _fachlich(db, abgleich.kandidaten, db, tenant_id, eintrag_id)


@router.get("/eintraege/{eintrag_id}/vorschau", response_model=list[VorschauZeileOut],
            summary="Aenderungsvorschau fuer einen Artikel (schreibt nichts)")
def vorschau(eintrag_id: str, artikelnummer: Optional[str] = Query(None, max_length=50),
             artikel_id: Optional[str] = Query(None, max_length=64), tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> list[dict]:
    def lesen() -> list[dict]:
        ziel = abgleich.zielartikel(db, tenant_id, eintrag_id, artikel_id, artikelnummer)
        return abgleich.vorschau(db, tenant_id, eintrag_id, ziel)

    return _fachlich(db, lesen)


@router.post("/eintraege/{eintrag_id}/actions/uebernehmen", response_model=UebernahmeOut,
             summary="Katalogeintrag in einen Artikel uebernehmen (mit Feldherkunft, Vorschlaege in den Pruefkorb)",
             dependencies=SCHREIBEN["STAMMDATEN"])
def uebernehmen(eintrag_id: str, body: UebernehmenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, abgleich.uebernehmen, db, tenant_id, eintrag_id, akteur, schreibend=True,
                     erwartet=body.erwartet, artikel_id=body.artikel_id, artikelnummer=body.artikelnummer)


@router.get("/aenderungsvorschlaege", response_model=list[VorschlagOut],
            summary="Pruefkorb des Katalogs: Aenderungsvorschlaege an Artikeln")
def vorschlaege(status: Optional[VorschlagStatus] = Query("offen"), artikel_id: Optional[str] = Query(None),
                limit: int = Query(100, ge=1, le=500), tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> list[dict]:
    return abgleich.vorschlaege(db, tenant_id, status, artikel_id, limit)


@router.post("/aenderungsvorschlaege/{vorschlag_id}/actions/uebernehmen", response_model=VorschlagOut,
             summary="Aenderungsvorschlag uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def vorschlag_uebernehmen(vorschlag_id: str, body: EntscheidungIn, request: Request,
                          tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, abgleich.vorschlag_uebernehmen, db, tenant_id, vorschlag_id, akteur, schreibend=True,
                     bemerkung=body.bemerkung)


@router.post("/aenderungsvorschlaege/{vorschlag_id}/actions/ablehnen", response_model=VorschlagOut,
             summary="Aenderungsvorschlag ablehnen (wird fuer denselben Wert nicht erneut vorgeschlagen)",
             dependencies=SCHREIBEN["STAMMDATEN"])
def vorschlag_ablehnen(vorschlag_id: str, body: AblehnungIn, request: Request,
                       tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, abgleich.vorschlag_ablehnen, db, tenant_id, vorschlag_id, akteur, schreibend=True,
                     bemerkung=body.bemerkung)
