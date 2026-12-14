"""Margenkontrolle: Kalkulation des Artikels, Marge des Belegs, Nebenkostenvorgaben (Spec preisbezug, PR 3).

Fachaktion: ``app/services/margenkontrolle.py``. Lesen nur mit Sicht auf EK und Marge (``MARGE_LESEN``, Einkauf,
Controlling, Leitung); Vorgaben pflegen Einkauf und Controlling.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import MARGE_LESEN, MARGE_SICHT, SCHREIBEN
from app.auth.deps import effective_roles, get_current_user
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import margenkontrolle

router = APIRouter()


class ArtikelKalkulation(BaseModel):
    version: str
    artikel_id: str
    artikel_nr: Optional[str] = None
    bezeichnung: Optional[str] = None
    einheit: Optional[str] = Field(None, description="Kalkulationspreisbezug, z. B. dt fuer EUR/dt")
    herkunft: str
    einstand: Optional[dict[str, Any]] = None
    vk: Optional[dict[str, Any]] = None
    kennzahlen: Optional[dict[str, Any]] = None
    hinweise: list[str]


class PositionsMarge(BaseModel):
    position_id: str
    zeile: Optional[int] = None
    artikel_nr: Optional[str] = None
    bezeichnung: Optional[str] = None
    einheit: Optional[str] = None
    menge: Optional[str] = Field(None, description="Positionsmenge im Kalkulationsbezug")
    einstand: Optional[dict[str, Any]] = None
    kennzahlen: Optional[dict[str, Any]] = None
    rohertrag: Optional[str] = None
    hinweis: Optional[str] = None


class BelegMargeSumme(BaseModel):
    vk_netto: Optional[str] = None
    einstand: Optional[str] = None
    rohertrag: Optional[str] = None
    spanne_prozent: Optional[str] = None
    aufschlag_prozent: Optional[str] = None
    vollstaendig: bool


class BelegMarge(BaseModel):
    version: str
    beleg_id: str
    belegart: Optional[str] = None
    belegnummer: Optional[str] = None
    herkunft: str
    positionen: list[PositionsMarge]
    summe: BelegMargeSumme


class Nebenkostenvorgabe(BaseModel):
    id: str
    artikel_id: Optional[str] = None
    warengruppe_id: Optional[str] = None
    art: str
    betrag: Decimal
    einheit: str
    bezugsmenge: Decimal
    aktiv: bool
    bemerkung: Optional[str] = None
    erfasst_am: datetime
    geaendert_am: Optional[datetime] = None


class NebenkostenvorgabeNeu(BaseModel):
    artikel_id: Optional[str] = Field(None, description="Artikel-ID oder -nummer; sonst warengruppe_id")
    warengruppe_id: Optional[str] = None
    art: str = Field(..., description="fracht, maut, energiezuschlag ...")
    betrag: Decimal = Field(..., ge=0, description="EUR je bezugsmenge einheit")
    einheit: str
    bezugsmenge: Decimal = Field(Decimal(1), gt=0)
    bemerkung: Optional[str] = None


@router.get("/artikel/{artikel}/kalkulation", response_model=ArtikelKalkulation,
            summary="Kalkulation des Artikels (EK, Einstand, VK, Marge)", dependencies=MARGE_LESEN)
def lies_artikelkalkulation(artikel: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return margenkontrolle.kalkulation_des_artikels(db, tenant_id, artikel)


@router.get("/belege/{beleg_id}/marge", response_model=BelegMarge, summary="Marge des Belegs je Position",
            dependencies=MARGE_LESEN)
def lies_belegmarge(beleg_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return margenkontrolle.marge_des_belegs(db, tenant_id, beleg_id)


@router.get("/nebenkostenvorgaben", response_model=list[Nebenkostenvorgabe], summary="Nebenkostenvorgaben eines Ziels",
            dependencies=MARGE_LESEN)
def lies_vorgaben(artikel_id: Optional[str] = Query(None), warengruppe_id: Optional[str] = Query(None),
                  alle: bool = Query(False, description="auch deaktivierte"),
                  tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    return margenkontrolle.vorgaben(db, tenant_id, artikel_id=artikel_id, warengruppe_id=warengruppe_id,
                                    nur_aktive=not alle)


@router.post("/nebenkostenvorgaben", response_model=Nebenkostenvorgabe, status_code=201,
             summary="Nebenkostenvorgabe anlegen (ersetzt die aktive gleicher Art)",
             dependencies=SCHREIBEN["NEBENKOSTENVORGABEN"])
def lege_vorgabe_an(payload: NebenkostenvorgabeNeu, tenant_id: str = Depends(get_tenant_id),
                    db: Session = Depends(get_db)):
    zeile = margenkontrolle.lege_vorgabe_an(db, tenant_id, **payload.model_dump())
    db.commit()
    return zeile


@router.post("/nebenkostenvorgaben/{vorgabe_id}/deaktivieren", response_model=Nebenkostenvorgabe,
             summary="Nebenkostenvorgabe deaktivieren", dependencies=SCHREIBEN["NEBENKOSTENVORGABEN"])
def deaktiviere_vorgabe(vorgabe_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    zeile = margenkontrolle.deaktiviere_vorgabe(db, tenant_id, vorgabe_id)
    db.commit()
    return zeile


# ------------------------------------------------------------------ Register der Masken (Tabellenform, ``items``)
class Kalkulationszeile(BaseModel):
    id: str
    bestandteil: str
    betrag: Optional[str] = None
    einheit: Optional[str] = None
    herkunft: str = ""
    rechenweg: str = ""


class KalkulationsTabelle(BaseModel):
    items: list[Kalkulationszeile]


class Vorgabezeile(BaseModel):
    id: str
    art: str
    betrag: Optional[Decimal] = None
    einheit: Optional[str] = None
    bezugsmenge: Optional[Decimal] = None
    bemerkung: Optional[str] = None
    ebene: Optional[str] = None
    wirksam: Optional[bool] = None


class VorgabeTabelle(BaseModel):
    items: list[Vorgabezeile]


class Margenzeile(BaseModel):
    id: str
    zeile: Optional[int] = None
    artikel_nr: Optional[str] = None
    bezeichnung: Optional[str] = None
    menge: Optional[Any] = None
    einheit: Optional[str] = None
    einstand: Optional[str] = None
    vk: Optional[str] = None
    rohertrag: Optional[str] = None
    spanne_prozent: Optional[str] = None
    hinweis: Optional[str] = None


class MargenTabelle(BaseModel):
    items: list[Margenzeile]


def _hat_sicht(user: dict) -> bool:
    return bool(effective_roles(user.get("roles")) & set(MARGE_SICHT))


@router.get("/artikel/{artikel}/kalkulation/zeilen", response_model=KalkulationsTabelle,
            summary="Kalkulation des Artikels als Tabelle (Register der Artikelmaske)")
def lies_kalkulationszeilen(artikel: str, user: dict = Depends(get_current_user),
                            tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    if not _hat_sicht(user):
        return {"items": [{"id": "0", "bestandteil": "Hinweis", "rechenweg": margenkontrolle.OHNE_SICHT}]}
    return {"items": margenkontrolle.kalkulationszeilen(margenkontrolle.kalkulation_des_artikels(db, tenant_id, artikel))}


@router.get("/artikel/{artikel}/nebenkostenvorgaben", response_model=VorgabeTabelle,
            summary="Nebenkostenvorgaben des Artikels und seiner Warengruppe (Register der Artikelmaske)")
def lies_artikelvorgaben(artikel: str, user: dict = Depends(get_current_user),
                         tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    if not _hat_sicht(user):
        return {"items": [{"id": "0", "art": "Hinweis", "bemerkung": margenkontrolle.OHNE_SICHT}]}
    return {"items": margenkontrolle.vorgabezeilen(db, tenant_id, artikel)}


@router.get("/belege/{beleg_id}/marge/zeilen", response_model=MargenTabelle,
            summary="Marge je Position und Summe als Tabelle (Register von Angebot und Auftrag)")
def lies_margenzeilen(beleg_id: str, user: dict = Depends(get_current_user),
                      tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    if not _hat_sicht(user):
        return {"items": [{"id": "0", "bezeichnung": "Hinweis", "hinweis": margenkontrolle.OHNE_SICHT}]}
    marge = margenkontrolle.marge_des_belegs(db, tenant_id, beleg_id)
    zeilen = [{"id": p["position_id"], "zeile": p["zeile"], "artikel_nr": p["artikel_nr"],
               "bezeichnung": p["bezeichnung"], "menge": p.get("menge"), "einheit": p["einheit"],
               "einstand": (p["kennzahlen"] or {}).get("einstand"), "vk": (p["kennzahlen"] or {}).get("vk"),
               "rohertrag": p["rohertrag"], "spanne_prozent": (p["kennzahlen"] or {}).get("spanne_prozent"),
               "hinweis": p["hinweis"]} for p in marge["positionen"]]
    summe = marge["summe"]
    zeilen.append({"id": "summe", "zeile": None, "artikel_nr": None, "bezeichnung": "Summe Beleg",
                   "menge": None, "einheit": "EUR", "einstand": summe["einstand"], "vk": summe["vk_netto"],
                   "rohertrag": summe["rohertrag"], "spanne_prozent": summe["spanne_prozent"],
                   "hinweis": None if summe["vollstaendig"] else "Nicht alle Positionen kalkulierbar."})
    return {"items": zeilen}
