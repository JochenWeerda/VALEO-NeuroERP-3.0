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


def _kreditorenkonto(db: Session, tenant_id: str) -> str:
    from app.finance.steuerschluessel import Steuerklaerung
    from app.services.finance_eingangsrechnung_buchung import kreditorenkonto

    try:
        return kreditorenkonto(db, tenant_id, {})
    except Steuerklaerung as klaerung:  # Kontenrahmen fehlt - fachliche Klaerung, kein 500
        raise ValidationFailedError(str(klaerung)) from klaerung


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

    fin = _fin(db, tenant_id)
    sammelkonto = _kreditorenkonto(db, tenant_id)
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


def buche_zahlungsausgang(db: Session, tenant_id: str, *, rechnungsnr: str, lieferant_id: Optional[str], betrag: Decimal,
                          tag: date, bankkonto: str, bediener: str) -> str:
    """Direkte Bankzahlung an einen Kreditor (ohne Zahlungslauf): Verbindlichkeit an Bank."""
    from app.finance.personenkonto import kreditorkonto_fuer_lieferant

    betrag = Decimal(str(betrag)).quantize(CENT)
    fin = _fin(db, tenant_id)
    eintrag = fin.create(
        entry_number=f"ZA-{rechnungsnr}"[:20], description=f"Zahlungsausgang {rechnungsnr}", entry_date=tag,
        lines=[
            {"account_id": fin.account_id_for_number(_kreditorenkonto(db, tenant_id)), "debit_amount": float(betrag),
             "credit_amount": 0, "description": f"Ausgleich {rechnungsnr}",
             "partner_konto": kreditorkonto_fuer_lieferant(db, tenant_id, lieferant_id)},
            {"account_id": fin.account_id_for_number(bankkonto), "debit_amount": 0, "credit_amount": float(betrag),
             "description": f"Zahlungsausgang {rechnungsnr}"},
        ],
        reference=rechnungsnr, source="zahlungsausgang", document_type="ZAHLUNG", period=tag.isoformat()[:7])
    fin.post(str(eintrag.id), bediener)
    return str(eintrag.id)


def bankkonto_des_auszugs(db: Session, tenant_id: str, statement_id: str) -> str:
    """Sachkonto zum Kontoauszug: ueber sein Bankkonto, sonst ueber die IBAN des Auszugs - nie geraten."""
    auszug = db.execute(text("SELECT bank_account_id, account_iban FROM domain_erp.bank_statements "
                             "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": statement_id}).mappings().first()
    if not auszug:
        raise ValidationFailedError("Kontoauszug nicht gefunden.")
    if auszug["bank_account_id"]:
        return bank_sachkonto(db, tenant_id, bank_account_id=str(auszug["bank_account_id"]))
    return bank_sachkonto(db, tenant_id, iban=auszug["account_iban"])


def zahlungslauf_bestaetigen(db: Session, tenant_id: str, run_id: str, line_id: str, bediener: str) -> dict[str, Any]:
    """Kontoauszugszeile als Bankbelastung eines ausgefuehrten Zahlungslaufs bestaetigen: Geldtransit an Bank.

    Genau einmal je Lauf und je Zeile; Betrag und Richtung muessen passen (Belastung = Laufsumme). Eine abgelehnte
    Ueberweisung erscheint nie als Belastung - der Lauf bleibt dann unbestaetigt, Geldtransit offen (Klaerung).
    """
    from app.core.exceptions import ConflictError, EntityNotFoundError

    lauf = db.execute(text("SELECT id, run_number, total_amount, status FROM domain_erp.payment_runs "
                           "WHERE tenant_id = :t AND id = :id FOR UPDATE"), {"t": tenant_id, "id": run_id}).mappings().first()
    if not lauf:
        raise EntityNotFoundError("Zahlungslauf", run_id)
    if lauf["status"] != "executed":
        raise ConflictError(f"Zahlungslauf ist {lauf['status']} - bestaetigt wird nur ein ausgefuehrter Lauf.")
    zeile = db.execute(text("SELECT id, statement_id, amount, booking_date, status, matched_op_id "
                            "FROM domain_erp.bank_statement_lines WHERE tenant_id = :t AND id = :id FOR UPDATE"),
                       {"t": tenant_id, "id": line_id}).mappings().first()
    if not zeile:
        raise EntityNotFoundError("Kontoauszugszeile", line_id)
    if zeile["status"] not in (None, "UNMATCHED") or zeile["matched_op_id"]:
        raise ConflictError("Kontoauszugszeile ist schon zugeordnet.")
    betrag = Decimal(str(zeile["amount"]))
    if betrag >= 0 or -betrag != Decimal(str(lauf["total_amount"])).quantize(CENT):
        raise ValidationFailedError(f"Bankbelastung {betrag} passt nicht zur Laufsumme {lauf['total_amount']}.")
    journal = buche_bankbestaetigung(db, tenant_id, laufnummer=lauf["run_number"], betrag=-betrag,
                                     tag=zeile["booking_date"], bankkonto=bankkonto_des_auszugs(
                                         db, tenant_id, str(zeile["statement_id"])), bediener=bediener)
    db.execute(text("UPDATE domain_erp.bank_statement_lines SET status = 'MATCHED', updated_at = now() "
                    "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": line_id})
    db.execute(text("INSERT INTO domain_erp.bank_matches (id, tenant_id, statement_line_id, op_id, confidence, "
                    "match_type, auto_matched, matched_at, matched_by, status) VALUES (gen_random_uuid()::text, :t, "
                    ":line, NULL, 1, 'PAYMENT_RUN', false, now(), :wer, 'confirmed')"),
               {"t": tenant_id, "line": line_id, "wer": bediener})
    db.execute(text("UPDATE domain_erp.payment_runs SET status = 'confirmed', updated_at = now() "
                    "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": run_id})
    return {"run_id": run_id, "line_id": line_id, "journal_entry_id": journal, "status": "confirmed"}
