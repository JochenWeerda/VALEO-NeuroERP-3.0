"""
Financial Reports API
FIBU-REP-01: Standardreports (Bilanz/GuV/BWA) Backend-Integration

Alle Zahlen kommen aus ``app.finance.jahresabschluss`` (Buchungsperiode, Kontoart). Ein Lesefehler ist 503, nie ein
leerer Bericht.
"""

import io
import logging
import re
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.schemas.base import TypedObjectOut
from app.api.v1.schemas.financial_reports_schemas import FinancialReportsOut
from app.auth.finance_roles import finance_read
from app.core.tenant import get_tenant_id  # Mandant aus dem Token (bis 27.10.2026 ?tenant_id=system)
from app.finance.jahresabschluss import NULL, GuV, Kontosaldo, bilanz, guv, jahresbeginn

from ....core.database import get_db

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/financial-reports", tags=["finance", "reports"])

_PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _parse_period_yyyy_mm(period: str) -> Tuple[int, int]:
    """Require YYYY-MM; raise 400 on invalid input (fail-closed)."""
    if not period or not _PERIOD_RE.fullmatch(period):
        raise HTTPException(
            status_code=400,
            detail="period must be YYYY-MM (e.g. 2026-03)",
        )
    year_s, month_s = period.split("-", 1)
    return int(year_s), int(month_s)


def _period_end_date(period: str) -> date:
    year, month = _parse_period_yyyy_mm(period)
    return date(year, month, monthrange(year, month)[1])


class BalanceSheetItem(BaseModel):
    """Balance sheet item"""
    account_number: str
    account_name: str
    account_type: str  # ASSET, LIABILITY, EQUITY
    balance: Decimal
    parent_account: Optional[str] = None
    level: int = 0


class BalanceSheet(BaseModel):
    """Balance sheet report"""
    period: str
    as_of_date: date
    assets: List[BalanceSheetItem]
    liabilities: List[BalanceSheetItem]
    equity: List[BalanceSheetItem]
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal
    #: Saldo der Erfolgskonten seit Jahresbeginn, im Eigenkapital enthalten, bis der Saldenvortrag ihn bucht.
    current_year_result: Decimal = Decimal("0.00")
    is_balanced: bool


class ProfitLossItem(BaseModel):
    """Profit & Loss statement item"""
    account_number: str
    account_name: str
    account_type: str  # REVENUE, EXPENSE
    amount: Decimal
    parent_account: Optional[str] = None
    level: int = 0


class ProfitLoss(BaseModel):
    """Profit & Loss statement"""
    period: str
    revenue: List[ProfitLossItem]
    expenses: List[ProfitLossItem]
    total_revenue: Decimal
    total_expenses: Decimal
    net_income: Decimal


class BWAItem(BaseModel):
    """BWA (Betriebswirtschaftliche Auswertung) item"""
    position: str
    description: str
    current_period: Decimal
    previous_period: Decimal
    year_to_date: Decimal
    percentage: Decimal


class BWA(BaseModel):
    """BWA (Betriebswirtschaftliche Auswertung) report"""
    period: str
    items: List[BWAItem]
    total_revenue: Decimal
    total_costs: Decimal
    net_result: Decimal


def _nicht_verfuegbar(db: Session, bericht: str, exc: Exception) -> HTTPException:
    """Ein Bericht, der nicht gelesen werden kann, ist nicht verfuegbar - nie leer (bis 29.11.2026 kam ein leerer)."""
    db.rollback()
    logger.error("%s: Datenbankfehler: %s", bericht, exc)
    return HTTPException(status_code=503, detail=f"{bericht} ist vorübergehend nicht verfügbar.")


def _bilanzposten(konto: Kontosaldo, vorzeichen: int) -> BalanceSheetItem:
    return BalanceSheetItem(account_number=konto.nummer, account_name=konto.name, account_type=konto.art.upper(),
                            balance=konto.saldo * vorzeichen)


def _guv_posten(konto: Kontosaldo, vorzeichen: int) -> ProfitLossItem:
    return ProfitLossItem(account_number=konto.nummer, account_name=konto.name, account_type=konto.art.upper(),
                          amount=konto.saldo * vorzeichen)


def _lies_guv(db: Session, tenant_id: str, von: str, bis: str) -> GuV:
    try:
        return guv(db, tenant_id, von, bis)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "GuV", exc) from exc


def _profit_loss(stand: GuV, period: str) -> ProfitLoss:
    return ProfitLoss(period=period,
                      revenue=[_guv_posten(k, -1) for k in stand.erloese],
                      expenses=[_guv_posten(k, 1) for k in stand.aufwendungen],
                      total_revenue=stand.summe_erloese, total_expenses=stand.summe_aufwendungen,
                      net_income=stand.ergebnis)


