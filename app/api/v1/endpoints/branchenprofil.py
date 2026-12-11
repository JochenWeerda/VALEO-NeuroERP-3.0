"""Branchenprofil Agrarhandel - Warengruppen-Hierarchie als Vorschlag der Ersteinrichtung (10.12.2026).

Fachaktion: ``app/services/branchenprofil_warengruppen.py``; ADR ``docs/adr/adr-artikelmodell-20261210.md``.
Gepflegt werden die angelegten Gruppen danach in der Warengruppenpflege (``/stammdaten/warengruppen``).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import branchenprofil_warengruppen as profil

router = APIRouter()


class WarengruppenProfilZeile(BaseModel):
    id: str
    gruppe_nr: str
    bezeichnung: str
    oberwarengruppen: str
    anzahl_gruppen: int
    anzahl_vorhanden: int
    stand: str = Field(..., description="fehlend, teilweise, vorhanden oder abweichend")
    abweichend: str = ""
    profil: str


class WarengruppenProfilAuswahl(BaseModel):
    ids: list[str] = Field(..., min_length=1, description="Nummern der Hauptwarengruppen aus dem Profil")


class WarengruppenProfilBericht(BaseModel):
    success: bool = True
    summary: str
    profil: str
    angelegt: int
    vorhanden: int
    abweichend: list[str]
    hauptgruppen: list[str]
    standardartikel_zugeordnet: list[str] = []
    mengeneinheiten_vorgeschlagen: list[str] = []


class WarengruppenProfilStand(BaseModel):
    profil: str
    version: str
    installiert: Optional[str] = None


def _bericht(bericht: dict) -> WarengruppenProfilBericht:
    return WarengruppenProfilBericht(summary=profil.zusammenfassung(bericht), **bericht)


@router.get("/warengruppen", response_model=list[WarengruppenProfilZeile],
            summary="Warengruppen-Branchenprofil: Hauptgruppen und Stand")
def lies_profil(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return profil.vorschau(db, tenant_id)


@router.get("/warengruppen/stand", response_model=WarengruppenProfilStand,
            summary="Warengruppen-Branchenprofil: installierte Fassung")
def lies_stand(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return WarengruppenProfilStand(profil=profil.PROFIL, version=profil.VERSION,
                                   installiert=profil.installierte_fassung(db, tenant_id))


@router.post("/warengruppen/installieren", response_model=WarengruppenProfilBericht,
             summary="Warengruppen-Branchenprofil ganz uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def installiere_alles(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    bericht = profil.installiere(db, tenant_id)
    db.commit()
    return _bericht(bericht)


@router.post("/warengruppen/auswahl-installieren", response_model=WarengruppenProfilBericht,
             summary="Ausgewaehlte Hauptwarengruppen des Profils uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def installiere_auswahl(payload: WarengruppenProfilAuswahl, tenant_id: str = Depends(get_tenant_id),
                        db: Session = Depends(get_db)):
    bericht = profil.installiere(db, tenant_id, payload.ids)
    db.commit()
    return _bericht(bericht)


@router.post("/warengruppen/{gruppe_nr}/installieren", response_model=WarengruppenProfilBericht,
             summary="Eine Hauptwarengruppe des Profils uebernehmen", dependencies=SCHREIBEN["STAMMDATEN"])
def installiere_eine(gruppe_nr: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    bericht = profil.installiere(db, tenant_id, [gruppe_nr])
    db.commit()
    return _bericht(bericht)
