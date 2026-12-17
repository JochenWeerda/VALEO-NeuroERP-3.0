"""Compliance API - DB-backed endpoints."""

from datetime import date, datetime
from typing import Optional
import logging
import csv
import io
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.akteur import gepruefter_akteur_aus_request
from app.core.tenant import get_tenant_id
from app.domains.operations.models import (
    ComplianceEintrag,
    ENNIMeldung,
    Charge,
    PCNMeldung,
    QSCheckEintrag,
    SaatgutNachbauEintrag,
    VVVOEintrag,
)
from app.services.compliance_service import (
    dt as _dt,
    pcn_to_dict as _pcn_to_dict,
    list_sales_deliveries as _list_sales_deliveries,
    extract_hazard_export_rows as _extract_hazard_export_rows,
    compute_nutrient_stream as _compute_nutrient_stream,
    build_lot_trace_report as _build_lot_trace_report,
    build_compliance_pdf_bytes as _build_compliance_pdf_bytes,
)

from app.api.v1.schemas.base import BaseSchema, TypedObjectOut
from pydantic import ConfigDict as _ConfigDict
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)


class ComplianceOut(BaseSchema):
    """Typed response schema for ComplianceOut endpoints (extra fields forwarded)."""
    model_config = _ConfigDict(extra="allow")


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/compliance", tags=["Compliance"])


