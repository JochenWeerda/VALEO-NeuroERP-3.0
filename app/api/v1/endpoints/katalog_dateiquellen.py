"""Dateiquellen des Herstellerkatalog-Frameworks: Konfiguration, Probelesen, Import (ADR Punkte 29-30, Schritt K3a).

Fachlogik in ``app/services/katalog/dateiquellen.py`` und ``datei_provider.py``. Konfigurieren und importieren darf
die Stammdatenpflege; ein echter Import setzt die Freischaltung der Registerquelle voraus (Plattformverwaltung, bei
Mandantenquellen mit bestaetigtem Nutzungsrecht). Der Datei-Upload (multipart) nimmt alle Formate an, der Textweg
(``actions/import-text``) dient der Maske fuer UTF-8-Dateien (CSV, JSON, XML), der Dokumentweg
(``actions/import-dokument``) fuer Excel und PDF als Base64 bis 10 MB. PDF liest Tabellen ohne KI oder, mit Lesart
``ki``, ueber das LLM-Gateway des Mandanten als Vorschlag.
"""
from __future__ import annotations

import base64
import binascii
from datetime import date, datetime
from typing import Any, Literal, Optional, Union

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import dateiquellen
from app.services.katalog.datei_provider import ZuordnungUngueltig, zielfelder

router = APIRouter(prefix="/stammdaten/katalog/dateiquellen", tags=["Stammdaten - Katalogquellen"])

Format = Literal["csv", "xlsx", "json", "xml", "pdf"]
Eintragstyp = Literal["psm_mittel", "sorte", "produkt", "preis"]
Objekt = Union[dict[str, Any], str]
WIRTSCHAFTSJAHR = r"^[0-9]{4}/[0-9]{2}$"


class DateiquelleIn(BaseModel):
    quelle: str = Field(..., max_length=40, description="Registerquelle mit Dateizugriff, z. B. hersteller_liste")
    bezeichnung: str = Field(..., min_length=2, max_length=200)
    anbieter: Optional[str] = Field(None, max_length=200, description="Hersteller oder Lieferant (Organisation)")
    format: Format
    eintragstyp: Eintragstyp
    feldzuordnung: Objekt = Field(..., description="Zielfeld -> Spalte, JSON-Pfad oder XML-Element")
    einstellungen: Optional[Objekt] = None
    wirtschaftsjahr: Optional[str] = Field(None, pattern=WIRTSCHAFTSJAHR)
    saison_ab: Optional[date] = None
    saison_bis: Optional[date] = None
    intervall_tage: Optional[int] = Field(None, ge=1, le=366)
    benachrichtigen: bool = False
    partner_id: Optional[str] = Field(None, max_length=64, description="Lieferant einer Preisliste")


class DateiquelleAendern(BaseModel):
    bezeichnung: Optional[str] = Field(None, min_length=2, max_length=200)
    anbieter: Optional[str] = Field(None, max_length=200)
    format: Optional[Format] = None
    feldzuordnung: Optional[Objekt] = None
    einstellungen: Optional[Objekt] = None
    wirtschaftsjahr: Optional[str] = Field(None, pattern=WIRTSCHAFTSJAHR)
    saison_ab: Optional[date] = None
    saison_bis: Optional[date] = None
    intervall_tage: Optional[int] = Field(None, ge=1, le=366)
    benachrichtigen: Optional[bool] = None
    partner_id: Optional[str] = Field(None, max_length=64)
    aktiv: Optional[bool] = None


class DateiquelleOut(BaseModel):
    id: str
    quelle: str
    quelle_bezeichnung: str
    bezeichnung: str
    anbieter: Optional[str] = None
    format: Format
    eintragstyp: Eintragstyp
    feldzuordnung: dict[str, str]
    einstellungen: dict[str, Any]
    wirtschaftsjahr: Optional[str] = None
    saison_ab: Optional[date] = None
    saison_bis: Optional[date] = None
    intervall_tage: Optional[int] = None
    benachrichtigen: bool
    aktiv: bool
    letzter_status: Optional[str] = None
    letzter_lauf_am: Optional[datetime] = None
    aktualisierung_faellig: bool
    partner_id: Optional[str] = None
    lieferant: Optional[str] = None
    preisaenderungen: Optional[int] = Field(None, description="Offene Preisaenderungen laut Vorschau (Preisdateien)")
    angelegt_von: str
    angelegt_am: datetime
    geaendert_von: Optional[str] = None
    geaendert_am: Optional[datetime] = None


#: Base64 der groessten Maskendatei (10 MiB) - der Dateiweg der Schnittstelle nimmt bis MAX_BYTES
DOKUMENT_MAX_BYTES = 10 * 1024 * 1024
_BASE64_MAX = (DOKUMENT_MAX_BYTES + 2) // 3 * 4


class ZielfeldOut(BaseModel):
    feld: str
    typ: str
    bezeichnung: str


class TextImportIn(BaseModel):
    inhalt: str = Field(..., min_length=1, max_length=dateiquellen.MAX_BYTES)
    datei_name: Optional[str] = Field(None, max_length=255)
    synthetisch: bool = False


class DokumentImportIn(BaseModel):
    """Binaerdatei aus der Maske: Base64 ohne Praefix (Feldvertrag ``encoding: base64``)."""

    inhalt: str = Field(..., min_length=4, max_length=_BASE64_MAX)
    datei_name: Optional[str] = Field(None, max_length=255)
    synthetisch: bool = False


