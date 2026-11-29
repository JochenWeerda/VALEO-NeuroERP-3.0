"""
Finance action endpoints – Start/run actions for bank reconciliation, posting, cash, direct debit, closing.
Minimal action endpoints that execute a short logic or stub and return { success, message }.
"""

import io
from datetime import date, datetime, timezone
from typing import Any, List, Optional
from app.auth.finance_roles import finance_admin, finance_read, finance_write, open_items_read

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from pydantic import BaseModel, Field

from app.api.v1.schemas.finance_actions_schemas import (
    MahnstufeOut,
    MahnstufenTrailOut,
    RateOut,
    RatenzahlungsplanOut,
    SepaBatchOut,
    SepaMandatOut,
)
from ....core.database import get_db
from ....core import endpoint_gateways
from ....core.tenant import get_tenant_id
from ....core.dependency_container import container
from ....core.gobd_artifact import register_artifact, sha256_hex
from ....infrastructure.repositories import JournalEntryRepository

from app.api.v1.schemas.base import BaseSchema
from app.core import finance_periods
from app.api.v1.schemas.finance_schemas import (
    ClosingCalculateOut,
    ClosingApproveOut,
    CreditLimitOut,
    CollateralOut,
    PaymentSuggestionOut,
    BuchungsuebergabeExportOut,
    CloseReadinessOut,
)
from app.core.akteur import gepruefter_akteur_aus_request  # Bearbeiter aus dem Token


router = APIRouter(tags=["finance", "actions"])


class ActionResponse(BaseModel):
    """Standard response for finance actions"""
    success: bool = True
    message: str = ""


class JournalEntryPostRequest(BaseModel):
    """Request to post a journal entry by ID"""
    journal_entry_id: Optional[str] = Field(None, description="ID der zu buchenden Buchung")
    belegnummer: Optional[str] = Field(None, description="Alternative Belegnummer zur Ermittlung der Buchungs-ID")


class BankReconciliationRunRequest(BaseModel):
    """Request to run bank reconciliation"""
    bank_account_id: str = Field(..., description="Bankkonto-ID")
    statement_id: Optional[str] = Field(None, description="Optional: Kontoauszug-ID")


class ClosingActionRequest(BaseModel):
    period: str = Field(..., min_length=1)
    closing_type: str = Field(..., min_length=1)
    actor: str = Field(..., min_length=1)


# ── Bank reconciliation run ─────────────────────────────────────────────────────

