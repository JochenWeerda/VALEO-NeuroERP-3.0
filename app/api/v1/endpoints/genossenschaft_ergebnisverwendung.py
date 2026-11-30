"""Genossenschaft - Ergebnisverwendungslauf als Fachaktionen (M3, ADR-087, Schnitt 4).

Ein Lauf je Geschaeftsjahr; jeder Schritt ist eine Aktion mit eigenem Zustandswechsel und Protokolleintrag
(``app/services/genossenschaft_ergebnisverwendung_service.py``). Lesen mit Finanz-Leserecht, Schritte nur mit
Finanz-Administration. Wer fuer welches Organ (Vorstand, Aufsichtsrat, Generalversammlung) handelt, steht im
Protokoll; eine eigene Organrolle je Schritt ist offen (ADR-087).
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.finance_roles import finance_admin, finance_read
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.services import genossenschaft_ergebnisverwendung_service as dienst

router = APIRouter(prefix="/genossenschaft/ergebnisverwendung", tags=["Genossenschaft - Ergebnisverwendung"])

AKTIONEN = ("berechnen", "pruefen", "rueckverguetung_beschliessen", "rueckverguetung_buchen",
            "rueckverguetung_nachweisen", "aufstellen",
            "aufsichtsrat_pruefen", "vorschlagen", "feststellen", "beschliessen", "verlustdeckung_beschliessen",
            "buchen", "mitglieder_abrechnen",
            "auszahlen", "archivieren")


class AbrechnungOut(BaseModel):
    mitglieds_id: str
    art: str
    zufluss_datum: date
    basis: Decimal
    satz: Decimal
    brutto: Decimal
    freigestellt: Decimal
    kapitalertragsteuer: Decimal
    solidaritaetszuschlag: Decimal
    kirchensteuer: Decimal
    netto: Decimal
    zuschreibung: Decimal
    auszahlung: Decimal
    hinweis: Optional[str] = None


class LaufOut(BaseModel):
    geschaeftsjahr: int
    profil_version: int
    status: str
    eingaben: Optional[dict[str, Any]] = None
    vorschlag: Optional[dict[str, Any]] = None
    beschluss: Optional[dict[str, Any]] = None
    rueckverguetung_journal_id: Optional[str] = None
    vorweg_journal_id: Optional[str] = None
    beschluss_journal_id: Optional[str] = None
    angelegt_von: str
    geaendert_am: datetime


class ProtokollOut(BaseModel):
    aktion: str
    von_status: Optional[str] = None
    nach_status: str
    akteur: str
    zeitpunkt: datetime
    bemerkung: Optional[str] = None


class SparteIn(BaseModel):
    name: str = Field(..., min_length=1)
    art: Literal["BEZUG", "ABSATZ"]
    konten: list[str] = Field(..., min_length=1)
    satz: str = Field(..., description="z. B. 0.02 fuer 2 %")


class DeckungIn(BaseModel):
    vortrag: Optional[str] = None
    andere_ruecklagen: Optional[str] = None
    gesetzliche_ruecklage: Optional[str] = None
    kapitalruecklage: Optional[str] = None
    geschaeftsguthaben: Optional[str] = None


class AktionIn(BaseModel):
    rueckverguetung: Optional[str] = Field(None, description="Vorgesehene Rückvergütung (nur beim Berechnen)")
    dividendensatz: Optional[str] = Field(None, description="z. B. 0.04 fuer 4 %")
    dividendenbasis: Optional[str] = Field(None, description="Dividendenberechtigtes Guthaben (bis Schnitt 6)")
    weitere_gesetzliche: Optional[str] = None
    weitere_andere: Optional[str] = None
    datum: Optional[date] = Field(None, description="Beschluss- bzw. Versammlungsdatum")
    journal_entry_id: Optional[str] = Field(None, description="Beleg der Rückvergütungsbuchung")
    sparten: Optional[list[SparteIn]] = Field(None, description="Saetze je Sparte (Rückvergütungsbeschluss)")
    deckung: Optional[DeckungIn] = Field(None, description="Deckung eines Bilanzverlusts (Satzung § 44)")


def _aus(lauf: dict) -> LaufOut:
    return LaufOut(**{k: lauf.get(k) for k in LaufOut.model_fields})


def _nicht_verfuegbar(db: Session, exc: Exception) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=503, detail=f"Ergebnisverwendung nicht verfuegbar: {exc.__class__.__name__}")


@router.get("/{jahr}", response_model=LaufOut, summary="Ergebnisverwendungslauf", dependencies=[Depends(finance_read)])
def lies_lauf(jahr: int, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        return _aus(dienst.lies(db, tenant_id, jahr))
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc


@router.get("/{jahr}/protokoll", response_model=list[ProtokollOut], summary="Protokoll des Laufs",
            dependencies=[Depends(finance_read)])
def lies_protokoll(jahr: int, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        return [ProtokollOut(**z) for z in dienst.protokoll(db, tenant_id, jahr)]
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc


@router.get("/{jahr}/abrechnungen", response_model=list[AbrechnungOut], summary="Mitgliederabrechnungen des Laufs",
            dependencies=[Depends(finance_read)])
def lies_abrechnungen(jahr: int, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    from app.services import genossenschaft_mitgliederabrechnung_service as abrechnung

    try:
        lauf = dienst.lies(db, tenant_id, jahr)
        return [AbrechnungOut(**{k: z[k] for k in AbrechnungOut.model_fields}) for z in
                abrechnung.abrechnungen(db, tenant_id, lauf["id"])]
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc


@router.post("/{jahr}", response_model=LaufOut, status_code=201, summary="Lauf anlegen",
             dependencies=[Depends(finance_admin)])
def lege_lauf_an(jahr: int, request: Request, tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    try:
        return _aus(dienst.lege_an(db, tenant_id, jahr, akteur=gepruefter_akteur_aus_request(request)))
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc


def _datum(body: AktionIn) -> date:
    if body.datum is None:
        raise HTTPException(status_code=400, detail="datum fehlt")
    return body.datum


@router.post("/{jahr}/aktionen/{aktion}", response_model=LaufOut, summary="Schritt des Laufs ausfuehren",
             dependencies=[Depends(finance_admin)])
def fuehre_aus(jahr: int, aktion: Literal[AKTIONEN], body: AktionIn, request: Request,  # type: ignore[valid-type]
               tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)):
    akteur = gepruefter_akteur_aus_request(request)
    zahlen = {k: v for k, v in body.model_dump().items()
              if k in dienst.BESCHLUSSFELDER and v is not None}
    try:
        if aktion == "berechnen":
            lauf = dienst.berechne(db, tenant_id, jahr, akteur=akteur, **zahlen)
        elif aktion == "pruefen":
            lauf = dienst.pruefe(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "rueckverguetung_beschliessen":
            lauf = dienst.beschliesse_rueckverguetung(
                db, tenant_id, jahr, akteur=akteur, beschluss_datum=_datum(body),
                sparten=[sp.model_dump() for sp in body.sparten] if body.sparten is not None else None)
        elif aktion == "rueckverguetung_buchen":
            lauf = dienst.buche_rueckverguetung(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "rueckverguetung_nachweisen":
            if not body.journal_entry_id:
                raise HTTPException(status_code=400, detail="journal_entry_id fehlt")
            lauf = dienst.weise_rueckverguetungsbuchung_nach(db, tenant_id, jahr, akteur=akteur,
                                                             journal_entry_id=body.journal_entry_id)
        elif aktion == "aufstellen":
            lauf = dienst.stelle_auf(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "aufsichtsrat_pruefen":
            lauf = dienst.pruefe_durch_aufsichtsrat(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "vorschlagen":
            lauf = dienst.schlage_vor(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "feststellen":
            lauf = dienst.stelle_fest(db, tenant_id, jahr, akteur=akteur, versammlung_datum=_datum(body))
        elif aktion == "beschliessen":
            lauf = dienst.beschliesse(db, tenant_id, jahr, akteur=akteur, beschluss_datum=_datum(body), **zahlen)
        elif aktion == "verlustdeckung_beschliessen":
            if body.deckung is None:
                raise HTTPException(status_code=400, detail="deckung fehlt")
            lauf = dienst.beschliesse_verlustdeckung(
                db, tenant_id, jahr, akteur=akteur, beschluss_datum=_datum(body),
                deckung={k: v for k, v in body.deckung.model_dump().items() if v is not None})
        elif aktion == "buchen":
            lauf = dienst.buche_verwendung(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "mitglieder_abrechnen":
            lauf = dienst.rechne_mitglieder_ab(db, tenant_id, jahr, akteur=akteur)
        elif aktion == "auszahlen":
            lauf = dienst.zahle_aus(db, tenant_id, jahr, akteur=akteur, auszahlungsdatum=_datum(body))
        else:
            lauf = dienst.archiviere(db, tenant_id, jahr, akteur=akteur)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, exc) from exc
    return _aus(lauf)
