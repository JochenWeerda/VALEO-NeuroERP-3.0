"""Periodische Buchungen [WZA] — Wiederkehrende FIBU-Buchungen.

Fachlicher Hintergrund (Referenz-ERP Wissensbasis, Domain 03 FIBU):
  Ständig wiederkehrende Buchungen (Miete, AfA, Versicherungen) werden als
  Stammdaten mit Konto/Gegenkonto, Buchungstext, Betrag, Turnus und Laufzeit
  gepflegt. Per Stichtag werden fällige Belege zur Buchung vorgeschlagen.

  Direktsprung: [WZA] = Wiederkehrende Zahlungsanweisungen / Periodische Buchungen.

  Turnus-Werte: monatlich, quartalsweise, halbjaehrlich, jaehrlich, einmalig.
  Vorgangsklassen: ZA (Zahlungseingang/ausgang), ER (Eingangsrechnung), AR (Ausgangsrechnung).
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.database import get_db
from app.core.dependencies import get_tenant_id
from app.core.business_time import business_today
from app.core.exceptions import DomainError
from app.core.fibu_audit import log_fibu_audit
from app.core.uuid7 import uuid7
from app.services import periodische_buchungen as wza

from app.api.v1.schemas.base import BaseSchema, IDResponse


from app.auth.finance_roles import finance_admin, finance_read, finance_write

router = APIRouter(prefix="/fibu/periodische-buchungen",
                   tags=["FIBU - Periodische Buchungen"])

GUELTIGE_TURNUS = {"monatlich", "quartalsweise", "halbjaehrlich", "jaehrlich", "einmalig"}
GUELTIGE_VORGANGSKLASSEN = {"ZA", "ER", "AR", "UM"}


# ── Schemas ───────────────────────────────────────────────────────────────────

class PeriodischeBuchungCreate(BaseModel):
    bezeichnung: str
    vorgangsklasse: str = "ZA"
    konto: str
    gegenkonto: str
    buchungstext: Optional[str] = None
    betrag: Decimal = Field(..., gt=0)
    turnus: str = "monatlich"
    gueltig_ab: date
    gueltig_bis: Optional[date] = None
    gesperrt: bool = False
    kostenstelle: Optional[str] = None

    def model_post_init(self, __context):
        if self.turnus not in GUELTIGE_TURNUS:
            raise ValueError(f"Ungültiger Turnus: {self.turnus}")
        if self.vorgangsklasse not in GUELTIGE_VORGANGSKLASSEN:
            raise ValueError(f"Ungültige Vorgangsklasse: {self.vorgangsklasse}")


class PeriodischeBuchungOut(BaseModel):
    id: str
    bezeichnung: str
    vorgangsklasse: str
    konto: str
    gegenkonto: str
    buchungstext: Optional[str]
    betrag: Decimal
    turnus: str
    gueltig_ab: date
    gueltig_bis: Optional[date]
    gesperrt: bool
    kostenstelle: Optional[str]
    aktiv: bool
    created_at: datetime
    gebucht_bis: Optional[date] = None
    anzahl_erzeugte_belege: int = 0
    naechster_termin: Optional[date] = None


class BuchenIn(BaseModel):
    stichtag: Optional[date] = Field(None, description="Bis zu diesem Tag faellige Termine buchen; leer = heute.")


class BuchenOut(BaseModel):
    id: str
    erzeugte_belege: int
    termine: list[date]
    journal_entry_ids: list[str]
    entry_numbers: list[str]
    gebucht_bis: Optional[date]
    message: str


def _aus(zeile) -> "PeriodischeBuchungOut":
    daten = dict(zeile._mapping)
    return PeriodischeBuchungOut(**daten, naechster_termin=wza.naechster_termin(daten))


class FaelligBelegOut(BaseModel):
    id: str
    bezeichnung: str
    konto: str
    gegenkonto: str
    betrag: Decimal
    vorgangsklasse: str
    turnus: str
    gueltig_ab: date
    termine: list[date] = []


# ── CRUD ──────────────────────────────────────────────────────────────────────

@router.get("", response_model=list[PeriodischeBuchungOut], summary="Periodische buchungen auflisten", dependencies=[Depends(finance_read)])
def list_periodische_buchungen(
    gesperrt: Optional[bool] = Query(None),
    turnus: Optional[str] = Query(None),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = """
        SELECT * FROM domain_shared.periodische_buchungen
        WHERE tenant_id = :tid AND aktiv = true
    """
    params: dict = {"tid": tenant_id}
    if gesperrt is not None:
        sql += " AND gesperrt = :gesperrt"
        params["gesperrt"] = gesperrt
    if turnus:
        sql += " AND turnus = :turnus"
        params["turnus"] = turnus
    sql += " ORDER BY bezeichnung"
    rows = db.execute(text(sql), params).fetchall()
    return [_aus(r) for r in rows]


@router.get("/faellig", response_model=list[FaelligBelegOut], summary="Faellige buchungen abrufen", dependencies=[Depends(finance_read)])
def get_faellige_buchungen(
    stichtag: date = Query(default=None),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Gibt alle zum Stichtag fälligen, nicht gesperrten Buchungen mit ihren noch nicht gebuchten Terminen zurück."""
    check_date = stichtag or business_today()
    rows = db.execute(text("""
        SELECT * FROM domain_shared.periodische_buchungen
        WHERE tenant_id = :tid
          AND aktiv = true
          AND gesperrt = false
          AND gueltig_ab <= :stichtag
        ORDER BY bezeichnung
    """), {"tid": tenant_id, "stichtag": check_date}).fetchall()
    faellig = []
    for zeile in rows:
        daten = dict(zeile._mapping)
        offen = wza.termine(daten, check_date)
        if offen:
            faellig.append(FaelligBelegOut(**daten, termine=offen))
    return faellig