@router.get("/balance-sheet", response_model=BalanceSheet, summary="Bilanz zum Periodenende",
            dependencies=[Depends(finance_read)])
async def get_balance_sheet(
    period: str = Query(..., description="Buchungsperiode (YYYY-MM)"),
    as_of_date: Optional[date] = Query(None, description="Stichtag (Vorgabe: Ende der Periode)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db)
):
    """Bilanz zum Ende der Periode: Bestandskonten seit Beginn des Geschaeftsjahres (Eroeffnungsbuchung eingeschlossen)
    und das laufende Jahresergebnis im Eigenkapital (``app.finance.jahresabschluss``)."""
    _parse_period_yyyy_mm(period)
    if not as_of_date:
        as_of_date = _period_end_date(period)
    try:
        stand = bilanz(db, tenant_id, period)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "Bilanz", exc) from exc
    eigenkapital = [_bilanzposten(k, -1) for k in stand.eigenkapital]
    if stand.jahresergebnis != NULL:
        eigenkapital.append(BalanceSheetItem(account_number="", account_name="Jahresergebnis (laufendes Jahr)",
                                             account_type="EQUITY", balance=stand.jahresergebnis))
    return BalanceSheet(
        period=period,
        as_of_date=as_of_date,
        assets=[_bilanzposten(k, 1) for k in stand.aktiva],
        liabilities=[_bilanzposten(k, -1) for k in stand.fremdkapital],
        equity=eigenkapital,
        total_assets=stand.summe_aktiva,
        total_liabilities=stand.summe_fremdkapital,
        total_equity=stand.summe_eigenkapital,
        current_year_result=stand.jahresergebnis,
        is_balanced=stand.ausgeglichen,
    )


@router.get("/balance-sheet/ausweis", response_model=TypedObjectOut,
            summary="Bilanzausweis nach freigegebenen Berichtszuordnungen (fest, Wechselkonto, brutto je Personenkonto)",
            dependencies=[Depends(finance_read)])
def get_balance_sheet_ausweis(
    period: str = Query(..., description="Buchungsperiode (YYYY-MM)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Positionen je Berichtscode mit Anteilen je Konto und Personenkonto (Drilldown), Klaerungen und
    Abschlussfaehigkeit (``app.finance.bilanzausweis``). Die Buchungen bleiben unveraendert."""
    from app.finance.bilanzausweis import bilanzausweis

    _parse_period_yyyy_mm(period)
    try:
        return bilanzausweis(db, tenant_id, period).als_dict()
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "Bilanzausweis", exc) from exc


@router.get("/profit-loss", response_model=ProfitLoss, summary="Gewinn- und Verlustrechnung",
            dependencies=[Depends(finance_read)])
async def get_profit_loss(
    period: str = Query(..., description="Buchungsperiode (YYYY-MM), bis einschliesslich"),
    from_period: Optional[str] = Query(None, description="Ab Periode (YYYY-MM); Vorgabe: dieselbe Periode"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db)
):
    """GuV der Perioden ``from_period`` bis ``period``; Erloese und Aufwand nach der Kontoart."""
    _parse_period_yyyy_mm(period)
    von = from_period or period
    _parse_period_yyyy_mm(von)
    return _profit_loss(_lies_guv(db, tenant_id, von, period), period)


def _anteil(betrag: Decimal, umsatz: Decimal) -> Decimal:
    return (betrag / umsatz * 100).quantize(Decimal("0.01")) if umsatz > 0 else Decimal("0.00")


@router.get("/bwa", response_model=BWA, summary="Betriebswirtschaftliche Auswertung",
            dependencies=[Depends(finance_read)])
async def get_bwa(
    period: str = Query(..., description="Buchungsperiode (YYYY-MM)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db)
):
    """BWA: Periode, Vorperiode und aufgelaufenes Geschaeftsjahr (erste Periode des Geschaeftsjahres bis Periode).

    Materialaufwand sind die Konten der Kategorie Wareneinsatz; alles andere ist sonstiger Aufwand. Eine eigene
    Personalzeile gibt es nicht, weil der Kontenplan Personalaufwand nicht kennzeichnet - die Kontonummer sagt es
    je Kontenrahmen anders (bis 29.11.2026 galt "beginnt mit 6").
    """
    jahr, monat = _parse_period_yyyy_mm(period)
    vorperiode = f"{jahr - 1}-12" if monat == 1 else f"{jahr}-{monat - 1:02d}"
    aktuell = _lies_guv(db, tenant_id, period, period)
    vorher = _lies_guv(db, tenant_id, vorperiode, vorperiode)
    try:
        ab = jahresbeginn(db, tenant_id, period)
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "BWA", exc) from exc
    jahr_bisher = _lies_guv(db, tenant_id, ab, period)
    umsatz = aktuell.summe_erloese

    def zeile(position: str, text_: str, wert) -> BWAItem:
        return BWAItem(position=position, description=text_, current_period=wert(aktuell),
                       previous_period=wert(vorher), year_to_date=wert(jahr_bisher),
                       percentage=_anteil(wert(aktuell), umsatz))

    items = [
        zeile("1", "Umsatzerlöse", lambda g: g.summe_erloese),
        zeile("2", "Materialaufwand", lambda g: g.materialaufwand),
        zeile("3", "Sonstiger Aufwand", lambda g: g.summe_aufwendungen - g.materialaufwand),
        zeile("4", "Ergebnis", lambda g: g.ergebnis),
    ]
    return BWA(period=period, items=items, total_revenue=umsatz, total_costs=aktuell.summe_aufwendungen,
               net_result=aktuell.ergebnis)


@router.get("/drilldown", response_model=list[FinancialReportsOut], summary="Report drilldown abrufen", dependencies=[Depends(finance_read)])
async def get_report_drilldown(
    account_number: str = Query(..., description="Account number to drill into"),
    period: str = Query(..., description="Accounting period (YYYY-MM)"),
    tenant_id: str = Depends(get_tenant_id),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """
    FIBU-REP-02: Drilldown - list journal entry lines for an account in a period.
    """
    _parse_period_yyyy_mm(period)
    try:
        rows = db.execute(
            text("""
                SELECT jel.id, jel.journal_entry_id, jel.account_id, jel.debit_amount, jel.credit_amount,
                       jel.description, jel.reference, je.entry_number, je.entry_date,
                       je.description AS entry_description
                FROM domain_erp.journal_entry_lines jel
                JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id
                JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id
                WHERE coa.tenant_id = :tenant_id AND coa.account_number = :account
                  AND je.tenant_id = :tenant_id AND je.status IN ('posted', 'reversed')
                  AND je.period = :period
                ORDER BY je.entry_date DESC, je.entry_number
                LIMIT :lim
            """),
            {
                "tenant_id": tenant_id,
                "account": account_number,
                "period": period,
                "lim": limit,
            },
        ).fetchall()
        return [
            {
                "line_id": str(r[0]),
                "journal_entry_id": str(r[1]),
                "debit": float(r[3]) if r[3] else 0,
                "credit": float(r[4]) if r[4] else 0,
                "description": r[5],
                "reference": r[6],
                "entry_number": r[7],
                "entry_date": r[8].isoformat() if r[8] else None,
                "entry_description": r[9],
            }
            for r in rows
        ]
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "Drilldown", exc) from exc


def _report_to_rows(report_type: str, data: Any) -> List[List[str]]:
    """Flatten report data to rows for Excel/PDF table."""
    rows = [[f"Bericht: {report_type}", f"Periode: {getattr(data, 'period', '')}"]]
    if hasattr(data, "assets") and hasattr(data, "liabilities"):
        rows.append(["Aktiva", "", ""])
        for item in data.assets:
            rows.append([item.account_number, item.account_name, str(item.balance)])
        rows.append(["Summe Aktiva", "", str(data.total_assets)])
        rows.append(["Passiva", "", ""])
        for item in data.liabilities:
            rows.append([item.account_number, item.account_name, str(item.balance)])
        for item in getattr(data, "equity", []):
            rows.append([item.account_number, item.account_name, str(item.balance)])
        rows.append(["Summe Passiva", "", str(data.total_liabilities + data.total_equity)])
    elif hasattr(data, "revenue") and hasattr(data, "expenses"):
        rows.append(["Erlöse", "", ""])
        for item in data.revenue:
            rows.append([item.account_number, item.account_name, str(item.amount)])
        rows.append(["Summe Erlöse", "", str(data.total_revenue)])
        rows.append(["Aufwendungen", "", ""])
        for item in data.expenses:
            rows.append([item.account_number, item.account_name, str(item.amount)])
        rows.append(["Summe Aufwendungen", "", str(data.total_expenses)])
        rows.append(["Jahresüberschuss/-fehlbetrag", "", str(data.net_income)])
    elif hasattr(data, "items"):
        rows.append(["Position", "Beschreibung", "Aktuelle Periode", "Vorperiode", "Jahr", "%"])
        for item in data.items:
            rows.append([
                getattr(item, "position", ""),
                getattr(item, "description", ""),
                str(getattr(item, "current_period", "")),
                str(getattr(item, "previous_period", "")),
                str(getattr(item, "year_to_date", "")),
                str(getattr(item, "percentage", "")),
            ])
        rows.append(["", "", str(data.total_revenue), "", str(data.net_result), ""])
    return rows


@router.get("/export/{report_type}", summary="Report exportieren",
    response_model=FinancialReportsOut, dependencies=[Depends(finance_read)])
async def export_report(
    report_type: str,
    period: str = Query(..., description="Accounting period (YYYY-MM)"),
    format: str = Query("pdf", description="Export format (pdf, excel)"),
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    """
    Export financial report as PDF or Excel. Falls back to JSON if format is 'json'.
    """
    _parse_period_yyyy_mm(period)
    try:
        if report_type == "balance-sheet":
            data = await get_balance_sheet(period=period, as_of_date=None, tenant_id=tenant_id, db=db)
        elif report_type == "profit-loss":
            data = await get_profit_loss(period=period, from_period=None, tenant_id=tenant_id, db=db)
        elif report_type == "bwa":
            data = await get_bwa(period=period, tenant_id=tenant_id, db=db)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown report type: {report_type}")

        fmt = (format or "pdf").lower()
        if fmt == "json":
            return {
                "report_type": report_type,
                "period": period,
                "format": format,
                "data": data.model_dump() if hasattr(data, "model_dump") else (data.dict() if hasattr(data, "dict") else data),
                "exported_at": datetime.now().isoformat(),
            }

        rows = _report_to_rows(report_type, data)
        filename = f"{report_type}_{period}.{('xlsx' if fmt == 'excel' else 'pdf')}"

        if fmt == "excel":
            import openpyxl
            from openpyxl.styles import Font
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = report_type[:31]
            for r, row in enumerate(rows, 1):
                for c, val in enumerate(row, 1):
                    cell = ws.cell(row=r, column=c, value=val)
                    if r == 1:
                        cell.font = Font(bold=True)
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            return Response(
                content=buf.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

        if fmt == "pdf":
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
            buf = io.BytesIO()
            doc = SimpleDocTemplate(buf, pagesize=A4)
            ncols = max(len(r) for r in rows) if rows else 3
            col_widths = [100] * ncols
            if ncols >= 2:
                col_widths[1] = 220
            table = Table(rows, colWidths=col_widths)
            table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold", 10),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]))
            doc.build([table])
            buf.seek(0)
            return Response(
                content=buf.getvalue(),
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

        return {
            "report_type": report_type,
            "period": period,
            "format": format,
            "data": data.model_dump() if hasattr(data, "model_dump") else (data.dict() if hasattr(data, "dict") else data),
            "exported_at": datetime.now().isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting report: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to export report: {str(e)}")


# ── BI-DRILL-001: Periodenvergleich + Beleg-Drilldown ────────────────────────

@router.get(
    "/periodenvergleich",
    response_model=TypedObjectOut,
    summary="Konten-Saldenliste mit Periodenvergleich (BI-DRILL-001)", dependencies=[Depends(finance_read)])
async def get_periodenvergleich(
    periode_aktuell: str = Query(..., description="Aktuelle Periode YYYY-MM"),
    periode_vergleich: str = Query(..., description="Vergleichsperiode YYYY-MM (Vormonat/Vorjahr)"),
    konto_klasse: str = Query(None, description="Kontonummern-Präfix (z. B. '8' für Erlöse in SKR03)"),
    tenant_id: str = Depends(get_tenant_id),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    """Saldenliste zwei Perioden nebeneinander mit Abweichung absolut + %.

    Ergebnis pro Konto: Saldo aktuell, Saldo Vergleich, Δ EUR, Δ %.
    Ermöglicht Monats- und Jahresvergleich (Plan/Ist wenn Vergleichsperiode = Planperiode).
    """
    _parse_period_yyyy_mm(periode_aktuell)
    _parse_period_yyyy_mm(periode_vergleich)
    try:
        where_kl = "AND coa.account_number LIKE :konto_klasse" if konto_klasse else ""
        params: dict = {
            "tenant_id": tenant_id,
            "p_akt": periode_aktuell,
            "p_vgl": periode_vergleich,
            "lim": limit,
        }
        if konto_klasse:
            params["konto_klasse"] = f"{konto_klasse}%"

        sql = text(f"""
            WITH saldi AS (
                SELECT
                    coa.account_number,
                    coa.account_name,
                    coa.account_type,
                    je.period AS periode,
                    SUM(jel.debit_amount)  AS total_debit,
                    SUM(jel.credit_amount) AS total_credit,
                    SUM(jel.debit_amount - jel.credit_amount) AS saldo
                FROM domain_erp.chart_of_accounts coa
                JOIN domain_erp.journal_entry_lines jel ON jel.account_id = coa.id
                JOIN domain_erp.journal_entries je       ON je.id = jel.journal_entry_id
                WHERE coa.tenant_id = :tenant_id
                  AND je.tenant_id  = :tenant_id
                  AND je.status IN ('posted', 'reversed')
                  AND je.period IN (:p_akt, :p_vgl)
                  {where_kl}
                GROUP BY coa.account_number, coa.account_name, coa.account_type, je.period
            )
            SELECT
                account_number,
                account_name,
                account_type,
                -- SUM, nicht MAX: bis 29.11.2026 machte MAX(..., 0) aus jedem Haben-Saldo (Erloese) eine Null.
                SUM(CASE WHEN periode = :p_akt THEN saldo ELSE 0 END) AS saldo_aktuell,
                SUM(CASE WHEN periode = :p_vgl THEN saldo ELSE 0 END) AS saldo_vergleich
            FROM saldi
            GROUP BY account_number, account_name, account_type
            ORDER BY account_number
            LIMIT :lim
        """)  # nosec B608  # reviewed-safe: dynamische Fragmente aus festen Literalen, Werte gebunden
        rows = db.execute(sql, params).fetchall()
        result = []
        for r in rows:
            s_akt = float(r[3] or 0)
            s_vgl = float(r[4] or 0)
            delta = s_akt - s_vgl
            delta_pct = (delta / s_vgl * 100) if s_vgl != 0 else None
            result.append({
                "account_number": r[0],
                "account_name": r[1],
                "account_type": r[2],
                "saldo_aktuell": round(s_akt, 2),
                "saldo_vergleich": round(s_vgl, 2),
                "delta_eur": round(delta, 2),
                "delta_pct": round(delta_pct, 1) if delta_pct is not None else None,
            })
        return {
            "periode_aktuell": periode_aktuell,
            "periode_vergleich": periode_vergleich,
            "konto_klasse": konto_klasse,
            "zeilen": result,
            "count": len(result),
        }
    except SQLAlchemyError as exc:
        raise _nicht_verfuegbar(db, "Periodenvergleich", exc) from exc


@router.get(
    "/beleg-drilldown/{journal_entry_id}", response_model=TypedObjectOut,
    summary="Beleg-Drilldown: JournalEntry → Quelldokument + Zeilen", dependencies=[Depends(finance_read)])
async def get_beleg_drilldown(
    journal_entry_id: str,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    """Vollständiger Drilldown eines JournalEntry: Header + Zeilen + Quelldokument-Link.

    Gibt source/document_type zurück, damit das Frontend direkt zum Quelldokument
    (Settlement, SalesInvoice, ProdAuftrag, …) verlinken kann.
    """
    try:
        header = db.execute(text("""
            SELECT id, entry_number, entry_date, description, status,
                   total_debit, total_credit, source, document_type, reference, period
              FROM domain_erp.journal_entries
             WHERE id = :id AND tenant_id = :tenant_id
        """), {"id": journal_entry_id, "tenant_id": tenant_id}).fetchone()

        if not header:
            raise HTTPException(status_code=404, detail="JournalEntry nicht gefunden")

        lines_rows = db.execute(text("""
            SELECT jel.id, coa.account_number, coa.account_name,
                   jel.debit_amount, jel.credit_amount, jel.description, jel.reference
              FROM domain_erp.journal_entry_lines jel
              LEFT JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id
             WHERE jel.journal_entry_id = :id
             ORDER BY jel.id
        """), {"id": journal_entry_id}).fetchall()

        return {
            "id": str(header[0]),
            "entry_number": header[1],
            "entry_date": header[2].isoformat() if header[2] else None,
            "description": header[3],
            "status": header[4],
            "total_debit": float(header[5] or 0),
            "total_credit": float(header[6] or 0),
            "source": header[7],
            "document_type": header[8],
            "reference": header[9],
            "period": header[10],
            "lines": [
                {
                    "id": str(ln[0]),
                    "account_number": ln[1],
                    "account_name": ln[2],
                    "debit": float(ln[3] or 0),
                    "credit": float(ln[4] or 0),
                    "description": ln[5],
                    "reference": ln[6],
                }
                for ln in lines_rows
            ],
        }
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Beleg-Drilldown failed: %s", exc)
        raise HTTPException(status_code=503, detail="DB-Fehler beim Beleg-Drilldown") from exc


