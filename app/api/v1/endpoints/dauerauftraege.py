"""Daueraufträge [DAU] — Wiederkehrende Aufträge/Rechnungen.

Fachlicher Hintergrund (Referenz-ERP Wissensbasis, Domain 02 Warenwirtschaft):
  Daueraufträge sind eine spezielle Form des Auftrages mit Turnus-Steuerung.
  Der Vorgangskopf enthält:
  - DA-Anfang: Startdatum
  - DA-Nächster Termin: nächste Fälligkeit
  - DA-Periode: Periodizität (1–12 Monate, wöchentlich, alle 2/3/4 Wochen,
    mehrfach im Monat/Woche)
  - DA-Ende: letztes wirksames Datum

  Funktion "Dauerauftrag starten" (SF9) erstellt eine Rechnung aus dem
  Dauerauftrag und setzt die nächste Fälligkeit neu.

  Perioden-Typen: monatlich (1..12), woechentlich, alle_2_wochen,
  alle_3_wochen, alle_4_wochen, mehrfach_monat, mehrfach_woche
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.database import get_db
from app.core.dependencies import get_tenant_id
from app.core.business_time import business_today
from app.core.uuid7 import uuid7

from app.api.v1.schemas.base import BaseSchema
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.services.mask_action_runtime_service import MaskActionResult
from app.services.mask_commands import statusaktion


router = APIRouter(prefix="/dauerauftraege", tags=["Warenwirtschaft - Daueraufträge"])

GUELTIGE_PERIODEN_TYPEN = (
    "monatlich", "woechentlich", "alle_2_wochen",
    "alle_3_wochen", "alle_4_wochen", "mehrfach_monat", "mehrfach_woche",
)


# ── Schemas ───────────────────────────────────────────────────────────────────

class DauerauftragPositionCreate(BaseModel):
    pos_nr: int
    artikel_nr: str
    menge: Decimal = Field(..., gt=0)
    mengeneinheit: Optional[str] = None
    preis_eur: Optional[Decimal] = Field(None, ge=0)


class DauerauftragCreate(BaseModel):
    da_nr: Optional[str] = None
    kunden_nr: str
    bezeichnung: Optional[str] = None
    da_anfang: date
    da_naechster: date
    da_ende: Optional[date] = None
    perioden_typ: str = Field(default="monatlich")
    perioden_wert: int = Field(default=1, ge=1, le=12)
    positionen: list[DauerauftragPositionCreate] = []


class DauerauftragPositionOut(BaseModel):
    id: str
    pos_nr: int
    artikel_nr: str
    menge: Decimal
    mengeneinheit: Optional[str]
    preis_eur: Optional[Decimal]


class DauerauftragOut(BaseModel):
    id: str
    da_nr: str
    kunden_nr: str
    bezeichnung: Optional[str]
    da_anfang: date
    da_naechster: date
    da_ende: Optional[date]
    perioden_typ: str
    perioden_wert: int
    aktiv: bool
    letzter_lauf: Optional[datetime]
    created_at: datetime
    positionen: list[DauerauftragPositionOut] = []


class AusfuehrungOut(BaseModel):
    id: str
    dauerauftrag_id: str
    ausfuehrungs_datum: date
    belegnummer: Optional[str]
    status: str
    created_at: datetime


# ── Helpers ───────────────────────────────────────────────────────────────────

def _naechster_termin(aktuell: date, perioden_typ: str, perioden_wert: int) -> date:
    """Berechnet den nächsten Fälligkeitstermin."""
    from calendar import monthrange
    if perioden_typ == "monatlich":
        monat = aktuell.month + perioden_wert
        jahr = aktuell.year + (monat - 1) // 12
        monat = ((monat - 1) % 12) + 1
        tag = min(aktuell.day, monthrange(jahr, monat)[1])
        return date(jahr, monat, tag)
    if perioden_typ == "woechentlich":
        return aktuell + timedelta(weeks=1)
    if perioden_typ == "alle_2_wochen":
        return aktuell + timedelta(weeks=2)
    if perioden_typ == "alle_3_wochen":
        return aktuell + timedelta(weeks=3)
    if perioden_typ == "alle_4_wochen":
        return aktuell + timedelta(weeks=4)
    return aktuell + timedelta(days=30)


def _load_positionen(db, tenant_id: str, dauerauftrag_id: str) -> list:
    rows = db.execute(text("""
        SELECT * FROM domain_shared.dauerauftrag_positionen
        WHERE tenant_id = :tid AND dauerauftrag_id = :did
        ORDER BY pos_nr
    """), {"tid": tenant_id, "did": dauerauftrag_id}).fetchall()
    return [DauerauftragPositionOut(**dict(r._mapping)) for r in rows]


def _row_to_out(db, tenant_id: str, row) -> DauerauftragOut:
    d = dict(row._mapping)
    d["positionen"] = _load_positionen(db, tenant_id, d["id"])
    return DauerauftragOut(**d)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("", response_model=list[DauerauftragOut], summary="Dauerauftraege auflisten")
def list_dauerauftraege(
    kunden_nr: Optional[str] = Query(None),
    nur_aktive: bool = Query(True),
    faellig_bis: Optional[date] = Query(None),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = "SELECT * FROM domain_shared.dauerauftraege WHERE tenant_id = :tid"
    params: dict = {"tid": tenant_id}
    if kunden_nr:
        sql += " AND kunden_nr = :kdnr"
        params["kdnr"] = kunden_nr
    if nur_aktive:
        sql += " AND aktiv = true"
    if faellig_bis:
        sql += " AND da_naechster <= :fdatum"
        params["fdatum"] = faellig_bis
    sql += " ORDER BY da_naechster"
    rows = db.execute(text(sql), params).fetchall()
    return [_row_to_out(db, tenant_id, r) for r in rows]


@router.get("/{da_nr}", response_model=DauerauftragOut, summary="Dauerauftrag abrufen")
def get_dauerauftrag(
    da_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    row = db.execute(text("""
        SELECT * FROM domain_shared.dauerauftraege
        WHERE tenant_id = :tid AND da_nr = :nr
    """), {"tid": tenant_id, "nr": da_nr}).fetchone()
    if not row:
        raise HTTPException(404, "Dauerauftrag nicht gefunden.")
    return _row_to_out(db, tenant_id, row)


@router.post("", response_model=DauerauftragOut, status_code=201, summary="Dauerauftrag anlegen", dependencies=SCHREIBEN["VERKAUF"])
def create_dauerauftrag(
    payload: DauerauftragCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    if payload.perioden_typ not in GUELTIGE_PERIODEN_TYPEN:
        raise HTTPException(422, f"Ungültiger Perioden-Typ: {payload.perioden_typ}")

    new_id = uuid7()
    da_nr = payload.da_nr or f"DA-{new_id[:8].upper()}"

    existing = db.execute(text("""
        SELECT id FROM domain_shared.dauerauftraege
        WHERE tenant_id = :tid AND da_nr = :nr
    """), {"tid": tenant_id, "nr": da_nr}).fetchone()
    if existing:
        raise HTTPException(409, f"Dauerauftrag {da_nr} bereits vorhanden.")

    db.execute(text("""
        INSERT INTO domain_shared.dauerauftraege
            (id, tenant_id, da_nr, kunden_nr, bezeichnung,
             da_anfang, da_naechster, da_ende, perioden_typ, perioden_wert, aktiv)
        VALUES (:id, :tid, :nr, :kdnr, :bez,
                :anfang, :naechster, :ende, :ptyp, :pwert, true)
    """), {
        "id": new_id, "tid": tenant_id, "nr": da_nr,
        "kdnr": payload.kunden_nr, "bez": payload.bezeichnung,
        "anfang": payload.da_anfang, "naechster": payload.da_naechster,
        "ende": payload.da_ende, "ptyp": payload.perioden_typ,
        "pwert": payload.perioden_wert,
    })

    for pos in payload.positionen:
        db.execute(text("""
            INSERT INTO domain_shared.dauerauftrag_positionen
                (id, tenant_id, dauerauftrag_id, pos_nr, artikel_nr, menge, mengeneinheit, preis_eur)
            VALUES (:id, :tid, :did, :pnr, :anr, :menge, :me, :preis)
        """), {
            "id": uuid7(), "tid": tenant_id, "did": new_id,
            "pnr": pos.pos_nr, "anr": pos.artikel_nr,
            "menge": pos.menge, "me": pos.mengeneinheit, "preis": pos.preis_eur,
        })

    db.commit()
    row = db.execute(text(
        "SELECT * FROM domain_shared.dauerauftraege WHERE id = :id"
    ), {"id": new_id}).fetchone()
    return _row_to_out(db, tenant_id, row)


@router.post("/{da_nr}/starten", response_model=AusfuehrungOut, summary="Starten dauerauftrag", dependencies=SCHREIBEN["VERKAUF"])
def dauerauftrag_starten(
    da_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Erstellt einen Rechnungsentwurf (Docflow ``sales_invoice``) aus dem Dauerauftrag und setzt die naechste
    Faelligkeit - alles in einer Transaktion (Z2b, 08.12.2026).

    Steuerfindung, Buchung und offener Posten entstehen beim Freigeben und Buchen dieser Rechnung - wie bei jeder
    anderen Ausgangsrechnung. Bis dahin legte dieser Weg einen Debitoren-OP ohne Rechnung und ohne Buchung an.
    """
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest
    from app.core.exceptions import DomainError
    from app.services.docflow_service import DocflowService

    row = db.execute(text("""
        SELECT * FROM domain_shared.dauerauftraege
        WHERE tenant_id = :tid AND da_nr = :nr AND aktiv = true
        FOR UPDATE
    """), {"tid": tenant_id, "nr": da_nr}).fetchone()
    if not row:
        raise HTTPException(404, "Dauerauftrag nicht gefunden oder inaktiv.")

    d = dict(row._mapping)
    heute = business_today()
    if d["da_ende"] and heute > d["da_ende"]:
        raise HTTPException(409, "Dauerauftrag ist abgelaufen (DA-Ende überschritten).")
    kunde = db.execute(text("SELECT id::text FROM domain_crm.customers WHERE tenant_id = :tid AND customer_number = :nr"),
                       {"tid": tenant_id, "nr": d["kunden_nr"]}).scalar()
    if not kunde:
        raise HTTPException(422, f"Kunde {d['kunden_nr']} ist im Kundenstamm nicht angelegt - Dauerauftrag klaeren.")
    positionen = [p for p in _load_positionen(db, tenant_id, d["id"]) if p.menge > 0 and p.preis_eur is not None]
    if not positionen:
        raise HTTPException(422, "Dauerauftrag ohne abrechenbare Position (Menge und Preis).")

    ausfuehrungs_id = uuid7()
    belegnummer = f"RE-DA-{ausfuehrungs_id[:8].upper()}"
    try:
        DocflowService(db, tenant_id, f"dauerauftrag {da_nr}").create_document(DocflowCreateRequest.model_validate({
            "doc_type": "sales_invoice", "doc_number": belegnummer, "customer_id": kunde,
            "document_date": f"{heute.isoformat()}T00:00:00", "source_ref": f"dauerauftrag:{da_nr}",
            "items": [{"article_number": p.artikel_nr, "quantity": float(p.menge), "unit_price": float(p.preis_eur),
                       **({"unit": p.mengeneinheit} if p.mengeneinheit else {})} for p in positionen]}))
    except DomainError as abgelehnt:
        db.rollback()
        raise HTTPException(422, str(abgelehnt)) from abgelehnt
    db.execute(text("""
        INSERT INTO domain_shared.dauerauftrag_ausfuehrungen
            (id, tenant_id, dauerauftrag_id, ausfuehrungs_datum, belegnummer, status)
        VALUES (:id, :tid, :did, :datum, :beleg, 'erstellt')
    """), {
        "id": ausfuehrungs_id, "tid": tenant_id, "did": d["id"],
        "datum": heute, "beleg": belegnummer,
    })
    naechster = _naechster_termin(d["da_naechster"], d["perioden_typ"], d["perioden_wert"])
    db.execute(text("""
        UPDATE domain_shared.dauerauftraege
        SET da_naechster = :naechster, letzter_lauf = now()
        WHERE id = :id AND tenant_id = :tid
    """), {"naechster": naechster, "id": d["id"], "tid": tenant_id})
    db.commit()

    aus_row = db.execute(text(
        "SELECT * FROM domain_shared.dauerauftrag_ausfuehrungen WHERE id = :id"
    ), {"id": ausfuehrungs_id}).fetchone()
    return AusfuehrungOut(**dict(aus_row._mapping))


