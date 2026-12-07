"""Berichts-Engine: Schemata anlegen, pruefen, Zuordnungen importieren, freigeben, auswerten, Laeufe (Wave D4c).

Fachlogik in ``app/finance/berichtsengine.py``; hier nur Rechte, Upload und Antwortform.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.akteur import akteur_aus_request
from app.core.business_time import business_today
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.finance import berichtsengine as be
from app.finance import rohertrag as rh

router = APIRouter(prefix="/berichtsschemata", tags=["finance", "berichte"])

#: Vorlagen der Engine und das Rohertragsprofil (D5) - beide fachliche Entwuerfe, vor Freigabe pruefen.
VORLAGEN = {**be.VORLAGEN, "rohertrag-agrar": rh.ROHERTRAG_ENTWURF}

_PERIODE = r"^\d{4}-(0[1-9]|1[0-2])$"
MAX_BYTES = 2 * 1024 * 1024


class _Freigabe(BaseModel):
    grund: str = Field(..., min_length=5, max_length=500)


class _Lauf(BaseModel):
    sparte: str | None = None
    von: str = Field(..., pattern=_PERIODE)
    bis: str = Field(..., pattern=_PERIODE)


def _json(zeile: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in zeile.items()}


@router.get("", response_model=TypedObjectOut, summary="Berichtsschemata des Mandanten",
            dependencies=[Depends(finance_read)])
def liste(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": [_json(s) for s in be.schemata(db, tenant_id)]}


@router.post("/vorlage/{vorlage}", response_model=TypedObjectOut, summary="Schema-Entwurf aus einer Vorlage anlegen",
             dependencies=[Depends(finance_write)])
def aus_vorlage(vorlage: str, gueltig_von: Optional[date] = Query(None), tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict[str, Any]:
    if vorlage not in VORLAGEN:
        raise EntityNotFoundError("Berichtsvorlage", vorlage)
    schema_id = be.schema_anlegen(db, tenant_id, VORLAGEN[vorlage], gueltig_von or business_today())
    db.commit()
    return {"id": schema_id}


@router.get("/{schema_id}", response_model=TypedObjectOut, summary="Schema mit Zeilen, Selektoren und Pruefung",
            dependencies=[Depends(finance_read)])
def lesen(schema_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    return _json(be.schema_lesen(db, tenant_id, schema_id))


@router.post("/{schema_id}/neue-version", response_model=TypedObjectOut, summary="Neue Version als Entwurf",
             dependencies=[Depends(finance_write)])
def neue_version(schema_id: str, gueltig_von: Optional[date] = Query(None), tenant_id: str = Depends(get_tenant_id),
                 db: Session = Depends(get_db)) -> dict[str, Any]:
    neu = be.neue_version(db, tenant_id, schema_id, gueltig_von or business_today())
    db.commit()
    return {"id": neu}


@router.post("/{schema_id}/selektoren", response_model=TypedObjectOut,
             summary="Kontenzuordnung aus CSV in einen Entwurf (z. B. L3-BWA-Zuordnungen)",
             dependencies=[Depends(finance_write)])
async def selektoren(schema_id: str, datei: UploadFile = File(...),
                     herkunft: str = Form("l3", pattern="^(l3|kanzlei|manuell|entwurf)$"),
                     tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    inhalt = await datei.read(MAX_BYTES + 1)
    if len(inhalt) > MAX_BYTES:
        raise ValidationFailedError("Die Datei ist zu gross (hoechstens 2 MB).")
    ergebnis = be.selektoren_importieren(db, tenant_id, schema_id, inhalt, herkunft)
    db.commit()
    return ergebnis


@router.post("/{schema_id}/freigeben", response_model=TypedObjectOut,
             summary="Schema fachlich freigeben (nur berechenbar, mit Begruendung)", dependencies=[Depends(finance_admin)])
def freigabe(schema_id: str, daten: _Freigabe, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> dict[str, Any]:
    akteur = akteur_aus_request(request)
    if not akteur:
        raise ValidationFailedError("Die Freigabe erfordert einen geprüften Bearbeiter.")
    be.freigeben(db, tenant_id, schema_id, akteur, daten.grund)
    db.commit()
    return {"freigegeben": schema_id}


@router.get("/{schema_id}/auswertung", response_model=TypedObjectOut,
            summary="Auswertung mit Drilldown, Klaerungen und Abstimmung (ohne Speichern)",
            dependencies=[Depends(finance_read)])
def auswertung(schema_id: str, von: str = Query(..., pattern=_PERIODE), bis: str = Query(..., pattern=_PERIODE),
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db), sparte: str | None = None) -> dict[str, Any]:
    return be.berechne(db, tenant_id, schema_id, von, bis, sparte)


@router.post("/{schema_id}/laeufe", response_model=TypedObjectOut, summary="Berichtslauf speichern (unveraenderlich)",
             dependencies=[Depends(finance_write)])
def lauf(schema_id: str, daten: _Lauf, request: Request, tenant_id: str = Depends(get_tenant_id),
         db: Session = Depends(get_db)) -> dict[str, Any]:
    ergebnis = be.lauf_speichern(db, tenant_id, schema_id, daten.von, daten.bis, akteur_aus_request(request), daten.sparte)
    db.commit()
    return ergebnis


@router.get("/{schema_id}/rohertrag", response_model=TypedObjectOut,
            summary="Rohertrag nach Rohertragsprofil (Wareneinsatz = Einkauf + AB - EB), optional je Sparte",
            dependencies=[Depends(finance_read)])
def rohertrag(schema_id: str, von: str = Query(..., pattern=_PERIODE), bis: str = Query(..., pattern=_PERIODE),
              sparte: Optional[str] = Query(None, max_length=40), tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)) -> dict[str, Any]:
    return rh.berechne(db, tenant_id, schema_id, von, bis, sparte)


@router.get("/{schema_id}/laeufe", response_model=TypedObjectOut, summary="Gespeicherte Berichtslaeufe",
            dependencies=[Depends(finance_read)])
def laeufe(schema_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": [_json(lauf_) for lauf_ in be.laeufe(db, tenant_id, schema_id)]}


@router.get("/{schema_id}/laeufe/{lauf_id}", response_model=TypedObjectOut, summary="Gespeichertes Berichtsergebnis",
            dependencies=[Depends(finance_read)])
def lauf_lesen(schema_id: str, lauf_id: str, tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)) -> dict[str, Any]:
    return be.lauf_lesen(db, tenant_id, schema_id, lauf_id)
