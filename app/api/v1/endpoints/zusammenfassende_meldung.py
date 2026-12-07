"""Fachliche Bestätigung und Vorschau zur Zusammenfassenden Meldung."""
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_admin, finance_read
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance.steuerfindung import zusammenfassende_meldung as zm

router = APIRouter(prefix="/finance/zusammenfassende-meldung", tags=["finance", "tax"])


class ZmBestaetigt(BaseModel):
    position_id: str
    meldemonat: str


class ZmVorschau(BaseModel):
    zeitraum: str
    zeilen: list[zm.ZmZeile]


@router.post("/belegnachweise", status_code=201, response_model=ZmBestaetigt,
             dependencies=[Depends(finance_admin)], summary="Gebuchte Position für die ZM bestätigen")
def bestaetigen(daten: zm.ZmBestaetigung, request: Request,
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ZmBestaetigt:
    monat = zm.bestaetigen(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ZmBestaetigt(position_id=daten.position_id, meldemonat=monat)


@router.get("/vorschau", response_model=ZmVorschau, dependencies=[Depends(finance_read)],
            summary="Bestätigte ZM-Beträge je USt-IdNr. und Meldeart")
def vorschau(zeitraum: str = Query(...), tenant_id: str = Depends(get_tenant_id),
             db: Session = Depends(get_db)) -> ZmVorschau:
    return ZmVorschau(zeitraum=zeitraum, zeilen=zm.vorschau(db, tenant_id, zeitraum))

class ZmBelegberichtigt(zm.ZmBerichtigt):
    position_id: str


@router.post("/belegnachweise/{position_id}/berichtigungen", status_code=201, response_model=ZmBelegberichtigt,
             dependencies=[Depends(finance_admin)], summary="Berichtigung einer bestätigten ZM-Position speichern")
def beleg_berichtigen(position_id: str, daten: zm.ZmBelegberichtigung, request: Request,
                       tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> ZmBelegberichtigt:
    ergebnis = zm.beleg_berichtigen(db, tenant_id, position_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ZmBelegberichtigt(position_id=position_id, **ergebnis.model_dump())


@router.post("/entgeltaenderungen", status_code=201, response_model=zm.ZmEntgeltaenderung,
             dependencies=[Depends(finance_admin)],
             summary="Nachträgliche Entgeltänderung (Gutschrift) im Zeitraum der Änderung erfassen")
def entgeltaenderung_erfassen(daten: zm.ZmEntgeltaenderungIn, request: Request,
                              tenant_id: str = Depends(get_tenant_id),
                              db: Session = Depends(get_db)) -> zm.ZmEntgeltaenderung:
    ergebnis = zm.entgeltaenderung_erfassen(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ergebnis


@router.post("/meldestaende", status_code=201, response_model=zm.ZmMeldestand,
             dependencies=[Depends(finance_admin)], summary="Geprüften ZM-Meldestand festhalten")
def meldestand_festhalten(daten: zm.ZmMeldestandIn, request: Request,
                         tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> zm.ZmMeldestand:
    ergebnis = zm.meldestand_festhalten(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ergebnis


@router.get("/meldestaende/{meldestand_id}", response_model=zm.ZmMeldestand, dependencies=[Depends(finance_read)],
            summary="Gespeicherten ZM-Meldestand lesen")
def meldestand_lesen(meldestand_id: str, tenant_id: str = Depends(get_tenant_id),
                     db: Session = Depends(get_db)) -> zm.ZmMeldestand:
    return zm.meldestand_lesen(db, tenant_id, meldestand_id)


@router.get("/meldestaende/{meldestand_id}/export", response_model=zm.ZmExport, dependencies=[Depends(finance_read)],
            summary="Übermittlungszeilen eines Meldestands (Erstmeldung/Berichtigung, Nullbeträge nach Meldungsart)")
def meldestand_export(meldestand_id: str, tenant_id: str = Depends(get_tenant_id),
                      db: Session = Depends(get_db)) -> zm.ZmExport:
    return zm.exportzeilen(db, tenant_id, meldestand_id)


class ZmKalenderFreigegeben(BaseModel):
    kalender_id: str


@router.post("/fristenkalender", status_code=201, response_model=ZmKalenderFreigegeben,
             dependencies=[Depends(finance_admin)],
             summary="Regionale Feiertagsregel für die Berichtigungsfrist fachlich freigeben (historisiert)")
def kalender_freigeben(daten: zm.ZmKalenderfreigabeIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                       db: Session = Depends(get_db)) -> ZmKalenderFreigegeben:
    kalender_id = zm.kalender_freigeben(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return ZmKalenderFreigegeben(kalender_id=kalender_id)
