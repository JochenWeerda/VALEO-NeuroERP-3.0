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


@router.post("/{ankuendigung_id}/kenntnisnahme", response_model=DienstAnkuendigungOut,
             summary="Dienstankuendigung fuer den Mandanten zur Kenntnis nehmen")
def zur_kenntnis_nehmen(
    ankuendigung_id: UUID,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
    user: dict = Depends(_kenntnis),
) -> dict:
    person = str(user.get("sub") or "").strip()
    if not person:
        raise HTTPException(status_code=403, detail="Gepruefte Anmeldung erforderlich")
    try:
        zeile = ankuendigungen.zur_kenntnis_nehmen(db, tenant_id, str(ankuendigung_id), person)
        db.commit()
        return zeile
    except ankuendigungen.AnkuendigungNichtGefunden:
        db.rollback()
        raise HTTPException(status_code=404, detail="Ankuendigung nicht gefunden") from None