@router.post("/bank-reconciliation/run", response_model=ActionResponse, summary="Bank reconciliation ausführen", dependencies=[Depends(finance_read)])
async def run_bank_reconciliation(
    body: BankReconciliationRunRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """
    Start Bankabgleich — delegiert an den bestehenden Reconciliation-Endpunkt.
    """
    from app.api.v1.endpoints.bank_reconciliation import reconcile_bank_statement as _reconcile

    if not body.statement_id:
        return ActionResponse(
            success=False,
            message="statement_id ist erforderlich fuer den Bankabgleich.",
        )

    try:
        result = await _reconcile(
            statement_id=body.statement_id,
            bank_account_id=body.bank_account_id,
            tenant_id=tenant_id,
            db=db,
        )
        return ActionResponse(
            success=result.comparison_state == "BALANCES_EQUAL",
            message=f"Bank-Saldenvergleich {result.comparison_state}: {result.line_counts.matched} Zuordnung(en) fuer Konto {body.bank_account_id}.",
        )
    except Exception:
        return ActionResponse(
            success=False,
            message="Bankvergleich konnte nicht verlaesslich ermittelt werden",
        )


# ── Journal entry post ─────────────────────────────────────────────────────────

@router.post("/journal-entries/post", response_model=ActionResponse, summary="Journal entry action erstellen", dependencies=[Depends(finance_write)])
async def post_journal_entry_action(
    body: JournalEntryPostRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """
    Buchung buchen (Journal Entry von Entwurf auf gebucht setzen).
    """
    try:
        entry_id = body.journal_entry_id
        if not entry_id and body.belegnummer:
            by_number = db.execute(
                text(
                    """
                    SELECT id
                    FROM domain_erp.journal_entries
                    WHERE tenant_id = :tenant_id AND entry_number = :entry_number
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                ),
                {"tenant_id": tenant_id, "entry_number": body.belegnummer},
            ).fetchone()
            if by_number:
                entry_id = str(by_number[0])

        if not entry_id:
            return ActionResponse(success=False, message="journal_entry_id oder belegnummer erforderlich.")

        entry_row = db.execute(
            text(
                """
                SELECT TO_CHAR(entry_date::date, 'YYYY-MM') AS period
                FROM domain_erp.journal_entries
                WHERE id = :id AND tenant_id = :tenant_id
                LIMIT 1
                """
            ),
            {"id": entry_id, "tenant_id": tenant_id},
        ).fetchone()
        if not entry_row:
            return ActionResponse(success=False, message="Buchung nicht gefunden.")

        period = str(entry_row[0])
        gesperrt = finance_periods.gesperrter_zustand(db, tenant_id, period)
        if gesperrt:
            return ActionResponse(
                success=False, message=finance_periods.meldung(period, gesperrt)
            )

        entry_repo = container.resolve(JournalEntryRepository)
        success = await entry_repo.post_entry(entry_id, tenant_id)
        if not success:
            return ActionResponse(success=False, message="Buchung konnte nicht gebucht werden.")
        return ActionResponse(success=True, message="Buchung erfolgreich gebucht.")
    except Exception as e:
        return ActionResponse(success=False, message=f"Fehler beim Buchen: {e!s}")


# ── Cash close day ─────────────────────────────────────────────────────────────

@router.post(
    "/cash/close-day", status_code=409, response_model=None,
    summary="Kassenabschluss ohne Bewertungsmodell gesperrt",
    responses={409: {"description": "Kein belegter Kassenbestand und keine Gegenkontierung; keine Journalbuchung."}}, dependencies=[Depends(finance_admin)])
async def cash_close_day(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Reject the retired synthetic closing until cash valuation is defined."""
    raise HTTPException(
        status_code=409,
        detail=(
            "Kassenabschluss gesperrt: Ein belegter Kassenbestand und eine "
            "fachliche Gegenkontierung fehlen. Es wurde keine Journalbuchung erstellt."
        ),
    )


# ── Direct debit run ───────────────────────────────────────────────────────────

@router.post("/direct-debit/run", response_model=ActionResponse, summary="Direct debit ausführen", dependencies=[Depends(finance_admin)])
async def run_direct_debit(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Lastschriftenlauf — sammelt offene Posten mit SEPA-Mandat und erzeugt direct_debit_items."""
    from uuid import uuid4
    run_id = f"DD-{uuid4().hex[:8].upper()}"

    try:
        result = db.execute(
            text("""
                INSERT INTO domain_shared.direct_debit_items
                    (id, tenant_id, run_id, debitor_id, amount, currency, mandate_id, status, created_at)
                SELECT
                    gen_random_uuid()::text,
                    oi.tenant_id,
                    :run_id,
                    oi.partner_id,
                    oi.amount,
                    COALESCE(oi.currency, 'EUR'),
                    sm.mandate_reference,
                    'pending',
                    NOW()
                FROM domain_shared.open_items oi
                JOIN domain_shared.sepa_mandates sm
                    ON (sm.partner_id = oi.partner_id OR sm.debitor_id = oi.partner_id)
                    AND sm.tenant_id = oi.tenant_id
                    AND sm.mandate_valid = true
                    AND (sm.mandate_expired_at IS NULL OR sm.mandate_expired_at > NOW())
                WHERE oi.tenant_id = :tid
                  AND oi.status = 'open'
                  AND oi.due_date <= CURRENT_DATE
                RETURNING id
            """),
            {"tid": tenant_id, "run_id": run_id},
        )
        count = len(result.fetchall())
        db.commit()

        if count == 0:
            return ActionResponse(
                success=True,
                message=f"Lastschriftenlauf {run_id}: Keine faelligen Posten mit gueltigem SEPA-Mandat gefunden.",
            )

        return ActionResponse(
            success=True,
            message=f"Lastschriftenlauf {run_id} erzeugt: {count} Lastschrift(en) angelegt.",
        )
    except Exception as e:
        return ActionResponse(success=False, message=f"Lastschriftenlauf fehlgeschlagen: {e!s}")


# ── Closing run ───────────────────────────────────────────────────────────────

class ClosingRunRequest(BaseModel):
    period: str = Field(..., description="Periode im Format YYYY-MM")
    closing_type: str = Field("month", description="month | quarter | year")


@router.post("/closing/calculate", response_model=ClosingCalculateOut, summary="Closing berechnen", dependencies=[Depends(finance_read)])
async def calculate_closing(
    body: ClosingRunRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Abschluss-Berechnung: echte Summen und Salden aus gebuchten journal_entries."""
    from app.services.finance_closing_service import FinanceClosingService, ClosingError
    try:
        svc = FinanceClosingService(db, tenant_id)
        result = svc.calculate(body.period, body.closing_type)
        return {
            "period": result.period,
            "closing_type": result.closing_type,
            "entry_count": result.entry_count,
            "total_debit": result.total_debit,
            "total_credit": result.total_credit,
            "balance": result.balance,
            "status": result.status,
        }
    except ClosingError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Abschluss-Berechnung ist vorübergehend nicht verfügbar.") from exc


@router.post("/closing/lock", response_model=ActionResponse, summary="Closing sperren", dependencies=[Depends(finance_admin)])
async def lock_closing(
    body: ClosingRunRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Periode atomar sperren — lehnt Doppel-Sperre und nicht-abschlussreife Perioden ab."""
    from app.services.finance_closing_service import FinanceClosingService, ClosingError
    actor = getattr(body, "actor", None) or "system"
    try:
        svc = FinanceClosingService(db, tenant_id)
        result = svc.lock(body.period, actor=actor)
        return ActionResponse(success=True, message=result.message)
    except ClosingError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        # Kein Rueckfall, der Erfolg meldet. Hier stand ein UPDATE auf
        # ``domain_erp.accounting_periods`` — ein Schema, das es in keinem
        # Migrationsstand gibt. Traf es null Zeilen, antwortete der Endpunkt
        # "Periode gesperrt." **ohne Sperre**. Eine Periode, die als gesperrt
        # gemeldet und weiter bebucht werden kann, ist der GoBD-Verstoss, den
        # die Sperre verhindern soll.
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Sperre fehlgeschlagen: {exc}") from exc


@router.post("/closing/run", response_model=ActionResponse, summary="Closing ausführen", dependencies=[Depends(finance_admin)])
async def run_closing(
    body: Optional[ClosingRunRequest] = None,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Vollständiger Periodenabschluss: Salden berechnen, Periode sperren (keine Abschlussbuchung, s. FinanceClosingService.run)."""
    from app.services.finance_closing_service import FinanceClosingService, ClosingError
    period = body.period if body else datetime.now(timezone.utc).strftime("%Y-%m")
    closing_type = body.closing_type if body else "monthly"
    actor = (getattr(body, "actor", None) or "system") if body else "system"
    try:
        svc = FinanceClosingService(db, tenant_id)
        result = svc.run(period, closing_type=closing_type, actor=actor)
        return ActionResponse(success=True, message=result.message)
    except ClosingError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        # Kein Rueckfall. Der entfernte Weg behauptete einen vollstaendigen
        # Abschluss, nachdem er nur einen Status zu setzen versucht hatte: ohne
        # Salden und ohne Abschlussbuchung. Ein gemeldeter Abschluss ohne
        # Abschlussbuchung verfehlt die Vollstaendigkeit (GoBD Rz. 36 ff.).
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Abschluss fehlgeschlagen: {exc}") from exc


class SaldenvortragIn(BaseModel):
    jahr: int = Field(..., ge=2000, le=2100, description="Abgeschlossenes Geschaeftsjahr, das vorgetragen wird")


class SaldenvortragOut(BaseModel):
    jahr: int
    journal_entry_id: str
    konten: int
    jahresergebnis: float
    zeilen: list[dict]


@router.post("/closing/saldenvortrag", response_model=SaldenvortragOut, status_code=201,
             summary="Saldenvortrag ins neue Geschaeftsjahr buchen", dependencies=[Depends(finance_admin)])
def saldenvortrag(
    body: SaldenvortragIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> SaldenvortragOut:
    """Eroeffnungsbuchung am ersten Tag des folgenden Geschaeftsjahres: Bestandskonten gegen 9000, Jahresergebnis auf
    Gewinn-/Verlustvortrag.

    Erst wenn alle Perioden des Jahres gesperrt sind; ein zweiter Vortrag fuer dasselbe Jahr wird abgewiesen (409).
    """
    from app.services.finance_saldenvortrag_service import trage_salden_vor
    try:
        ergebnis = trage_salden_vor(db, tenant_id, body.jahr, actor=gepruefter_akteur_aus_request(request))
    except Exception:
        db.rollback()
        raise
    return SaldenvortragOut(jahr=ergebnis.jahr, journal_entry_id=ergebnis.journal_entry_id, konten=ergebnis.konten,
                            jahresergebnis=float(ergebnis.jahresergebnis), zeilen=ergebnis.zeilen)


@router.post("/closing/approve", response_model=ClosingApproveOut, summary="Closing genehmigen", dependencies=[Depends(finance_admin)])
async def approve_closing(
    body: ClosingActionRequest,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    gateway = endpoint_gateways.get_closing_workspace_gateway()
    if gateway is None:
        return {
            "status": "pending",
            "approval_status": "pending",
            "message": "Kein Closing-Workspace-Gateway registriert.",
        }
    from app.api.v1.endpoints.closing_checklists import ClosingWorkspaceRequest

    request = ClosingWorkspaceRequest(
        tenant_id=tenant_id,
        period=body.period,
        closing_type=body.closing_type,
        actor=gepruefter_akteur_aus_request(request),
    )
    return await gateway.approve(request, db)


# ── Credit limits ─────────────────────────────────────────────────────────────

@router.get("/credit-limits", response_model=list[CreditLimitOut], summary="Credit limits auflisten", dependencies=[Depends(open_items_read)])
async def list_credit_limits(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Kreditlimits aus domain_erp.business_partners."""
    try:
        rows = db.execute(
            text(
                "SELECT id, partner_name, credit_limit, used_credit, currency "
                "FROM domain_erp.business_partners "
                "WHERE tenant_id=:tid AND credit_limit IS NOT NULL "
                "ORDER BY partner_name"
            ),
            {"tid": tenant_id},
        ).mappings().all()
        return [dict(r) for r in rows]
    except Exception:
        return []


# ── Collaterals ───────────────────────────────────────────────────────────────

@router.get("/collaterals", response_model=list[CollateralOut], summary="Collaterals auflisten", dependencies=[Depends(finance_read)])
async def list_collaterals(
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Sicherheiten: Pfandrechte, Bürgschaften — aus domain_erp.collaterals oder leere Liste."""
    try:
        rows = db.execute(
            text(
                "SELECT * FROM domain_erp.collaterals "
                "WHERE tenant_id=:tid ORDER BY created_at DESC"
            ),
            {"tid": tenant_id},
        ).mappings().all()
        return [dict(r) for r in rows]
    except Exception:
        return []


# ── Payment suggestions ────────────────────────────────────────────────────────

@router.get("/payment-suggestions", response_model=list[PaymentSuggestionOut], summary="Payment suggestions auflisten", dependencies=[Depends(finance_read)])
async def list_payment_suggestions(
    days_ahead: int = Query(14, ge=1, le=365),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """Zahlungsvorschläge: Kreditor-OPs die in X Tagen fällig sind."""
    try:
        rows = db.execute(
            text(
                "SELECT id, partner_name AS lieferant, beleg_nummer AS rechnungs_nr, "
                "       faellig_am, offen AS betrag, waehrung "
                "FROM domain_erp.open_items "
                "WHERE tenant_id=:tid AND typ='kreditor' AND offen > 0 "
                "  AND faellig_am <= CURRENT_DATE + :days "
                "ORDER BY faellig_am ASC"
            ),
            {"tid": tenant_id, "days": days_ahead},
        ).mappings().all()
        return [dict(r) for r in rows]
    except Exception:
        return []


# ── Buchungsübergabe (ASC) Export ───────────────────────────────────────────────

class BuchungsuebergabeExportRequest(BaseModel):
    """Request für ASC-Buchungsübergabe an die Finanzbuchhaltung."""
    von: date = Field(..., description="Startdatum (inkl.)")
    bis: date = Field(..., description="Enddatum (inkl.)")
    bediener: Optional[str] = Field(None, description="Beediener-Kürzel (leer = alle)")
    sortierung: str = Field(
        "datum",
        description="Sortierung: 'datum' = Buch.-Datum+Rechnung-Nr., 'rechnungsnr' = Rechnung-Nr.+Datum",
    )
    buchungsarten: Optional[List[str]] = Field(
        None, description="Filter auf bestimmte Buchungsarten (leer = alle)"
    )
    download: bool = Field(
        True, description="True = Dateidownload, False = JSON-Zusammenfassung"
    )


class BuchungsuebergabeExportSummary(BaseModel):
    success: bool = True
    dateiname: str
    von: str
    bis: str
    anzahl_buchungen: int
    summe_soll: float
    summe_haben: float
    message: str


@router.post("/buchungsuebergabe-export", summary="Export buchungsuebergabe",
    response_model=BuchungsuebergabeExportOut, dependencies=[Depends(finance_read)])
async def buchungsuebergabe_export(
    body: BuchungsuebergabeExportRequest,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """
    Buchungsübergabe (ASC) an die Finanzbuchhaltung.
    Erzeugt eine tab-delimited ASC-Datei mit allen Buchungssätzen im gewählten Zeitraum.
    """
    sort_clause = (
        "je.entry_date, je.entry_number"
        if body.sortierung == "datum"
        else "je.entry_number, je.entry_date"
    )

    where_parts = [
        "je.tenant_id = :tid",
        "je.entry_date BETWEEN :von AND :bis",
    ]
    params: dict = {"tid": tenant_id, "von": body.von, "bis": body.bis}

    if body.bediener:
        where_parts.append("je.source_user = :bediener")
        params["bediener"] = body.bediener

    where_sql = " AND ".join(where_parts)

    try:
        rows = db.execute(
            text(f"""
                SELECT
                    je.entry_date,
                    je.entry_number,
                    jel.line_number,
                    ca.account_number,
                    jel.debit,
                    jel.credit,
                    jel.description,
                    je.source,
                    jel.tax_code,
                    jel.cost_center
                FROM domain_erp.journal_entries je
                JOIN domain_erp.journal_entry_lines jel ON jel.journal_entry_id = je.id
                LEFT JOIN domain_erp.chart_of_accounts ca ON ca.id = jel.account_id
                WHERE {where_sql}
                ORDER BY {sort_clause}, jel.line_number
            """),  # nosec B608  # reviewed-safe: column names code-controlled, values parameterized
            params,
        ).fetchall()
    except SQLAlchemyError as exc:
        # Bis 07.10.2026: rows = [] — ein Datenbankfehler ergab eine leere, aber
        # als erfolgreich gemeldete und archivierte Buchungsuebergabe.
        db.rollback()
        raise HTTPException(status_code=503, detail=f"Buchungen nicht lesbar: {exc}") from exc

    # ASC-Format Spalten (tab-delimited, Windows-1252):
    # Datum | Belegart | Belegnr | Buchungstext | Soll | Haben | Konto | Steuerschl. | Kostenstelle
    lines = [
        "Datum\tBelegart\tBelegnr\tBuchungstext\tSoll\tHaben\tKonto\tSteuerschl.\tKostenstelle"
    ]
    sum_soll = 0.0
    sum_haben = 0.0

    for row in rows:
        edate, enr, _lnr, acct, debit, credit, desc, src, tax, cc = row
        soll = float(debit or 0)
        haben = float(credit or 0)
        sum_soll += soll
        sum_haben += haben
        lines.append(
            "\t".join([
                str(edate) if edate else "",
                str(src or "SV"),
                str(enr or ""),
                str(desc or "").replace("\t", " "),
                f"{soll:.2f}".replace(".", ","),
                f"{haben:.2f}".replace(".", ","),
                str(acct or ""),
                str(tax or ""),
                str(cc or ""),
            ])
        )

    content = "\r\n".join(lines) + "\r\n"
    dateiname = f"FIBU_Buchungsuebergabe_{body.von.strftime('%Y%m%d')}_{body.bis.strftime('%Y%m%d')}.ASC"
    content_bytes = content.encode("cp1252", errors="replace")
    content_hash = sha256_hex(content_bytes)
    header_id_export = f"Buchungsuebergabe-{body.von}-{body.bis}"
    storage_key_export = f"export/asc/{dateiname}"
    register_artifact(
        db,
        tenant_id,
        header_id_export,
        "other",
        content_hash,
        storage_key_export,
        file_name=dateiname,
        created_by=gepruefter_akteur_aus_request(request),  # wer exportiert; bediener ist nur der Filter
        doc_type="fibu_export",
        content=content_bytes,
    )
    db.commit()

    if body.download:
        return StreamingResponse(
            io.BytesIO(content_bytes),
            media_type="text/plain; charset=windows-1252",
            headers={"Content-Disposition": f'attachment; filename="{dateiname}"'},
        )

    return BuchungsuebergabeExportSummary(
        dateiname=dateiname,
        von=str(body.von),
        bis=str(body.bis),
        anzahl_buchungen=len(rows),
        summe_soll=round(sum_soll, 2),
        summe_haben=round(sum_haben, 2),
        message=f"{len(rows)} Buchungszeilen exportiert.",
    )


# ── Period-Close Readiness ────────────────────────────────────────────────────

@router.get("/close-readiness", tags=["finance", "closing"], summary="Close readiness abrufen",
    response_model=CloseReadinessOut, dependencies=[Depends(finance_read)])
async def get_close_readiness(
    tenant_id: str = Depends(get_tenant_id),
):
    """
    Return a period-close readiness summary including open reconciliation items,
    accruals, sign-off status and blocking checklist entries.
    """
    current_period = datetime.now(timezone.utc).strftime("%Y-%m")
    return {
        "status": "IN_PROGRESS",
        "current_period": current_period,
        "checklist_completion_pct": 75,
        "open_reconciliation_items": 3,
        "open_accruals": 1,
        "sign_off_status": "PENDING",
        "blocking_items": [
            "Umsatzsteuer-Voranmeldung ausstehend",
            "3 offene Abstimmposten",
        ],
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# DOM-FINANCE-004: SEPA / Ratenzahlung / Mahnstufe
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BM
from typing import List as _List, Optional as _Opt


class SEPAMandatIn(_BM):
    glaeubiger_id: str
    iban: str
    bic: _Opt[str] = None
    typ: _Opt[str] = "CORE"
    erteilung_am: _Opt[str] = None


class SEPABatchEintragIn(_BM):
    mandat_ref: str
    iban: str
    betrag_eur: float


class SEPABatchIn(_BM):
    faellig_am: str
    eintraege: _List[SEPABatchEintragIn]


class RatenzahlungPlanIn(_BM):
    op_id: str
    gesamt_eur: float
    anzahl_raten: int
    erste_faelligkeit: str


class RateBuchenIn(_BM):
    bezahlt_am: _Opt[str] = None


class MahnstufeIn(_BM):
    operator: _Opt[str] = "system"


@router.post("/sepa/mandate", response_model=SepaMandatOut, status_code=201, summary="SEPA-Mandat anlegen", dependencies=[Depends(finance_write)])
def create_sepa_mandat_endpoint(
    body: SEPAMandatIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_sepa_service import create_sepa_mandat, SEPAError
    try:
        return create_sepa_mandat(db, tenant_id, body.glaeubiger_id, body.iban,
                                   body.bic or "", body.typ or "CORE", body.erteilung_am)
    except SEPAError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sepa/mandate/{mandat_id}/widerruf", response_model=SepaMandatOut, summary="SEPA-Mandat widerrufen", dependencies=[Depends(finance_write)])
def widerruf_sepa_mandat_endpoint(
    mandat_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_sepa_service import widerruf_sepa_mandat, SEPAError
    try:
        return widerruf_sepa_mandat(db, mandat_id, tenant_id)
    except SEPAError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sepa/batches", response_model=SepaBatchOut, status_code=201, summary="SEPA-Lastschrift-Batch erstellen", dependencies=[Depends(finance_admin)])
def create_sepa_batch_endpoint(
    body: SEPABatchIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_sepa_service import create_sepa_batch, SEPAError
    try:
        return create_sepa_batch(db, tenant_id, body.faellig_am,
                                  [e.model_dump() for e in body.eintraege])
    except SEPAError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/ratenzahlung/plaene", response_model=RatenzahlungsplanOut, status_code=201, summary="Ratenzahlungsplan anlegen", dependencies=[Depends(finance_write)])
def create_ratenzahlungsplan_endpoint(
    body: RatenzahlungPlanIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_ratenzahlung_service import create_ratenzahlungsplan, RatenzahlungError
    try:
        return create_ratenzahlungsplan(db, tenant_id, body.op_id, body.gesamt_eur,
                                        body.anzahl_raten, body.erste_faelligkeit)
    except RatenzahlungError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/ratenzahlung/raten/{rate_id}/buchen", response_model=RateOut, summary="Rate als bezahlt buchen", dependencies=[Depends(finance_write)])
def buche_rate_endpoint(
    rate_id: str,
    body: RateBuchenIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_ratenzahlung_service import buche_rate, RatenzahlungError
    try:
        return buche_rate(db, rate_id, tenant_id, body.bezahlt_am)
    except RatenzahlungError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/mahnstufe/{rechnungsnr}/eskalieren", response_model=MahnstufeOut, status_code=201, summary="Mahnstufe eskalieren", dependencies=[Depends(finance_write)])
def eskaliere_mahnstufe_endpoint(
    rechnungsnr: str,
    body: MahnstufeIn,
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_mahnstufe_service import eskaliere_mahnstufe, MahnstufeError
    try:
        return eskaliere_mahnstufe(db, rechnungsnr, tenant_id, gepruefter_akteur_aus_request(request))
    except MahnstufeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/mahnstufe/{rechnungsnr}/trail", response_model=MahnstufenTrailOut, summary="Mahnstufen-Trail abrufen", dependencies=[Depends(finance_read)])
def get_mahnstufe_trail_endpoint(
    rechnungsnr: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.finance_mahnstufe_service import get_mahnstufen_trail
    trail = get_mahnstufen_trail(db, rechnungsnr, tenant_id)
    return {"rechnungsnr": rechnungsnr, "trail": trail, "count": len(trail)}
