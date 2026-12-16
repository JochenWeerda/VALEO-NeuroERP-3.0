"""Externe Katalogquellen: Register, Freischaltung, Importlauf, Katalogeintraege.

ADR artikelvarianten-katalogquellen-20261215, Schritt K1. Fachlogik in ``app/services/katalog``. Freischalten und
Sperren sind eine Rechtsentscheidung und bleiben der Plattformverwaltung vorbehalten; importieren darf die
Stammdatenpflege. Katalogeintraege sind Referenzdaten und werden nie automatisch Handelsartikel.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services.katalog import import_lauf, rechte, register

router = APIRouter(prefix="/stammdaten/katalog", tags=["Stammdaten - Katalogquellen"])

Recht = Literal["ja", "nein", "ungeklaert"]
Rechtestatus = Literal["open_data", "permission_required", "permission_requested", "permission_granted",
                       "contract_required", "restricted", "revoked"]


class KatalogQuelleOut(BaseModel):
    id: str = Field(..., description="Gleich dem Schluessel; Zeilenkennung der Listenmaske")
    schluessel: str
    bezeichnung: str
    anbieter: str
    zugriffsart: str
    fundstelle: str
    lizenz: str
    lizenz_fundstelle: Optional[str] = None
    kommerziell: Recht
    speicherung: Recht
    weitergabe: Recht
    rechtestatus: Rechtestatus
    abruf_automatisiert: Recht
    verarbeitung: Recht
    veraenderung: Recht
    datenlizenz_kennung: Optional[str] = None
    quellenangabe: Optional[str] = None
    mandantenquelle: bool
    rechtsklaerung: Optional[str] = None
    geprueft_am: date
    freischaltbar: bool
    freigeschaltet: bool
    freigegeben_von: Optional[str] = None
    freigegeben_am: Optional[datetime] = None
    nutzungsrecht_bestaetigt: Optional[bool] = None


class FreischaltungIn(BaseModel):
    nutzungsrecht_bestaetigt: bool = False
    bemerkung: Optional[str] = Field(None, max_length=500)


class ImportlaufOut(BaseModel):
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
    anzahl_fehlerhaft: int = 0
    fehler: Optional[str] = None
    dateiquelle_id: Optional[str] = None
    datei_name: Optional[str] = None
    datei_pruefsumme: Optional[str] = None
    gestartet_von: str
    gestartet_am: datetime
    beendet_am: Optional[datetime] = None


class HerkunftOut(BaseModel):
    quelle: str
    quellenangabe: str
    datenstand: Optional[str] = None
    abgerufen_am: Optional[date] = None
    lizenz: str
    lizenz_fundstelle: Optional[str] = None
    veraenderungshinweis: str


class RechteIn(BaseModel):
    rechtestatus: Rechtestatus
    kommerziell: Optional[Recht] = None
    abruf_automatisiert: Optional[Recht] = None
    speicherung: Optional[Recht] = None
    verarbeitung: Optional[Recht] = None
    veraenderung: Optional[Recht] = None
    weitergabe: Optional[Recht] = None
    datenlizenz_kennung: Optional[str] = Field(None, max_length=60)
    begruendung: str = Field(..., min_length=5, max_length=2000, description="Nachweis oder Fundstelle")


class RechteanfrageIn(BaseModel):
    quelle: str = Field(..., max_length=40)
    adressat: str = Field(..., min_length=2, max_length=200, description="Organisation, nie eine Person")
    kanal: Literal["email", "brief", "formular", "telefon"]
    gegenstand: str = Field(..., min_length=5, max_length=4000)
    wiedervorlage_am: Optional[date] = None


class VersendetIn(BaseModel):
    versendet_am: Optional[date] = None
    wiedervorlage_am: Optional[date] = None


class AntwortIn(BaseModel):
    erteilt: bool
    antwort: str = Field(..., min_length=2, max_length=4000)
    antwort_am: Optional[date] = None
    nachweis_dokument_id: Optional[str] = Field(None, max_length=36, description="Dokument im DMS (ops_dokumente)")
    kommerziell: Optional[Recht] = None
    abruf_automatisiert: Optional[Recht] = None
    speicherung: Optional[Recht] = None
    verarbeitung: Optional[Recht] = None
    veraenderung: Optional[Recht] = None
    weitergabe: Optional[Recht] = None


class RechteanfrageOut(BaseModel):
    id: str
    quelle: str
    quelle_bezeichnung: str
    anbieter: str
    rechtestatus: Rechtestatus
    adressat: str
    kanal: str
    gegenstand: str
    status: str
    versendet_am: Optional[date] = None
    wiedervorlage_am: Optional[date] = None
    faellig: bool
    antwort_am: Optional[date] = None
    antwort: Optional[str] = None
    nachweis_mandant: Optional[str] = None
    nachweis_dokument_id: Optional[str] = None
    angelegt_von: str
    angelegt_am: datetime
    geaendert_von: Optional[str] = None
    geaendert_am: Optional[datetime] = None


class KatalogEintragOut(BaseModel):
    id: str
    quelle: str
    eintragstyp: str
    externe_id: str
    bezeichnung: str
    gueltig_bis: Optional[date] = None
    status: str
    synthetisch: bool
    aktualisiert_am: datetime
    quellenangabe: str
    herkunft: HerkunftOut


class KatalogEintraegeOut(BaseModel):
    items: list[KatalogEintragOut]
    total: int


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


@router.get("/quellen", response_model=list[KatalogQuelleOut], summary="Katalogquellen mit Rechtelage")
def quellen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return register.quellen(db, tenant_id)


@router.post("/quellen/{schluessel}/freischaltung", response_model=KatalogQuelleOut,
             summary="Katalogquelle fuer den Mandanten freischalten", dependencies=SCHREIBEN["PLATTFORM"])
def freischalten(schluessel: str, body: FreischaltungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                 db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = register.freischalten(db, tenant_id, schluessel, akteur, body.nutzungsrecht_bestaetigt, body.bemerkung)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.delete("/quellen/{schluessel}/freischaltung", response_model=KatalogQuelleOut,
               summary="Freischaltung einer Katalogquelle aufheben", dependencies=SCHREIBEN["PLATTFORM"])
def sperren(schluessel: str, request: Request, tenant_id: str = Depends(get_tenant_id),
            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = register.sperren(db, tenant_id, schluessel, akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/quellen/{schluessel}/import", response_model=ImportlaufOut, status_code=201,
             summary="Katalogquelle importieren (protokollierter Lauf)", dependencies=SCHREIBEN["STAMMDATEN"])
def importieren(schluessel: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        lauf = import_lauf.ausfuehren(db, tenant_id, schluessel, akteur)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()  # auch ein Fehlerlauf bleibt protokolliert
    if lauf["status"] == "fehler":
        raise HTTPException(status_code=502, detail=f"Quelle {schluessel} nicht abrufbar: {lauf['fehler']}")
    return lauf


@router.get("/importlaeufe", response_model=list[ImportlaufOut], summary="Importlaeufe")
def laeufe(quelle: Optional[str] = Query(None), limit: int = Query(50, ge=1, le=200),
           tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return import_lauf.laeufe(db, tenant_id, quelle, limit)


@router.get("/eintraege", response_model=KatalogEintraegeOut, summary="Katalogeintraege (Referenzdaten)")
def eintraege(quelle: Optional[str] = Query(None), q: Optional[str] = Query(None, max_length=120),
              status: Optional[Literal["aktiv", "abgelaufen", "widerrufen", "entfallen"]] = Query(None),
              limit: int = Query(50, ge=1, le=200), page: int = Query(1, ge=1),
              tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    return import_lauf.eintraege(db, tenant_id, quelle, q, status, limit, (page - 1) * limit)


def _rechte(body: BaseModel) -> dict[str, Optional[str]]:
    return {r: getattr(body, r) for r in rechte.RECHTE if getattr(body, r) is not None}


@router.put("/quellen/{schluessel}/rechte", response_model=KatalogQuelleOut,
            summary="Rechtestatus und Einzelrechte einer Quelle setzen (mit Begruendung)",
            dependencies=SCHREIBEN["PLATTFORM"])
def rechte_setzen(schluessel: str, body: RechteIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        rechte.rechte_setzen(db, schluessel, body.rechtestatus, _rechte(body), body.begruendung, akteur,
                             body.datenlizenz_kennung)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return next(z for z in register.quellen(db, tenant_id) if z["schluessel"] == schluessel)


@router.get("/rechteanfragen", response_model=list[RechteanfrageOut],
            summary="Rechteanfragen an Rechteinhaber (offen: vorbereitet oder versendet)")
def rechteanfragen(offen: bool = Query(False), quelle: Optional[str] = Query(None, max_length=40),
                   tenant_id: str = Depends(get_tenant_id),
                   db: Session = Depends(get_db)) -> list[dict]:
    return rechte.anfragen(db, offen, quelle)


@router.post("/rechteanfragen", response_model=RechteanfrageOut, status_code=201,
             summary="Rechteanfrage vorbereiten", dependencies=SCHREIBEN["PLATTFORM"])
def rechteanfrage_anlegen(body: RechteanfrageIn, request: Request, db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = rechte.anfrage_anlegen(db, body.quelle, body.adressat, body.kanal, body.gegenstand, akteur,
                                       body.wiedervorlage_am)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/rechteanfragen/{anfrage_id}/actions/versendet", response_model=RechteanfrageOut,
             summary="Rechteanfrage als versendet festhalten", dependencies=SCHREIBEN["PLATTFORM"])
def rechteanfrage_versendet(anfrage_id: str, body: VersendetIn, request: Request,
                            db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = rechte.anfrage_versendet(db, anfrage_id, akteur, body.versendet_am, body.wiedervorlage_am)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/rechteanfragen/{anfrage_id}/actions/beantworten", response_model=RechteanfrageOut,
             summary="Antwort des Rechteinhabers festhalten (Erteilung nur mit Nachweis im DMS)",
             dependencies=SCHREIBEN["PLATTFORM"])
def rechteanfrage_beantworten(anfrage_id: str, body: AntwortIn, request: Request,
                              tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = rechte.anfrage_beantworten(db, tenant_id, anfrage_id, akteur, erteilt=body.erteilt,
                                           antwort=body.antwort, antwort_am=body.antwort_am,
                                           nachweis_dokument_id=body.nachweis_dokument_id, rechte=_rechte(body))
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile
