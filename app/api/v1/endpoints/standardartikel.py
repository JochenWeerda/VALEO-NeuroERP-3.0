"""Standardrollen bei der Ersteinrichtung: Vorschlaege uebernehmen oder vorhandene Artikel zuordnen (10.12.2026).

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
    steuerschluessel_verkauf: Optional[str] = None
    steuerschluessel_einkauf: Optional[str] = None
    warengruppe: str
    vorausgewaehlt: bool
    hinweis: str = ""
    nebenleistung: bool = False
    vorhanden: bool
    artikel_nr_vorhanden: Optional[str] = None
    id: str
    stand: str
    empfehlung: str


class StandardartikelAenderung(BaseModel):
    """Vor der Uebernahme geaenderte Werte eines Vorschlags (leer = Vorschlag)."""

    artikel_nr: Optional[str] = Field(None, max_length=50)
    bezeichnung: Optional[str] = Field(None, max_length=100)
    einheit: Optional[str] = Field(None, max_length=10)
    steuerschluessel_verkauf: Optional[str] = Field(None, max_length=2)


class StandardartikelAuswahl(StandardartikelAenderung):
    rolle: str = Field(..., description="Vorschlag aus dem Katalog, z. B. ernte.trocknung")


class StandardartikelIds(BaseModel):
    ids: list[str] = Field(..., min_length=1, description="Rollen der ausgewaehlten Vorschlaege")


class StandardrolleZuordnung(BaseModel):
    artikel_nr: str = Field(..., min_length=1, max_length=50, description="Vorhandener Artikel des Mandanten")


class StandardrolleStand(BaseModel):
    success: bool = True
    summary: str
    rolle: str
    artikel_nr: Optional[str] = None
    stand: str


class StandardartikelUebernahme(BaseModel):
    auswahl: list[StandardartikelAuswahl]


class StandardartikelBericht(BaseModel):
    success: bool = True
    summary: str
    angelegt: list[str]
    vorhanden: list[str]
    nummer_belegt: list[str]


@router.get("/vorschlaege", response_model=list[StandardartikelVorschlag], summary="Standardartikel-Vorschlaege")
def lies_vorschlaege(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return standardartikel.vorschlaege(db, tenant_id)


def _uebernimm(db: Session, tenant_id: str, auswahl: list[dict]) -> dict:
    bericht = standardartikel.uebernehme(db, tenant_id, auswahl)
    db.commit()
    return {**bericht, "summary": standardartikel.zusammenfassung(bericht)}


@router.post("/uebernehmen", response_model=StandardartikelBericht, summary="Standardartikel uebernehmen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def uebernimm(payload: StandardartikelUebernahme, tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)):
    return _uebernimm(db, tenant_id, [a.model_dump() for a in payload.auswahl])


@router.post("/auswahl-uebernehmen", response_model=StandardartikelBericht,
             summary="Ausgewaehlte Standardartikel uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def uebernimm_auswahl(payload: StandardartikelIds, tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)):
    return _uebernimm(db, tenant_id, [{"rolle": r} for r in payload.ids])


@router.post("/empfohlene-uebernehmen", response_model=StandardartikelBericht,
             summary="Empfohlene Standardartikel uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def uebernimm_empfohlene(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return _uebernimm(db, tenant_id, standardartikel.vorauswahl())


@router.post("/{rolle}/uebernehmen", response_model=StandardartikelBericht,
             summary="Standardartikel angepasst uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def uebernimm_angepasst(rolle: str, payload: StandardartikelAenderung, tenant_id: str = Depends(get_tenant_id),
                        db: Session = Depends(get_db)):
    return _uebernimm(db, tenant_id, [{"rolle": rolle, **payload.model_dump()}])


@router.post("/{rolle}/zuordnen", response_model=StandardrolleStand, summary="Vorhandenen Artikel der Rolle zuordnen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def ordne_zu(rolle: str, payload: StandardrolleZuordnung, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)):
    stand = standardartikel.ordne_zu(db, tenant_id, rolle, payload.artikel_nr)
    db.commit()
    return {**stand, "summary": f"{stand['artikel_nr']}: {stand['stand']}"}


@router.post("/{rolle}/loesen", response_model=StandardrolleStand, summary="Zuordnung der Standardrolle loesen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def loese(rolle: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    stand = standardartikel.loese(db, tenant_id, rolle)
    db.commit()
    return {**stand, "summary": f"{rolle}: {stand['stand']}"}