@router.get("/{da_nr}/ausfuehrungen", response_model=list[AusfuehrungOut], summary="Ausfuehrungen auflisten")
def list_ausfuehrungen(
    da_nr: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    da_row = db.execute(text("""
        SELECT id FROM domain_shared.dauerauftraege
        WHERE tenant_id = :tid AND da_nr = :nr
    """), {"tid": tenant_id, "nr": da_nr}).fetchone()
    if not da_row:
        raise HTTPException(404, "Dauerauftrag nicht gefunden.")

    rows = db.execute(text("""
        SELECT * FROM domain_shared.dauerauftrag_ausfuehrungen
        WHERE tenant_id = :tid AND dauerauftrag_id = :did
        ORDER BY ausfuehrungs_datum DESC
    """), {"tid": tenant_id, "did": da_row.id}).fetchall()
    return [AusfuehrungOut(**dict(r._mapping)) for r in rows]


def _aktiven_dauerauftrag_deaktivieren(db, tenant_id: str, da_nr: str) -> None:
    affected = db.execute(text("""
        UPDATE domain_shared.dauerauftraege SET aktiv = false
        WHERE tenant_id = :tid AND da_nr = :nr AND aktiv = true
        RETURNING id
    """), {"tid": tenant_id, "nr": da_nr}).scalar_one_or_none()
    if affected is None:
        raise HTTPException(404, "Aktiver Dauerauftrag nicht gefunden.")


@router.patch("/{da_nr}/deaktivieren", summary="Dauerauftrag deaktivieren",
    status_code=204, response_model=None, dependencies=SCHREIBEN["VERKAUF"])
def deaktivieren(da_nr: str, db=Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    _aktiven_dauerauftrag_deaktivieren(db, tenant_id, da_nr)
    db.commit()
    return Response(status_code=204)


@router.post("/{entity_id}/actions/deaktivieren", response_model=MaskActionResult,
             summary="Dauerauftrag mit Begründung deaktivieren", dependencies=SCHREIBEN["VERKAUF"])
async def dauerauftrag_deaktivieren(
    entity_id: str, body: dict = Body(default_factory=dict),
    db=Depends(get_db), tenant_id: str = Depends(get_tenant_id),
) -> MaskActionResult:
    def ausfuehren(session, _payload):
        _aktiven_dauerauftrag_deaktivieren(session, tenant_id, entity_id)
        return "Dauerauftrag deaktiviert."

    return await statusaktion(
        db, action_key="deaktivieren", entity_type="dauerauftrag", entity_id=entity_id,
        tenant_id=tenant_id, body=body,
        status_sql="SELECT CASE WHEN aktiv THEN 'AKTIV' ELSE 'INAKTIV' END AS status "
                   "FROM domain_shared.dauerauftraege WHERE da_nr = :id AND tenant_id = :tid",
        erlaubt={"AKTIV"}, ausfuehren=ausfuehren, event_type="verkauf.dauerauftrag.deaktiviert",
        begruendung_pflicht=body.get("_mode", "execute") == "execute",
    )
