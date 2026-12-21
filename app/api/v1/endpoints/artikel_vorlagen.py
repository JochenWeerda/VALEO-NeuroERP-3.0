"""Merkmale, Artikelvorlagen, Varianten und Aenderungsprotokoll des Artikelstamms.

ADR artikelvarianten-katalogquellen-20261215, Punkte 1-6 und 15 (Schritt A2a); Fachlogik in
``app/services/artikel_vorlagen.py`` und ``app/services/artikel_protokoll.py``. Eine Vorlagenaenderung wirkt erst mit
``anwenden`` auf die Varianten, und nur mit der Zahl der Aenderungen aus der bestaetigten Vorschau.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import artikel_protokoll, artikel_vorlagen as av

router = APIRouter(tags=["inventory", "articles"])

Datentyp = Literal["text", "zahl", "zahl_einheit", "auswahl", "janein", "datum", "referenz"]
Merkmalsart = Literal["identitaet", "spezifikation", "information", "regulatorik"]
Regel = Literal["fest", "vorbelegt", "je_variante"]
_MERKMALSART_ANZEIGE = {"identitaet": "Identitaet", "spezifikation": "Spezifikation", "information": "Information",
                        "regulatorik": "Regulatorik"}
_REGEL_ANZEIGE = {"fest": "fest", "vorbelegt": "vorbelegt", "je_variante": "je Variante"}


class MerkmalIn(BaseModel):
    schluessel: str = Field(..., min_length=1, max_length=60, description="klein, Buchstaben/Ziffern/_, z. B. sorte")
    bezeichnung: str = Field(..., min_length=1, max_length=120)
    datentyp: Datentyp
    merkmalsart: Merkmalsart
    einheit: Optional[str] = Field(None, max_length=20)
    auswahlwerte: Optional[list[str]] = None
    auswahlwerte_text: Optional[str] = Field(None, description="Auswahlwerte, einer je Zeile (Maskeneingabe)")
    referenz_auf: Optional[Literal["sorte", "zulassung"]] = None


class MerkmalOut(BaseModel):
    id: str
    schluessel: str
    bezeichnung: str
    datentyp: str
    einheit: Optional[str] = None
    auswahlwerte: Optional[list[Any]] = None
    referenz_auf: Optional[str] = None
    merkmalsart: str
    aktiv: bool


class VorlageMerkmalIn(BaseModel):
    merkmal: str = Field(..., description="Schluessel oder ID des Merkmals")
    regel: Regel = "je_variante"
    pflicht: bool = False
    wert: Optional[Any] = None
    grund: Optional[str] = Field(None, max_length=500)


class VorbelegungIn(BaseModel):
    feld: str
    wert: Any
    regel: Literal["fest", "vorbelegt"] = "vorbelegt"
    grund: Optional[str] = Field(None, max_length=500)


class VorlageIn(BaseModel):
    warengruppe_id: str = Field(..., min_length=1)
    bezeichnung: str = Field(..., min_length=1, max_length=120)
    merkmale: list[VorlageMerkmalIn] = Field(default_factory=list)
    vorbelegungen: list[VorbelegungIn] = Field(default_factory=list)


class VorlageOut(BaseModel):
    id: str
    warengruppe_id: str
    warengruppe: Optional[str] = None
    bezeichnung: str
    aktiv: bool
    varianten: int
    angelegt_von: str
    angelegt_am: datetime
    merkmale: list[dict[str, Any]] = Field(default_factory=list)
    vorbelegungen: list[dict[str, Any]] = Field(default_factory=list)


class VarianteIn(BaseModel):
    artikelnummer: str = Field(..., min_length=1, max_length=100)
    bezeichnung: str = Field(..., min_length=1, max_length=255)
    merkmalwerte: dict[str, Any] = Field(default_factory=dict)
    merkmale_text: Optional[str] = Field(None, description="schluessel=wert je Zeile (Maskeneingabe)")
    felder: dict[str, Any] = Field(default_factory=dict)
    verkaufspreis: Optional[Decimal] = None


class VarianteOut(BaseModel):
    id: str
    article_number: str
    name: str
    vorlage_id: Optional[str] = None
    unit: Optional[str] = None
    chargenpflicht: Optional[bool] = None
    merkmale: dict[str, Any]


class VorschauOut(BaseModel):
    id: str
    artikel_id: str
    artikelnummer: str
    feld: str
    ist: Optional[Any] = None
    soll: Optional[Any] = None
    vorlage_id: Optional[str] = None
    vorlage: Optional[str] = None


class ArtikelMerkmalOut(BaseModel):
    id: str
    merkmal: str
    bezeichnung: str
    merkmalsart: str
    merkmalsart_anzeige: str
    wert: Optional[Any] = None
    regel: Optional[str] = None
    regel_anzeige: Optional[str] = None


class AnwendenIn(BaseModel):
    erwartet: int = Field(..., ge=0, description="Zahl der Aenderungen laut bestaetigter Vorschau")
    grund: Optional[str] = Field(None, max_length=500)


class MerkmalwertIn(BaseModel):
    merkmal: str
    wert: Optional[Any] = None
    grund: Optional[str] = Field(None, max_length=500)


class AenderungOut(BaseModel):
    id: str
    objekt_typ: str
    objekt_id: str
    feld: str
    alt: Optional[Any] = None
    neu: Optional[Any] = None
    grund: Optional[str] = None
    quelle: str
    akteur: str
    zeitpunkt: datetime


def _fachlich(db: Session, aufruf, *args, **kwargs):
    """Fuehrt einen Schreibweg aus: Fachfehler -> 404/409 mit Rueckrollen, sonst Commit."""
    try:
        ergebnis = aufruf(*args, **kwargs)
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    db.commit()
    return ergebnis


def _lesen(aufruf, *args, **kwargs):
    try:
        return aufruf(*args, **kwargs)
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ------------------------------------------------------------------------------------------------ Merkmale

@router.get("/stammdaten/merkmale", response_model=list[MerkmalOut], summary="Merkmaldefinitionen")
def merkmale(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return av.merkmale(db, tenant_id)


@router.post("/stammdaten/merkmale", response_model=MerkmalOut, status_code=201, summary="Merkmal anlegen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def merkmal_anlegen(body: MerkmalIn, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    auswahl = body.auswahlwerte or [z.strip() for z in (body.auswahlwerte_text or "").splitlines() if z.strip()]
    return _fachlich(db, av.merkmal_anlegen, db, tenant_id, schluessel=body.schluessel, bezeichnung=body.bezeichnung,
                     datentyp=body.datentyp, merkmalsart=body.merkmalsart, einheit=body.einheit,
                     auswahlwerte=auswahl or None, referenz_auf=body.referenz_auf)


# ------------------------------------------------------------------------------------------------ Vorlagen

@router.get("/stammdaten/artikelvorlagen", response_model=list[VorlageOut], summary="Artikelvorlagen")
def vorlagen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return av.vorlagen(db, tenant_id)


@router.post("/stammdaten/artikelvorlagen", response_model=VorlageOut, status_code=201,
             summary="Artikelvorlage anlegen", dependencies=SCHREIBEN["STAMMDATEN"])
def vorlage_anlegen(body: VorlageIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                    db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, av.vorlage_anlegen, db, tenant_id, warengruppe_id=body.warengruppe_id,
                     bezeichnung=body.bezeichnung, akteur=akteur,
                     merkmale_=[m.model_dump(exclude={"grund"}) for m in body.merkmale],
                     vorbelegungen=[v.model_dump(exclude={"grund"}) for v in body.vorbelegungen])


@router.get("/stammdaten/artikelvorlagen/anwenden-vorschau", response_model=list[VorschauOut],
            summary="Offene Vorlagenaenderungen aller Vorlagen (Vorschau)")
def alle_vorschauen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    zeilen = []
    for v in av.vorlagen(db, tenant_id):
        zeilen += [{**z, "vorlage_id": v["id"], "vorlage": v["bezeichnung"]}
                   for z in av.anwenden_vorschau(db, tenant_id, v["id"])]
    return zeilen


@router.get("/stammdaten/artikelvorlagen/{vorlage_id}", response_model=VorlageOut, summary="Artikelvorlage")
def vorlage(vorlage_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return _lesen(av.vorlage, db, tenant_id, vorlage_id)


@router.post("/stammdaten/artikelvorlagen/{vorlage_id}/merkmale", response_model=VorlageOut,
             summary="Merkmal der Vorlage zuordnen oder aendern", dependencies=SCHREIBEN["STAMMDATEN"])
def vorlage_merkmal(vorlage_id: str, body: VorlageMerkmalIn, request: Request,
                    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, av.vorlage_aendern, db, tenant_id, vorlage_id, akteur, grund=body.grund,
                     merkmale_=[body.model_dump(exclude={"grund"})])


@router.post("/stammdaten/artikelvorlagen/{vorlage_id}/vorbelegungen", response_model=VorlageOut,
             summary="Feldvorbelegung der Vorlage setzen", dependencies=SCHREIBEN["STAMMDATEN"])
def vorlage_vorbelegung(vorlage_id: str, body: VorbelegungIn, request: Request,
                        tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, av.vorlage_aendern, db, tenant_id, vorlage_id, akteur, grund=body.grund,
                     vorbelegungen=[body.model_dump(exclude={"grund"})])


@router.get("/stammdaten/artikelvorlagen/{vorlage_id}/varianten", response_model=list[VarianteOut],
            summary="Varianten der Vorlage")
def varianten(vorlage_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return _lesen(av.varianten, db, tenant_id, vorlage_id)


@router.post("/stammdaten/artikelvorlagen/{vorlage_id}/varianten", response_model=VarianteOut, status_code=201,
             summary="Variante anlegen (einzeln, keine kartesische Erzeugung)", dependencies=SCHREIBEN["STAMMDATEN"])
def variante_anlegen(vorlage_id: str, body: VarianteIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        werte = {**av.merkmale_aus_text(body.merkmale_text), **body.merkmalwerte}
    except ValidationFailedError as exc:
        raise HTTPException(status_code=409, detail=exc.detail) from exc
    return _fachlich(db, av.variante_anlegen, db, tenant_id, vorlage_id, artikelnummer=body.artikelnummer,
                     bezeichnung=body.bezeichnung, akteur=akteur, merkmalwerte=werte, felder=body.felder,
                     verkaufspreis=body.verkaufspreis)


@router.get("/stammdaten/artikelvorlagen/{vorlage_id}/anwenden-vorschau", response_model=list[VorschauOut],
            summary="Was 'Vorlage anwenden' an den Varianten aendern wuerde")
def vorschau(vorlage_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return _lesen(av.anwenden_vorschau, db, tenant_id, vorlage_id)


@router.post("/stammdaten/artikelvorlagen/{vorlage_id}/actions/anwenden", response_model=list[VorschauOut],
             summary="Vorlage auf Varianten anwenden (nach bestaetigter Vorschau)",
             dependencies=SCHREIBEN["STAMMDATEN"])
def anwenden(vorlage_id: str, body: AnwendenIn, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> list[dict]:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, av.anwenden, db, tenant_id, vorlage_id, akteur, erwartet=body.erwartet, grund=body.grund)


# ------------------------------------------------------------------------------------------------ Artikel

@router.get("/articles/{artikel_id}/merkmale", response_model=list[ArtikelMerkmalOut],
            summary="Merkmalwerte des Artikels mit Regel der Vorlage")
def artikel_merkmale(artikel_id: str, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> list[dict]:
    art = _lesen(av.variante, db, tenant_id, artikel_id)
    profil = {m["schluessel"]: m for m in av.vorlage(db, tenant_id, art["vorlage_id"])["merkmale"]} \
        if art["vorlage_id"] else {}
    namen = {m["schluessel"]: m for m in av.merkmale(db, tenant_id)}
    schluessel = list(profil) + [s for s in art["merkmale"] if s not in profil]
    return [{"id": s, "merkmal": s, "bezeichnung": namen[s]["bezeichnung"], "merkmalsart": namen[s]["merkmalsart"],
             "merkmalsart_anzeige": _MERKMALSART_ANZEIGE.get(namen[s]["merkmalsart"], namen[s]["merkmalsart"]),
             "regel_anzeige": _REGEL_ANZEIGE.get(profil[s]["regel"]) if s in profil else None,
             "wert": art["merkmale"].get(s), "regel": profil[s]["regel"] if s in profil else None}
            for s in schluessel if s in namen]


@router.post("/articles/{artikel_id}/merkmale", response_model=VarianteOut, summary="Merkmalwert setzen",
             dependencies=SCHREIBEN["STAMMDATEN"])
def artikel_merkmal_setzen(artikel_id: str, body: MerkmalwertIn, request: Request,
                           tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _fachlich(db, av.merkmalwert_setzen, db, tenant_id, artikel_id, body.merkmal, body.wert, akteur,
                     grund=body.grund)


@router.get("/articles/{artikel_id}/aenderungen", response_model=list[AenderungOut],
            summary="Aenderungsprotokoll des Artikels")
def artikel_aenderungen(artikel_id: str, limit: int = Query(200, ge=1, le=1000),
                        tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return artikel_protokoll.verlauf(db, tenant_id, "artikel", artikel_id, limit)
