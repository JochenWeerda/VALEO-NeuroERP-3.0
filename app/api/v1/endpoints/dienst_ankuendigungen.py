"""Dienstankuendigungen: geaenderte Lohnparameter sehen und je Mandant zur Kenntnis nehmen (01.01.2027).

Die Ankuendigung entsteht bei der Freigabe eines verbindlichen Lohnparameters (Plattform). Sehen duerfen sie die
Rollen, die Lohn abrechnen oder an den Steuerberater uebergeben (Personal, Finanzbuchhaltung); zur Kenntnis nehmen
die Lohnzustaendigen des Mandanten. Der Nachweis (wer, wann) bleibt unveraenderlich.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.bereich_roles import FINANZ, PERSONAL
from app.auth.deps import require_roles
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import dienst_ankuendigung_versand as versand
from app.services import dienst_ankuendigungen as ankuendigungen

router = APIRouter(prefix="/dienst-ankuendigungen", tags=["personal", "hr", "lohn", "plattform"])

_lesen = require_roles(*PERSONAL, "PERSONAL_LESEN", *FINANZ, "FINANCE_LESEN")
_kenntnis = require_roles(*PERSONAL)


class DienstAnkuendigungOut(BaseModel):
    id: str
    bereich: str
    art: str
    lohn_parameter_id: Optional[str] = None
    titel: str
    text: str
    wert_alt: Optional[float] = None
    wert_neu: Optional[float] = None
    einheit: Optional[str] = None
    gueltig_ab: date
    anwendbar_ab_periode: date = Field(description="Abrechnungsmonat, ab dem die Aenderung angewendet wird")
    rueckwirkend: bool
    rueckrechnung_grundlage: Optional[str] = None
    quelle_fundstelle: str
    veroeffentlicht_von: str
    veroeffentlicht_am: datetime
    zur_kenntnis_von: Optional[str] = None
    zur_kenntnis_am: Optional[datetime] = None
    stand: Literal["offen", "zur_kenntnis_genommen"]


@router.get("", response_model=list[DienstAnkuendigungOut],
            summary="Dienstankuendigungen mit der Kenntnisnahme des Mandanten")
def ankuendigungen_liste(
    nur_offen: bool = Query(False, description="Nur noch nicht zur Kenntnis genommene"),
    limit: int = Query(200, ge=1, le=1000),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    _user: dict = Depends(_lesen),
) -> list[dict]:
    return ankuendigungen.liste(db, tenant_id, nur_offen=nur_offen, limit=limit)


class EmpfaengerIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    funktion: Literal["lohn", "steuerberater"]
    name: Optional[str] = Field(None, max_length=120)


class EmpfaengerOut(BaseModel):
    id: str
    email: str
    name: Optional[str] = None
    funktion: str
    aktiv: bool
    stand: Literal["aktiv", "beendet"]
    angelegt_von: str
    angelegt_am: datetime
    beendet_von: Optional[str] = None
    beendet_am: Optional[datetime] = None


class VersandOut(BaseModel):
    id: str
    versucht_am: datetime
    status: Literal["versendet", "fehlgeschlagen"]
    message_id: Optional[str] = None
    fehler: Optional[str] = None
    email: str
    funktion: str
    titel: str


def _person(user: dict) -> str:
    person = str(user.get("sub") or "").strip()
    if not person:
        raise HTTPException(status_code=403, detail="Gepruefte Anmeldung erforderlich")
    return person


def _empfaenger(zeile: dict) -> dict:
    return {**zeile, "stand": "aktiv" if zeile["aktiv"] else "beendet"}


@router.get("/empfaenger", response_model=list[EmpfaengerOut],
            summary="Empfaenger der Dienstankuendigungen (Lohnzustaendige, Steuerberater) des Mandanten")
def empfaenger_liste(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    _user: dict = Depends(_lesen),
) -> list[dict]:
    return [_empfaenger(z) for z in versand.empfaenger_liste(db, tenant_id)]


@router.post("/empfaenger", response_model=EmpfaengerOut, status_code=201,
             summary="Empfaenger der Dienstankuendigungen eintragen")
def empfaenger_anlegen(
    daten: EmpfaengerIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(_kenntnis),
) -> dict:
    person = _person(user)
    try:
        zeile = versand.empfaenger_anlegen(db, tenant_id, email=daten.email, funktion=daten.funktion,
                                           name=daten.name, angelegt_von=person)
        db.commit()
        return _empfaenger(zeile)
    except versand.EmpfaengerUngueltig as fehler:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(fehler)) from None


@router.post("/empfaenger/{empfaenger_id}/beenden", response_model=EmpfaengerOut,
             summary="Empfaenger beenden (bleibt mit seinen Versandnachweisen erhalten)")
def empfaenger_beenden(
    empfaenger_id: UUID,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(_kenntnis),
) -> dict:
    person = _person(user)
    try:
        zeile = versand.empfaenger_beenden(db, tenant_id, str(empfaenger_id), person)
        db.commit()
        return _empfaenger(zeile)
    except versand.EmpfaengerNichtGefunden:
        db.rollback()
        raise HTTPException(status_code=404, detail="Empfaenger nicht gefunden") from None


@router.get("/versand", response_model=list[VersandOut],
            summary="Versandprotokoll der Dienstankuendigungen des Mandanten")
def versand_protokoll(
    limit: int = Query(200, ge=1, le=1000),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    _user: dict = Depends(_lesen),
) -> list[dict]:
    return versand.protokoll(db, tenant_id, limit=limit)


@router.post("/{ankuendigung_id}/kenntnisnahme", response_model=DienstAnkuendigungOut,
             summary="Dienstankuendigung fuer den Mandanten zur Kenntnis nehmen")
def zur_kenntnis_nehmen(
    ankuendigung_id: UUID,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(_kenntnis),
) -> dict:
    person = _person(user)
    try:
        zeile = ankuendigungen.zur_kenntnis_nehmen(db, tenant_id, str(ankuendigung_id), person)
        db.commit()
        return zeile
    except ankuendigungen.AnkuendigungNichtGefunden:
        db.rollback()
        raise HTTPException(status_code=404, detail="Ankuendigung nicht gefunden") from None
