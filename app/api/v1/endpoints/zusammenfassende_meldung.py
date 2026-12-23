"""Fachliche Bestätigung und Vorschau zur Zusammenfassenden Meldung."""
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from sqlalchemy import text

from app.auth.finance_roles import finance_admin, finance_read, finance_write
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance.steuerfindung import meldemonat_festlegung as festlegung
from app.finance.steuerfindung import zusammenfassende_meldung as zm

router = APIRouter(prefix="/finance/zusammenfassende-meldung", tags=["finance", "tax"])


def _vorlegen(db: Session, tenant_id: str, position_id: str, monate: list[str], akteur: str) -> list[str]:
    """Nach jeder Aenderung eines Nachweises: Berichtigungsbedarf uebermittelter Voranmeldungen in den Pruefkorb -
    fuer den Meldemonat und die Liefermonate der Belegkette (Abnahme 23.12.2026, Grenze 1 und 2)."""
    from app.api.v1.endpoints.vat_return_export import berichtigungsbedarf_vorlegen

    kopf = db.execute(text("SELECT header_id::text FROM domain_docflow.document_items WHERE tenant_id = :t AND id = :p"),
                      {"t": tenant_id, "p": position_id}).scalar()
    alle = set(monate) | (set(festlegung.ausfuehrungsmonate(db, tenant_id, kopf)) if kopf else set())
    return berichtigungsbedarf_vorlegen(db, tenant_id, sorted(alle), akteur)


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
    akteur = gepruefter_akteur_aus_request(request)
    monat = zm.bestaetigen(db, tenant_id, daten, akteur)
    _vorlegen(db, tenant_id, daten.position_id, [monat], akteur)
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
    akteur = gepruefter_akteur_aus_request(request)
    ergebnis = zm.beleg_berichtigen(db, tenant_id, position_id, daten, akteur)
    _vorlegen(db, tenant_id, position_id, [daten.meldemonat], akteur)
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


class FestlegungFreigegeben(festlegung.Festlegung):
    #: Berichtigungsbedarf uebermittelter Voranmeldungen, der in den Pruefkorb gelegt wurde.
    berichtigungsbedarf: list[str] = []


@router.post("/meldemonat-festlegungen", status_code=201, response_model=festlegung.Festlegung,
             dependencies=[Depends(finance_write)],
             summary="Abweichenden Kz-42-Meldemonat begründet festlegen (Antrag)")
def festlegung_beantragen(daten: festlegung.FestlegungIn, request: Request, tenant_id: str = Depends(get_tenant_id),
                          db: Session = Depends(get_db)) -> festlegung.Festlegung:
    neu = festlegung.beantragen(db, tenant_id, daten, gepruefter_akteur_aus_request(request))
    db.commit()
    return neu


@router.post("/meldemonat-festlegungen/{festlegung_id}/freigeben", response_model=FestlegungFreigegeben,
             dependencies=[Depends(finance_admin)],
             summary="Meldemonat-Festlegung freigeben (Vier-Augen)")
def festlegung_freigeben(festlegung_id: str, request: Request, tenant_id: str = Depends(get_tenant_id),
                         db: Session = Depends(get_db)) -> FestlegungFreigegeben:
    akteur = gepruefter_akteur_aus_request(request)
    frei = festlegung.freigeben(db, tenant_id, festlegung_id, akteur)
    bedarf = _vorlegen(db, tenant_id, frei.position_id, frei.betroffene_monate, akteur)
    db.commit()
    return FestlegungFreigegeben(**frei.model_dump(), berichtigungsbedarf=bedarf)


@router.get("/meldemonat-festlegungen", response_model=list[festlegung.Festlegung],
            dependencies=[Depends(finance_read)], summary="Meldemonat-Festlegungen mit Antrag und Freigabe")
def festlegungen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> list[festlegung.Festlegung]:
    return festlegung.liste(db, tenant_id)
