"""Genossenschaft - Mitglieder-Nebenbuch: Geschaeftsguthaben je Mitglied und Abstimmung mit dem Hauptbuch (ADR-087).

Lesen mit Finanz-Leserecht; geschrieben wird das Nebenbuch von den Fachaktionen (Anteilsbewegung, Ergebnisverwendung).
Steuerprofile der Mitglieder (Kapitalertragsteuer) pflegt die Finanz-Administration.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_admin, finance_read
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.finance.geschaeftsjahr import geschaeftsjahr
from app.services import genossenschaft_nebenbuch_service as dienst
from app.services.genossenschaft_satzung_service import profil_am

router = APIRouter(prefix="/genossenschaft/nebenbuch", tags=["Genossenschaft - Ergebnisverwendung"])


class MitgliedskontoOut(BaseModel):
    mitglieds_id: str
    mitglieds_nr: str
    name: str
    anteile: int
    soll: Decimal
    guthaben: Decimal
    offene_einzahlung: Decimal
    verlustminderung: Decimal


class NebenbuchOut(BaseModel):
    stichtag: date
    summe_guthaben: Decimal
    konten: list[MitgliedskontoOut]


class AbstimmungOut(BaseModel):
    stichtag: date
    nebenbuch: Decimal
    hauptbuch: Decimal
    differenz: Decimal
    abgestimmt: bool


class DividendenbasisOut(BaseModel):
    geschaeftsjahr: int
    summe: Decimal
    je_mitglied: dict[str, Decimal]


def _nicht_verfuegbar(db: Session, exc: Exception) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=503, detail=f"Mitglieder-Nebenbuch nicht verfuegbar: {exc.__class__.__name__}")


@router.get("", response_model=NebenbuchOut, summary="Geschaeftsguthaben je Mitglied zum Stichtag",
            dependencies=[Depends(finance_read)])
def nebenbuch(stichtag: date = Query(...), tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        konten = dienst.konten(db, tenant_id, stichtag)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return NebenbuchOut(stichtag=stichtag, summe_guthaben=sum((k.guthaben for k in konten), Decimal("0.00")),
                        konten=[MitgliedskontoOut(mitglieds_id=k.mitglieds_id, mitglieds_nr=k.mitglieds_nr,
                                                  name=k.name, anteile=k.anteile, soll=k.soll, guthaben=k.guthaben,
                                                  offene_einzahlung=k.offene_einzahlung,
                                                  verlustminderung=k.verlustminderung) for k in konten])


@router.get("/abstimmung", response_model=AbstimmungOut, summary="Abstimmung Nebenbuch gegen Hauptbuch",
            dependencies=[Depends(finance_read)])
def abstimmung(stichtag: date = Query(...), tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        a = dienst.stimme_ab(db, tenant_id, stichtag)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return AbstimmungOut(stichtag=a.stichtag, nebenbuch=a.nebenbuch, hauptbuch=a.hauptbuch, differenz=a.differenz,
                         abgestimmt=a.abgestimmt)


class MitgliedskontoZeileOut(MitgliedskontoOut):
    id: str = Field(..., description="Mitglieds-ID als Kennung der Listenzeile")


class AbstimmungZeileOut(AbstimmungOut):
    id: str = Field(..., description="Stichtag als Kennung der Listenzeile")
    anlass: str


@router.get("/konten", response_model=list[MitgliedskontoZeileOut],
            summary="Mitgliedskonten zum Stichtag (ohne Angabe: heute)", dependencies=[Depends(finance_read)])
def konten(stichtag: Optional[date] = Query(None), tenant_id: str = Depends(get_tenant_id),
           db: Session = Depends(get_db)):
    from app.core.business_time import business_today

    try:
        liste = dienst.konten(db, tenant_id, stichtag or business_today())
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return [MitgliedskontoZeileOut(id=k.mitglieds_id, mitglieds_id=k.mitglieds_id, mitglieds_nr=k.mitglieds_nr,
                                   name=k.name, anteile=k.anteile, soll=k.soll, guthaben=k.guthaben,
                                   offene_einzahlung=k.offene_einzahlung, verlustminderung=k.verlustminderung)
            for k in liste]


@router.get("/abstimmungen", response_model=list[AbstimmungZeileOut],
            summary="Abstimmung zu jedem Geschaeftsjahresende mit Ergebnisverwendungslauf und zu heute",
            dependencies=[Depends(finance_read)])
def abstimmungen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    from app.core.business_time import business_today
    from app.services import genossenschaft_ergebnisverwendung_service as verwendung

    try:
        stichtage = {business_today(): "Heute"}
        for lauf in verwendung.laeufe(db, tenant_id):
            gj = geschaeftsjahr(db, tenant_id, lauf["geschaeftsjahr"])
            stichtage.setdefault(gj.ende, f"Ende Geschaeftsjahr {lauf['geschaeftsjahr']}")
        zeilen = []
        for tag in sorted(stichtage, reverse=True):
            a = dienst.stimme_ab(db, tenant_id, tag)
            zeilen.append(AbstimmungZeileOut(id=tag.isoformat(), anlass=stichtage[tag], stichtag=a.stichtag,
                                             nebenbuch=a.nebenbuch, hauptbuch=a.hauptbuch, differenz=a.differenz,
                                             abgestimmt=a.abgestimmt))
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return zeilen


@router.get("/dividendenbasen", response_model=DividendenbasisOut, summary="Dividendenberechtigtes Guthaben",
            dependencies=[Depends(finance_read)])
def dividendenbasen(geschaeftsjahr_nr: int = Query(..., alias="geschaeftsjahr"),
                    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        gj = geschaeftsjahr(db, tenant_id, geschaeftsjahr_nr)
        basen = dienst.dividendenbasen(db, tenant_id, gj, profil_am(db, tenant_id, gj.ende).profil)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return DividendenbasisOut(geschaeftsjahr=geschaeftsjahr_nr, summe=sum(basen.values(), Decimal("0.00")),
                              je_mitglied=basen)


class SteuerprofilIn(BaseModel):
    gueltig_ab: date
    kirchensteuersatz: Literal["0", "0.08", "0.09"] = "0"
    freistellungsauftrag: Decimal = Field(Decimal("0"), ge=0)
    nv_bescheinigung_bis: Optional[date] = None
    kirchensteuermerkmal_abgefragt: bool = False


class SteuerprofilGespeichert(BaseModel):
    mitglieds_id: str
    gueltig_ab: date


@router.post("/steuerprofile/{mitglieds_id}", response_model=SteuerprofilGespeichert, status_code=201,
             summary="Steuerprofil eines Mitglieds ab einem Datum", dependencies=[Depends(finance_admin)])
def setze_steuerprofil(mitglieds_id: str, body: SteuerprofilIn, request: Request,
                       tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    from app.core.akteur import gepruefter_akteur_aus_request
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung

    try:
        abrechnung.setze_steuerprofil(db, tenant_id, mitglieds_id, gueltig_ab=body.gueltig_ab,
                                      akteur=gepruefter_akteur_aus_request(request),
                                      kirchensteuersatz=Decimal(body.kirchensteuersatz),
                                      freistellungsauftrag=body.freistellungsauftrag,
                                      nv_bescheinigung_bis=body.nv_bescheinigung_bis,
                                      kirchensteuermerkmal_abgefragt=body.kirchensteuermerkmal_abgefragt)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Fuer dieses Datum besteht schon ein Steuerprofil oder das "
                                                    "Mitglied ist unbekannt.") from exc
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return SteuerprofilGespeichert(mitglieds_id=mitglieds_id, gueltig_ab=body.gueltig_ab)
