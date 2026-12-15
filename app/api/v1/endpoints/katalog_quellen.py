"""Externe Katalogquellen: Register, Freischaltung, Importlauf, Katalogeintraege.

ADR artikelvarianten-katalogquellen-20261215, Schritt K1. Fachlogik in ``app/services/katalog``. Freischalten und
Sperren sind eine Rechtsentscheidung und bleiben der Plattformverwaltung vorbehalten; importieren darf die
Stammdatenpflege. Katalogeintraege sind Referenzdaten und werden nie automatisch Handelsartikel.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import import_lauf, register

router = APIRouter(prefix="/stammdaten/katalog", tags=["Stammdaten - Katalogquellen"])

Recht = Literal["ja", "nein", "ungeklaert"]


class KatalogQuelleOut(BaseModel):
    id: str = Field(..., description="Gleich dem Schluessel; Zeilenkennung der Listenmaske")
    schluessel: str
    bezeichnung: str
    anbieter: str
    zugriffsart: str
    fundstelle: str
    lizenz: str
    lizenz_fundstelle: Optional[str] = None
    kommerziell: Recht
    speicherung: Recht
    weitergabe: Recht
    quellenangabe: Optional[str] = None
    mandantenquelle: bool
    rechtsklaerung: Optional[str] = None
    geprueft_am: date
    freischaltbar: bool
    freigeschaltet: bool
    freigegeben_von: Optional[str] = None
    freigegeben_am: Optional[datetime] = None
    nutzungsrecht_bestaetigt: Optional[bool] = None


class FreischaltungIn(BaseModel):
    nutzungsrecht_bestaetigt: bool = False
    bemerkung: Optional[str] = Field(None, max_length=500)


class ImportlaufOut(BaseModel):
    id: str
    quelle: str
    synthetisch: bool
    status: str
    quelle_stand: Optional[str] = None
    pruefsumme: Optional[str] = None
    anzahl_neu: int
    anzahl_geaendert: int
    anzahl_unveraendert: int
    anzahl_entfallen: int
    fehler: Optional[str] = None
    gestartet_von: str
    gestartet_am: datetime
    beendet_am: Optional[datetime] = None


class KatalogEintragOut(BaseModel):
    id: str
    quelle: str
    eintragstyp: str
    externe_id: str
    bezeichnung: str
    gueltig_bis: Optional[date] = None
    status: str
    synthetisch: bool
    aktualisiert_am: datetime


class KatalogEintraegeOut(BaseModel):
    items: list[KatalogEintragOut]
    total: int


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/quellen", response_model=list[KatalogQuelleOut], summary="Katalogquellen mit Rechtelage")
def quellen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return register.quellen(db, tenant_id)


@router.post("/quellen/{schluessel}/freischaltung", response_model=KatalogQuelleOut,
             summary="Katalogquelle fuer den Mandanten freischalten", dependencies=SCHREIBEN["PLATTFORM"])
def freischalten(schluessel: str, body: FreischaltungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                 db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = register.freischalten(db, tenant_id, schluessel, akteur, body.nutzungsrecht_bestaetigt, body.bemerkung)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.delete("/quellen/{schluessel}/freischaltung", response_model=KatalogQuelleOut,
               summary="Freischaltung einer Katalogquelle aufheben", dependencies=SCHREIBEN["PLATTFORM"])
def sperren(schluessel: str, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = register.sperren(db, tenant_id, schluessel, akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/quellen/{schluessel}/import", response_model=ImportlaufOut, status_code=201,
             summary="Katalogquelle importieren (protokollierter Lauf)", dependencies=SCHREIBEN["STAMMDATEN"])
def importieren(schluessel: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        lauf = import_lauf.ausfuehren(db, tenant_id, schluessel, akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()  # auch ein Fehlerlauf bleibt protokolliert
    if lauf["status"] == "fehler":
        raise HTTPException(status_code=502, detail=f"Quelle {schluessel} nicht abrufbar: {lauf['fehler']}")
    return lauf


@router.get("/importlaeufe", response_model=list[ImportlaufOut], summary="Importlaeufe")
def laeufe(quelle: Optional[str] = Query(None), limit: int = Query(50, ge=1, le=200),
           tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return import_lauf.laeufe(db, tenant_id, quelle, limit)


@router.get("/eintraege", response_model=KatalogEintraegeOut, summary="Katalogeintraege (Referenzdaten)")
def eintraege(quelle: Optional[str] = Query(None), q: Optional[str] = Query(None, max_length=120),
              status: Optional[Literal["aktiv", "abgelaufen", "widerrufen", "entfallen"]] = Query(None),
              limit: int = Query(50, ge=1, le=200), page: int = Query(1, ge=1),
              tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return import_lauf.eintraege(db, tenant_id, quelle, q, status, limit, (page - 1) * limit)
