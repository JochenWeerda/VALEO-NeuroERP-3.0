"""Zahlungen in der Finanzbuchhaltung (Entscheidung 07.12.2026): Zahlungseingang und Zahlungslauf buchen den Zahlbetrag.

Bis zum 07.12.2026 glichen Zahlungseingang (``finance_clearing.record_payment``) und Zahlungslauf
(``payment-runs/{id}/execute``) nur den offenen Posten aus - eine Buchung "Bank an Forderung" bzw. "Verbindlichkeit an
Bank" entstand nie; Bank- und Personenkonten der Fibu kannten die Zahlung nicht.

Jetzt:

* **Zahlungseingang:** Bank an Forderung (Sammelkonto der Ausgangsrechnung, Personenkonto des Debitors).
* **Zahlungslauf:** Ausfuehren heisst "Zahlungsauftrag erteilt" (SEPA-Datei), nicht "Bank hat gezahlt" - je Posten
  Verbindlichkeit (Sammelkonto, Personenkonto des Kreditors) an **Geldtransit**. Erst die bestaetigte Bankbewegung
  (Kontoauszug) bucht Geldtransit an Bank (``buche_bankbestaetigung``). So bleibt der Bankbestand richtig, und eine
  abgelehnte Ueberweisung gleicht nichts faelschlich aus (Vorgabe 07.12.2026: Zahlungsstatus trennen).
* **Bankkonto:** das Sachkonto des Bankkontos (``bank_accounts.gl_account_id``) - im Zahlungslauf ueber die
  Auftraggeber-IBAN, beim Zahlungseingang das angegebene oder das einzige aktive Bankkonto mit Sachkonto.
* **Skonto** aendert die Bemessungsgrundlage (§ 17 UStG: Umsatzsteuer/Vorsteuer, Kz 41/42/81, ZM-Entgeltaenderung). Es
  wird erst gebucht, wenn die Kanzlei Skontokonten je Steuerfall freigegeben hat - bis dahin ist ein Skonto eine
  Klaerung, nie eine stille Buchung.

Gebucht wird ueber den zentralen Buchungsdienst (Periodensperre, Soll = Haben, Belegbezug).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

CENT = Decimal("0.01")
SKONTO_KLAERUNG = ("Skonto wird erst gebucht, wenn die Kanzlei die Skontokonten je Steuerfall freigegeben hat "
                   "(Steuerkorrektur § 17 UStG) - Zahlung ohne Skonto erfassen oder Klaerung abwarten.")


_BANKKONTEN = (
    "SELECT coa.account_number FROM domain_erp.bank_accounts ba "
    "JOIN domain_erp.chart_of_accounts coa ON coa.id::text = ba.gl_account_id::text AND coa.tenant_id = ba.tenant_id "
    "WHERE ba.tenant_id = :t AND ba.is_active "
    "AND (CAST(:id AS text) IS NULL OR ba.id::text = :id) "
    "AND (CAST(:iban AS text) IS NULL OR replace(upper(ba.iban), ' ', '') = :iban)"
)


def bank_sachkonto(db: Session, tenant_id: str, *, bank_account_id: Optional[str] = None,
                   iban: Optional[str] = None) -> str:
    """Kontonummer des Sachkontos zum Bankkonto (``bank_accounts.gl_account_id``) - nie geraten."""
    zeilen = db.execute(text(_BANKKONTEN), {
        "t": tenant_id, "id": str(bank_account_id) if bank_account_id else None,
        "iban": iban.replace(" ", "").upper() if iban else None}).scalars().all()
    if len(zeilen) != 1:
        raise ValidationFailedError(
            "Bankkonto der Zahlung nicht eindeutig: " + ("kein aktives Bankkonto mit Sachkonto" if not zeilen
                                                         else f"{len(zeilen)} Bankkonten - Bankkonto angeben") + ".")
    return str(zeilen[0])


def _fin(db: Session, tenant_id: str):
    from app.services.finance_transaction_service import FinanceTransactionService

    return FinanceTransactionService(db, tenant_id, commit_on_success=False)


def buche_zahlungseingang(db: Session, tenant_id: str, *, rechnungsnr: str, kunde_id: Optional[str], betrag: Decimal,
                          tag: date, bankkonto: str, bediener: str) -> str:
    """Bank an Forderung fuer einen Zahlungseingang; gibt die Buchungs-ID zurueck."""
    from app.finance.personenkonto import debitorkonto_fuer_kunde
    from app.services.sales_posting_service import SalesPostingService

    betrag = Decimal(str(betrag)).quantize(CENT)
    fin = _fin(db, tenant_id)
    eintrag = fin.create(
        entry_number=f"ZE-{rechnungsnr}"[:20], description=f"Zahlungseingang {rechnungsnr}", entry_date=tag,
        lines=[
            {"account_id": fin.account_id_for_number(bankkonto), "debit_amount": float(betrag), "credit_amount": 0,
             "description": f"Zahlungseingang {rechnungsnr}"},
            {"account_id": fin.account_id_for_number(SalesPostingService.ACCOUNT_RECEIVABLES), "debit_amount": 0,
             "credit_amount": float(betrag), "description": f"Ausgleich {rechnungsnr}",
             "partner_konto": debitorkonto_fuer_kunde(db, tenant_id, kunde_id)},
        ],
        reference=rechnungsnr, source="zahlungseingang", document_type="ZAHLUNG", period=tag.isoformat()[:7])
    fin.post(str(eintrag.id), bediener)
    return str(eintrag.id)


def geldtransitkonto(db: Session, tenant_id: str) -> str:
    from app.finance.steuerschluessel import GELDTRANSITKONTO, kontenrahmen

    rahmen = kontenrahmen(db, tenant_id)
    if rahmen not in GELDTRANSITKONTO:
        raise ValidationFailedError("Kein Geldtransitkonto: der Kontenrahmen des Mandanten ist nicht festgelegt.")
    return GELDTRANSITKONTO[rahmen]


def buche_zahlungslauf(db: Session, tenant_id: str, *, laufnummer: str, posten: list[dict[str, Any]], tag: date,
                       bediener: str) -> str:
    """Zahlungsauftrag: je Posten Verbindlichkeit an Geldtransit; ``posten``: amount, invoice_number, creditor_id."""
    from app.finance.personenkonto import kreditorkonto_fuer_lieferant
    from app.services.finance_eingangsrechnung_buchung import kreditorenkonto

    fin = _fin(db, tenant_id)
    sammelkonto = kreditorenkonto(db, tenant_id, {})
    zeilen, summe = [], Decimal(0)
    for p in posten:
        betrag = Decimal(str(p["amount"])).quantize(CENT)
        summe += betrag
        zeilen.append({"account_id": fin.account_id_for_number(sammelkonto), "debit_amount": float(betrag),
                       "credit_amount": 0, "description": f"Zahlung {p.get('invoice_number') or laufnummer}",
                       "partner_konto": kreditorkonto_fuer_lieferant(db, tenant_id, p.get("creditor_id"))})
    zeilen.append({"account_id": fin.account_id_for_number(geldtransitkonto(db, tenant_id)), "debit_amount": 0,
                   "credit_amount": float(summe), "description": f"Zahlungsauftrag {laufnummer} (Geldtransit)"})
    eintrag = fin.create(
        entry_number=f"ZL-{laufnummer}"[:20], description=f"Zahlungslauf {laufnummer}", entry_date=tag, lines=zeilen,
        reference=laufnummer, source="zahlungslauf", document_type="ZAHLUNG", period=tag.isoformat()[:7])
    fin.post(str(eintrag.id), bediener)
    return str(eintrag.id)


def buche_bankbestaetigung(db: Session, tenant_id: str, *, laufnummer: str, betrag: Decimal, tag: date, bankkonto: str,
                           bediener: str) -> str:
    """Bestaetigte Bankbewegung eines Zahlungsauftrags (Kontoauszug): Geldtransit an Bank."""
    betrag = Decimal(str(betrag)).quantize(CENT)
    fin = _fin(db, tenant_id)
    eintrag = fin.create(
        entry_number=f"ZB-{laufnummer}"[:20], description=f"Bankbelastung Zahlungslauf {laufnummer}", entry_date=tag,
        lines=[
            {"account_id": fin.account_id_for_number(geldtransitkonto(db, tenant_id)), "debit_amount": float(betrag),
             "credit_amount": 0, "description": f"Zahlungslauf {laufnummer} bestaetigt"},
            {"account_id": fin.account_id_for_number(bankkonto), "debit_amount": 0, "credit_amount": float(betrag),
             "description": f"Bankbelastung {laufnummer}"},
        ],
        reference=laufnummer, source="bankbestaetigung", document_type="ZAHLUNG", period=tag.isoformat()[:7])
    fin.post(str(eintrag.id), bediener)
    return str(eintrag.id)
