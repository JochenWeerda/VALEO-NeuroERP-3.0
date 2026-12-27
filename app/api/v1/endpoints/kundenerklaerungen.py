"""Kundenerklaerungen (Auftrag 27.12.2026): Erklaerungsarten pflegen, Eingang in der Kundenakte erfassen, im Portal
abgeben. Fachlogik in ``app/services/kundenerklaerungen.py``.

Zeilen der Kundenakte tragen die Kennung ``<kunde>~<schluessel>`` (eine Zeile je Erklaerungsart), damit die
Zeilenaktion "Eingang erfassen" Kunde und Art aus einer Kennung kennt. Im Portal kennt der Weg den Kunden aus der
Anmeldung; die Zeile traegt nur den Schluessel.
"""
from __future__ import annotations

import base64
from datetime import date, datetime
from typing import Literal, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import SCHREIBEN
from app.auth.portal_kunde import ERKLAEREN, UNTERLAGEN, PortalKunde, portal_recht
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.exceptions import EntityNotFoundError, ValidationFailedError
from app.core.tenant import get_tenant_id
from app.services import kundenerklaerungen as erkl
from app.services.kunden_unterlagen import MAX_BYTES

router = APIRouter(tags=["crm", "portal", "erklaerungen"])

_BASE64_MAX = (MAX_BYTES + 2) // 3 * 4
Vordruck = Literal["biomasse", "umsatzsteuer", "sortenschutz", "qualitaet", "allgemein"]
Wert = Union[bool, str]


# ── Modelle ──────────────────────────────────────────────────────────────────


class ErklaerungsFeldOut(BaseModel):
    key: str
    label: str
    typ: str
    pflicht: bool = False
    muss_ja: bool = False
    optionen: Optional[dict[str, str]] = None


class ErklaerungsartIn(BaseModel):
    vordruck: Vordruck
    wortlaut: str = Field(..., min_length=20, max_length=20000,
                          description="Text der Erklaerung aus dem eigenen Schreiben des Mandanten")
    bezeichnung: Optional[str] = Field(None, max_length=200)
    schluessel: Optional[str] = Field(None, max_length=60, description="Standard: der Vordruck; gleicher Schluessel = neue Fassung")
    gueltigkeit: Optional[Literal["bis_widerruf", "erntejahr"]] = None
    wirkung: Optional[Literal["hinweis", "sperre"]] = None
    erneut_einholen: bool = Field(False, description="Erklaerungen frueherer Fassungen gelten nicht mehr")
    original: Optional[str] = Field(None, max_length=_BASE64_MAX,
                                    description="Eigenes Schreiben des Mandanten (PDF als Base64); wird dem "
                                                "vorbefuellten Vordruck angehaengt. Gehoert zur Fassung.")


class ErklaerungsartOut(BaseModel):
    id: str
    schluessel: str
    fassung: int
    bezeichnung: str
    vordruck: str
    vordruck_anzeige: str
    wortlaut: str
    wortlaut_sha256: str
    gueltigkeit: str
    gueltigkeit_anzeige: str
    wirkung: str
    wirkung_anzeige: str
    erneut_einholen: bool
    felder: list[ErklaerungsFeldOut]
    stand: str
    stand_anzeige: str
    angelegt_von: str
    angelegt_am: datetime
    abgeloest_am: Optional[datetime] = None
    abgeloest_von: Optional[str] = None
    hat_original: bool = False
    original_dateiname: Optional[str] = None


class ErklaerungStandOut(BaseModel):
    id: str
    schluessel: str
    bezeichnung: str
    vordruck: str
    fassung: int
    wortlaut: str
    felder: list[ErklaerungsFeldOut]
    gueltigkeit_anzeige: str
    wirkung: str
    wirkung_anzeige: str
    erntejahr: Optional[int] = None
    vorliegend: bool
    stand_anzeige: str
    erklaerung_id: Optional[str] = None
    erklaert_am: Optional[date] = None
    eingang_anzeige: Optional[str] = None
    unterzeichner: Optional[str] = None
    angaben: dict[str, Wert] = Field(default_factory=dict)


