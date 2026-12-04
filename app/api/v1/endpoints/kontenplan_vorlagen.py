"""Kontenplan-Vorlage je Mandant: Probelauf, Import, Vergleich, Auswahl, Freigabe (Finanz-Wave D4a).

Fachlogik in ``app/finance/kontenplan_vorlage.py``; hier nur Rechte, Upload und Antwortform. Der Probelauf schreibt nichts.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.akteur import akteur_aus_request
from app.core.business_time import business_today
from app.core.database import get_db
from app.core.exceptions import ValidationFailedError
from app.core.tenant import get_tenant_id
from app.finance import kontenplan_vorlage as kv

router = APIRouter(prefix="/kontenplan-vorlagen", tags=["finance", "kontenplan"])

#: Obergrenze einer Kontenplan-Datei (ein Kontenplan hat einige tausend Zeilen).
MAX_BYTES = 5 * 1024 * 1024


class _Auswahl(BaseModel):
    konten: list[str] = Field(..., min_length=1, max_length=20000)
    gueltig_von: date


class _Eigene(BaseModel):
    konto: str = Field(..., min_length=1, max_length=20)
    aktiva_code: Optional[str] = Field(None, max_length=12)
    passiva_code: Optional[str] = Field(None, max_length=12)
    guv_code: Optional[str] = Field(None, max_length=12)
    gueltig_von: date
    quelle: str = Field("kanzlei", pattern="^(kanzlei|manuell)$")


class _Freigabe(BaseModel):
    zuordnungen: list[str] = Field(..., min_length=1, max_length=20000)
    grund: str = Field(..., min_length=5, max_length=500)


async def _lesen(datei: UploadFile, kontolaenge: Optional[int]) -> tuple[bytes, list[kv.Zeile]]:
    inhalt = await datei.read(MAX_BYTES + 1)
    if len(inhalt) > MAX_BYTES:
        raise ValidationFailedError("Die Datei ist zu gross (hoechstens 5 MB).")
    return inhalt, kv.zeilen_lesen(kv.tabellenzeilen(datei.filename or "", inhalt), kontolaenge)


def _json(zeile: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in zeile.items()}


@router.post("/probelauf", response_model=TypedObjectOut, summary="Probelauf: Datei pruefen, nichts schreiben",
             dependencies=[Depends(finance_write)])
async def probelauf(datei: UploadFile = File(...), kontolaenge: Optional[int] = Form(4, ge=1, le=10)) -> dict[str, Any]:
    inhalt, zeilen = await _lesen(datei, kontolaenge)
    return {"pruefsumme": kv.pruefsumme(inhalt), **kv.probelauf(zeilen)}


@router.post("", response_model=TypedObjectOut, summary="Vorlage importieren (gleiche Datei = gleiche Vorlage)",
             dependencies=[Depends(finance_admin)])
async def importieren(request: Request, datei: UploadFile = File(...), name: str = Form(..., min_length=3, max_length=200),
                      kontenrahmen: str = Form("SKR03", max_length=20), quelle_stand: Optional[date] = Form(None),
                      kontolaenge: Optional[int] = Form(4, ge=1, le=10), tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    inhalt, zeilen = await _lesen(datei, kontolaenge)
    ergebnis = kv.importieren(db, tenant_id, zeilen, name=name, kontenrahmen=kontenrahmen,
                              quelle=datei.filename or "upload", summe=kv.pruefsumme(inhalt), quelle_stand=quelle_stand,
                              wer=akteur_aus_request(request))
    db.commit()
    return {**ergebnis, **kv.probelauf(zeilen)}


@router.get("", response_model=TypedObjectOut, summary="Vorlagen des Mandanten", dependencies=[Depends(finance_read)])
def liste(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": [_json(v) for v in kv.vorlagen(db, tenant_id)]}


@router.get("/zuordnungen", response_model=TypedObjectOut, summary="Berichtszuordnungen der Sachkonten",
            dependencies=[Depends(finance_read)])
def berichtszuordnungen(freigabe: Optional[str] = Query(None, pattern="^(entwurf|freigegeben|gesperrt)$"),
                        tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": [_json(z) for z in kv.zuordnungen(db, tenant_id, freigabe)]}


@router.post("/zuordnungen", response_model=TypedObjectOut, summary="Eigene Zuordnung (Kanzlei/manuell) als Entwurf",
             dependencies=[Depends(finance_write)])
def eigene_zuordnung(daten: _Eigene, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> dict[str, Any]:
    kennung = kv.zuordnung_erfassen(db, tenant_id, daten.konto, aktiva_code=daten.aktiva_code,
                                    passiva_code=daten.passiva_code, guv_code=daten.guv_code,
                                    gueltig_von=daten.gueltig_von, quelle=daten.quelle)
    db.commit()
    return {"id": kennung}


@router.post("/zuordnungen/freigeben", response_model=TypedObjectOut,
             summary="Berichtszuordnungen fachlich freigeben (mit Begruendung)", dependencies=[Depends(finance_admin)])
def freigabe(daten: _Freigabe, request: Request, tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> dict[str, Any]:
    anzahl = kv.freigeben(db, tenant_id, daten.zuordnungen, akteur_aus_request(request) or "unbekannt", daten.grund)
    db.commit()
    return {"freigegeben": anzahl}


@router.get("/{vorlage_id}/vergleich", response_model=TypedObjectOut,
            summary="Je Konto: Vorschlag neben bestehender Zuordnung", dependencies=[Depends(finance_read)])
def vergleich(vorlage_id: str, am: Optional[date] = Query(None), tenant_id: str = Depends(get_tenant_id),
              db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": kv.vergleich(db, tenant_id, vorlage_id, am or business_today())}


@router.post("/{vorlage_id}/uebernehmen", response_model=TypedObjectOut,
             summary="Gewaehlte Konten als Entwurf uebernehmen", dependencies=[Depends(finance_write)])
def uebernehmen(vorlage_id: str, daten: _Auswahl, tenant_id: str = Depends(get_tenant_id),
                db: Session = Depends(get_db)) -> dict[str, Any]:
    ergebnis = kv.uebernehmen(db, tenant_id, vorlage_id, daten.konten, daten.gueltig_von)
    db.commit()
    return ergebnis