@router.post("", response_model=PeriodischeBuchungOut, status_code=201, summary="Periodische buchung anlegen", dependencies=[Depends(finance_write)])
def create_periodische_buchung(
    payload: PeriodischeBuchungCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    new_id = uuid7()
    db.execute(text("""
        INSERT INTO domain_shared.periodische_buchungen
            (id, tenant_id, bezeichnung, vorgangsklasse, konto, gegenkonto,
             buchungstext, betrag, turnus, gueltig_ab, gueltig_bis, gesperrt, kostenstelle)
        VALUES (:id, :tid, :bez, :vk, :kt, :gkt, :bt, :betr, :tur, :gab, :gbis, :gesperrt, :kst)
    """), {
        "id": new_id, "tid": tenant_id, "bez": payload.bezeichnung,
        "vk": payload.vorgangsklasse, "kt": payload.konto, "gkt": payload.gegenkonto,
        "bt": payload.buchungstext, "betr": payload.betrag, "tur": payload.turnus,
        "gab": payload.gueltig_ab, "gbis": payload.gueltig_bis,
        "gesperrt": payload.gesperrt, "kst": payload.kostenstelle,
    })
    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.periodische_buchungen WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return _aus(row)


@router.post("/{buchung_id}/buchen", response_model=BuchenOut, summary="Faellige Termine als Buchungsentwuerfe anlegen",
             dependencies=[Depends(finance_write)])
def faellige_buchen(
    buchung_id: str,
    request: Request,
    payload: Optional[BuchenIn] = None,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Je faelligem Termin bis zum Stichtag ein Buchungsentwurf (eigene Konten, Periodensperre, Belegbezug).

    Bis 27.12.2026 buchte keiner der beiden Wege: Diese Maske schlug nur vor, ``/fibu/geschaeftsjahre/periodisch``
    zaehlte beim "Ausfuehren" einen Zaehler hoch.
    """
    stichtag = (payload.stichtag if payload else None) or business_today()
    try:
        ergebnis = wza.faellige_buchen(db, tenant_id, buchung_id, stichtag)
        for eintrag_id, nummer in zip(ergebnis.journal_entry_ids, ergebnis.entry_numbers):
            log_fibu_audit(db, tenant_id, "create", "journal_entry", eintrag_id,
                           {"source": "periodische_buchung", "periodische_buchung_id": buchung_id,
                            "entry_number": nummer}, request=request, commit=False)
    except DomainError as fehler:
        db.rollback()
        raise HTTPException(status_code=fehler.http_status, detail=str(fehler)) from fehler
    db.commit()
    anzahl = len(ergebnis.termine)
    return BuchenOut(
        id=buchung_id, erzeugte_belege=anzahl, termine=ergebnis.termine,
        journal_entry_ids=ergebnis.journal_entry_ids, entry_numbers=ergebnis.entry_numbers,
        gebucht_bis=ergebnis.gebucht_bis,
        message=(f"{anzahl} Buchungsentwurf/-entwuerfe angelegt bis {ergebnis.gebucht_bis:%d.%m.%Y}."
                 if anzahl else f"Keine faelligen Termine bis {stichtag:%d.%m.%Y}."),
    )


@router.patch("/{buchung_id}/sperren", summary="Buchung sperren",
    response_model=IDResponse, dependencies=[Depends(finance_write)])
def sperren_buchung(
    buchung_id: str,
    gesperrt: bool = Query(...),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    result = db.execute(text("""
        UPDATE domain_shared.periodische_buchungen SET gesperrt = :gesperrt
        WHERE id = :id AND tenant_id = :tid AND aktiv = true
    """), {"gesperrt": gesperrt, "id": buchung_id, "tid": tenant_id})
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Periodische Buchung nicht gefunden.")
    return {"id": buchung_id, "gesperrt": gesperrt}


@router.delete("/{buchung_id}", summary="Periodische buchung löschen",
    response_model=None, dependencies=[Depends(finance_admin)])
def delete_periodische_buchung(
    buchung_id: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    db.execute(text("""
        UPDATE domain_shared.periodische_buchungen SET aktiv = false
        WHERE id = :id AND tenant_id = :tid
    """), {"id": buchung_id, "tid": tenant_id})
    db.commit()
    return Response(status_code=204)
