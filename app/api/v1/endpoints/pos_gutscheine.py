"""Gutscheine der Kasse: verkaufen, pruefen, auflisten (ADR kasse-neuaufbau-20261221, Schritt K6a).

Eingeloest wird ein Gutschein als Zahlart ``gutschein`` beim Bezahlen des Bons (``/pos/verkauf/{id}/abschliessen``).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.endpoints.pos_verkauf import FEHLER, SCHREIBRECHT, BonTseOut, VerkaeuferOut, _fehlerweg, _kasse
from app.services.pos_gutschein import KassenGutscheine
from app.services.pos_verkauf import KassenVerkauf

router = APIRouter(prefix="/pos/gutscheine", tags=["pos"], responses=FEHLER)


class GutscheinVerkaufIn(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    wert: Decimal = Field(gt=0, le=10000, description="Wert in Euro, auf den Cent genau")
    zahlart: Literal["bar", "karte"] = "bar"
    vorgang: str = Field(min_length=8, max_length=100, description="Kennung des Verkaufs; Wiederholung setzt fort")


class GutscheinBewegungOut(BaseModel):
    art: str
    betrag: Decimal
    vorgang: str
    erstellt_am: datetime
    erstellt_von: str


class GutscheinOut(BaseModel):
    id: str
    code: str
    wert: Decimal
    restwert: Decimal
    gueltig_bis: date
    kasse: str
    ausgegeben_am: datetime
    ausgegeben_von: str
    signiert: bool
    einloesbar: bool
    status: str = Field(description="offen, eingelöst, abgelaufen oder unsigniert")
    hinweis: Optional[str] = Field(default=None, description="Warum der Gutschein nicht einloesbar ist")


class GutscheinStandOut(GutscheinOut):
    bewegungen: list[GutscheinBewegungOut]


class GutscheinZahlungOut(BaseModel):
    art: str
    betrag: Decimal


class GutscheinDruckOut(GutscheinOut):
    tse: Optional[BonTseOut] = None
    zahlungen: list[GutscheinZahlungOut]
    verkaeufer: VerkaeuferOut


def _gutscheine(kasse: KassenVerkauf = Depends(_kasse)) -> KassenGutscheine:
    return KassenGutscheine(kasse.db, kasse.tenant_id, kasse.akteur)


@router.post("", response_model=GutscheinDruckOut, summary="Gutschein verkaufen und signieren",
             dependencies=SCHREIBRECHT)
def verkaufen(body: GutscheinVerkaufIn, gutscheine: KassenGutscheine = Depends(_gutscheine)) -> dict[str, Any]:
    with _fehlerweg(gutscheine):
        return gutscheine.verkaufen(wert=body.wert, zahlart=body.zahlart, vorgang=body.vorgang)


@router.get("", response_model=list[GutscheinOut], summary="Gutscheine, neueste zuerst", dependencies=SCHREIBRECHT)
def liste(offen: bool = Query(False, description="nur einloesbare"),
          gutscheine: KassenGutscheine = Depends(_gutscheine)) -> list[dict[str, Any]]:
    return gutscheine.liste(offen=offen)


@router.get("/{code}", response_model=GutscheinStandOut, summary="Gutschein pruefen: Restwert, Frist, Konto",
            dependencies=SCHREIBRECHT)
def pruefen(code: str, gutscheine: KassenGutscheine = Depends(_gutscheine)) -> dict[str, Any]:
    with _fehlerweg(gutscheine):
        return gutscheine.pruefen(code)


@router.get("/{gutschein_id}/druck", response_model=GutscheinDruckOut, summary="Gutschein nachdrucken",
            dependencies=SCHREIBRECHT)
def druck(gutschein_id: str, gutscheine: KassenGutscheine = Depends(_gutscheine)) -> dict[str, Any]:
    with _fehlerweg(gutscheine):
        return gutscheine.druck(gutschein_id)
