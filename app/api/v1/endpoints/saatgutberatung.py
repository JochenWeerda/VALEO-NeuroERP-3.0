"""Saatgutberatung (Spec preisbezug-saatguteinheiten-20261210, PR 5): EH/ha, Bedarf, Kosten/ha, Gewicht/ha.

Ein Rechenweg (``app/services/saatgutberatung.py``) fuer Maske (Register der Artikelmaske), REST, MCP und CLI. Lesend;
die Kosten stehen im Verkaufspreis, der Einkaufspreis wird nicht gebraucht.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import saatgutberatung

router = APIRouter()


class Verkaufseinheit(BaseModel):
    einheit: str
    faktor: str
    anzahl: str
    menge: str


class SaatgutBeratung(BaseModel):
    artikel: str
    bestandseinheit: str
    flaeche_ha: str
    grundlage: str
    eh_je_ha: Optional[str] = None
    kg_je_ha: Optional[str] = None
    bedarf: Optional[str] = None
    kosten_je_ha: Optional[str] = None
    gewicht_kg_je_ha: Optional[str] = None
    verkaufseinheiten: list[Verkaufseinheit]
    partie: Optional[str] = None
    hinweise: list[str]


class Beratungszeile(BaseModel):
    id: str
    kennzahl: str
    wert: Optional[str] = None
    einheit: Optional[str] = None
    rechenweg: Optional[str] = None


class Beratungstabelle(BaseModel):
    items: list[Beratungszeile]


def _parameter(flaeche_ha: Decimal = Query(Decimal(1), gt=0, description="Flaeche in ha"),
               koerner_je_m2: Optional[Decimal] = Query(None, gt=0, description="Keimfaehige Koerner je m2"),
               kg_je_ha: Optional[Decimal] = Query(None, gt=0, description="Aussaatstaerke in kg/ha"),
               charge: Optional[str] = Query(None, max_length=80, description="Partie (Charge) fuer TKG/Gewicht")):
    return {"flaeche_ha": flaeche_ha, "koerner_je_m2": koerner_je_m2, "kg_je_ha": kg_je_ha, "charge": charge}


@router.get("/{artikel}", response_model=SaatgutBeratung, summary="Saatgutberatung fuer einen Artikel")
def berate(artikel: str, parameter: dict = Depends(_parameter), _user: dict = Depends(get_current_user),
           tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return saatgutberatung.berate(db, tenant_id, artikel, **parameter).abbild()


@router.get("/{artikel}/zeilen", response_model=Beratungstabelle,
            summary="Saatgutberatung als Tabelle (Register der Artikelmaske)")
def beratungszeilen(artikel: str, parameter: dict = Depends(_parameter), _user: dict = Depends(get_current_user),
                    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        beratung = saatgutberatung.berate(db, tenant_id, artikel, **parameter)
    except HTTPException as fehler:  # das Register steht an jedem Artikel: kein Saatgut ist ein Hinweis, kein Fehler
        if fehler.status_code != 404:
            raise
        return {"items": [{"id": "0", "kennzahl": "Hinweis", "rechenweg": str(fehler.detail)}]}
    return {"items": saatgutberatung.beratungszeilen(beratung)}
