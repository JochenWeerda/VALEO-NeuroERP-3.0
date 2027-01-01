"""Payroll calculation and closeout contracts.

The module is deliberately deterministic and dependency-free. It does not
replace the official BMF PAP or certified DATEV payroll software; it provides a
versioned ERP-side preview, audit and handoff contract.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from typing import Iterable


CENT = Decimal("0.01")


def _d(value: Decimal | float | int | str) -> Decimal:
    return Decimal(str(value))


def _money(value: Decimal | float | int | str) -> Decimal:
    return _d(value).quantize(CENT, rounding=ROUND_HALF_UP)


STATUS_VERKUENDET = "enacted"
STATUS_UEBERGANG = "transitional"
STATUS_ENTWURF = "draft"
STATUS_UNGEPRUEFT = "unverified"


@dataclass(frozen=True)
class PayrollParameterSet:
    version: str
    year: int
    bbg_kv_pv_month: Decimal
    bbg_rv_alv_month: Decimal
    kv_general_rate: Decimal
    kv_additional_rate_avg: Decimal
    rv_rate: Decimal
    alv_rate: Decimal
    pv_rate: Decimal
    pv_childless_surcharge_employee: Decimal
    grundfreibetrag_year: Decimal
    arbeitnehmer_pauschbetrag_year: Decimal
    # Tarif § 32a Abs. 1 EStG des Jahres: Zone 2 (a*y+1400)*y bis ``zone2_bis``, Zone 3 (a*z+2397)*z+Sockel bis
    # ``zone3_bis``, Zone 4 42 % minus Abzug bis ``zone4_bis``, darueber 45 % minus Abzug.
    tarif_zone2_bis: Decimal
    tarif_zone2_faktor: Decimal
    tarif_zone3_bis: Decimal
    tarif_zone3_faktor: Decimal
    tarif_zone3_sockel: Decimal
    tarif_zone4_bis: Decimal
    tarif_zone4_abzug: Decimal
    tarif_zone5_abzug: Decimal
    soli_freigrenze_year: Decimal
    status: str = "preview"
    # Herkunft je Block: enacted (verkuendet), transitional (Uebergang), draft (Entwurf), unverified (nicht geprueft).
    sv_status: str = STATUS_VERKUENDET
    steuer_status: str = STATUS_VERKUENDET
    beitragssaetze_status: str = STATUS_VERKUENDET
    bbg_knappschaft_month: Decimal | None = None
    bezugsgroesse_month: Decimal | None = None
    jaeg_year: Decimal | None = None
    jaeg_6_7_year: Decimal | None = None
    jaeg_6_8_year: Decimal | None = None
    source_refs: tuple[str, ...] = (
        "BMF PAP must be implemented/certified before productive payroll.",
        "DATEV LODAS/Lohn und Gehalt target format requires tax-advisor approval.",
    )

    def status_je_block(self) -> dict[str, str]:
        return {"sozialversicherung": self.sv_status, "lohnsteuer": self.steuer_status,
                "beitragssaetze": self.beitragssaetze_status}

    @property
    def grundfreibetrag_month(self) -> Decimal:
        return self.grundfreibetrag_year / Decimal("12")

    @property
    def arbeitnehmer_pauschbetrag_month(self) -> Decimal:
        return self.arbeitnehmer_pauschbetrag_year / Decimal("12")


_TARIF_2025 = dict(
    grundfreibetrag_year=Decimal("12096.00"), tarif_zone2_bis=Decimal("17443"), tarif_zone2_faktor=Decimal("932.30"),
    tarif_zone3_bis=Decimal("68480"), tarif_zone3_faktor=Decimal("176.64"), tarif_zone3_sockel=Decimal("1015.13"),
    tarif_zone4_bis=Decimal("277825"), tarif_zone4_abzug=Decimal("10911.92"), tarif_zone5_abzug=Decimal("19246.67"),
    soli_freigrenze_year=Decimal("19950"),
)
_TARIF_2026 = dict(
    grundfreibetrag_year=Decimal("12348.00"), tarif_zone2_bis=Decimal("17799"), tarif_zone2_faktor=Decimal("914.51"),
    tarif_zone3_bis=Decimal("69878"), tarif_zone3_faktor=Decimal("173.10"), tarif_zone3_sockel=Decimal("1034.87"),
    tarif_zone4_bis=Decimal("277825"), tarif_zone4_abzug=Decimal("11135.63"), tarif_zone5_abzug=Decimal("19470.38"),
    soli_freigrenze_year=Decimal("20350"),
)

PARAMS_2025 = PayrollParameterSet(
    version="DE-PAYROLL-2025-PREVIEW-1",
    year=2025,
    bbg_kv_pv_month=Decimal("5512.50"),
    bbg_rv_alv_month=Decimal("8050.00"),
    kv_general_rate=Decimal("0.146"),
    kv_additional_rate_avg=Decimal("0.025"),
    rv_rate=Decimal("0.186"),
    alv_rate=Decimal("0.026"),
    pv_rate=Decimal("0.036"),
    pv_childless_surcharge_employee=Decimal("0.006"),
    arbeitnehmer_pauschbetrag_year=Decimal("1230.00"),
    **_TARIF_2025,
)

# Bis 01.01.2027: Tarifzonen von 2023 und Grundfreibetrag von 2025 (12.096), dazu doppelt abgezogen.
PARAMS_2026 = PayrollParameterSet(
    version="DE-PAYROLL-2026-PREVIEW-2",
    year=2026,
    bbg_kv_pv_month=Decimal("5812.50"),
    bbg_rv_alv_month=Decimal("8450.00"),
    kv_general_rate=Decimal("0.146"),
    kv_additional_rate_avg=Decimal("0.029"),
    rv_rate=Decimal("0.186"),
    alv_rate=Decimal("0.026"),
    pv_rate=Decimal("0.036"),
    pv_childless_surcharge_employee=Decimal("0.006"),
    arbeitnehmer_pauschbetrag_year=Decimal("1230.00"),
    jaeg_year=Decimal("77400"),
    jaeg_6_7_year=Decimal("69750"),
    **_TARIF_2026,
)

# SV-Rechengroessen aus der Sozialversicherungsrechengroessen-Verordnung 2027 (Bundesrat 20.11.2026; vor dem
# Produktivlauf gegen das Bundesgesetzblatt pruefen). Lohnsteuer: Tarif 2027 nicht verkuendet - Uebergang nach
# PAP 2026, Korrektur nach § 41c EStG moeglich. Beitragssaetze aus 2026 uebernommen, fuer 2027 nicht geprueft.
PARAMS_2027 = replace(
    PARAMS_2026,
    version="DE-PAYROLL-2027-PREVIEW-1",
    year=2027,
    bbg_kv_pv_month=Decimal("6375.00"),
    bbg_rv_alv_month=Decimal("8850.00"),
    bbg_knappschaft_month=Decimal("10900.00"),
    bezugsgroesse_month=Decimal("4130.00"),
    jaeg_year=Decimal("84150"),
    jaeg_6_7_year=Decimal("72900"),
    jaeg_6_8_year=Decimal("80550"),
    steuer_status=STATUS_UEBERGANG,
    beitragssaetze_status=STATUS_UNGEPRUEFT,
    source_refs=(
        "SV-Rechengroessen: Sozialversicherungsrechengroessen-Verordnung 2027 - gegen BGBl. pruefen.",
        "Lohnsteuer: Uebergang nach PAP 2026 bis zur Verkuendung des Tarifs 2027; Korrektur nach § 41c EStG.",
        "Beitragssaetze (KV-Zusatzbeitrag, RV, ALV, PV) aus 2026 uebernommen, fuer 2027 nicht geprueft.",
        "DATEV LODAS/Lohn und Gehalt target format requires tax-advisor approval.",
    ),
)

# Nur als ausdruecklich gewaehltes Szenario, nie im Abschluss: Entwurfswerte (Angabe 01.01.2027, Quelle nicht
# geprueft), Tarifzonen 2026 mit neuem Grundfreibetrag - kein vollstaendiger Tarif 2027.
PARAMS_2027_ENTWURF = replace(
    PARAMS_2027,
    version="DE-PAYROLL-2027-ENTWURF-1",
    grundfreibetrag_year=Decimal("12564.00"),
    arbeitnehmer_pauschbetrag_year=Decimal("1430.00"),
    steuer_status=STATUS_ENTWURF,
)

_PARAMS_BY_YEAR = {2025: PARAMS_2025, 2026: PARAMS_2026, 2027: PARAMS_2027}
_ENTWURF_BY_YEAR = {2027: PARAMS_2027_ENTWURF}
SZENARIO_VERBINDLICH = "verbindlich"
SZENARIO_ENTWURF = "entwurf"
# Vorgabejahr ohne Angabe: das neueste hinterlegte Parameterjahr, nie eine feste Jahreszahl (bis 01.01.2027 2026).
NEUESTES_PARAMETERJAHR = max(_PARAMS_BY_YEAR)


# Naeherung je Steuerklasse (kein PAP): Entlastungsbetrag Alleinerziehende (Jahr), Splitting, Grundfreibetrag.
# Bis 01.01.2027 zog die Berechnung den Grundfreibetrag vor dem Tarif ein zweites Mal ab.
_SK_CONFIG = {
    1: {"entlastung_year": Decimal("0"), "splitting": False, "grundfreibetrag": True},
    2: {"entlastung_year": Decimal("4260"), "splitting": False, "grundfreibetrag": True},
    3: {"entlastung_year": Decimal("0"), "splitting": True, "grundfreibetrag": True},
    4: {"entlastung_year": Decimal("0"), "splitting": False, "grundfreibetrag": True},
    5: {"entlastung_year": Decimal("0"), "splitting": False, "grundfreibetrag": False},
    6: {"entlastung_year": Decimal("0"), "splitting": False, "grundfreibetrag": False},
}


@dataclass(frozen=True)
class SocialContributions:
    kv: Decimal
    rv: Decimal
    alv: Decimal
    pv: Decimal

    @property
    def total(self) -> Decimal:
        return _money(self.kv + self.rv + self.alv + self.pv)

    def as_dict(self) -> dict[str, float]:
        return {
            "kv": float(self.kv),
            "rv": float(self.rv),
            "alv": float(self.alv),
            "pv": float(self.pv),
            "total": float(self.total),
        }


@dataclass(frozen=True)
class TaxResult:
    taxable_month: Decimal
    wage_tax: Decimal
    solidarity_surcharge: Decimal
    church_tax: Decimal

    @property
    def total(self) -> Decimal:
        return _money(self.wage_tax + self.solidarity_surcharge + self.church_tax)

    def as_dict(self) -> dict[str, float]:
        return {
            "zvE_monat": float(self.taxable_month),
            "lohnsteuer": float(self.wage_tax),
            "solidaritaetszuschlag": float(self.solidarity_surcharge),
            "kirchensteuer": float(self.church_tax),
            "total": float(self.total),
        }


@dataclass(frozen=True)
class LohnAbrechnungErgebnis:
    brutto: Decimal
    steuerklasse: int
    kinder_freibetraege: Decimal
    employee_social: SocialContributions
    employer_social: SocialContributions
    taxes: TaxResult
    netto: Decimal
    employer_total_cost: Decimal
    parameter_version: str
    external_gates: tuple[str, ...] = (
        "BMF_PAP_CERTIFIED_CALCULATION",
        "DATEV_TARGET_FORMAT_APPROVED",
        "TAX_ADVISOR_CUTOVER_APPROVED",
    )
    parameter_status: dict[str, str] = field(default_factory=dict)

    @property
    def kv_beitrag(self) -> Decimal:
        return self.employee_social.kv

    @property
    def rv_beitrag(self) -> Decimal:
        return self.employee_social.rv

    @property
    def alv_beitrag(self) -> Decimal:
        return self.employee_social.alv

    @property
    def pv_beitrag(self) -> Decimal:
        return self.employee_social.pv

    @property
    def sv_gesamt(self) -> Decimal:
        return self.employee_social.total

    @property
    def zvE_monat(self) -> Decimal:
        return self.taxes.taxable_month

    @property
    def lohnsteuer(self) -> Decimal:
        return self.taxes.wage_tax

    @property
    def solidaritaetszuschlag(self) -> Decimal:
        return self.taxes.solidarity_surcharge

    @property
    def kirchensteuer(self) -> Decimal:
        return self.taxes.church_tax

    def as_dict(self) -> dict:
        return {
            "brutto": float(self.brutto),
            "steuerklasse": self.steuerklasse,
            "kinder_freibetraege": float(self.kinder_freibetraege),
            "kv_beitrag": float(self.kv_beitrag),
            "rv_beitrag": float(self.rv_beitrag),
            "alv_beitrag": float(self.alv_beitrag),
            "pv_beitrag": float(self.pv_beitrag),
            "sv_gesamt": float(self.sv_gesamt),
            "zvE_monat": float(self.zvE_monat),
            "lohnsteuer": float(self.lohnsteuer),
            "solidaritaetszuschlag": float(self.solidaritaetszuschlag),
            "kirchensteuer": float(self.kirchensteuer),
            "netto": float(self.netto),
            "employee_social": self.employee_social.as_dict(),
            "employer_social": self.employer_social.as_dict(),
            "taxes": self.taxes.as_dict(),
            "employer_total_cost": float(self.employer_total_cost),
            "parameter_version": self.parameter_version,
            "parameter_status": dict(self.parameter_status),
            "external_gates": list(self.external_gates),
        }


@dataclass(frozen=True)
class PayrollEmployeeInput:
    employee_ref: str
    gross: Decimal
    tax_class: int
    has_children: bool = False
    child_allowances: Decimal = Decimal("0")
    church_tax_rate: Decimal = Decimal("0.09")
    health_additional_rate: Decimal | None = None
    cost_center: str | None = None
    personnel_number: str | None = None


@dataclass(frozen=True)
class PayrollJournalEntry:
    account: str
    side: str
    amount: Decimal
    text: str
    employee_ref: str
    cost_center: str | None = None

    def as_dict(self) -> dict:
        return {
            "account": self.account,
            "side": self.side,
            "amount": float(self.amount),
            "text": self.text,
            "employeeRef": self.employee_ref,
            "costCenter": self.cost_center,
        }


@dataclass(frozen=True)
class PayrollCloseoutLine:
    employee_ref: str
    personnel_number: str
    cost_center: str | None
    calculation: LohnAbrechnungErgebnis
    datev_ascii_rows: list[dict[str, str]]
    journal_entries: list[PayrollJournalEntry]

    def as_dict(self) -> dict:
        return {
            "employeeRef": self.employee_ref,
            "personnelNumber": self.personnel_number,
            "costCenter": self.cost_center,
            "calculation": self.calculation.as_dict(),
            "datevAsciiRows": self.datev_ascii_rows,
            "journalEntries": [entry.as_dict() for entry in self.journal_entries],
        }


@dataclass(frozen=True)
class PayrollCloseout:
    period: str
    parameter_version: str
    status: str
    lines: list[PayrollCloseoutLine]
    blockers: list[dict[str, str]] = field(default_factory=list)
    external_gates: tuple[str, ...] = (
        "BMF_PAP_CERTIFIED_CALCULATION",
        "DATEV_TARGET_FORMAT_APPROVED",
        "TAX_ADVISOR_CUTOVER_APPROVED",
    )

    def as_dict(self) -> dict:
        totals = {
            "gross": sum((line.calculation.brutto for line in self.lines), Decimal("0")),
            "net": sum((line.calculation.netto for line in self.lines), Decimal("0")),
            "employeeSocial": sum((line.calculation.employee_social.total for line in self.lines), Decimal("0")),
            "employerSocial": sum((line.calculation.employer_social.total for line in self.lines), Decimal("0")),
            "taxes": sum((line.calculation.taxes.total for line in self.lines), Decimal("0")),
            "employerTotalCost": sum((line.calculation.employer_total_cost for line in self.lines), Decimal("0")),
        }
        return {
            "period": self.period,
            "parameterVersion": self.parameter_version,
            "status": self.status,
            "totals": {key: float(_money(value)) for key, value in totals.items()},
            "lines": [line.as_dict() for line in self.lines],
            "blockers": self.blockers,
            "externalGates": list(self.external_gates),
        }


def get_parameter_set(year: int, szenario: str = SZENARIO_VERBINDLICH) -> PayrollParameterSet:
    quelle = _ENTWURF_BY_YEAR if szenario == SZENARIO_ENTWURF else _PARAMS_BY_YEAR
    if szenario not in (SZENARIO_VERBINDLICH, SZENARIO_ENTWURF):
        raise ValueError(f"Unbekanntes Szenario {szenario}")
    try:
        return quelle[year]
    except KeyError as exc:
        art = "Entwurfs-" if szenario == SZENARIO_ENTWURF else ""
        raise ValueError(f"Keine {art}Payroll-Parameter fuer Jahr {year}") from exc


def _einkommensteuer_jahr(zve_year: Decimal, params: PayrollParameterSet, *, mit_grundfreibetrag: bool = True) -> Decimal:
    """Tarif § 32a Abs. 1 EStG des Parameterjahres auf volle Euro (ohne Grundfreibetrag: Naeherung SK V/VI)."""
    x = zve_year.to_integral_value(rounding=ROUND_FLOOR)
    if not mit_grundfreibetrag:
        x += params.grundfreibetrag_year
    gf = params.grundfreibetrag_year
    if x <= gf:
        return Decimal("0")
    if x <= params.tarif_zone2_bis:
        y = (x - gf) / Decimal("10000")
        steuer = (params.tarif_zone2_faktor * y + Decimal("1400")) * y
    elif x <= params.tarif_zone3_bis:
        z = (x - params.tarif_zone2_bis) / Decimal("10000")
        steuer = (params.tarif_zone3_faktor * z + Decimal("2397")) * z + params.tarif_zone3_sockel
    elif x <= params.tarif_zone4_bis:
        steuer = Decimal("0.42") * x - params.tarif_zone4_abzug
    else:
        steuer = Decimal("0.45") * x - params.tarif_zone5_abzug
    return steuer.to_integral_value(rounding=ROUND_FLOOR)


def _lohnsteuer_monat(zve_month: Decimal, params: PayrollParameterSet, steuerklasse: int = 1) -> Decimal:
    """Preview only: Jahrestarif des Parameterjahres, nicht der zertifizierte BMF-PAP."""
    if zve_month <= 0:
        return Decimal("0.00")
    cfg = _SK_CONFIG[steuerklasse]
    zve_year = zve_month * Decimal("12")
    if cfg["splitting"]:
        tax_year = Decimal("2") * _einkommensteuer_jahr(zve_year / Decimal("2"), params)
    else:
        tax_year = _einkommensteuer_jahr(zve_year, params, mit_grundfreibetrag=cfg["grundfreibetrag"])
    return _money(tax_year / Decimal("12"))


def _solidarity_surcharge(wage_tax: Decimal, params: PayrollParameterSet, steuerklasse: int = 1) -> Decimal:
    """5,5 % mit Freigrenze und Milderungszone (11,9 % des Betrags ueber der Freigrenze).

    Bis 01.01.2027 fiel der Zuschlag ab 18,33 EUR Lohnsteuer im Monat an, die Milderung rechnete immer 5,5 %.
    """
    freigrenze = params.soli_freigrenze_year * (Decimal("2") if _SK_CONFIG[steuerklasse]["splitting"] else Decimal("1"))
    freigrenze_monat = freigrenze / Decimal("12")
    if wage_tax <= freigrenze_monat:
        return Decimal("0.00")
    return _money(min(wage_tax * Decimal("0.055"), (wage_tax - freigrenze_monat) * Decimal("0.119")))


def _social_contributions(
    gross: Decimal,
    params: PayrollParameterSet,
    *,
    has_children: bool,
    health_additional_rate: Decimal | None,
) -> tuple[SocialContributions, SocialContributions]:
    kv_basis = min(gross, params.bbg_kv_pv_month)
    rv_basis = min(gross, params.bbg_rv_alv_month)
    kv_additional = health_additional_rate if health_additional_rate is not None else params.kv_additional_rate_avg
    employee = SocialContributions(
        kv=_money(kv_basis * ((params.kv_general_rate + kv_additional) / Decimal("2"))),
        rv=_money(rv_basis * (params.rv_rate / Decimal("2"))),
        alv=_money(rv_basis * (params.alv_rate / Decimal("2"))),
        pv=_money(kv_basis * ((params.pv_rate / Decimal("2")) + (Decimal("0") if has_children else params.pv_childless_surcharge_employee))),
    )
    employer = SocialContributions(
        kv=_money(kv_basis * ((params.kv_general_rate + kv_additional) / Decimal("2"))),
        rv=_money(rv_basis * (params.rv_rate / Decimal("2"))),
        alv=_money(rv_basis * (params.alv_rate / Decimal("2"))),
        pv=_money(kv_basis * (params.pv_rate / Decimal("2"))),
    )
    return employee, employer


_BASIS_GATES = (
    "BMF_PAP_CERTIFIED_CALCULATION",
    "DATEV_TARGET_FORMAT_APPROVED",
    "TAX_ADVISOR_CUTOVER_APPROVED",
)


def _status_gates(params: PayrollParameterSet) -> tuple[str, ...]:
    """Was vor einem Produktivlauf mit diesem Parametersatz noch offen ist."""
    gates = []
    if params.steuer_status == STATUS_UEBERGANG:
        gates.append("LOHNSTEUER_UEBERGANG_KORREKTUR_41C")
    if params.steuer_status == STATUS_ENTWURF:
        gates.append("ENTWURF_NICHT_ABRECHENBAR")
    if params.beitragssaetze_status == STATUS_UNGEPRUEFT:
        gates.append("BEITRAGSSAETZE_PRUEFEN")
    if params.sv_status != STATUS_VERKUENDET:
        gates.append("SV_RECHENGROESSEN_PRUEFEN")
    return tuple(gates)


def berechne_netto(
    brutto: float,
    steuerklasse: int,
    *,
    hat_kinder: bool = False,
    kinder_freibetraege: float = 0.0,
    kirchensteuersatz: float = 0.09,
    zusatzbeitrag_kv: float | None = None,
    year: int = NEUESTES_PARAMETERJAHR,
    szenario: str = SZENARIO_VERBINDLICH,
) -> LohnAbrechnungErgebnis:
    if steuerklasse not in _SK_CONFIG:
        raise ValueError(f"Ungueltige Steuerklasse: {steuerklasse}")
    params = get_parameter_set(year, szenario)
    gross = _money(brutto)
    cfg = _SK_CONFIG[steuerklasse]
    child_allowances = _d(kinder_freibetraege)
    employee_social, employer_social = _social_contributions(
        gross,
        params,
        has_children=hat_kinder,
        health_additional_rate=None if zusatzbeitrag_kv is None else _d(zusatzbeitrag_kv),
    )
    taxable = gross
    taxable -= employee_social.total
    taxable -= cfg["entlastung_year"] / Decimal("12")
    taxable -= params.arbeitnehmer_pauschbetrag_month
    taxable -= child_allowances * Decimal("306.17")
    taxable = max(Decimal("0.00"), _money(taxable))
    wage_tax = _lohnsteuer_monat(taxable, params, steuerklasse)
    soli = _solidarity_surcharge(wage_tax, params, steuerklasse)
    church_tax = _money(wage_tax * _d(kirchensteuersatz)) if kirchensteuersatz > 0 else Decimal("0.00")
    taxes = TaxResult(taxable_month=taxable, wage_tax=wage_tax, solidarity_surcharge=soli, church_tax=church_tax)
    net = _money(gross - employee_social.total - taxes.total)
    return LohnAbrechnungErgebnis(
        brutto=gross,
        steuerklasse=steuerklasse,
        kinder_freibetraege=child_allowances,
        employee_social=employee_social,
        employer_social=employer_social,
        taxes=taxes,
        netto=net,
        employer_total_cost=_money(gross + employer_social.total),
        parameter_version=params.version,
        parameter_status=params.status_je_block(),
        external_gates=_BASIS_GATES + _status_gates(params),
    )


def _datev_rows(period: str, employee: PayrollEmployeeInput, calc: LohnAbrechnungErgebnis) -> list[dict[str, str]]:
    personnel_number = employee.personnel_number or employee.employee_ref
    base = {
        "periode": period,
        "personalnummer": personnel_number,
        "kostenstelle": employee.cost_center or "",
    }
    rows = [
        ("1000", "Bruttolohn", calc.brutto),
        ("9001", "Lohnsteuer", calc.taxes.wage_tax),
        ("9002", "Solidaritaetszuschlag", calc.taxes.solidarity_surcharge),
        ("9003", "Kirchensteuer", calc.taxes.church_tax),
        ("9010", "SV Arbeitnehmer", calc.employee_social.total),
        ("9020", "SV Arbeitgeber", calc.employer_social.total),
        ("9030", "Auszahlungsbetrag", calc.netto),
    ]
    return [
        {
            **base,
            "lohnart": wage_type,
            "bezeichnung": label,
            "betrag": f"{amount:.2f}".replace(".", ","),
        }
        for wage_type, label, amount in rows
        if amount != Decimal("0.00")
    ]


def _journal_entries(employee: PayrollEmployeeInput, calc: LohnAbrechnungErgebnis) -> list[PayrollJournalEntry]:
    emp = employee.employee_ref
    cc = employee.cost_center
    return [
        PayrollJournalEntry("6000", "debit", calc.brutto, "Bruttolohn", emp, cc),
        PayrollJournalEntry("6110", "debit", calc.employer_social.total, "AG-SV-Aufwand", emp, cc),
        PayrollJournalEntry("1740", "credit", calc.netto, "Lohnverbindlichkeit netto", emp, cc),
        PayrollJournalEntry("1741", "credit", calc.taxes.total, "Lohnsteuer/KiSt/SolZ", emp, cc),
        PayrollJournalEntry(
            "1742",
            "credit",
            _money(calc.employee_social.total + calc.employer_social.total),
            "SV-Verbindlichkeit",
            emp,
            cc,
        ),
    ]


def build_payroll_closeout(period: str, employees: Iterable[PayrollEmployeeInput]) -> PayrollCloseout:
    try:
        year = int(period[:4])
    except (TypeError, ValueError) as exc:
        raise ValueError("Periode muss YYYY-MM sein") from exc
    if len(period) != 7 or period[4] != "-":
        raise ValueError("Periode muss YYYY-MM sein")
    params = get_parameter_set(year)
    lines: list[PayrollCloseoutLine] = []
    blockers: list[dict[str, str]] = []
    for employee in employees:
        if employee.gross <= 0:
            blockers.append({
                "code": "GROSS_NOT_POSITIVE",
                "message": "Bruttolohn muss groesser 0 sein.",
                "employeeRef": employee.employee_ref,
            })
            continue
        calc = berechne_netto(
            float(employee.gross),
            employee.tax_class,
            hat_kinder=employee.has_children,
            kinder_freibetraege=float(employee.child_allowances),
            kirchensteuersatz=float(employee.church_tax_rate),
            zusatzbeitrag_kv=None if employee.health_additional_rate is None else float(employee.health_additional_rate),
            year=year,
        )
        lines.append(PayrollCloseoutLine(
            employee_ref=employee.employee_ref,
            personnel_number=employee.personnel_number or employee.employee_ref,
            cost_center=employee.cost_center,
            calculation=calc,
            datev_ascii_rows=_datev_rows(period, employee, calc),
            journal_entries=_journal_entries(employee, calc),
        ))
    status = "blocked" if blockers else "ready_for_external_approval"
    return PayrollCloseout(period=period, parameter_version=params.version, status=status, lines=lines, blockers=blockers,
                           external_gates=_BASIS_GATES + _status_gates(params))
