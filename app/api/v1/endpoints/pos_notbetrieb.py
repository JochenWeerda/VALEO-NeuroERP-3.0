"""Notbetrieb der Kasse: Notbons nachreichen und Klaerliste (ADR kasse-neuaufbau-20261221, K5).

Fachlogik in ``app/services/pos_notbetrieb.py``. Ersetzt den frueheren Weg ``POST /pos/checkout``, der Notbons
nachtraeglich signierte (mit falscher Zeit) und weder Kassentag noch Sachkunde kannte.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.endpoints.pos_verkauf import SCHREIBRECHT, BonOut, _fehlerweg, _kasse
from app.services.pos_notbetrieb import KassenNotbetrieb
from app.services.pos_verkauf import KassenVerkauf

router = APIRouter(prefix="/pos", tags=["Kasse"])


class NotbonPositionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artikelnummer: str = Field(min_length=1, max_length=80)
    menge: Decimal = Field(gt=0, le=Decimal("100000"))
    preis_brutto: Decimal = Field(ge=0, le=Decimal("1000000"), description="Bezahlter Preis je Einheit")


class NotbonZahlungIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    art: Literal["bar", "karte"]
    betrag: Decimal = Field(ge=0, le=Decimal("10000000"))


class NotbonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kennung: str = Field(min_length=8, max_length=120, description="Im Browser erzeugt; macht das Nachreichen wiederholbar")
    zeit: datetime = Field(description="Verkaufszeit des Notbons")
    positionen: list[NotbonPositionIn] = Field(min_length=1, max_length=200)
    zahlungen: list[NotbonZahlungIn] = Field(min_length=1, max_length=4)
    gegeben: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("10000000"))


class KlaerfallKurzOut(BaseModel):
    id: str
    anlass: str
    text: str


class NotbonOut(BaseModel):
    kennung: str
    bon: Optional[BonOut] = Field(default=None, description="Gebuchter Bon; fehlt, wenn er nicht buchbar war")
    klaerfaelle: list[KlaerfallKurzOut]


class KlaerfallOut(BaseModel):
    id: str
    beleg_id: Optional[str] = None
    beleg: Optional[str] = None
    offline_id: Optional[str] = None
    anlass: str
    anlass_text: str
    text: str
    erstellt_am: datetime
    erledigt: bool
    erledigt_am: Optional[datetime] = None
    erledigt_von: Optional[str] = None
    erledigung: Optional[str] = None


class ErledigenIn(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    erledigung: str = Field(min_length=3, max_length=500)
    # Die Klaerliste schickt wie jede Listenaktion einen Schluessel gegen Doppelklick; ein Fall wird ohnehin nur
    # einmal erledigt (409 beim zweiten Mal).
    idempotenz: Optional[str] = Field(default=None, alias="_idempotencyKey", max_length=100)


def _notbetrieb(kasse: KassenVerkauf = Depends(_kasse)) -> KassenNotbetrieb:
    return KassenNotbetrieb(kasse.db, kasse.tenant_id, kasse.akteur)


@router.post("/notbons", response_model=NotbonOut, summary="Notbon aus dem Notbetrieb nachreichen",
             dependencies=SCHREIBRECHT)
async def notbon(body: NotbonIn, kasse: KassenNotbetrieb = Depends(_notbetrieb)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return await kasse.nachreichen(
            offline_id=body.kennung, zeit=body.zeit, positionen=[p.model_dump() for p in body.positionen],
            zahlungen=[z.model_dump() for z in body.zahlungen], gegeben=body.gegeben)


@router.get("/klaerfaelle", response_model=list[KlaerfallOut], summary="Klaerliste der Kasse",
            dependencies=SCHREIBRECHT)
def klaerfaelle(offen: bool = Query(True, description="Nur offene Faelle"), limit: int = Query(200, ge=1, le=500),
                kasse: KassenNotbetrieb = Depends(_notbetrieb)) -> list[dict[str, Any]]:
    return kasse.klaerfaelle(offen, limit)


@router.post("/klaerfaelle/{klaerfall_id}/erledigen", response_model=KlaerfallOut, summary="Klaerfall erledigen",
             dependencies=SCHREIBRECHT)
def erledigen(klaerfall_id: str, body: ErledigenIn, kasse: KassenNotbetrieb = Depends(_notbetrieb)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.erledigen(klaerfall_id, body.erledigung)