class KundenerklaerungOut(BaseModel):
    id: str
    customer_id: str
    schluessel: str
    bezeichnung: str
    fassung: int
    erntejahr: Optional[int] = None
    angaben: dict[str, Wert] = Field(default_factory=dict)
    eingang: str
    eingang_anzeige: str
    unterzeichner: str
    erklaert_am: date
    erfasst_von: str
    erfasst_am: datetime
    hat_scan: bool
    scan_dateiname: Optional[str] = None
    stand: str
    stand_anzeige: str
    widerrufen_am: Optional[datetime] = None
    widerrufen_von: Optional[str] = None
    widerrufen_grund: Optional[str] = None


class OffeneErklaerungOut(BaseModel):
    id: str
    kundennummer: str
    kunde: str
    annahmen: int
    erntejahr: int
    sperrend: str
    hinweise: str
    gesperrt: str


class _Angaben(BaseModel):
    """Felder aller Vordrucke; der Dienst nimmt nur die des Vordrucks der Art an."""
    kulturen: Optional[str] = Field(None, max_length=300)
    nuts2: Optional[str] = Field(None, max_length=10)
    nachhaltigkeitskriterien: Optional[bool] = None
    gute_praxis: Optional[bool] = None
    thg_standardwert: Optional[bool] = None
    besteuerung: Optional[Literal["regel", "durchschnitt"]] = None
    steuernummer: Optional[str] = Field(None, max_length=30)
    ust_idnr: Optional[str] = Field(None, max_length=20)

    def angaben(self) -> dict[str, Wert]:
        return {k: v for k, v in self.model_dump(include=set(_Angaben.model_fields)).items() if v is not None}


class EingangIn(_Angaben):
    eingang: Literal["scan", "papier"]
    unterzeichner: str = Field(..., min_length=1, max_length=200)
    erklaert_am: Optional[date] = Field(None, description="Datum auf dem Vordruck; Standard heute")
    erntejahr: Optional[int] = Field(None, ge=2000, le=2100)
    scan: Optional[str] = Field(None, max_length=_BASE64_MAX, description="Unterschriebener Vordruck, PDF als Base64")
    scan_dateiname: Optional[str] = Field(None, max_length=255)


class AbgabeIn(_Angaben):
    unterzeichner: str = Field(..., min_length=1, max_length=200, description="Name der erklaerenden Person")
    bestaetigt: bool = Field(..., description="Wortlaut gelesen und als eigene Erklaerung abgegeben")
    erntejahr: Optional[int] = Field(None, ge=2000, le=2100)


class WiderrufIn(BaseModel):
    grund: str = Field(..., min_length=1, max_length=300)


class ErklaerungPdfOut(BaseModel):
    pdf: str = Field(..., description="PDF, Base64-kodiert")
    dateiname: str


class ErklaerungErledigtOut(BaseModel):
    id: str
    ok: bool = True


