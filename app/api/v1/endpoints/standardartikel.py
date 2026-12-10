"""Standardartikel bei der Ersteinrichtung: Vorschlaege lesen, ausgewaehlte uebernehmen (10.12.2026).

Fachaktion: ``app/services/standardartikel.py``. Uebernommene Artikel sind normale Artikel (Artikelmaske).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import standardartikel

router = APIRouter()


class StandardartikelVorschlag(BaseModel):
    rolle: str
    artikel_nr: str
    bezeichnung: str
    gruppe: str
    einheit: str
    steuerschluessel_verkauf: str
    steuerschluessel_einkauf: Optional[str] = None
    warengruppe: str
    vorausgewaehlt: bool
    hinweis: str = ""
    vorhanden: bool
    artikel_nr_vorhanden: Optional[str] = None


class StandardartikelAuswahl(BaseModel):
    rolle: str = Field(..., description="Vorschlag aus dem Katalog, z. B. ernte.trocknung")
    artikel_nr: Optional[str] = Field(None, max_length=50)
    bezeichnung: Optional[str] = Field(None, max_length=100)
    einheit: Optional[str] = Field(None, max_length=10)
    steuerschluessel_verkauf: Optional[str] = Field(None, max_length=2)


class StandardartikelUebernahme(BaseModel):
    auswahl: list[StandardartikelAuswahl]


class StandardartikelBericht(BaseModel):
    angelegt: list[str]
    vorhanden: list[str]
    nummer_belegt: list[str]


@router.get("/vorschlaege", response_model=list[StandardartikelVorschlag], summary="Standardartikel-Vorschlaege")
def lies_vorschlaege(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return standardartikel.vorschlaege(db, tenant_id)


@router.post("/uebernehmen", response_model=StandardartikelBericht, summary="Standardartikel uebernehmen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def uebernimm(payload: StandardartikelUebernahme, tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)):
    bericht = standardartikel.uebernehme(db, tenant_id, [a.model_dump() for a in payload.auswahl])
    db.commit()
    return bericht
