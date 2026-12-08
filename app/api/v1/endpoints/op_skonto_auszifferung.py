"""OP Skonto-Auszifferung — Offene Posten mit Skontoaufteilung ausgleichen.

Fachlicher Hintergrund (Referenz-ERP Wissensbasis, Domain 03 FIBU):
  Bei der Auszifferung mit Skonto wird der eingegangene Zahlungsbetrag
  aufgeteilt in:
  1. Zahlungsbetrag (Kontoeingang)
  2. Skontoabzug (Skontokonto / Erlösminderung)

  Der Gesamtbetrag (Zahlung + Skonto) muss dem Rechnungsbetrag entsprechen.

  Fachlich: "Auszifferung mit Skonto aufteilen" ist eine Standard-FIBU-Funktion
  für Warenhändler. Der Skontobetrag wird auf ein separates Skontokonto gebucht.
  Wichtig für korrekte GuV-Darstellung und periodengerechte Buchung.
"""
from app.auth.finance_roles import finance_read, finance_write
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from app.core.database import get_db
from app.core.tenant import get_tenant_id

from app.api.v1.schemas.op_skonto_auszifferung_schemas import OpSkontoAuszifferungOut
from app.documents.router_helpers import eigener_beleg, get_repository, save_to_store


router = APIRouter(prefix="/fibu/op-auszifferung", tags=["FIBU - OP Skonto-Auszifferung"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class SkontoAuszifferungCreate(BaseModel):
    op_id: str
    rechnungsnr: Optional[str] = None
    zahlungsdatum: date
    zahlungsbetrag_eur: Decimal = Field(..., gt=0)
    skonto_betrag_eur: Decimal = Field(default=Decimal("0"), ge=0)
    zahlungsart: Optional[str] = Field(None,
        description="ueberweisung, lastschrift, bar, scheck")
    buchungstext: Optional[str] = None
    fibu_konto: Optional[str] = None
    skonto_konto: Optional[str] = Field(None,
        description="FIBU-Skontokonto (z.B. 8736 SKR03 Erhaltene Skonti)")

    @model_validator(mode="after")
    def validate_betraege(self) -> "SkontoAuszifferungCreate":
        gesamt = self.zahlungsbetrag_eur + self.skonto_betrag_eur
        if gesamt <= 0:
            raise ValueError("Gesamtbetrag muss positiv sein.")
        return self


class SkontoAuszifferungOut(BaseModel):
    id: str
    op_id: str
    rechnungsnr: Optional[str]
    zahlungsdatum: date
    zahlungsbetrag_eur: Decimal
    skonto_betrag_eur: Decimal
    skonto_prozent: Optional[Decimal]
    gesamtbetrag_eur: Decimal
    zahlungsart: Optional[str]
    buchungstext: Optional[str]
    fibu_konto: Optional[str]
    skonto_konto: Optional[str]
    status: str
    storniert: bool
    created_at: datetime


class SkontoBerechnung(BaseModel):
    rechnungsbetrag_eur: Decimal = Field(..., gt=0)
    skonto_prozent: Decimal = Field(..., ge=0, le=100)
    zahlungsdatum: date
    skonto_bis: Optional[date] = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/berechnen", summary="Skonto berechne",
    response_model=OpSkontoAuszifferungOut, dependencies=[Depends(finance_write)])
def berechne_skonto(payload: SkontoBerechnung):
    """Skontobetrag aus Rechnungsbetrag und Prozentsatz berechnen.

    Prüft auch ob das Skontodatum noch gültig ist.
    """
    skonto_gueltig = True
    if payload.skonto_bis and payload.zahlungsdatum > payload.skonto_bis:
        skonto_gueltig = False

    skontobetrag = Decimal("0")
    if skonto_gueltig:
        skontobetrag = (payload.rechnungsbetrag_eur * payload.skonto_prozent / 100
                        ).quantize(Decimal("0.01"))

    zahlungsbetrag = payload.rechnungsbetrag_eur - skontobetrag

    return {
        "rechnungsbetrag_eur": float(payload.rechnungsbetrag_eur),
        "skonto_prozent": float(payload.skonto_prozent),
        "skonto_gueltig": skonto_gueltig,
        "skontobetrag_eur": float(skontobetrag),
        "zahlungsbetrag_eur": float(zahlungsbetrag),
        "hinweis": None if skonto_gueltig else
                   f"Skontofrist abgelaufen (Fälligkeit: {payload.skonto_bis})",
    }


@router.get("", response_model=list[SkontoAuszifferungOut], summary="Auszifferungen auflisten", dependencies=[Depends(finance_read)])
def list_auszifferungen(
    op_id: Optional[str] = Query(None),
    von_datum: Optional[date] = Query(None),
    bis_datum: Optional[date] = Query(None),
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    sql = """
        SELECT * FROM domain_shared.op_auszifferungen
        WHERE tenant_id = :tid AND NOT storniert
    """
    params: dict = {"tid": tenant_id}
    if op_id:
        sql += " AND op_id = :op_id"
        params["op_id"] = op_id
    if von_datum:
        sql += " AND zahlungsdatum >= :von"
        params["von"] = von_datum
    if bis_datum:
        sql += " AND zahlungsdatum <= :bis"
        params["bis"] = bis_datum
    sql += " ORDER BY zahlungsdatum DESC"
    rows = db.execute(text(sql), params).fetchall()
    return [SkontoAuszifferungOut(**dict(r._mapping)) for r in rows]


@router.get("/{auszifferung_id}", response_model=SkontoAuszifferungOut, summary="Auszifferung abrufen", dependencies=[Depends(finance_read)])
def get_auszifferung(auszifferung_id: str, db=Depends(get_db), tenant_id: str = Depends(get_tenant_id)):
    row = db.execute(text("""
        SELECT * FROM domain_shared.op_auszifferungen
        WHERE tenant_id = :tid AND id = :id AND NOT storniert
    """), {"tid": tenant_id, "id": auszifferung_id}).fetchone()
    if row is None:
        raise HTTPException(404, "Auszifferung nicht gefunden.")
    return SkontoAuszifferungOut(**dict(row._mapping))


@router.post("", response_model=SkontoAuszifferungOut, status_code=201, summary="Auszifferung anlegen", dependencies=[Depends(finance_write)])
def create_auszifferung(
    payload: SkontoAuszifferungCreate,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """OP ausgleichen - ueber den einen Zahlungseingangsweg (Z2, 08.12.2026): Buchung Bank an Forderung, OP-Ausgleich
    und Auszifferungsprotokoll in einer Transaktion. Skonto aendert die Bemessungsgrundlage (§ 17 UStG) und bleibt bis
    zur Freigabe der Skontokonten eine Klaerung. Bis dahin minderte dieser Weg den OP ohne Buchung, schluckte Fehler
    und kappte Ueberzahlungen."""
    from app.finance.zahlungsbuchung import SKONTO_KLAERUNG
    from app.services.finance_clearing_service import ClearingError, FinanceClearingService

    if payload.skonto_betrag_eur > 0:
        raise HTTPException(422, SKONTO_KLAERUNG)
    op = db.execute(text("SELECT rechnungsnr FROM domain_erp.offene_posten WHERE id = :op AND tenant_id = :tid"),
                    {"op": payload.op_id, "tid": tenant_id}).fetchone()
    if not op or not op[0]:
        raise HTTPException(404, "Offener Posten nicht gefunden.")
    if payload.rechnungsnr and payload.rechnungsnr != op[0]:
        raise HTTPException(409, "Rechnungsnummer passt nicht zum offenen Posten.")
    try:
        ergebnis = FinanceClearingService(db, tenant_id).record_payment(
            rechnungsnr=op[0], betrag=float(payload.zahlungsbetrag_eur), zahlungsdatum=payload.zahlungsdatum,
            zahlungsart=payload.zahlungsart or "ueberweisung", bediener="op-auszifferung")
    except ClearingError as abgelehnt:
        raise HTTPException(422, str(abgelehnt)) from abgelehnt
    if ergebnis.get("voll_ausgeziffert"):  # Belegbruch schliessen: eigene Rechnung auf BEZAHLT
        repo = get_repository(db)
        inv = eigener_beleg("sales_invoice", op[0], tenant_id, repo)
        if inv and inv.get("status") not in ("BEZAHLT", "STORNIERT"):
            inv["status"] = "BEZAHLT"
            save_to_store("sales_invoice", op[0], inv, repo)
    row = db.execute(text("""
        SELECT * FROM domain_shared.op_auszifferungen WHERE id = :id AND tenant_id = :tid
    """), {"id": ergebnis["auszifferung_id"], "tid": tenant_id}).fetchone()
    return SkontoAuszifferungOut(**{k: v for k, v in dict(row._mapping).items() if k in SkontoAuszifferungOut.model_fields})


@router.post("/{auszifferung_id}/stornieren", response_model=SkontoAuszifferungOut, summary="Auszifferung storniere", dependencies=[Depends(finance_write)])
def storniere_auszifferung(
    auszifferung_id: str,
    db=Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
):
    """Auszifferung stornieren - Zahlungsbuchung wird gegengebucht, der OP wieder geoeffnet (Z2, 08.12.2026)."""
    from app.services.finance_clearing_service import ClearingError, FinanceClearingService

    try:
        FinanceClearingService(db, tenant_id).storniere(auszifferung_id, bediener="op-auszifferung")
    except ClearingError as abgelehnt:
        meldung = str(abgelehnt)
        raise HTTPException(404 if "nicht gefunden" in meldung else 409 if "storniert" in meldung else 422,
                            meldung) from abgelehnt
    row = db.execute(text("""
        SELECT * FROM domain_shared.op_auszifferungen WHERE id = :id AND tenant_id = :tid
    """), {"id": auszifferung_id, "tid": tenant_id}).fetchone()
    return SkontoAuszifferungOut(**{k: v for k, v in dict(row._mapping).items() if k in SkontoAuszifferungOut.model_fields})