def _fehler(exc: Exception) -> HTTPException:
    if isinstance(exc, EntityNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


def _kennung(kennung: str) -> tuple[str, str]:
    kunde, _, schluessel = (kennung or "").rpartition("~")
    if not kunde or not schluessel:
        raise HTTPException(status_code=404, detail="Kennung muss <kunde>~<schluessel> sein")
    return kunde, schluessel


def _mit_kennung(customer_id: str, zeilen: list[dict]) -> list[dict]:
    return [{**z, "id": f"{customer_id}~{z['schluessel']}"} for z in zeilen]


# ── Erklaerungsarten (Innendienst) ───────────────────────────────────────────


@router.get("/kundenerklaerungen/arten", response_model=list[ErklaerungsartOut],
            summary="Erklaerungsarten des Mandanten", dependencies=SCHREIBEN["BERECHNEN"])
def arten(alle_fassungen: bool = Query(False), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> list[dict]:
    return erkl.arten(db, tenant_id, alle_fassungen=alle_fassungen)


@router.post("/kundenerklaerungen/arten", response_model=ErklaerungsartOut, status_code=201,
             summary="Erklaerungsart anlegen oder neue Fassung (gleicher Schluessel)", dependencies=SCHREIBEN["QUALITAET"])
def art_anlegen(body: ErklaerungsartIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = erkl.art_anlegen(db, tenant_id, akteur, **body.model_dump())
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.get("/kundenerklaerungen/arten/{art_id}/original", response_model=ErklaerungPdfOut,
            summary="Originalschreiben einer Fassung (PDF)", dependencies=SCHREIBEN["QUALITAET"],
            responses={404: {"description": "Kein Originalschreiben"}})
def art_original(art_id: str, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ErklaerungPdfOut:
    try:
        daten, name = erkl.original_inhalt(db, tenant_id, art_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return ErklaerungPdfOut(dateiname=name, pdf=base64.b64encode(daten).decode("ascii"))


@router.post("/kundenerklaerungen/arten/{art_id}/actions/beenden", response_model=ErklaerungErledigtOut,
             summary="Erklaerungsart nicht mehr einholen", dependencies=SCHREIBEN["QUALITAET"])
def art_beenden(art_id: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> ErklaerungErledigtOut:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        erkl.art_beenden(db, tenant_id, art_id, akteur)
    except EntityNotFoundError as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return ErklaerungErledigtOut(id=art_id)


@router.get("/kundenerklaerungen/offen", response_model=list[OffeneErklaerungOut],
            summary="Kunden mit Ernteannahmen, denen eine Erklaerung fehlt", dependencies=SCHREIBEN["BERECHNEN"])
def offen(erntejahr: Optional[int] = Query(None, ge=2000, le=2100), tenant_id: str = Depends(get_tenant_id),
          db: Session = Depends(get_db)) -> list[dict]:
    return erkl.offene(db, tenant_id, erntejahr)


# ── Kundenakte (Innendienst) ─────────────────────────────────────────────────


@router.get("/crm/customers/{customer_id}/erklaerungen", response_model=list[ErklaerungStandOut],
            summary="Stand der Erklaerungen eines Kunden je Erklaerungsart", dependencies=SCHREIBEN["BERECHNEN"])
def kunde_stand(customer_id: str, erntejahr: Optional[int] = Query(None, ge=2000, le=2100),
                tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[dict]:
    return _mit_kennung(customer_id, erkl.stand(db, tenant_id, customer_id, erntejahr))


@router.get("/crm/customers/{customer_id}/erklaerungen/verlauf", response_model=list[KundenerklaerungOut],
            summary="Alle Erklaerungen eines Kunden, auch widerrufene", dependencies=SCHREIBEN["BERECHNEN"])
def kunde_verlauf(customer_id: str, tenant_id: str = Depends(get_tenant_id),
                  db: Session = Depends(get_db)) -> list[dict]:
    return erkl.verlauf(db, tenant_id, customer_id)


@router.post("/crm/kundenerklaerungen/{kennung}/actions/eingang-erfassen", response_model=KundenerklaerungOut,
             status_code=201, summary="Eingang einer unterschriebenen Erklaerung erfassen (Scan oder Papier)",
             dependencies=SCHREIBEN["CRM"])
def eingang_erfassen(kennung: str, body: EingangIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> dict:
    kunde, schluessel = _kennung(kennung)
    akteur = gepruefter_akteur_aus_request(request)
    try:
        zeile = erkl.abgeben(db, tenant_id, kunde, akteur, schluessel=schluessel, eingang=body.eingang,
                             unterzeichner=body.unterzeichner, angaben=body.angaben(), erntejahr=body.erntejahr,
                             erklaert_am=body.erklaert_am, scan_base64=body.scan, scan_dateiname=body.scan_dateiname)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.get("/crm/kundenerklaerungen/{kennung}/vordruck", response_model=ErklaerungPdfOut,
            summary="Vorbefuellter Vordruck zum Unterschreiben", dependencies=SCHREIBEN["BERECHNEN"])
def vordruck_intern(kennung: str, erntejahr: Optional[int] = Query(None, ge=2000, le=2100),
                    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ErklaerungPdfOut:
    kunde, schluessel = _kennung(kennung)
    try:
        daten, name = erkl.vordruck_pdf(db, tenant_id, kunde, schluessel, erntejahr)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return ErklaerungPdfOut(pdf=base64.b64encode(daten).decode("ascii"), dateiname=name)


@router.post("/crm/kundenerklaerungen/{erklaerung_id}/actions/widerrufen", response_model=ErklaerungErledigtOut,
             summary="Erklaerung widerrufen (bleibt als Nachweis)", dependencies=SCHREIBEN["CRM"])
def widerrufen_intern(erklaerung_id: str, body: WiderrufIn, request: Request,
                      tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ErklaerungErledigtOut:
    akteur = gepruefter_akteur_aus_request(request)
    try:
        erkl.widerrufen(db, tenant_id, erklaerung_id, akteur, body.grund)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return ErklaerungErledigtOut(id=erklaerung_id)


@router.get("/crm/kundenerklaerungen/{erklaerung_id}/scan", response_model=ErklaerungPdfOut,
            summary="Scan einer Erklaerung ansehen", dependencies=SCHREIBEN["BERECHNEN"])
def scan(erklaerung_id: str, tenant_id: str = Depends(get_tenant_id),
         db: Session = Depends(get_db)) -> ErklaerungPdfOut:
    try:
        daten, name = erkl.scan_inhalt(db, tenant_id, erklaerung_id)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return ErklaerungPdfOut(pdf=base64.b64encode(daten).decode("ascii"), dateiname=name)


# ── Kundenportal ─────────────────────────────────────────────────────────────


@router.get("/portal/erklaerungen", response_model=list[ErklaerungStandOut],
            summary="Erklaerungen des Kundenkontos: was vorliegt, was fehlt")
def portal_stand(erntejahr: Optional[int] = Query(None, ge=2000, le=2100),
                 kunde: PortalKunde = Depends(portal_recht(UNTERLAGEN)), db: Session = Depends(get_db)) -> list[dict]:
    return erkl.stand(db, kunde.tenant_id, kunde.customer_id, erntejahr)


@router.get("/portal/erklaerungen/{schluessel}/vordruck", response_model=ErklaerungPdfOut,
            summary="Vordruck der Erklaerung herunterladen (vorbefuellt)")
def portal_vordruck(schluessel: str, erntejahr: Optional[int] = Query(None, ge=2000, le=2100),
                    kunde: PortalKunde = Depends(portal_recht(UNTERLAGEN)),
                    db: Session = Depends(get_db)) -> ErklaerungPdfOut:
    try:
        daten, name = erkl.vordruck_pdf(db, kunde.tenant_id, kunde.customer_id, schluessel, erntejahr)
    except EntityNotFoundError as exc:
        raise _fehler(exc) from exc
    return ErklaerungPdfOut(pdf=base64.b64encode(daten).decode("ascii"), dateiname=name)


@router.post("/portal/erklaerungen/{schluessel}/abgeben", response_model=KundenerklaerungOut, status_code=201,
             summary="Erklaerung elektronisch abgeben")
def portal_abgeben(schluessel: str, body: AbgabeIn, kunde: PortalKunde = Depends(portal_recht(ERKLAEREN)),
                   db: Session = Depends(get_db)) -> dict:
    try:
        zeile = erkl.abgeben(db, kunde.tenant_id, kunde.customer_id, kunde.subject, schluessel=schluessel,
                             eingang="portal", unterzeichner=body.unterzeichner, angaben=body.angaben(),
                             erntejahr=body.erntejahr, bestaetigt=body.bestaetigt)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return zeile


@router.post("/portal/erklaerungen/{schluessel}/widerrufen", response_model=ErklaerungErledigtOut,
             summary="Geltende Erklaerung dieser Art widerrufen")
def portal_widerrufen(schluessel: str, body: WiderrufIn, erntejahr: Optional[int] = Query(None, ge=2000, le=2100),
                      kunde: PortalKunde = Depends(portal_recht(ERKLAEREN)),
                      db: Session = Depends(get_db)) -> ErklaerungErledigtOut:
    try:
        zeile = next((z for z in erkl.stand(db, kunde.tenant_id, kunde.customer_id, erntejahr)
                      if z["schluessel"] == schluessel and z["erklaerung_id"]), None)
        if zeile is None:
            raise EntityNotFoundError("Geltende Erklaerung", schluessel)
        erkl.widerrufen(db, kunde.tenant_id, zeile["erklaerung_id"], kunde.subject, body.grund,
                        customer_id=kunde.customer_id)
    except (EntityNotFoundError, ValidationFailedError) as exc:
        db.rollback()
        raise _fehler(exc) from exc
    db.commit()
    return ErklaerungErledigtOut(id=zeile["erklaerung_id"])
