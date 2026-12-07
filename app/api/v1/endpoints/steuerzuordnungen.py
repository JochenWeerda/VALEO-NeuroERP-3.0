"""Zuordnung Steuerkategorie -> Konten, UStVA, DATEV-BU: lesen, Entwurf pflegen, fachlich freigeben (Wave D1)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.akteur import akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id

router = APIRouter(prefix="/steuerzuordnungen", tags=["finance", "steuer"])


class _Entwurf(BaseModel):
    erloes_konto: Optional[str] = Field(None, max_length=20)
    aufwand_konto: Optional[str] = Field(None, max_length=20)
    steuer_konto: Optional[str] = Field(None, max_length=20)
    vorsteuer_konto: Optional[str] = Field(None, max_length=20)
    kz_bemessung: Optional[str] = Field(None, max_length=4)
    kz_steuer: Optional[str] = Field(None, max_length=4)
    kz_vorsteuer: Optional[str] = Field(None, max_length=4)
    datev_bu: Optional[str] = Field(None, max_length=4)
    steuerschluessel: Optional[str] = Field(None, max_length=2)
    #: Schluessel fuer Anzahlungs- und Abzugszeilen steuerfreier EU-Lieferungen/Dreiecksgeschaefte; sein Erloeskonto
    #: darf keine Kz 41/42 bedienen (app/finance/steuerfindung/anzahlung.py).
    anzahlung_steuerschluessel: Optional[str] = Field(None, max_length=2)


class _Freigabe(BaseModel):
    grund: str = Field(..., min_length=5, max_length=500)


@router.get("", response_model=TypedObjectOut, summary="Zuordnungen mit fehlenden Pflichtfeldern",
            dependencies=[Depends(finance_read)])
def zuordnungen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.zuordnungen import liste

    return {"items": liste(db, tenant_id)}


@router.post("/vorlage", response_model=TypedObjectOut, summary="SKR03-Vorlage als Entwurf anlegen",
             dependencies=[Depends(finance_write)])
def vorlage(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.zuordnungen import richte_vorlage_ein

    anzahl = richte_vorlage_ein(db, tenant_id)
    db.commit()
    return {"angelegt": anzahl}


@router.put("/{zuordnung_id}", response_model=TypedObjectOut, summary="Entwurf pflegen (Konten, Kennzahlen, BU)",
            dependencies=[Depends(finance_write)])
def entwurf_pflegen(zuordnung_id: str, daten: _Entwurf, tenant_id: str = Depends(get_tenant_id),
                    db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.zuordnungen import aendern

    ergebnis = aendern(db, tenant_id, zuordnung_id, daten.model_dump(exclude_unset=True))
    db.commit()
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in ergebnis.items()}


@router.post("/{zuordnung_id}/freigeben", response_model=TypedObjectOut,
             summary="Zuordnung fachlich freigeben (nur vollstaendig, mit Begruendung)",
             dependencies=[Depends(finance_admin)])
def freigabe(zuordnung_id: str, daten: _Freigabe, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.finance.steuerfindung.zuordnungen import freigeben

    ergebnis = freigeben(db, tenant_id, zuordnung_id, akteur_aus_request(request) or "unbekannt", daten.grund)
    db.commit()
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in ergebnis.items()}
