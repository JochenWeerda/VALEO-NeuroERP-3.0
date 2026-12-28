"""Periodische Buchungen [WZA] buchen: je faelligem Termin ein Buchungsentwurf (27.12.2026).

Fuehrend ist ``domain_shared.periodische_buchungen`` (Maske FIBU Periodische Buchungen). Termine laufen ab
``gueltig_ab`` im Turnus bis ``gueltig_bis``; ``gebucht_bis`` merkt sich den letzten gebuchten Termin. Gebucht wird
ueber den kanonischen Buchungsdienst (eigene buchbare Konten, Periodensperre, Belegbezug); es entstehen Entwuerfe,
die die Buchhaltung bucht. Der Ankertag bleibt: 31.01. -> 28.02. -> 31.03.
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError
from app.core.uuid7 import uuid7

MONATE_JE_TURNUS = {"monatlich": 1, "quartalsweise": 3, "halbjaehrlich": 6, "jaehrlich": 12}
HOECHSTENS_JE_LAUF = 120

_SQL_SPERREN = text(
    "SELECT * FROM domain_shared.periodische_buchungen WHERE id = :id AND tenant_id = :t AND aktiv = true FOR UPDATE")
_SQL_FORTSCHREIBEN = text(
    "UPDATE domain_shared.periodische_buchungen SET gebucht_bis = :bis, "
    "anzahl_erzeugte_belege = anzahl_erzeugte_belege + :anzahl WHERE id = :id AND tenant_id = :t")


def _plus_monate(anker: date, monate: int) -> date:
    jahr, monat = divmod(anker.year * 12 + anker.month - 1 + monate, 12)
    return date(jahr, monat + 1, min(anker.day, monthrange(jahr, monat + 1)[1]))


def termine(zeile: dict[str, Any], bis: date) -> list[date]:
    """Alle Termine nach ``gebucht_bis`` bis einschliesslich ``bis`` (und ``gueltig_bis``)."""
    ende = min(bis, zeile["gueltig_bis"]) if zeile.get("gueltig_bis") else bis
    gebucht = zeile.get("gebucht_bis")
    if zeile["turnus"] == "einmalig":
        tag = zeile["gueltig_ab"]
        return [tag] if tag <= ende and (gebucht is None or tag > gebucht) else []
    schritt, ergebnis, n = MONATE_JE_TURNUS[zeile["turnus"]], [], 0
    while True:
        tag = _plus_monate(zeile["gueltig_ab"], schritt * n)
        if tag > ende:
            return ergebnis
        if gebucht is None or tag > gebucht:
            ergebnis.append(tag)
        n += 1


def naechster_termin(zeile: dict[str, Any]) -> Optional[date]:
    """Der erste noch nicht gebuchte Termin innerhalb der Laufzeit; ``None``, wenn keiner mehr kommt."""
    gebucht, schritt, n = zeile.get("gebucht_bis"), MONATE_JE_TURNUS.get(zeile.get("turnus")), 0
    while True:
        tag = _plus_monate(zeile["gueltig_ab"], schritt * n) if schritt else zeile["gueltig_ab"]
        if zeile.get("gueltig_bis") and tag > zeile["gueltig_bis"]:
            return None
        if gebucht is None or tag > gebucht:
            return tag
        if not schritt:
            return None
        n += 1


@dataclass
class Ergebnis:
    termine: list[date] = field(default_factory=list)
    journal_entry_ids: list[str] = field(default_factory=list)
    entry_numbers: list[str] = field(default_factory=list)
    gebucht_bis: Optional[date] = None


def faellige_buchen(db: Session, tenant_id: str, buchung_id: str, stichtag: date) -> Ergebnis:
    """Legt je faelligem Termin bis ``stichtag`` einen Entwurf an. Der Aufrufer committet (oder rollt zurueck)."""
    from app.services.finance_transaction_service import FinanceTransactionService

    row = db.execute(_SQL_SPERREN, {"id": buchung_id, "t": tenant_id}).fetchone()
    if row is None:
        raise EntityNotFoundError("PeriodischeBuchung", buchung_id)
    zeile = dict(row._mapping)
    if zeile["gesperrt"]:
        raise ConflictError(f"Periodische Buchung '{zeile['bezeichnung']}' ist gesperrt.")
    faellig = termine(zeile, stichtag)
    if len(faellig) > HOECHSTENS_JE_LAUF:
        raise ConflictError(f"{len(faellig)} Termine faellig; hoechstens {HOECHSTENS_JE_LAUF} je Lauf - "
                            "Stichtag frueher waehlen.")
    ergebnis = Ergebnis(gebucht_bis=zeile.get("gebucht_bis"))
    if not faellig:
        return ergebnis
    buchung = FinanceTransactionService(db, tenant_id, commit_on_success=False)
    konto, gegenkonto = buchung.account_id_for_number(zeile["konto"]), buchung.account_id_for_number(zeile["gegenkonto"])
    betrag = Decimal(str(zeile["betrag"])).quantize(Decimal("0.01"))
    beschreibung = (zeile.get("buchungstext") or zeile["bezeichnung"])[:200]
    for tag in faellig:
        bezug = f"WZA-{buchung_id}-{tag:%Y%m%d}"[:50]
        nummer = f"WZA-{tag:%Y%m%d}-{uuid7()[:6].upper()}"
        gemeinsam = {"description": beschreibung, "reference": bezug, "cost_center": zeile.get("kostenstelle")}
        eintrag = buchung.create(
            entry_number=nummer, description=beschreibung, entry_date=tag, reference=bezug,
            source="periodische_buchung",
            lines=[{"account_id": konto, "debit_amount": betrag, "credit_amount": Decimal("0.00"), **gemeinsam},
                   {"account_id": gegenkonto, "debit_amount": Decimal("0.00"), "credit_amount": betrag, **gemeinsam}],
        )
        ergebnis.termine.append(tag)
        ergebnis.journal_entry_ids.append(str(eintrag.id))
        ergebnis.entry_numbers.append(nummer)
    ergebnis.gebucht_bis = faellig[-1]
    db.execute(_SQL_FORTSCHREIBEN, {"id": buchung_id, "t": tenant_id, "bis": faellig[-1], "anzahl": len(faellig)})
    return ergebnis