@router.get("/cross-compliance", response_model=ComplianceOut, summary="Cross compliance auflisten")
async def list_cross_compliance(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    items = db.query(ComplianceEintrag).filter(ComplianceEintrag.tenant_id == tenant_id).all()
    payload = [
        {
            "id": i.id,
            "bereich": i.bereich,
            "anforderung": i.anforderung,
            "erfuellt": bool(i.erfuellt),
            "nachweis": i.nachweis,
            "frist": _dt(i.frist),
        }
        for i in items
    ]
    return {
        "items": payload,
        "total": len(payload),
        "erfuellt": sum(1 for i in payload if i["erfuellt"]),
        "offen": sum(1 for i in payload if not i["erfuellt"]),
    }


@router.get("/enni-meldungen", response_model=ComplianceOut, summary="Enni meldungen auflisten")
async def list_enni_meldungen(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    items = db.query(ENNIMeldung).filter(ENNIMeldung.tenant_id == tenant_id).all()
    return {
        "items": [
            {
                "id": i.id,
                "typ": i.typ,
                "betrieb": i.betrieb,
                "vvvo": i.vvvo,
                "datum": _dt(i.datum),
                "status": i.status,
                "naehrstoffe": {"n": i.naehrstoff_n, "p": i.naehrstoff_p, "k": i.naehrstoff_k},
            }
            for i in items
        ],
        "total": len(items),
    }


@router.get("/qs-checkliste", response_model=ComplianceOut, summary="Qs checkliste auflisten")
async def list_qs_checkliste(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    items = db.query(QSCheckEintrag).filter(QSCheckEintrag.tenant_id == tenant_id).all()
    payload = [
        {
            "id": i.id,
            "bereich": i.bereich,
            "pruefpunkt": i.pruefpunkt,
            "erfuellt": bool(i.erfuellt),
            "bemerkung": i.bemerkung,
            "geprueft_am": _dt(i.geprueft_am),
            "geprueftAm": _dt(i.geprueft_am),
        }
        for i in items
    ]
    return {
        "items": payload,
        "total": len(payload),
        "erfuellt": sum(1 for i in payload if i["erfuellt"]),
        "offen": sum(1 for i in payload if not i["erfuellt"]),
    }


@router.get("/sachkunde-register", response_model=ComplianceOut, summary="Sachkunde auflisten")
async def list_sachkunde(status: Optional[str] = Query(None), tenant_id: str = Depends(get_tenant_id),
                         db: Session = Depends(get_db)) -> dict:
    """Sicht auf das PSM-Sachkunderegister je Kunde (Schritt P1, 17.12.2026) in den bisherigen Feldnamen;
    gefuehrt wird es unter ``/stammdaten/psm-sachkunde`` und in der Kundenakte."""
    from app.services import psm_sachkunde

    zeilen = [z for z in psm_sachkunde.liste(db, tenant_id) if not status or z["status"] == status]

    def _tag(wert: Optional[date]) -> Optional[str]:
        return wert.isoformat() if wert else None

    return {
        "items": [
            {
                "id": z["id"], "kunde": z["kunde"], "kundennr": z["kundennr"], "inhaber": z["inhaber_name"],
                "nachweis_nr": z["nachweis_nr"], "nachweisNr": z["nachweis_nr"],
                "ausstellungsdatum": _tag(z["vorgelegt_am"]), "vorgelegt_am": _tag(z["vorgelegt_am"]),
                "gueltig_bis": _tag(z["wiedervorlage_am"]), "gueltigBis": _tag(z["wiedervorlage_am"]),
                "ausstellende_stelle": z["ausstellende_stelle"], "ausstellendeStelle": z["ausstellende_stelle"],
                "status": z["status"],
            }
            for z in zeilen
        ],
        "total": len(zeilen),
    }


@router.get("/saatgut-nachbau", response_model=ComplianceOut, summary="Saatgut nachbau auflisten")
async def list_saatgut_nachbau(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    items = db.query(SaatgutNachbauEintrag).filter(SaatgutNachbauEintrag.tenant_id == tenant_id).all()
    return {
        "items": [
            {
                "id": i.id,
                "betrieb": i.betrieb,
                "sorte": i.sorte,
                "kultur": i.kultur,
                "flaeche": i.flaeche,
                "erntejahr": i.erntejahr,
                "gebuehr": float(i.gebuehr or 0),
                "status": i.status,
            }
            for i in items
        ],
        "total": len(items),
    }


@router.get("/vvvo-register", response_model=ComplianceOut, summary="Vvvo auflisten")
async def list_vvvo(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    items = db.query(VVVOEintrag).filter(VVVOEintrag.tenant_id == tenant_id).all()
    return {
        "items": [
            {
                "id": i.id,
                "betriebsname": i.betriebsname,
                "vvvo": i.vvvo,
                "bundesland": i.bundesland,
                "tierart": i.tierart,
                "status": i.status,
                "letzte_aktualisierung": _dt(i.letzte_aktualisierung),
                "letzteAktualisierung": _dt(i.letzte_aktualisierung),
            }
            for i in items
        ],
        "total": len(items),
    }


@router.get("/report-pdf", summary="Compliance report pdf abrufen",
    response_model=ComplianceOut
)
async def get_compliance_report_pdf(
    inline: bool = Query(False, description="Vorschau im Browser (inline) statt Download"),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
) -> Response:
    """Liefert Compliance-Report als mehrseitiges PDF mit Zwischensummen und automatischen Seitenumbrüchen."""
    stats = await get_compliance_stats(tenant_id=tenant_id, db=db)
    cross_payload = await list_cross_compliance(tenant_id=tenant_id, db=db)
    cross_items = cross_payload.get("items", [])
    pdf_bytes = _build_compliance_pdf_bytes(stats, cross_items)
    disposition = "inline" if inline else "attachment"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="compliance-report.pdf"'},
    )


@router.get("/stats", response_model=ComplianceOut, summary="Compliance stats abrufen")
async def get_compliance_stats(tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db)) -> dict:
    total_checks = db.query(ComplianceEintrag).filter(ComplianceEintrag.tenant_id == tenant_id).count()
    fulfilled = db.query(ComplianceEintrag).filter(ComplianceEintrag.tenant_id == tenant_id).filter(ComplianceEintrag.erfuellt == True).count()  # noqa: E712
    enni_total = db.query(ENNIMeldung).filter(ENNIMeldung.tenant_id == tenant_id).count()
    enni_confirmed = db.query(ENNIMeldung).filter(ENNIMeldung.tenant_id == tenant_id).filter(ENNIMeldung.status == "bestaetigt").count()
    avg_n = db.query(ENNIMeldung).filter(ENNIMeldung.tenant_id == tenant_id).with_entities(ENNIMeldung.naehrstoff_n).all()
    avg_n_val = sum(float(x[0] or 0) for x in avg_n) / len(avg_n) if avg_n else 0

    return {
        "cross_compliance": {
            "total": total_checks,
            "erfuellt": fulfilled,
            "offen": total_checks - fulfilled,
            "quote": round((fulfilled / total_checks * 100) if total_checks else 0, 1),
        },
        "enni": {
            "total": enni_total,
            "bestaetigt": enni_confirmed,
            "in_bearbeitung": enni_total - enni_confirmed,
            "durchschnitt_n": round(avg_n_val, 1),
        },
        "generated_at": datetime.utcnow().isoformat(),
    }


@router.get("/exports/gefahrstoffdoku", response_model=ComplianceOut, summary="Gefahrstoffdoku exportieren")
async def export_gefahrstoffdoku(
    year: Optional[int] = Query(None, ge=2000, le=2100),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
) -> dict:
    deliveries = _list_sales_deliveries(db, tenant_id)
    rows = _extract_hazard_export_rows(deliveries, year=year)
    return {
        "year": year,
        "rows": rows,
        "total": len(rows),
        "generated_at": datetime.utcnow().isoformat(),
    }


@router.get("/exports/gefahrstoffdoku.csv", summary="Gefahrstoffdoku csv exportieren",
    response_model=ComplianceOut
)
async def export_gefahrstoffdoku_csv(
    year: Optional[int] = Query(None, ge=2000, le=2100),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
):
    payload = await export_gefahrstoffdoku(year=year, tenant_id=tenant_id, db=db)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Lieferschein",
            "Datum",
            "Lieferant",
            "Kunde",
            "Artikel",
            "BVL-Zulassungsnummer",
            "Gefahrhinweise",
            "SDB-Referenz",
            "Sachkunde-Status",
            "SDB mitgeliefert",
            "ADR Punkte",
            "Compliance",
        ]
    )
    for row in payload["rows"]:
        writer.writerow(
            [
                row.get("deliveryNumber"),
                row.get("deliveryDate"),
                row.get("supplierName"),
                row.get("customerId"),
                row.get("article"),
                row.get("bvlZulassungsnummer"),
                row.get("hazardHinweise"),
                row.get("sdsReference"),
                row.get("sachkundeStatus"),
                row.get("sdsMitgeliefert"),
                row.get("adrPunkte"),
                "ja" if row.get("compliant") else "nein",
            ]
        )
    filename = f"gefahrstoffdoku-{year}.csv" if year else "gefahrstoffdoku.csv"
    return StreamingResponse(
        io.BytesIO(buffer.getvalue().encode("utf-8-sig")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/exports/naehrstoffstrom", response_model=ComplianceOut, summary="Naehrstoffstrom exportieren")
async def export_naehrstoffstrom(
    year: int = Query(..., ge=2000, le=2100),
    tenant_id: str = Depends(get_tenant_id), db: Session = Depends(get_db),
) -> dict:
    deliveries = _list_sales_deliveries(db, tenant_id)
    data = _compute_nutrient_stream(deliveries, year=year)
    data["generated_at"] = datetime.utcnow().isoformat()
    return data


@router.get("/exports/naehrstoffstrom.csv", summary="Naehrstoffstrom csv exportieren",
    response_model=ComplianceOut
)
async def export_naehrstoffstrom_csv(
    year: int = Query(..., ge=2000, le=2100),
    db: Session = Depends(get_db),
):
    data = await export_naehrstoffstrom(year=year, db=db)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Jahr", data["year"]])
    writer.writerow(["Anzahl Lieferscheine", data["deliveryCount"]])
    writer.writerow(["Summe N (kg)", data["totalNutrientNKg"]])
    writer.writerow(["Summe P2O5 (kg)", data["totalNutrientP2o5Kg"]])
    writer.writerow([])
    writer.writerow(["Monat", "Lieferscheine", "N (kg)", "P2O5 (kg)"])
    for month, row in data.get("byMonth", {}).items():
        writer.writerow([month, row.get("deliveries", 0), row.get("n_kg", 0), row.get("p2o5_kg", 0)])
    filename = f"naehrstoffstrom-{year}.csv"
    return StreamingResponse(
        io.BytesIO(buffer.getvalue().encode("utf-8-sig")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/exports/chargen-trace/{lot_id}", response_model=ComplianceOut, summary="Chargen trace report exportieren")
async def export_chargen_trace_report(
    lot_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    lot = db.query(Charge).filter(
        Charge.tenant_id == tenant_id,
        (Charge.id == lot_id) | (Charge.chargen_id == lot_id),
    ).first()
    if not lot:
        return {"error": "lot not found", "lot_id": lot_id}
    deliveries = _list_sales_deliveries(db, tenant_id)
    report = _build_lot_trace_report(lot, deliveries)
    report["generated_at"] = datetime.utcnow().isoformat()
    return report


# ---------------------------------------------------------------------------
# Wave 23 AP4: Intrastat-Meldungen
# ---------------------------------------------------------------------------

# Intrastat liegt in ``endpoints/intrastat.py`` (``domain_compliance.intrastat_meldungen``). Bis 20.10.2026 standen
# hier Wege, die erfundene Beispielmeldungen anlegten (Mandant aus dem Body, Standard "demo-tenant"), sie ohne
# Mandantenfilter im Arbeitsspeicher listeten und jede Kennung als "gueltig" prueften.


# ── PCN-Meldungen (Product Classification Notification / UFI) ────────────────

import re as _re
_UFI_PATTERN = _re.compile(r"^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$")
_PCN_STATUS_VALUES = {"entwurf", "validiert", "eingereicht", "angenommen", "abgelehnt"}




@router.post("/pcn-meldungen", response_model=ComplianceOut, status_code=201, summary="Pcn meldung anlegen", dependencies=SCHREIBEN["QUALITAET"])
async def create_pcn_meldung(
    body: dict,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict:
    """
    Anlage einer neuen PCN-Meldung (Product Classification Notification) mit UFI.

    Validiert das UFI-Format (XXXX-XXXX-XXXX-XXXX) und legt die Meldung persistent an.
    Entspricht den Anforderungen der EU-Verordnung 2017/542 (CLP-Anhang VIII).
    """
    produktname = str(body.get("produktname", "")).strip()
    if not produktname:
        raise HTTPException(status_code=422, detail="produktname ist erforderlich.")

    ufi = str(body.get("ufi", "")).strip()
    if ufi and not _UFI_PATTERN.match(ufi):
        raise HTTPException(
            status_code=422,
            detail=f"Ungültiges UFI-Format '{ufi}'. Erwartet: XXXX-XXXX-XXXX-XXXX (A-Z, 0-9).",
        )

    pcn_status = str(body.get("pcnStatus", "entwurf")).strip() or "entwurf"
    if pcn_status not in _PCN_STATUS_VALUES:
        raise HTTPException(
            status_code=422,
            detail=f"pcnStatus muss einer von {sorted(_PCN_STATUS_VALUES)} sein.",
        )

    meldung = PCNMeldung(
        id=f"PCN-{uuid4().hex[:12].upper()}",
        produktname=produktname,
        ufi=ufi or None,
        cas_nummern=body.get("cas_nummern") or None,
        gefahrenklassen=body.get("gefahrenklassen") or [],
        verwendungskategorie=body.get("verwendungskategorie") or None,
        pcn_status=pcn_status,
        tenant_id=tenant_id,
    )
    # Bis 20.10.2026 meldete ein gescheitertes Speichern Erfolg und hielt die Meldung nur im Arbeitsspeicher
    # (nach einem Neustart verloren). Eine PCN-Meldung (CLP-Anhang VIII) ist gespeichert oder nicht angelegt.
    try:
        db.add(meldung)
        db.commit()
        db.refresh(meldung)
    except Exception as exc:
        db.rollback()
        logger.error("PCN-Meldung konnte nicht gespeichert werden: %s", exc, exc_info=True)
        raise HTTPException(status_code=503, detail="PCN-Meldung konnte nicht gespeichert werden.") from exc

    return _pcn_to_dict(meldung)


@router.get("/pcn-meldungen", response_model=ComplianceOut, summary="Pcn meldungen auflisten")
async def list_pcn_meldungen(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> dict:
    """Liste aller PCN-Meldungen (tenant-isoliert, paginiert)."""
    base_q = (
        db.query(PCNMeldung)
        .filter(PCNMeldung.tenant_id == tenant_id)
        .order_by(PCNMeldung.created_at.desc())
    )
    total = base_q.count()
    rows = base_q.offset(skip).limit(limit).all()
    meldungen = [_pcn_to_dict(m) for m in rows]
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "meldungen": meldungen,
        "items": meldungen,
        "schema_version": 1,
    }


# ── EUDR (EU Deforestation Regulation) ───────────────────────────────────────

@router.get("/eudr", response_model=ComplianceOut, summary="Eudr status abrufen")
async def get_eudr_status(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """EUDR-Stand aus dem Sorgfaltserklaerungsregister.

    Bis zum 01.10.2026 las dieser Weg ``domain_inventory.lots`` — eine Tabelle
    ohne Migration, deren Spalten ``eudr_compliant``/``origin_country`` es
    nirgends gibt. Jeder Lesefehler lief in ``except: ... = 0``, und daraus
    wurde ``status: "KONFORM"`` mit ``deforestation_risk: "NIEDRIG"``: behauptete
    Konformitaet, die nie geprueft wurde — bei einem Inverkehrbringungsverbot
    nach Art. 3/4 der Verordnung (EU) 2023/1115 die gefaehrlichste Antwort.

    Jetzt kommt der Stand aus dem Register, der Mandant aus dem Kopf, und ein
    Lesefehler ist ein 503. Ein leeres Register ist ``OHNE_ERKLAERUNG`` — nicht
    ``KONFORM``: "nichts erfasst" ist kein Nachweis.

    Chargenbezogene Kennzeichnung aus `lot_eudr_erklaerungen`, siehe
    ``docs/quality-assurance/eudr-sorgfaltserklaerung-20261001.md``."""
    from app.api.v1.endpoints.eudr_register import registerstand

    stand = registerstand(tenant_id=tenant_id, db=db)
    riskant = int(stand["risiko_nicht_vernachlaessigbar"])
    unbewertet = int(stand["ohne_risikobewertung"])
    return {
        "status": stand["status"],
        "last_check": stand["stand_am"],
        "due_diligence_statements": stand["erklaerungen_gesamt"],
        "statements_submitted": stand["erklaerungen_eingereicht"],
        "statements_draft": stand["erklaerungen_entwurf"],
        "statements_unassessed": unbewertet,
        "origin_countries": stand["produktionslaender"],
        "commodities": stand["rohstoffe"],
        # Abgeleitet aus dem, was bewertet wurde — nicht aus dem Fehlen von
        # Daten. Ein leeres Register und unbewertete Erklaerungen sind ein
        # offenes Risiko, kein niedriges: "nichts geprueft" ist keine Entlastung.
        "deforestation_risk": (
            "HOCH"
            if riskant > 0
            else (
                "UNBEKANNT"
                if (unbewertet > 0 or int(stand["erklaerungen_gesamt"]) == 0)
                else "NIEDRIG"
            )
        ),
        # Art. 4: Eine relevante Charge ohne Nachweis darf nicht in Verkehr.
        "lots_relevant": stand["chargen_relevant"],
        "lots_covered": stand["chargen_nachgewiesen"],
        "lots_open": stand["chargen_offen"], "open_quantity_kg": stand["offene_menge_kg"],
        "next_report_due": None,
    }


# ── USTVA (Umsatzsteuer-Voranmeldung) ────────────────────────────────────────

@router.get("/ustva", response_model=ComplianceOut, summary="Ustva status abrufen")
async def get_ustva_status(
    periode: Optional[str] = Query(None, description="Meldezeitraum z.B. 2026-03 oder 2026-Q1"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """UStVA-Stand des Zeitraums: Zahlen aus dem Hauptbuch (``app.finance.ustva``), Uebermittlung aus der Anmeldung.

    Bis 27.10.2026 stand hier ``EINGEREICHT``, sobald der Zeitraum keine Buchungsentwuerfe hatte — ohne dass
    irgendetwas uebermittelt war; der Mandant kam aus ``?tenant_id=`` mit ``default`` als Rueckfall, und ein
    Lesefehler wurde zu Nullen. Uebermittelt ist jetzt nur, was mit ELSTER-Transferticket festgehalten ist.
    """
    from datetime import timezone

    from sqlalchemy import text as _text
    from sqlalchemy.exc import SQLAlchemyError

    from app.finance.ustva import abgabefrist, berechne

    current_period = periode or datetime.now(timezone.utc).strftime("%Y-%m")
    try:
        stand = berechne(db, tenant_id, current_period)
        anmeldung = db.execute(
            _text("""
                SELECT status, elster_transferticket, submitted_at
                FROM domain_erp.vat_returns
                WHERE tenant_id = :tid AND period = :period
                ORDER BY (status = 'submitted') DESC, updated_at DESC
                LIMIT 1
            """),
            {"tid": tenant_id, "period": current_period},
        ).mappings().first()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="UStVA-Stand ist vorübergehend nicht verfügbar.") from exc

    alle = stand.gebuchte_buchungen + stand.offene_entwuerfe
    readiness = 100 if alle == 0 else int(100 * stand.gebuchte_buchungen / alle)
    uebermittelt = bool(anmeldung and anmeldung["status"] == "submitted")
    if uebermittelt:
        status = "UEBERMITTELT"
    elif stand.offene_entwuerfe == 0 and not stand.klaerungen:
        status = "BEREIT"
    else:
        status = "IN_VORBEREITUNG"
    return {
        "periode": current_period,
        "status": status,
        "readiness_pct": readiness,
        "steuerliche_bemessungsgrundlage": float(stand.umsatz_netto),
        "ust_soll": float(stand.umsatzsteuer),
        "vorsteuer": float(stand.vorsteuer),
        "zahllast": float(stand.zahllast),
        "offene_positionen": stand.offene_entwuerfe,
        "klaerungen": stand.klaerungen,
        "anmeldung_status": anmeldung["status"] if anmeldung else None,
        "elster_uebermittlung": "UEBERMITTELT" if uebermittelt else "NICHT_UEBERMITTELT",
        "elster_transferticket": anmeldung["elster_transferticket"] if uebermittelt else None,
        "deadline": abgabefrist(current_period).isoformat(),
        "deadline_hinweis": "10. Tag nach Ablauf des Zeitraums, Wochenende verschoben; ohne Dauerfristverlängerung und Feiertage.",
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }

# ── BVL-Umsatzmeldung (Pflanzenschutzmittel) ────────────────────────────────

@router.get("/bvl-umsaetze", response_model=list[ComplianceOut], summary="Bvl umsaetze abrufen")
async def get_bvl_umsaetze(
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_tenant_id),
) -> list:
    """
    PSM-Umsaetze fuer BVL-Meldung aggregieren.
    Liefert Wirkstoffe mit Absatzmengen aus Lagerbewegungen/Rechnungen.
    """
    from sqlalchemy import text
    tid = tenant_id
    try:
        rows = db.execute(
            text("""
                SELECT a.name AS wirkstoff,
                       COALESCE(SUM(sm.quantity), 0) AS menge,
                       COALESCE(a.unit, 'kg') AS einheit
                FROM domain_inventory.inventory_stock_movements sm
                JOIN domain_inventory.articles a ON a.id = sm.article_id
                WHERE sm.tenant_id = :tid
                  AND sm.movement_type = 'out'
                  AND a.pflanzenschutzmittel
                  AND EXTRACT(YEAR FROM sm.movement_date) = EXTRACT(YEAR FROM CURRENT_DATE) - 1
                GROUP BY a.name, a.unit
                ORDER BY menge DESC
            """),
            {"tid": tid},
        ).fetchall()
        return [{"wirkstoff": r[0], "menge": float(r[1]), "einheit": r[2]} for r in rows]
    except Exception as exc:
        # Bis 27.10.2026 lieferte ein Fehler (die Abfrage nannte die fehlende Spalte article_group) still eine leere
        # Meldung; eine leere BVL-Meldung ist von "keine PSM verkauft" nicht zu unterscheiden.
        logger.exception("BVL-Umsaetze konnten nicht ermittelt werden")
        raise HTTPException(status_code=500, detail="BVL-Umsaetze konnten nicht ermittelt werden") from exc


# ── COMP-SPERR-001: Artikelsperre ─────────────────────────────────────────────
# Ein Dienst (app/services/compliance_artikel_sperre.py): Zustand in artikel_sperren, Geschichte im Audit, beides in einer
# Transaktion. Die Wege unter /artikel/{id}/sperre... (DOM-COMPLIANCE-004) fuehren in denselben Dienst.

from pydantic import BaseModel as _BaseModel


class ArtikelSperreIn(_BaseModel):
    artikel_id: str
    sperrgrund: str   # NACHBAUPFLICHT | FUTTERMITTELRECHT | ZULASSUNG_ABGELAUFEN | MYKOTOXIN | QUALITAET | MANUELL
    gesperrt_bis: Optional[date] = None   # None = unbegrenzt
    bemerkung: Optional[str] = None
    nachweis_ref: Optional[str] = None


class ArtikelFreigabeIn(_BaseModel):
    bemerkung: Optional[str] = None
    nachweis_ref: Optional[str] = None


def _sperre_aus(zeile: dict) -> dict:
    return {"id": str(zeile["id"]), "artikel_id": str(zeile["artikel_id"]), "sperrgrund": zeile["sperrgrund"],
            "gesperrt_bis": zeile["gesperrt_bis"].isoformat() if zeile.get("gesperrt_bis") else None,
            "bemerkung": zeile.get("bemerkung"),
            "gesperrt_am": zeile["gesperrt_am"].isoformat() if zeile.get("gesperrt_am") else None}


def _sperren(db: Session, tenant_id: str, artikel_id: str, body: ArtikelSperreIn | None, request: Request,
             sperrgrund: str, bemerkung: Optional[str], nachweis_ref: Optional[str]) -> dict:
    from app.core.exceptions import ValidationFailedError
    from app.services import compliance_artikel_sperre as artikel_sperre

    try:
        zeile = artikel_sperre.sperren(db, tenant_id, artikel_id, sperrgrund=sperrgrund,
                                       gesperrt_bis=body.gesperrt_bis if body else None, bemerkung=bemerkung,
                                       nachweis_ref=nachweis_ref, akteur=gepruefter_akteur_aus_request(request))
        db.commit()
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**_sperre_aus(zeile), "status": "AKTIV"}


def _aufheben(db: Session, tenant_id: str, artikel_id: str, request: Request, *, storno: bool,
              bemerkung: Optional[str], nachweis_ref: Optional[str]) -> dict:
    from app.core.exceptions import ValidationFailedError
    from app.services import compliance_artikel_sperre as artikel_sperre

    try:
        artikel_sperre.aufheben(db, tenant_id, artikel_id, storno=storno, bemerkung=bemerkung,
                                nachweis_ref=nachweis_ref, akteur=gepruefter_akteur_aus_request(request))
        db.commit()
    except ValidationFailedError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"artikel_id": artikel_id, "status": "AUFGEHOBEN", "aktion": "STORNO" if storno else "FREIGABE"}


@router.post("/artikel-sperre", response_model=TypedObjectOut, status_code=201, summary="Artikel sperren (COMP-SPERR-001)", dependencies=SCHREIBEN["QUALITAET"])
async def sperre_artikel(
    body: ArtikelSperreIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Sperrt den Artikel mit Grund und optionaler Befristung. Gesperrte Artikel bietet die Belegauswahl nicht an,
    und die Positionsvorbelegung lehnt sie ab."""
    return _sperren(db, tenant_id, body.artikel_id, body, request, body.sperrgrund, body.bemerkung,
                    body.nachweis_ref)


@router.get("/artikel-sperre/{artikel_id}", response_model=TypedObjectOut, summary="Artikel-Sperrstatus prüfen")
async def get_artikel_sperre(
    artikel_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Wirksame Sperre des Artikels (abgelaufene Befristung zaehlt nicht)."""
    from app.services import compliance_artikel_sperre as artikel_sperre

    zeile = artikel_sperre.aktive_sperre(db, tenant_id, artikel_id)
    if not zeile:
        return {"artikel_id": artikel_id, "gesperrt": False, "sperrgrund": None}
    return {**_sperre_aus(zeile), "gesperrt": True}


@router.delete("/artikel-sperre/{artikel_id}", response_model=TypedObjectOut, summary="Artikel freigeben", dependencies=SCHREIBEN["QUALITAET"])
async def freigabe_artikel(
    artikel_id: str,
    body: ArtikelFreigabeIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Hebt die Sperre auf (Grund entfallen)."""
    return _aufheben(db, tenant_id, artikel_id, request, storno=False, bemerkung=body.bemerkung,
                     nachweis_ref=body.nachweis_ref)


@router.get("/artikel-sperren", response_model=TypedObjectOut, summary="Alle aktiven Artikel-Sperren auflisten")
async def list_artikel_sperren(
    sperrgrund: Optional[str] = Query(None),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Alle wirksamen Sperren; abgelaufene Befristungen zaehlen nicht."""
    from app.services import compliance_artikel_sperre as artikel_sperre

    items = [_sperre_aus(z) for z in artikel_sperre.liste(db, tenant_id, sperrgrund)]
    return {"items": items, "count": len(items)}


# ---------------------------------------------------------------------------
# DOM-COMPLIANCE-004: PCN-Lifecycle / VVVO-Sachkunde / Sperre-Audit
# Mandant aus der geprueften Anmeldung (get_tenant_id), Bearbeiter aus dem Token. Bis 19.10.2026 kamen sie aus
# dem Kopf X-Tenant-ID (Rueckfall "default") und aus dem Feld "operator" im Body.
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BaseModel
from typing import Optional as _Optional


class PCNTransitionIn(_BaseModel):
    new_status: str
    reason: _Optional[str] = None


class PCNWithdrawIn(_BaseModel):
    grund: str


class VVVOPruefungIn(_BaseModel):
    pruefung_am: str


class SperreIn(_BaseModel):
    grund: str
    nachweis_ref: _Optional[str] = None


class FreigabeIn(_BaseModel):
    nachweis_ref: _Optional[str] = None
    bemerkung: _Optional[str] = None


class SperreStornoIn(_BaseModel):
    grund: str


@router.post("/pcn-meldungen/{meldung_id}/transition", response_model=ComplianceOut, summary="PCN-Status wechseln", dependencies=SCHREIBEN["QUALITAET"])
def transition_pcn_meldung(
    meldung_id: str,
    body: PCNTransitionIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.compliance_pcn_lifecycle_service import transition_pcn_status, PCNError
    try:
        return transition_pcn_status(db, meldung_id, tenant_id, body.new_status,
                                      gepruefter_akteur_aus_request(request), body.reason)
    except PCNError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/pcn-meldungen/{meldung_id}/withdraw", response_model=ComplianceOut, summary="PCN-Meldung zurückziehen", dependencies=SCHREIBEN["QUALITAET"])
def withdraw_pcn(
    meldung_id: str,
    body: PCNWithdrawIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.compliance_pcn_lifecycle_service import withdraw_pcn_meldung, PCNError
    try:
        return withdraw_pcn_meldung(db, meldung_id, tenant_id, body.grund, gepruefter_akteur_aus_request(request))
    except PCNError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/vvvo/faellige-pruefungen", response_model=ComplianceOut, summary="Fällige VVVO-Prüfungen listen")
def list_vvvo_faellig(
    within_days: int = Query(30),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.compliance_vvvo_sachkunde_service import list_faellige_vvvo_pruefungen
    items = list_faellige_vvvo_pruefungen(db, tenant_id, within_days)
    return {"items": items, "count": len(items)}


@router.post("/vvvo/{vvvo_id}/pruefung", response_model=ComplianceOut, summary="VVVO-Prüfung aktualisieren", dependencies=SCHREIBEN["QUALITAET"])
def update_vvvo_pruefung(
    vvvo_id: str,
    body: VVVOPruefungIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.compliance_vvvo_sachkunde_service import berechne_naechste_vvvo_pruefung, VVVOError
    try:
        return berechne_naechste_vvvo_pruefung(db, vvvo_id, tenant_id, body.pruefung_am, gepruefter_akteur_aus_request(request))
    except VVVOError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/sachkunde/ablaufend", response_model=ComplianceOut, summary="Ablaufende Sachkunde-Zertifikate")
def list_sachkunde_ablaufend(
    within_days: int = Query(30),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.compliance_vvvo_sachkunde_service import list_ablaufende_sachkunde
    items = list_ablaufende_sachkunde(db, tenant_id, within_days)
    return {"items": items, "count": len(items)}


@router.post("/artikel/{artikel_id}/sperre", response_model=ComplianceOut, summary="Artikel sperren (Audit-Trail)", dependencies=SCHREIBEN["QUALITAET"])
def sperre_artikel_audit(
    artikel_id: str,
    body: SperreIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Derselbe Dienst wie POST /artikel-sperre; ``grund`` ist ein Sperrgrund oder Freitext (dann MANUELL)."""
    from app.services.compliance_artikel_sperre import SPERRGRUENDE

    code = body.grund.strip().upper()
    sperrgrund, bemerkung = (code, None) if code in SPERRGRUENDE else ("MANUELL", body.grund)
    return _sperren(db, tenant_id, artikel_id, None, request, sperrgrund, bemerkung, body.nachweis_ref)


@router.post("/artikel/{artikel_id}/freigabe", response_model=ComplianceOut, summary="Artikel freigeben (Audit-Trail)", dependencies=SCHREIBEN["QUALITAET"])
def freigabe_artikel_audit(
    artikel_id: str,
    body: FreigabeIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    return _aufheben(db, tenant_id, artikel_id, request, storno=False, bemerkung=body.bemerkung,
                     nachweis_ref=body.nachweis_ref)


@router.post("/artikel/{artikel_id}/sperre-storno", response_model=ComplianceOut, summary="Artikelsperre stornieren", dependencies=SCHREIBEN["QUALITAET"])
def storno_artikel_sperre(
    artikel_id: str,
    body: SperreStornoIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    return _aufheben(db, tenant_id, artikel_id, request, storno=True, bemerkung=body.grund, nachweis_ref=None)


@router.get("/artikel/{artikel_id}/sperre-audit", response_model=ComplianceOut, summary="Sperre-Audit-Trail abrufen")
def get_artikel_sperre_audit(
    artikel_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services import compliance_artikel_sperre as artikel_sperre

    trail = artikel_sperre.geschichte(db, tenant_id, artikel_id)
    return {"artikel_id": artikel_id, "trail": trail, "count": len(trail)}
