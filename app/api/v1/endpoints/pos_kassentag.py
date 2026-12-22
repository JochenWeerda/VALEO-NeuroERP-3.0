"""Kassentag: oeffnen, Einlage, Entnahme, Tagesabschluss und Kassenjournal (ADR kasse-neuaufbau-20261221, K4).

Fachlogik in ``app/services/pos_kassentag.py``. Vom Kassierer kommt nur die Zaehlung; Umsaetze und Soll rechnet der
Server aus den signierten Vorgaengen.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.endpoints.pos_verkauf import SCHREIBRECHT, _fehlerweg, _kasse
from app.services.pos_kassentag import Kassentage
from app.services.pos_verkauf import KassenVerkauf

router = APIRouter(prefix="/pos/kassentag", tags=["Kasse"])

Geld = Annotated[Decimal, Field(ge=0, le=Decimal("10000000"))]


class OeffnenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    anfangsbestand: Optional[Geld] = Field(
        default=None, description="Nur beim ersten Kassentag; sonst gilt der gezaehlte Endbestand des Vortags")


class BewegungIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    art: Literal["einlage", "entnahme"]
    zweck: Literal["bank", "privat"] = "bank"
    betrag: Decimal = Field(gt=0, le=Decimal("10000000"))
    grund: str = Field(min_length=3, max_length=300)
    vorgang: str = Field(min_length=8, max_length=100, description="Je Bewegung einmal erzeugt; bucht nur einmal")


class AbschliessenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gezaehlt: Geld = Field(description="Gezaehltes Bargeld")
    zaehlung: Optional[dict[Literal["500", "200", "100", "50", "20", "10", "5", "2", "1", "0.50", "0.20", "0.10",
                                    "0.05", "0.02", "0.01"], Annotated[int, Field(ge=0, le=100000)]]] = Field(
        default=None, description="Stueckelung: Wert -> Anzahl")
    karte_abgerechnet: Optional[Geld] = Field(default=None, description="Summe laut Kassenschnitt des Kartenterminals")
    begruendung: Optional[str] = Field(default=None, max_length=500, description="Pflicht bei einer Differenz")


class BewegungOut(BaseModel):
    id: str
    art: Literal["anfangsbestand", "einlage", "entnahme"]
    zweck: str
    betrag: Decimal
    grund: str
    erstellt_von: str
    erstellt_am: datetime
    signiert: bool


class OffenerTagOut(BaseModel):
    id: str
    datum: date
    status: str
    anfangsbestand: Decimal
    bestand: Decimal = Field(description="Rechnerischer Bargeldbestand")
    karte: Decimal = Field(description="Kartenumsatz des Tages")
    bewegungen: list[BewegungOut]


class TseAusfallOut(BaseModel):
    beginn: datetime
    grund: str
    vorgaenge: int = Field(description="Vorgaenge ohne Signatur seit Beginn des Ausfalls")


class KassentagStandOut(BaseModel):
    kasse: str
    heute: date
    simuliert: bool
    tag: Optional[OffenerTagOut] = None
    heute_abgeschlossen: bool
    vortag_bestand: Optional[Decimal] = Field(default=None, description="Anfangsbestand beim naechsten Oeffnen")
    hinderung: Optional[str] = Field(default=None, description="Grund, warum kein neuer Vorgang beginnt")
    tse_ausfall: Optional[TseAusfallOut] = Field(default=None, description="Laufender TSE-Ausfall der Kasse")


class AbschlussZeileOut(BaseModel):
    id: str
    datum: date
    z_nr: Optional[int] = None
    z_bon_nr: Optional[str] = None
    kasse_id: str
    simuliert: bool
    vorgaenge: Optional[int] = None
    umsatz_brutto_eur: Optional[Decimal] = None
    umsatz_bar: Optional[Decimal] = None
    umsatz_karte: Optional[Decimal] = None
    gutscheine_ausgegeben: Decimal = Field(default=Decimal("0"), description="Verkaufte Gutscheine (in Bar/Karte)")
    gutscheine_eingeloest: Decimal = Field(default=Decimal("0"), description="Mit Gutschein bezahlt")
    anfangsbestand: Decimal
    einlagen: Optional[Decimal] = None
    entnahmen: Optional[Decimal] = None
    soll_bestand: Optional[Decimal] = None
    gezaehlt: Optional[Decimal] = None
    differenz: Optional[Decimal] = None
    begruendung: Optional[str] = None
    karte_abgerechnet: Optional[Decimal] = None
    abgeschlossen_von: Optional[str] = None
    abgeschlossen_am: Optional[datetime] = None
    journal_id: Optional[str] = None


class AbschlussOut(AbschlussZeileOut):
    steuern: Optional[dict[str, Decimal]] = Field(default=None, description="Bruttoumsatz je Steuersatz")
    zaehlung: Optional[dict[str, int]] = None
    bewegungen: list[BewegungOut]
    ohne_tse: int = Field(default=0, description="Vorgaenge des Tages ohne Signatur (TSE-Ausfall)")
    verkaeufer: dict[str, Optional[str]]


class JournalZeileOut(BaseModel):
    id: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    vorgang: str
    signatur: str
    receipt_number: Optional[str] = None
    gross_total: Decimal
    zahlarten: str
    signature_counter: Optional[int] = None
    serial_number: Optional[str] = None
    simulated: bool


def _tage(kasse: KassenVerkauf = Depends(_kasse)) -> Kassentage:
    return Kassentage(kasse.db, kasse.tenant_id, kasse.akteur)


@router.get("", response_model=KassentagStandOut, summary="Stand des Kassentags", dependencies=SCHREIBRECHT)
def stand(tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return tage.stand()


@router.get("/abschluesse", response_model=list[AbschlussZeileOut], summary="Tagesabschluesse der Kasse",
            dependencies=SCHREIBRECHT)
def abschluesse(limit: int = Query(200, ge=1, le=500), tage: Kassentage = Depends(_tage)) -> list[dict[str, Any]]:
    return tage.abschluesse(limit)


@router.get("/abschluesse/{tag_id}", response_model=AbschlussOut, summary="Tagesabschluss fuer den Z-Bon",
            dependencies=SCHREIBRECHT)
def abschluss(tag_id: str, tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return tage.bericht(tag_id)


@router.get("/journal", response_model=list[JournalZeileOut], summary="Signierte Kassenvorgaenge (TSE-Journal)",
            dependencies=SCHREIBRECHT)
def journal(tag: Optional[date] = Query(None), limit: int = Query(200, ge=1, le=500),
            tage: Kassentage = Depends(_tage)) -> list[dict[str, Any]]:
    return tage.journal(tag, limit)


@router.post("/oeffnen", response_model=KassentagStandOut, summary="Kasse oeffnen", dependencies=SCHREIBRECHT)
def oeffnen(body: OeffnenIn, tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return tage.oeffnen(body.anfangsbestand)


@router.post("/bewegungen", response_model=KassentagStandOut, summary="Einlage oder Entnahme buchen",
             dependencies=SCHREIBRECHT)
def bewegen(body: BewegungIn, tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return tage.bewegen(**body.model_dump())


@router.post("/bewegungen/{bewegung_id}/signieren", response_model=KassentagStandOut,
             summary="Signatur einer Kassenbewegung nachholen", dependencies=SCHREIBRECHT)
def nachsignieren(bewegung_id: str, tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return tage.nachsignieren(bewegung_id)


@router.post("/abschliessen", response_model=AbschlussOut, summary="Kassensturz und Tagesabschluss",
             dependencies=SCHREIBRECHT)
async def abschliessen(body: AbschliessenIn, tage: Kassentage = Depends(_tage)) -> dict[str, Any]:
    with _fehlerweg(tage):
        return await tage.abschliessen(**body.model_dump())
