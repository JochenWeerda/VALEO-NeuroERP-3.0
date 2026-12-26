"""Beschaffungs-Abgleich / 3-Wege-Match (DOM-PROC-004).

Bestellung ↔ Wareneingang (Basis; Rechnungs-Stufe folgt). Read-only: Mengen-/
Wertabweichung und Lücken je Bestellung sichtbar machen.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import get_tenant_id
from app.api.v1.schemas.procurement_match_schemas import (
    AutoMatchOut,
    FollowUpListOut,
    FollowUpOut,
    MatchOut,
    MatchRecordOut,
    MatchResultListOut,
    MatchReviewRow,
    OrderPickerListOut,
    RueckforderungOut,
    RechnungspruefungOut,
    ThreeWayMatchOut,
    WareneingangOut,
)
from app.services.procurement_match_service import ProcurementMatchService, betrag_text
from app.api.v1.schemas.base import TypedObjectOut
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)
from app.core.akteur import gepruefter_akteur_aus_request  # Bearbeiter aus dem Token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/procurement", tags=["procurement", "einkauf"])


class FollowUpIn(BaseModel):
    bestellnummer: str = Field(..., min_length=1)
    action_type: str = Field(..., description="nachforderung | reklamation | eskalation | freigabe")
    grund: str = Field(..., min_length=3)
    ausnahme_code: Optional[str] = None
    created_by: Optional[str] = None


class RueckforderungIn(BaseModel):
    grund: str = Field(..., min_length=5, max_length=500)


@router.get("/match/orders", response_model=OrderPickerListOut, summary="Bestellungen mit Match-Übersicht (Picker)")
def list_orders(
    limit: int = Query(50, ge=1, le=500),
    skip: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return {"items": ProcurementMatchService(db, tenant_id).list_orders(limit=limit, skip=skip)}


@router.get("/match", response_model=MatchOut, summary="3-Wege-Match je Bestellung (Bestellung ↔ Wareneingang)")
def match(
    bestellung: str = Query(..., description="Bestellnummer oder -ID"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return ProcurementMatchService(db, tenant_id).match(bestellung)


@router.get("/match/three-way", response_model=ThreeWayMatchOut, summary="3-Wege-Match inkl. Eingangsrechnung")
def match_three_way(
    bestellung: str = Query(..., description="Bestellnummer oder -ID"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return ProcurementMatchService(db, tenant_id).match_three_way(bestellung)


_SCHWERE = {"info": "Hinweis", "warnung": "Warnung", "blocker": "Sperre"}


@router.get("/match/orders/{entity_id}/review", response_model=list[MatchReviewRow], summary="Prüfdetails zur Bestellung")
def review_order_match(
    entity_id: str,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> list[MatchReviewRow]:
    result = ProcurementMatchService(db, tenant_id).match_three_way(entity_id)
    if not result["found"]:
        raise HTTPException(404, "Bestellung nicht gefunden.")
    value = result["three_way"]
    rows = [
        MatchReviewRow(art="Bestellung", bezug=result["bestellnummer"], netto=value["bestellt_wert"]),
        MatchReviewRow(art="Gelieferter Wert", bezug=result["bestellnummer"], netto=value["geliefert_wert"]),
        MatchReviewRow(art="Fakturierter Wert", bezug=result["bestellnummer"], netto=value["fakturiert_netto"],
                       abweichung_pct=value["abweichung_pct"]),
    ]
    rows.extend(MatchReviewRow(
        art="Bestellposition", bezug=str(item.get("artikel_nr") or item["pos_nr"]),
        hinweis=item.get("bezeichnung"), bestellt=item["bestellt"], geliefert=item["geliefert"],
        offen=item["offen"], einheit=item.get("einheit"), abweichung_pct=item["abweichung_pct"],
    ) for item in result["positionen"])
    rows.extend(MatchReviewRow(art="Wareneingang", bezug=item["gr_number"], hinweis=item.get("lieferschein"))
                for item in result["wareneingaenge"])
    rows.extend(MatchReviewRow(art="Eingangsrechnung", bezug=item["rechnungsnummer"], netto=item["gesamt_netto"],
                               hinweis=item.get("zugeordneter_lieferschein") or item.get("quelle"))
                for item in result["rechnungen"])
    rows.extend(MatchReviewRow(
        art="Rechnungsposition", bezug=f"{row['rechnung']} / {row.get('rechnungsposition') or '—'}",
        netto=row.get("fakturiert"), abweichung_pct=row.get("abweichung_pct"),
        hinweis=(f"Bestellposition {row['bestellposition']}, erwarteter Nettowert {betrag_text(row['bezug'])}"
                 + (f" ({row['umrechnung']})" if row.get("umrechnung") else "")
                 if row.get("bezug") is not None else f"Nicht prüfbar: {row.get('grund') or 'Grund unbekannt'}"),
    ) for row in result["positionswerte"])
    # EK-07-Browserabnahme 26.12.2026: die Maske zeigte den internen Schluessel ("warnung") als Bezug.
    rows.extend(MatchReviewRow(art="Abweichung", bezug=_SCHWERE.get(str(item.get("schwere")), "Hinweis"),
                               hinweis=item.get("text"))
                for item in result["ausnahmen"])
    # EK-07 26.12.2026: was zurueckzufordern ist und welche Eingangsgutschriften es zur Bestellung schon gibt.
    forderung = result.get("rueckforderung") or {}
    rows.extend(MatchReviewRow(art="Rückforderung", bezug=f"{z['rechnung']} / {z['rechnungsposition']}",
                               netto=z["betrag_netto"], hinweis=z["text"])
                for z in forderung.get("positionen") or [])
    rows.extend(MatchReviewRow(art="Rückforderung", bezug="Hinweis", hinweis=h) for h in forderung.get("hinweise") or [])
    rows.extend(MatchReviewRow(art="Eingangsgutschrift", bezug=g["belegnummer"], netto=g["betrag_netto"],
                               hinweis=f"zu {g['rechnung']}, {_GUTSCHRIFT_STATUS.get(g['status'], g['status'])}")
                for g in result.get("rueckforderungen") or [])
    return rows


_GUTSCHRIFT_STATUS = {"draft": "Entwurf", "open": "freigegeben", "posted": "gebucht", "cancelled": "storniert",
                      "reversed": "storniert"}


@router.get("/match/follow-up", response_model=FollowUpListOut, summary="Folgeaktionen je Bestellung (append-only)")
def list_follow_ups(
    bestellung: str = Query(..., description="Bestellnummer"),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    return {
        "items": ProcurementMatchService(db, tenant_id).list_follow_ups(bestellung),
    }


@router.post("/match/follow-up", response_model=FollowUpOut, summary="Folgeaktion erfassen (append-only)", status_code=201, dependencies=SCHREIBEN["EINKAUF"])
def create_follow_up(
    body: FollowUpIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    service = ProcurementMatchService(db, tenant_id)
    try:
        return service.create_follow_up(
            bestellnummer=body.bestellnummer,
            action_type=body.action_type,
            grund=body.grund,
            ausnahme_code=body.ausnahme_code,
            created_by=gepruefter_akteur_aus_request(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=f"Folgeaktion konnte nicht gespeichert werden: {exc}") from exc


class MatchToleranceIn(BaseModel):
    # Ohne Angabe gilt die Vorgabe des Lieferanten, sonst der Standard (Menge 2 %, Wert 1 %) - EK-07 26.12.2026.
    qty_tolerance_pct: Optional[float] = Field(default=None, ge=0, le=50)
    price_tolerance_pct: Optional[float] = Field(default=None, ge=0, le=50)


class AutoMatchIn(MatchToleranceIn):
    bestellnummer: str = Field(..., min_length=1)
    po_id: Optional[str] = None
    gr_id: Optional[str] = None
    ap_invoice_id: Optional[str] = None
    matched_by: Optional[str] = None


def _decimal_from(value: Any) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _sum_position_value(positionen: list[dict[str, Any]], field: str) -> Decimal:
    return sum((_decimal_from(pos.get(field)) for pos in positionen), Decimal("0"))


def _max_abs_position_delta_pct(positionen: list[dict[str, Any]]) -> Decimal:
    deltas = [_decimal_from(pos.get("abweichung_pct")).copy_abs() for pos in positionen]
    return max(deltas, default=Decimal("0"))


@router.post("/match/auto", response_model=AutoMatchOut, summary="PROC-3WM-001: 3-Wege-Match ausführen und Ergebnis persistieren", status_code=201, dependencies=SCHREIBEN["EINKAUF"])
def auto_match_and_persist(
    body: AutoMatchIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    """Führt den 3-Wege-Match aus und speichert das Ergebnis in procurement_match_results."""
    from sqlalchemy import text

    actor = gepruefter_akteur_aus_request(request)
    if body.matched_by is not None and body.matched_by != actor:
        raise HTTPException(422, "Der angegebene Bearbeiter entspricht nicht der Anmeldung.")
    service = ProcurementMatchService(db, tenant_id)
    result = service.match_three_way(body.bestellnummer)
    if not result.get("found", False):
        raise HTTPException(status_code=404, detail=result.get("detail") or "Bestellung nicht gefunden")

    three_way = result.get("three_way", {})
    positionen = result.get("positionen") or []
    invoices = result.get("rechnungen") or []
    goods_receipts = result.get("wareneingaenge") or []
    po_id = result["bestellung_id"]
    # Der Abgleich umfasst die gesamte Bestellung. Die vorhandenen Einzel-ID-Spalten
    # dürfen bei mehreren Belegen nicht stellvertretend auf einen davon zeigen.
    receipt_ids = sorted({str(row["id"]) for row in goods_receipts})
    invoice_ids = sorted({str(row["id"]) for row in invoices})
    gr_id = receipt_ids[0] if len(receipt_ids) == 1 else None
    invoice_id = invoice_ids[0] if len(invoice_ids) == 1 else None
    for supplied, resolved in ((body.po_id, po_id), (body.gr_id, gr_id), (body.ap_invoice_id, invoice_id)):
        if supplied is not None and supplied != resolved:
            raise HTTPException(422, "Die angegebene Beleg-ID entspricht nicht eindeutig der geprüften Belegkette.")
    qty_delta_pct = _max_abs_position_delta_pct(positionen)
    positionswerte = result.get("positionswerte") or []
    value_delta_pct = max(
        _decimal_from(three_way.get("abweichung_pct")).copy_abs(), _max_abs_position_delta_pct(positionswerte),
    )
    from app.services.procurement_match_service import abgleichstoleranz

    vorgabe = abgleichstoleranz(db, tenant_id, result.get("lieferant_id"))
    toleranz_menge = body.qty_tolerance_pct if body.qty_tolerance_pct is not None else vorgabe["menge_pct"]
    toleranz_wert = body.price_tolerance_pct if body.price_tolerance_pct is not None else vorgabe["wert_pct"]
    toleranzquelle = "eingabe" if body.qty_tolerance_pct is not None or body.price_tolerance_pct is not None \
        else vorgabe["quelle"]
    qty_tolerance_pct = _decimal_from(toleranz_menge)
    price_tolerance_pct = _decimal_from(toleranz_wert)

    missing_context: list[str] = []
    if not goods_receipts:
        missing_context.append("Wareneingang")
    if not invoices:
        missing_context.append("Eingangsrechnung")
    if any(row["status"] == "nicht_pruefbar" for row in positionswerte):
        missing_context.append("Vergleichbarer Rechnungspositionswert")

    qty_ok = qty_delta_pct <= qty_tolerance_pct
    value_ok = value_delta_pct <= price_tolerance_pct
    if missing_context:
        match_status = "PENDING"
    elif qty_ok and value_ok:
        match_status = "MATCH_OK"
    else:
        match_status = "MISMATCH"

    discrepancy_parts: list[str] = []
    if missing_context:
        discrepancy_parts.append(f"Offen: {', '.join(missing_context)} fehlt")
    if not qty_ok:
        discrepancy_parts.append(f"Mengenabweichung {qty_delta_pct}% > Toleranz {qty_tolerance_pct}%")
    if not value_ok:
        discrepancy_parts.append(f"Wertabweichung {value_delta_pct}% > Toleranz {price_tolerance_pct}%")
    ausnahmen = result.get("ausnahmen") or []
    if ausnahmen:
        discrepancy_parts.extend(a.get("text", "") for a in ausnahmen[:3] if a.get("text"))
    discrepancy = "; ".join(discrepancy_parts) or None

    try:
        from app.core.uuid7 import uuid7
        match_id = str(uuid7())
        match_id = db.execute(
            text("""
                INSERT INTO domain_procurement.procurement_match_results
                    (id, tenant_id, po_id, gr_id, ap_invoice_id, wareneingang_ids, eingangsrechnung_ids, match_status,
                     qty_po, qty_gr, qty_ap, price_po, price_ap,
                     qty_tolerance_pct, price_tolerance_pct,
                     discrepancy_reason, matched_by, matched_at)
                VALUES (:id, :tid, :po_id, :gr_id, :ap_id, :receipt_ids, :invoice_ids, :status,
                        :qty_po, :qty_gr, :qty_ap, :price_po, :price_ap,
                        :qty_tol, :price_tol, :discr, :by, NOW())
                RETURNING id
            """),
            {
                "id": match_id, "tid": tenant_id,
                "po_id": po_id, "gr_id": gr_id, "ap_id": invoice_id,
                "receipt_ids": receipt_ids, "invoice_ids": invoice_ids,
                "status": match_status,
                "qty_po": _sum_position_value(positionen, "bestellt"),
                "qty_gr": _sum_position_value(positionen, "geliefert"),
                "qty_ap": None,
                "price_po": three_way.get("bestellt_wert"),
                "price_ap": three_way.get("fakturiert_netto"),
                "qty_tol": toleranz_menge,
                "price_tol": toleranz_wert,
                "discr": discrepancy, "by": actor,
            },
        ).scalar_one()
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(503, "Match-Ergebnis konnte nicht gespeichert werden.") from exc

    return {
        "match_id": match_id,
        "wareneingang_ids": receipt_ids,
        "eingangsrechnung_ids": invoice_ids,
        "match_status": match_status,
        "drei_wege_abgeglichen": match_status == "MATCH_OK",
        "discrepancy_reason": discrepancy,
        "tolerance_check": {
            "qty_delta_pct": float(qty_delta_pct),
            "qty_tolerance_pct": toleranz_menge,
            "qty_ok": qty_ok,
            "value_delta_pct": float(value_delta_pct),
            "price_tolerance_pct": toleranz_wert,
            "tolerance_source": toleranzquelle,
            "value_ok": value_ok,
            "missing_context": missing_context,
        },
        "detail": result,
    }


@router.post("/match/orders/{entity_id}/record", response_model=MatchRecordOut, status_code=201,
             summary="Abgleich der ausgewählten Bestellung speichern", dependencies=SCHREIBEN["EINKAUF"])
def record_order_match(
    entity_id: str,
    body: MatchToleranceIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> MatchRecordOut:
    result = auto_match_and_persist(AutoMatchIn(
        bestellnummer=entity_id, po_id=entity_id, **body.model_dump(),
    ), request, db, tenant_id)
    labels = {"MATCH_OK": "Abgeglichen", "MISMATCH": "Abweichung festgestellt", "PENDING": "Belege fehlen"}
    return MatchRecordOut(**result, summary=labels[result["match_status"]])


class LieferantenToleranzIn(BaseModel):
    menge_pct: float = Field(ge=0, le=50)
    wert_pct: float = Field(ge=0, le=50)
    begruendung: str = Field(min_length=5, max_length=500)


class LieferantenToleranzOut(BaseModel):
    summary: Optional[str] = None
    partner_id: Optional[str] = None
    menge_pct: float
    wert_pct: float
    quelle: str
    begruendung: Optional[str] = None
    geaendert_von: Optional[str] = None
    geaendert_am: Optional[str] = None


@router.get("/match/suppliers/{partner_id}/tolerance", response_model=LieferantenToleranzOut,
            summary="Abgleichstoleranz des Lieferanten (oder Standard)")
def get_supplier_tolerance(
    partner_id: str,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    from app.services.procurement_match_service import abgleichstoleranz

    return abgleichstoleranz(db, tenant_id, partner_id)


@router.put("/match/suppliers/{partner_id}/tolerance", response_model=LieferantenToleranzOut,
            summary="Abgleichstoleranz des Lieferanten festlegen", dependencies=SCHREIBEN["EINKAUF"])
def put_supplier_tolerance(
    partner_id: str,
    body: LieferantenToleranzIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    from app.services.procurement_match_service import setze_abgleichstoleranz

    from app.services.procurement_match_service import _menge

    try:
        ergebnis = setze_abgleichstoleranz(db, tenant_id, partner_id, menge_pct=Decimal(str(body.menge_pct)),
                                           wert_pct=Decimal(str(body.wert_pct)), begruendung=body.begruendung,
                                           akteur=gepruefter_akteur_aus_request(request))
    except ValueError as exc:  # geprueft vor jedem Schreiben - nichts zurueckzurollen
        raise HTTPException(404, str(exc)) from exc
    # Browserabnahme 26.12.2026: statt "Ausgefuehrt." sagt die Meldung, was jetzt gilt.
    ergebnis["summary"] = (f"Abgleichstoleranz gespeichert: Menge {_menge(ergebnis['menge_pct'])} %, "
                           f"Wert {_menge(ergebnis['wert_pct'])} %")
    return ergebnis


@router.get("/match/results", response_model=MatchResultListOut, summary="Gespeicherte Match-Ergebnisse abrufen")
def list_match_results(
    po_id: Optional[str] = Query(None),
    match_status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    from sqlalchemy import text
    filters = ["tenant_id = :tid"]
    params: dict = {"tid": tenant_id, "limit": limit}
    if po_id:
        filters.append("po_id = :po_id")
        params["po_id"] = po_id
    if match_status:
        filters.append("match_status = :status")
        params["status"] = match_status
    where = " AND ".join(filters)
    rows = db.execute(
        text(f"SELECT * FROM domain_procurement.procurement_match_results WHERE {where} ORDER BY created_at DESC LIMIT :limit"),  # nosec B608  # reviewed-safe: where fragments are code-controlled, values parameterized
        params,
    ).mappings().all()
    return {"items": [dict(r) for r in rows]}


@router.post("/match/orders/{entity_id}/rueckforderung", response_model=RueckforderungOut, status_code=201,
             summary="Rueckforderung an den Lieferanten als Eingangsgutschrift erfassen (ungebucht)",
             dependencies=SCHREIBEN["EINKAUF"])
def record_order_claim(
    entity_id: str,
    body: RueckforderungIn,
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict[str, Any]:
    """EK-07 26.12.2026: ersetzt ``/match/ers`` (ERS-Gutschrift aus dem Abgleich, ohne Maske, ohne Beleg)."""
    from app.core.exceptions import ConflictError, DomainError, EntityNotFoundError

    try:
        ergebnis = ProcurementMatchService(db, tenant_id).rueckforderung_erfassen(
            bestellnummer=entity_id, grund=body.grund, akteur=gepruefter_akteur_aus_request(request))
    except ConflictError as exc:
        db.rollback()
        raise HTTPException(409, str(exc)) from exc
    except EntityNotFoundError as exc:
        db.rollback()
        raise HTTPException(404, str(exc)) from exc
    except (ValueError, DomainError) as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    nummern = ", ".join(b["belegnummer"] for b in ergebnis["belege"])
    ergebnis["summary"] = (f"Eingangsgutschrift {nummern} besteht bereits" if ergebnis["bereits_erfasst"]
                           else f"Eingangsgutschrift {nummern} erfasst (noch nicht gebucht)")
    return ergebnis


# ---------------------------------------------------------------------------
# DOM-PROC-004: Bestellung-Lifecycle / Wareneingang / Rechnungsprüfung
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BM
from typing import Optional as _Opt


class BestellungTransitionIn(_BM):
    new_status: str
    operator: _Opt[str] = "system"
    reason: _Opt[str] = None


class WareneingangIn(_BM):
    menge_erhalten: float
    einheit: str
    lager_id: str
    operator: _Opt[str] = "system"
    qs_status: _Opt[str] = "AUSSTEHEND"


class QSUpdateIn(_BM):
    qs_status: str
    operator: _Opt[str] = "system"


class RechnungspruefungIn(_BM):
    rechnungs_nr: str
    rechnungs_betrag_eur: float
    bestell_preis_eur: float
    we_menge: float
    schwelle_pct: _Opt[float] = 3.0


class RechnungsFreigabeIn(_BM):
    entscheidung: str
    operator: str
    grund: _Opt[str] = None


# SPEC-P1-06: Der Service liefert `SELECT *` ueber die Legacy-Tabelle
# domain_procurement.proc_purchase_orders, deren Spaltenbreite je Installation
# abweicht (die Migration legt sie nur additiv mit id/tenant_id/status an). Ein
# striktes response_model wuerde dort Felder still verwerfen, deshalb
# TypedObjectOut: es ist in OpenAPI ein getyptes Objekt, laesst dank
# extra="allow" aber jedes zusaetzliche Feld unveraendert durch. Ein
# domaenenspezifisches Schema kann folgen, sobald die Tabelle ein verbindliches
# Schema hat.
@router.post("/bestellungen/{bestellung_id}/transition", response_model=TypedObjectOut, summary="Bestellungs-Status wechseln", dependencies=SCHREIBEN["EINKAUF"])
def bestellung_transition_endpoint(
    bestellung_id: str,
    body: BestellungTransitionIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.proc_bestellung_lifecycle_service import transition_bestellung_status, BestellungLifecycleError
    try:
        return transition_bestellung_status(db, bestellung_id, tenant_id, body.new_status,
                                             gepruefter_akteur_aus_request(request), body.reason)
    except BestellungLifecycleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/bestellungen/{bestellung_id}/wareneingang", response_model=WareneingangOut, status_code=201, summary="Wareneingang buchen", dependencies=SCHREIBEN["EINKAUF"])
def buche_wareneingang_endpoint(
    bestellung_id: str,
    body: WareneingangIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.proc_wareneingang_service import buche_wareneingang, WareneingangError
    try:
        return buche_wareneingang(db, bestellung_id, tenant_id, body.menge_erhalten,
                                   body.einheit, body.lager_id, gepruefter_akteur_aus_request(request),
                                   body.qs_status or "AUSSTEHEND")
    except WareneingangError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/wareneingaenge/{we_id}/qs", response_model=WareneingangOut, summary="QS-Status eines Wareneingangs aktualisieren", dependencies=SCHREIBEN["EINKAUF"])
def update_we_qs_endpoint(
    we_id: str,
    body: QSUpdateIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.proc_wareneingang_service import update_qs_status, WareneingangError
    try:
        return update_qs_status(db, we_id, tenant_id, body.qs_status, gepruefter_akteur_aus_request(request))
    except WareneingangError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/bestellungen/{bestellung_id}/rechnungspruefung", response_model=RechnungspruefungOut, status_code=201, summary="Rechnungsprüfung (3-Wege-Match)", dependencies=SCHREIBEN["EINKAUF"])
def rechnungspruefung_endpoint(
    bestellung_id: str,
    body: RechnungspruefungIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.proc_rechnungspruefung_service import pruefe_rechnung, RechnungspruefungError
    try:
        return pruefe_rechnung(db, bestellung_id, tenant_id, body.rechnungs_nr,
                                body.rechnungs_betrag_eur, body.bestell_preis_eur,
                                body.we_menge, body.schwelle_pct or 3.0)
    except RechnungspruefungError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/rechnungspruefungen/{pruefung_id}/freigabe", response_model=RechnungspruefungOut, summary="Rechnungsprüfung manuell freigeben", dependencies=SCHREIBEN["EINKAUF"])
def rechnungsfreigabe_endpoint(
    pruefung_id: str,
    body: RechnungsFreigabeIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.proc_rechnungspruefung_service import freigabe_rechnungspruefung, RechnungspruefungError
    try:
        return freigabe_rechnungspruefung(db, pruefung_id, tenant_id, body.entscheidung,
                                           gepruefter_akteur_aus_request(request), body.grund)
    except RechnungspruefungError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