class BeispielOut(BaseModel):
    externe_id: str
    bezeichnung: str
    status: str
    gueltig_bis: Optional[date] = None
    daten: dict[str, Any]


class ProbeOut(BaseModel):
    anzahl_saetze: int
    anzahl_fehlerhaft: int
    fehler: list[str]
    datei_pruefsumme: str
    beispiele: list[BeispielOut]


class DateiImportlaufOut(BaseModel):
    id: str
    quelle: str
    synthetisch: bool
    status: str
    quelle_stand: Optional[str] = None
    pruefsumme: Optional[str] = None
    anzahl_neu: int
    anzahl_geaendert: int
    anzahl_unveraendert: int
    anzahl_entfallen: int
    anzahl_fehlerhaft: int
    fehler: Optional[str] = None
    dateiquelle_id: Optional[str] = None
    datei_name: Optional[str] = None
    datei_pruefsumme: Optional[str] = None
    gestartet_von: str
    gestartet_am: datetime
    beendet_am: Optional[datetime] = None


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("", response_model=list[DateiquelleOut], summary="Konfigurierte Katalogdateien des Mandanten")
def liste(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return dateiquellen.liste(db, tenant_id)


@router.get("/zielfelder", response_model=list[ZielfeldOut], summary="Zielfelder der Feldzuordnung je Eintragstyp")
def felder(eintragstyp: Eintragstyp) -> list[dict]:
    try:
        return zielfelder(eintragstyp)
    except ZuordnungUngueltig as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("", response_model=DateiquelleOut, status_code=201, summary="Katalogdatei konfigurieren",
             dependencies=SCHREIBEN["STAMMDATEN"])
def anlegen(body: DateiquelleIn, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = dateiquellen.anlegen(db, tenant_id, body.model_dump(), akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.put("/{dateiquelle_id}", response_model=DateiquelleOut, summary="Katalogdatei umkonfigurieren",
            dependencies=SCHREIBEN["STAMMDATEN"])
def aendern(dateiquelle_id: str, body: DateiquelleAendern, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = dateiquellen.aendern(db, tenant_id, dateiquelle_id, body.model_dump(), akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/{dateiquelle_id}/probe", response_model=ProbeOut,
             summary="Datei mit der Zuordnung probelesen (schreibt nichts)", dependencies=SCHREIBEN["STAMMDATEN"])
async def probe(dateiquelle_id: str, datei: UploadFile = File(...), tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    inhalt = await datei.read(dateiquellen.MAX_BYTES + 1)
    try:
        return dateiquellen.probelesen(db, tenant_id, dateiquelle_id, inhalt)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        raise _fehler(exc) from exc


def _import(db: Session, tenant_id: str, dateiquelle_id: str, inhalt: bytes, datei_name: Optional[str], akteur: str,
            synthetisch: bool) -> dict:
    try:
        lauf = dateiquellen.importieren(db, tenant_id, dateiquelle_id, inhalt, datei_name, akteur,
                                        synthetisch=synthetisch)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()  # auch ein Fehlerlauf bleibt protokolliert
    if lauf["status"] == "fehler":
        raise HTTPException(status_code=422, detail=f"Datei nicht lesbar: {lauf['fehler']}")
    return lauf


@router.post("/{dateiquelle_id}/import", response_model=DateiImportlaufOut, status_code=201,
             summary="Katalogdatei importieren (protokollierter Lauf, alle Formate)",
             dependencies=SCHREIBEN["STAMMDATEN"])
async def importieren(dateiquelle_id: str, request: Request, datei: UploadFile = File(...),
                      synthetisch: bool = Form(False), tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    inhalt = await datei.read(dateiquellen.MAX_BYTES + 1)
    return _import(db, tenant_id, dateiquelle_id, inhalt, datei.filename, akteur, synthetisch)


@router.post("/{dateiquelle_id}/actions/import-text", response_model=DateiImportlaufOut, status_code=201,
             summary="Katalogdatei als UTF-8-Text importieren (Maske: CSV, JSON, XML)",
             dependencies=SCHREIBEN["STAMMDATEN"])
def importieren_text(dateiquelle_id: str, body: TextImportIn, request: Request,
                     tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    return _import(db, tenant_id, dateiquelle_id, body.inhalt.encode("utf-8"), body.datei_name, akteur,
                   body.synthetisch)


@router.post("/{dateiquelle_id}/actions/import-dokument", response_model=DateiImportlaufOut, status_code=201,
             summary="Katalogdatei als Base64-Dokument importieren (Maske: Excel, PDF)",
             dependencies=SCHREIBEN["STAMMDATEN"])
def importieren_dokument(dateiquelle_id: str, body: DokumentImportIn, request: Request,
                         tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        inhalt = base64.b64decode(body.inhalt, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Die Datei ist kein gueltiges Base64-Dokument.") from exc
    if not 1 <= len(inhalt) <= DOKUMENT_MAX_BYTES:
        raise HTTPException(status_code=422, detail="Die Datei ist leer oder groesser als 10 MB.")
    return _import(db, tenant_id, dateiquelle_id, inhalt, body.datei_name, akteur, body.synthetisch)
