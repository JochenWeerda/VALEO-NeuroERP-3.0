"""Barverkauf an der Kasse (ADR kasse-neuaufbau-20261221): Bon anlegen, fuehren, bezahlen, abbrechen."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from typing import Any, Iterator, Literal, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.v1.endpoints.docflow import _akteur, get_current_user
from app.api.v1.endpoints.psm_sachkunde import VorlageIn
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.auth.deps import effective_roles
from app.core.database import get_db
from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.fiscalization.providers import FiscalKonfigurationsfehler, FiscalProviderError
from app.services.fiscalization.service import FiscalNotConfiguredError, FiscalTaxRateError
from app.services.mail_versand import MailVersandFehler, MailVersandNichtEingerichtet, MailVersandVerweigert
from app.services.pos_ebeleg import ebeleg_senden
from app.services.pos_ruecknahme import KassenRuecknahme
from app.services.pos_verkauf import KassenVerkauf

FEHLER: dict[Union[int, str], dict[str, Any]] = {
    403: {"description": "Recht oder Anmeldung fehlt"}, 404: {"description": "Bon, Artikel oder Kunde unbekannt"},
    409: {"description": "Bon in diesem Stand nicht aenderbar"}, 422: {"description": "Fachlich abgelehnt"},
    503: {"description": "TSE nicht erreichbar oder nicht eingerichtet"}}
router = APIRouter(prefix="/pos/verkauf", tags=["pos"], responses=FEHLER)
SCHREIBRECHT = SCHREIBEN["VERKAUF"]
#: Verkaufsleitung: Rabatte ohne die Grenze der Kassenkonfiguration.
RABATT_FREI = frozenset({"SALES_ADMIN", "admin"})


class PositionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # Preis und Steuersatz bestimmt der Server

    artikelnummer: str = Field(min_length=1, max_length=80, description="Artikelnummer oder Strichcode")
    menge: Decimal = Field(gt=0, le=Decimal("1000000"))
    rabatt_prozent: Optional[Decimal] = Field(default=None, ge=0, le=100, description="Leer: Rabatt der Preisfindung")
    charge: Optional[str] = Field(default=None, max_length=64)


class BeginnIn(BaseModel):
    positionen: list[PositionIn] = Field(min_length=1, max_length=200)
    kunde_id: Optional[str] = Field(default=None, max_length=64)


class PositionenIn(BaseModel):
    positionen: list[PositionIn] = Field(min_length=1, max_length=200)
    version: Optional[int] = Field(default=None, ge=1)


class KundeIn(BaseModel):
    kunde_id: Optional[str] = Field(default=None, max_length=64)
    version: Optional[int] = Field(default=None, ge=1)


class ParkenIn(BaseModel):
    notiz: Optional[str] = Field(default=None, max_length=200)


class AbbruchIn(BaseModel):
    grund: str = Field(min_length=3, max_length=300)


class ZahlungIn(BaseModel):
    art: Literal["bar", "karte", "gutschein"]
    betrag: Decimal = Field(ge=0)
    code: Optional[str] = Field(default=None, max_length=20, description="Gutscheincode, nur bei art=gutschein")
    terminal_beleg: Optional[str] = Field(default=None, max_length=40,
                                          description="Belegnummer des Kartenterminals, nur bei art=karte")


class AbschlussIn(BaseModel):
    zahlungen: list[ZahlungIn] = Field(min_length=1, max_length=10)
    gegeben: Optional[Decimal] = Field(default=None, ge=0, description="Bar erhalten, fuer das Rueckgeld")


class RueckgabePositionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # Preis und Steuersatz stehen auf dem Originalbon

    position: int = Field(ge=1, description="Position des Originalbons")
    menge: Decimal = Field(gt=0, le=Decimal("1000000"))
    einlagern: bool = Field(default=True, description="Ware ist wieder verkaeuflich und geht ins Lager")


class RuecknahmeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    art: Literal["retoure", "storno"]
    vorgang: str = Field(min_length=8, max_length=100, description="Je Ruecknahme einmal erzeugt; bucht nur einmal")
    grund: str = Field(min_length=3, max_length=300)
    positionen: list[RueckgabePositionIn] = Field(
        default_factory=list, max_length=200, description="Fuer die Rueckgabe; ein Storno nimmt den ganzen Bon zurueck")
    erstattung: Literal["bar", "karte"] = Field(default="bar", description="Ein Storno geht auf die Zahlwege des Bons")


class KassenartikelOut(BaseModel):
    artikelnummer: str
    bezeichnung: Optional[str] = None
    einheit: Optional[str] = None
    code_einheit: Optional[str] = None
    steuersatz: Decimal
    preis_brutto: Decimal
    rabatt_prozent: Decimal
    preisquelle: str
    chargenpflicht: bool
    charge: Optional[str] = None
    charge_aus_code: Optional[str] = Field(default=None, description="Charge aus dem gescannten GS1- oder QR-Code")
    sachkunde_noetig: bool
    rabatt_sperrgrund: Optional[str] = None


class KachelOut(BaseModel):
    artikelnummer: str
    bezeichnung: str
    einheit: Optional[str] = None
    warengruppe: Optional[str] = None
    bild: Optional[str] = None
    bestand: Optional[Decimal] = None
    preis_brutto: Optional[Decimal] = None
    sachkunde_noetig: bool
    hinderung: Optional[str] = Field(default=None, description="Grund, warum der Artikel nicht verkaeuflich ist")


class WarengruppeOut(BaseModel):
    warengruppe: str
    artikel: int


class BonPositionOut(BaseModel):
    position: int
    artikelnummer: str
    bezeichnung: Optional[str] = None
    menge: Decimal
    einheit: Optional[str] = None
    preis_brutto: Decimal
    rabatt_prozent: Decimal
    rabatt_gewaehlt: Optional[Decimal] = Field(default=None, description="Handrabatt; leer: Preisfindung")
    steuersatz: Decimal
    gesamt_brutto: Decimal
    charge: Optional[str] = None
    charge_fehlt: bool


class BonSteuerOut(BaseModel):
    steuersatz: Decimal
    netto: Decimal
    steuer: Decimal
    brutto: Decimal


class BonZahlungOut(BaseModel):
    art: str
    betrag: Decimal
    code: Optional[str] = None
    terminal_beleg: Optional[str] = None


class SachkundePositionOut(BaseModel):
    position: int
    artikelnummer: str
    kennnummer: str


class BonSachkundeOut(BaseModel):
    erforderlich: bool
    erfuellt: bool
    positionen: list[SachkundePositionOut]


class BonTseOut(BaseModel):
    zustand: str
    transaktion: str
    transaktionsnummer: str
    kasse: str
    seriennummer: Optional[str] = None
    signatur: Optional[str] = None
    signaturzaehler: Optional[int] = None
    qr_code: Optional[str] = None
    beginn: datetime
    ende: Optional[datetime] = None
    simuliert: bool
    ausfall: bool = Field(default=False, description="Ohne Signatur: TSE ausgefallen oder Notbetrieb")
    umgebung: Literal["MOCK", "TEST", "LIVE"] = Field(
        default="LIVE", description="MOCK simuliert, TEST Sandbox des Anbieters (beide Testbeleg), LIVE zertifiziert")


class BonOut(BaseModel):
    id: str
    nummer: str
    art: Literal["verkauf", "storno", "retoure"]
    status: str
    grund: Optional[str] = Field(default=None, description="Grund der Ruecknahme")
    original_id: Optional[str] = None
    original_nummer: Optional[str] = None
    version: int
    kunde_id: Optional[str] = None
    kunde: Optional[str] = None
    notiz: Optional[str] = None
    positionen: list[BonPositionOut]
    steuern: list[BonSteuerOut]
    netto: Decimal
    steuer: Decimal
    gesamt: Decimal
    zahlungen: list[BonZahlungOut]
    gegeben: Optional[Decimal] = None
    rueckgeld: Optional[Decimal] = None
    sachkunde: BonSachkundeOut
    tse: Optional[BonTseOut] = None


class VerkaeuferOut(BaseModel):
    name: str
    strasse: Optional[str] = None
    plz: Optional[str] = None
    ort: Optional[str] = None
    ust_id: Optional[str] = None
    steuernummer: Optional[str] = None


class EbelegIn(BaseModel):
    empfaenger: str = Field(min_length=3, max_length=254, description="E-Mail-Adresse des Empfaengers")
    zustimmung: bool = Field(description="Der Empfaenger stimmt dem elektronischen Beleg zu (Paragraf 6 KassenSichV)")


class EbelegVersandOut(BaseModel):
    empfaenger: str
    zustimmung_am: datetime
    zustimmung_erfasst_von: str
    versendet_am: datetime


class EbelegOut(BaseModel):
    bon_id: str
    belegnummer: str
    empfaenger: str
    zustimmung_am: datetime
    versendet: list[EbelegVersandOut]


class BonBelegOut(BonOut):
    verkaeufer: VerkaeuferOut
    fehlende_angaben: list[str] = Field(description="Pflichtangaben nach § 6 KassenSichV, die nicht gepflegt sind")


class BonZeileOut(BaseModel):
    id: str
    nummer: str
    art: Literal["verkauf", "storno", "retoure"]
    status: str
    datum: datetime
    gesamt: Decimal
    kunde: Optional[str] = None
    kassiert_von: Optional[str] = None
    original_nummer: Optional[str] = None
    grund: Optional[str] = None


class RestPositionOut(BaseModel):
    position: int
    artikelnummer: str
    bezeichnung: Optional[str] = None
    einheit: Optional[str] = None
    charge: Optional[str] = None
    menge: Decimal
    gesamt_brutto: Decimal
    rest_menge: Decimal
    rest_brutto: Decimal


class RuecknahmeZeileOut(BaseModel):
    id: str
    nummer: str
    art: Literal["storno", "retoure"]
    status: str
    gesamt: Decimal


class RuecknahmeStandOut(BaseModel):
    id: str
    nummer: str
    status: str
    kunde: Optional[str] = None
    gesamt: Decimal
    bezahlt_am: datetime
    positionen: list[RestPositionOut]
    hinderung: Optional[str] = Field(default=None, description="Grund, warum keine Ruecknahme moeglich ist")
    storno_moeglich: bool
    karte_offen: Decimal = Field(description="Betrag, der auf die Karte zurueckgehen kann")
    ruecknahmen: list[RuecknahmeZeileOut]


class OffenerBonOut(BaseModel):
    id: str
    art: Literal["verkauf", "storno", "retoure"]
    doc_number: str
    total_gross: Decimal
    created_by: Optional[str] = None
    created_at: datetime
    customer_id: Optional[str] = None
    kunde: Optional[str] = None
    notiz: Optional[str] = None
    positionen: int
    signiert: bool


def _kasse(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
           nutzer: Any = Depends(get_current_user)) -> KassenVerkauf:
    akteur = _akteur(nutzer)
    if not akteur:
        raise HTTPException(status_code=403, detail="Kassiert wird nur mit angemeldeter Person.")
    rollen = nutzer.get("roles") if isinstance(nutzer, dict) else getattr(nutzer, "roles", None)
    return KassenVerkauf(db, tenant_id, akteur, rabatt_frei=bool(effective_roles(rollen) & RABATT_FREI))


def _ruecknahme(kasse: KassenVerkauf = Depends(_kasse)) -> KassenRuecknahme:
    return KassenRuecknahme(kasse.db, kasse.tenant_id, kasse.akteur)


def _nicht_eingerichtet(exc: Exception) -> HTTPException:
    """Einrichtung fehlt (kein Ausfall): ein Zustand des Mandanten, kein voruebergehender Serverfehler - 409."""
    return HTTPException(status_code=409, detail=f"Kasse nicht eingerichtet: {exc}")


@contextmanager
def _fehlerweg(kasse: Any) -> Iterator[None]:
    """Fachliche Ablehnung 422, Stand oder fehlende Einrichtung 409, TSE-Ausfall 503 - nie ein halb gespeicherter Bon."""
    try:
        yield
    except Exception as exc:
        kasse.db.rollback()
        if isinstance(exc, EntityNotFoundError):
            raise HTTPException(status_code=404, detail=exc.detail) from exc
        if isinstance(exc, ConflictError):
            raise HTTPException(status_code=409, detail=exc.detail) from exc
        if isinstance(exc, ValidationFailedError):
            raise HTTPException(status_code=422, detail=exc.detail) from exc
        if isinstance(exc, FiscalTaxRateError):
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if isinstance(exc, (FiscalNotConfiguredError, FiscalKonfigurationsfehler)):
            raise _nicht_eingerichtet(exc) from exc
        if isinstance(exc, FiscalProviderError):
            raise HTTPException(status_code=503, detail=f"TSE: {exc}") from exc
        raise


@router.get("/artikel", response_model=KassenartikelOut, summary="Kassenartikel zu Nummer oder Strichcode",
            dependencies=SCHREIBRECHT)
async def artikel(code: str = Query(..., min_length=1, max_length=200,
                                    description="Artikelnummer, Strichcode, GS1-Code oder QR-Code (GS1 Digital Link)"), menge: Decimal = Query(Decimal("1"), gt=0),
                  kunde_id: Optional[str] = Query(None, max_length=64),
                  kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return await kasse.artikel(code, menge, kunde_id)


@router.get("/kacheln", response_model=list[KachelOut], summary="Artikelkacheln mit Kassenpreis",
            dependencies=SCHREIBRECHT)
async def kacheln(suche: Optional[str] = Query(None, max_length=80), warengruppe: Optional[str] = Query(None, max_length=200),
                  kunde_id: Optional[str] = Query(None, max_length=64),
                  kasse: KassenVerkauf = Depends(_kasse)) -> list[dict[str, Any]]:
    with _fehlerweg(kasse):
        return await kasse.kacheln(suche, warengruppe, kunde_id)


@router.get("/warengruppen", response_model=list[WarengruppeOut], summary="Warengruppen der Kasse",
            dependencies=SCHREIBRECHT)
def warengruppen(kasse: KassenVerkauf = Depends(_kasse)) -> list[dict[str, Any]]:
    return kasse.warengruppen()


@router.get("/offene", response_model=list[OffenerBonOut], summary="Offene und geparkte Bons",
            dependencies=SCHREIBRECHT)
def offene(kasse: KassenVerkauf = Depends(_kasse)) -> list[dict[str, Any]]:
    return kasse.offene()


@router.get("/bons", response_model=list[BonZeileOut], summary="Abgeschlossene Bons (Nachdruck, Ruecknahme)",
            dependencies=SCHREIBRECHT)
def bons(suche: Optional[str] = Query(None, max_length=80, description="Bonnummer oder Kunde"),
         art: Optional[Literal["verkauf", "ruecknahme"]] = Query(None), limit: int = Query(50, ge=1, le=200),
         kasse: KassenVerkauf = Depends(_kasse)) -> list[dict[str, Any]]:
    return kasse.bons(suche, art, limit)


@router.post("", response_model=BonOut, status_code=201, summary="Bon mit der ersten Position beginnen",
             dependencies=SCHREIBRECHT)
async def beginnen(body: BeginnIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return await kasse.beginnen([p.model_dump() for p in body.positionen], body.kunde_id)


@router.get("/{bon_id}", response_model=BonOut, summary="Bon mit Steuer- und TSE-Angaben", dependencies=SCHREIBRECHT)
def bon(bon_id: str, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.bon(bon_id)


@router.get("/{bon_id}/beleg", response_model=BonBelegOut, summary="Druckdaten des bezahlten Bons (§ 6 KassenSichV)",
            dependencies=SCHREIBRECHT)
def beleg(bon_id: str, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.beleg(bon_id)


@router.post("/{bon_id}/ebeleg", response_model=EbelegOut,
             summary="Bezahlten Bon mit Zustimmung des Empfaengers per Mail senden (Paragraf 6 KassenSichV)",
             dependencies=SCHREIBRECHT)
def ebeleg(bon_id: str, body: EbelegIn, kasse: KassenVerkauf = Depends(_kasse),
           nutzer: Any = Depends(get_current_user)) -> dict[str, Any]:
    try:
        with _fehlerweg(kasse):
            return ebeleg_senden(kasse, bon_id, body.empfaenger, zustimmung=body.zustimmung,
                                 nutzer=nutzer if isinstance(nutzer, dict) else None)
    except MailVersandVerweigert as fehler:
        raise HTTPException(status_code=403, detail=str(fehler)) from fehler
    except (MailVersandNichtEingerichtet, MailVersandFehler) as fehler:
        raise HTTPException(status_code=503, detail=f"E-Beleg nicht versandt: {fehler}") from fehler


@router.put("/{bon_id}/positionen", response_model=BonOut, summary="Positionen des offenen Bons ersetzen",
            dependencies=SCHREIBRECHT)
async def positionen(bon_id: str, body: PositionenIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return await kasse.positionen_setzen(bon_id, [p.model_dump() for p in body.positionen], body.version)


@router.put("/{bon_id}/kunde", response_model=BonOut, summary="Kunden des offenen Bons setzen",
            dependencies=SCHREIBRECHT)
async def kunde(bon_id: str, body: KundeIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return await kasse.kunde_setzen(bon_id, body.kunde_id, body.version)


@router.post("/{bon_id}/sachkunde-vorlage", response_model=BonOut,
             summary="Vorgelegten Sachkundenachweis am Bon erfassen", dependencies=SCHREIBRECHT)
def sachkunde_vorlage(bon_id: str, body: VorlageIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.sachkunde_vorlage(bon_id, **body.model_dump())


@router.post("/{bon_id}/parken", response_model=BonOut, summary="Bon zuruecklegen", dependencies=SCHREIBRECHT)
def parken(bon_id: str, body: ParkenIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.parken(bon_id, body.notiz)


@router.post("/{bon_id}/abbrechen", response_model=BonOut, summary="Bon abbrechen (signierter Belegabbruch)",
             dependencies=SCHREIBRECHT)
def abbrechen(bon_id: str, body: AbbruchIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.abbrechen(bon_id, body.grund)


@router.post("/{bon_id}/abschliessen", response_model=BonOut, summary="Bon bezahlen, signieren und ausbuchen",
             dependencies=SCHREIBRECHT)
def abschliessen(bon_id: str, body: AbschlussIn, kasse: KassenVerkauf = Depends(_kasse)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.abschliessen(bon_id, [z.model_dump() for z in body.zahlungen], body.gegeben)


@router.get("/{bon_id}/ruecknahme", response_model=RuecknahmeStandOut,
            summary="Restmengen des Bons fuer Rueckgabe oder Storno", dependencies=SCHREIBRECHT)
def ruecknahme_stand(bon_id: str, kasse: KassenRuecknahme = Depends(_ruecknahme)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.stand(bon_id)


@router.post("/{bon_id}/ruecknahme", response_model=BonOut,
             summary="Ware zuruecknehmen oder Bon stornieren (eigene TSE-Signatur)", dependencies=SCHREIBRECHT)
def zuruecknehmen(bon_id: str, body: RuecknahmeIn, kasse: KassenRuecknahme = Depends(_ruecknahme)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.zuruecknehmen(bon_id, art=body.art, grund=body.grund, vorgang=body.vorgang,
                                   erstattung=body.erstattung, positionen=[p.model_dump() for p in body.positionen])


@router.post("/{bon_id}/ruecknahme-fortsetzen", response_model=BonOut,
             summary="Angefangene Ruecknahme signieren und buchen", dependencies=SCHREIBRECHT)
def ruecknahme_fortsetzen(bon_id: str, kasse: KassenRuecknahme = Depends(_ruecknahme)) -> dict[str, Any]:
    with _fehlerweg(kasse):
        return kasse.fortsetzen(bon_id)
