"""Pflichtdokumente des Artikels: Sicherheitsdatenblatt, Gebrauchsanleitung, Kennzeichnung, Anwendungsbestimmungen,
Gefahrgutangaben (ADR artikelvarianten-katalogquellen-20261215, Punkt 31; Schritt D1).

Fachlogik in ``app/services/artikel_pflichtdokumente.py``. Die Datei kommt als Base64 aus dem Dateifeld der Maske
(Vertrag ``fileContent`` mit ``encoding: base64``) und wird unveraendert gespeichert; Fassungen werden beendet, nicht
geloescht.
"""
from __future__ import annotations

import base64
import binascii
from datetime import date, datetime
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import artikel_pflichtdokumente as pflicht

router = APIRouter(prefix="/articles", tags=["inventory", "articles"])

Art = Literal["sicherheitsdatenblatt", "gebrauchsanleitung", "kennzeichnung", "anwendungsbestimmungen", "gefahrgut"]
Belegart = Literal["sales_offer", "sales_order", "sales_delivery", "sales_invoice", "sales_credit_memo"]
_BASE64_MAX = (pflicht.MAX_BYTES + 2) // 3 * 4


class PflichtdokumentIn(BaseModel):
    dokumentart: Art
    inhalt: str = Field(..., min_length=8, max_length=_BASE64_MAX, description="PDF als Base64")
    dateiname: Optional[str] = Field(None, max_length=255, description="Standard: <dokumentart>.pdf")
    bezeichnung: Optional[str] = Field(None, max_length=200)
    fassung: Optional[str] = Field(None, max_length=80, description="Fassung des Herstellers, z. B. Version 4.0")
    gueltig_ab: Optional[date] = None
    beilage_belegarten: list[Belegart] = Field(default_factory=lambda: ["sales_delivery"], min_length=1)
    quelle: Optional[str] = Field(None, max_length=500, description="Herkunft, z. B. Download-Adresse des Herstellers")


class PflichtdokumentBeendenIn(BaseModel):
    dokumentart: Art
    gueltig_bis: Optional[date] = Field(None, description="Letzter Gueltigkeitstag; Standard heute")


class PflichtdokumentOut(BaseModel):
    id: str
    artikel_id: str
    dokumentart: str
    dokumentart_anzeige: str
    bezeichnung: str
    fassung: Optional[str] = None
    dateiname: str
    groesse: int
    sha256: str
    gueltig_ab: date
    gueltig_bis: Optional[date] = None
    beilage_belegarten: list[str]
    beilage_anzeige: Optional[str] = None
    quelle: Optional[str] = None
    angelegt_von: str
    angelegt_am: datetime


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/{artikel_id}/pflichtdokumente", response_model=list[PflichtdokumentOut],
            summary="Pflichtdokumente des Artikels")
def liste(artikel_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    try:
        return pflicht.liste(db, tenant_id, artikel_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc


@router.get("/{artikel_id}/pflichtdokumente/{dokument_id}/inhalt", response_class=Response,
            summary="Pflichtdokument als PDF", responses={200: {"content": {"application/pdf": {}}}})
def herunterladen(artikel_id: str, dokument_id: str, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> Response:
    try:
        name, daten = pflicht.inhalt(db, tenant_id, artikel_id, dokument_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return Response(content=daten, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.post("/{artikel_id}/pflichtdokumente", response_model=PflichtdokumentOut, status_code=201,
             summary="Pflichtdokument am Artikel hinterlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def hinterlegen(artikel_id: str, body: PflichtdokumentIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        daten = base64.b64decode(body.inhalt, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Datei ist kein gueltiges Base64.") from exc
    try:
        zeile = pflicht.hinterlegen(db, tenant_id, artikel_id, body.dokumentart, daten,
                                    body.dateiname or f"{body.dokumentart}.pdf", akteur,
                                    bezeichnung=body.bezeichnung, fassung=body.fassung, gueltig_ab=body.gueltig_ab,
                                    beilage_belegarten=body.beilage_belegarten, quelle=body.quelle)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/{artikel_id}/pflichtdokumente/actions/beenden", response_model=PflichtdokumentOut,
             summary="Laufende Fassung eines Pflichtdokuments beenden", dependencies=SCHREIBEN["STAMMDATEN"])
def beenden(artikel_id: str, body: PflichtdokumentBeendenIn, request: Request,
            tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    gepruefter_akteur_aus_request(request)
    try:
        zeile = pflicht.beenden(db, tenant_id, artikel_id, body.dokumentart, body.gueltig_bis)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile
