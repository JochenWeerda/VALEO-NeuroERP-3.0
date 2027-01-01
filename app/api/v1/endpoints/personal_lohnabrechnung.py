"""Lohnabrechnung — Brutto-Netto-Preview und Monats-Closeout.

Herausgenommen aus `personal.py` am 06.10.2026 (Godfile-Ratsche). Die Rechnung
selbst liegt wie bisher in `app/services/lohn_service.py`; hier stehen nur die
Wege und ihre Vertraege.

Der Code ist **unveraendert** uebernommen. Grundlage und Vorbehalt bleiben
dieselben: § 38 EStG, SGB IV; produktiv massgeblich sind amtlicher BMF-PAP,
DATEV-/Steuerberaterfreigabe und freigegebene SV-Parameter.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.tenant import get_tenant_id
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.auth.bereich_roles import SCHREIBEN  # Schreibrecht je Bereich (WRITE-ROLES)

router = APIRouter(prefix="/personal", tags=["personal", "hr", "lohn"])


class LohnBerechnungRequest(BaseModel):
    brutto: float = Field(..., gt=0, description="Monatliches Bruttogehalt EUR")
    steuerklasse: int = Field(..., ge=1, le=6)
    hat_kinder: bool = False
    kinder_freibetraege: float = Field(0.0, ge=0)
    kirchensteuersatz: float = Field(0.09, ge=0, le=0.12, description="0,08 oder 0,09")
    zusatzbeitrag_kv: float = Field(0.029, ge=0, le=0.05, description="Individueller KV-Zusatzbeitrag")
    abrechnungsmonat: str | None = Field(
        None, pattern=r"^\d{4}-\d{2}$", description="YYYY-MM; ohne Angabe der laufende Monat (Geschaeftstag Berlin)")
    jahr: int | None = Field(None, ge=2025, le=2100, description="Alt: Januar dieses Jahres, wenn kein Monat genannt ist")
    stand: str | None = Field(
        None, pattern=r"^\d{4}-\d{2}$",
        description="Kenntnisstand (Abrechnungslauf YYYY-MM); ohne Angabe der laufende Monat, fuer Zukunftsmonate der Monat")
    szenario: Literal["verbindlich", "entwurf"] = Field(
        "verbindlich", description="entwurf: Entwurfswerte als Szenario, nie abrechenbar")


class LohnBerechnungResponse(BaseModel):
    #: Der Mandant, fuer den gerechnet wurde — siehe PayrollCloseoutPreviewOut.
    mandant: str
    eingabe: dict[str, Any]
    ergebnis: dict[str, Any]
    hinweis: str
    beitragsgrundlagen: dict[str, float]


class PayrollCloseoutEmployeeIn(BaseModel):
    employeeRef: str = Field(..., min_length=1, max_length=120)
    gross: float = Field(..., gt=0)
    taxClass: int = Field(..., ge=1, le=6)
    hasChildren: bool = False
    childAllowances: float = Field(0.0, ge=0)
    churchTaxRate: float = Field(0.09, ge=0, le=0.12)
    healthAdditionalRate: float | None = Field(default=None, ge=0, le=0.05)
    costCenter: str | None = Field(default=None, max_length=80)
    personnelNumber: str | None = Field(default=None, max_length=80)


class PayrollCloseoutPreviewIn(BaseModel):
    period: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    stand: str | None = Field(None, pattern=r"^\d{4}-\d{2}$",
                              description="Kenntnisstand des Laufs (YYYY-MM); ohne Angabe die Periode selbst")
    employees: list[PayrollCloseoutEmployeeIn] = Field(..., min_length=1)


class PayrollCloseoutPreviewOut(BaseModel):
    """Die Uebergabe an DATEV/FIBU.

    Bis zum 06.10.2026 nahmen beide Wege `tenant_id` mit `noqa: ARG001` entgegen
    und verwarfen ihn. Fuer eine Rechenvorschau ist das tragbar; fuer eine
    Uebergabe nicht: Eine Lohnabrechnung, die nicht sagt, fuer welches Haus sie
    gilt, laesst sich dem falschen zuordnen.
    """

    #: Der Mandant, fuer den gerechnet wurde.
    mandant: str
    period: str
    parameterVersion: str
    status: str
    totals: dict[str, float]
    lines: list[dict[str, Any]]
    blockers: list[dict[str, str]]
    externalGates: list[str]
    #: Lohnparameter-Aenderungen, die diesen Monat betreffen, mit der Kenntnisnahme des Mandanten (Dienstankuendigung).
    parameterAenderungen: list[dict[str, Any]] = []


@router.post(
    "/lohn/berechnung",
    summary="Brutto-Netto-Berechnung als Payroll-Preview",
    response_model=LohnBerechnungResponse, dependencies=SCHREIBEN["PERSONAL"])
async def berechne_lohn(
    payload: LohnBerechnungRequest,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from app.core.business_time import business_today
    from app.services.lohn_parameter_service import abrechnungsmonat, lade_parametersatz
    from app.services.lohn_service import berechne_netto

    heute = f"{business_today():%Y-%m}"
    monat = payload.abrechnungsmonat or (f"{payload.jahr}-01" if payload.jahr else heute)
    try:
        # Die Vorschau rechnet mit dem heutigen Kenntnisstand (Rueckrechnung sichtbar), der Lauf mit seinem eigenen.
        stand = abrechnungsmonat(payload.stand or max(monat, heute))
        params = lade_parametersatz(db, abrechnungsmonat(monat), payload.szenario, stand=stand)
        ergebnis = berechne_netto(
            brutto=payload.brutto,
            steuerklasse=payload.steuerklasse,
            hat_kinder=payload.hat_kinder,
            kinder_freibetraege=payload.kinder_freibetraege,
            kirchensteuersatz=payload.kirchensteuersatz,
            zusatzbeitrag_kv=payload.zusatzbeitrag_kv,
            params=params,
        )
    except ValueError as exc:  # Monat oder Szenario ohne (eindeutige) Parameter
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "mandant": tenant_id,
        "eingabe": payload.model_dump(),
        "ergebnis": ergebnis.as_dict(),
        "hinweis": "Preview-Berechnung. Produktiv massgeblich sind amtlicher BMF-PAP, DATEV-/Steuerberaterfreigabe und freigegebene SV-Parameter.",
        # Bis 01.01.2027 fest die Werte 2026 (Grundfreibetrag sogar 2025), gleich welches Jahr gerechnet wurde.
        "beitragsgrundlagen": {
            "bbg_kv_monat": float(params.bbg_kv_pv_month),
            "bbg_rv_monat": float(params.bbg_rv_alv_month),
            "grundfreibetrag_monat": float(round(params.grundfreibetrag_month, 2)),
        },
    }


@router.post(
    "/lohn/closeout-preview",
    summary="Payroll Monats-Closeout als DATEV-/FIBU-Uebergabevertrag vorbereiten",
    response_model=PayrollCloseoutPreviewOut, dependencies=SCHREIBEN["PERSONAL"])
async def preview_payroll_closeout(
    payload: PayrollCloseoutPreviewIn,
    tenant_id: str = Depends(get_tenant_id),
    db: Session = Depends(get_db),
) -> dict:
    from decimal import Decimal

    from app.services.lohn_parameter_service import abrechnungsmonat, lade_parametersatz
    from app.services.lohn_service import PayrollEmployeeInput, build_payroll_closeout

    try:
        closeout = build_payroll_closeout(
            payload.period,
            [
                PayrollEmployeeInput(
                    employee_ref=row.employeeRef,
                    gross=Decimal(str(row.gross)),
                    tax_class=row.taxClass,
                    has_children=row.hasChildren,
                    child_allowances=Decimal(str(row.childAllowances)),
                    church_tax_rate=Decimal(str(row.churchTaxRate)),
                    health_additional_rate=None if row.healthAdditionalRate is None else Decimal(str(row.healthAdditionalRate)),
                    cost_center=row.costCenter,
                    personnel_number=row.personnelNumber,
                )
                for row in payload.employees
            ],
            lade_parametersatz(db, abrechnungsmonat(payload.period),
                               stand=abrechnungsmonat(payload.stand) if payload.stand else None),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    from app.services.dienst_ankuendigungen import aenderungen_der_periode, sperren_ohne_kenntnisnahme

    # Der Mandant kommt aus dem Kopf; die Rechnung selbst kennt ihn nicht.
    ergebnis = {"mandant": tenant_id, **closeout.as_dict()}
    # Die Uebergabe an den Steuerberater nennt die Parameteraenderungen ihres Monats und sperrt, solange der Mandant
    # eine davon nicht zur Kenntnis genommen hat.
    aenderungen = aenderungen_der_periode(db, tenant_id, abrechnungsmonat(payload.period))
    sperren = sperren_ohne_kenntnisnahme(aenderungen)
    ergebnis["parameterAenderungen"] = aenderungen
    if sperren:
        ergebnis["blockers"] = [*ergebnis["blockers"], *sperren]
        ergebnis["status"] = "blocked"
    return ergebnis
