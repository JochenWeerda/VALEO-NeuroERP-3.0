"""Steuerlicher Widerspruch gegen eine Gutschrift (Selbstfakturierung) - Vorgabe 03.12.2026, Abschnitt 4.

§ 14 Abs. 2 Satz 3 UStG: Widerspricht der leistende Unternehmer der Gutschrift, verliert sie ihre Wirkung als Rechnung.
Das ist etwas anderes als eine kaufmaennische Beanstandung (Menge, Qualitaet, Betrag - ``self_billing.dispute``): Der
Vorsteuerabzug aus der Gutschrift entfaellt und ist zu korrigieren.

Hier wird der Widerspruch festgehalten (Zeitpunkt, Grund, wer) und die Vorsteuerkorrektur als offen markiert. Die
Gutschrift selbst und ihr Dokument bleiben unveraendert (GoBD). ``vorsteuer_korrigieren`` (Wave D3d) bucht die
Korrektur: Der Widerspruch wirkt **ex nunc** (BFH XI R 41/20), die Vorsteuer wird im Voranmeldungszeitraum des
Widerspruchs berichtigt (Abschn. 14.3 Abs. 4 UStAE; BFH XI R 25/11) - nicht rueckwirkend im Zeitraum der Gutschrift.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, ValidationFailedError


def widerspruch_erfassen(db: Session, tenant_id: str, gutschrift_id: str, grund: str,
                         von: Optional[str] = None) -> dict[str, Any]:
    if not (grund or "").strip():
        raise ValidationFailedError("Der Widerspruch braucht einen Grund.")
    zeile = db.execute(text(
        "SELECT status, widerspruch_am, docflow_header_id, total_vat_amount_eur FROM domain_finance.self_billing_invoices "
        "WHERE tenant_id = :t AND id = :id FOR UPDATE"), {"t": tenant_id, "id": gutschrift_id}).mappings().first()
    if not zeile:
        raise EntityNotFoundError("SelfBillingInvoice", gutschrift_id)
    if zeile["widerspruch_am"] is not None:
        raise ValidationFailedError("Gegen diese Gutschrift ist bereits Widerspruch erfasst.")
    if zeile["status"] in ("draft", "cancelled"):
        raise ValidationFailedError("Widerspruch nur gegen eine ausgestellte Gutschrift.")
    db.execute(text(
        "UPDATE domain_finance.self_billing_invoices SET widerspruch_am = now(), widerspruch_grund = :grund, "
        "widerspruch_von = :von, vorsteuer_korrektur = 'offen', updated_at = now(), updated_by = :von "
        "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": gutschrift_id, "grund": grund.strip(), "von": von})
    if zeile["docflow_header_id"]:
        from app.services.docflow_service import DocflowService

        DocflowService(db, tenant_id, von or "system").\
            _protokolliere("gutschrift_widerspruch", str(zeile["docflow_header_id"]),
                           {"gutschrift": gutschrift_id, "grund": grund.strip(),
                            "vorsteuer": str(zeile["total_vat_amount_eur"])})
    return {"gutschrift": gutschrift_id, "rechnungswirkung": False, "vorsteuer_korrektur": "offen",
            "hinweis": "Vorsteuerabzug aus dieser Gutschrift entfaellt (§ 14 Abs. 2 Satz 3 UStG) - Korrektur offen."}


def vorsteuer_korrigieren(db: Session, tenant_id: str, gutschrift_id: str, gegenkonto: str,
                          wer: Optional[str] = None) -> dict[str, Any]:
    """Bucht die Vorsteuerkorrektur nach Widerspruch und setzt ``vorsteuer_korrektur`` auf ``erledigt``.

    Umgekehrt wird genau die Vorsteuer, die die Buchung der Gutschrift abgezogen hat (Zeilen auf Vorsteuerkonten der
    Steuerschluessel): Vorsteuerkonto im Haben, ``gegenkonto`` im Soll. Das Gegenkonto ist eine fachliche Entscheidung
    (z. B. Forderung an den Lieferanten bis zur korrekten Rechnung oder Verrechnungskonto) und wird nicht geraten.
    Buchungsdatum ist der Tag des Widerspruchs. Die Gutschrift und ihre Buchung bleiben unveraendert.
    """
    from app.services.finance_transaction_service import FinanceTransactionService

    gegenkonto = (gegenkonto or "").strip()
    if not gegenkonto:
        raise ValidationFailedError("Die Vorsteuerkorrektur braucht ein Gegenkonto.")
    zeile = db.execute(text(
        "SELECT invoice_number, widerspruch_am, vorsteuer_korrektur, journal_entry_id, docflow_header_id "
        "FROM domain_finance.self_billing_invoices WHERE tenant_id = :t AND id = :id FOR UPDATE"),
        {"t": tenant_id, "id": gutschrift_id}).mappings().first()
    if not zeile:
        raise EntityNotFoundError("SelfBillingInvoice", gutschrift_id)
    if zeile["widerspruch_am"] is None:
        raise ValidationFailedError("Ohne Widerspruch keine Vorsteuerkorrektur.")
    if zeile["vorsteuer_korrektur"] != "offen":
        raise ValidationFailedError("Die Vorsteuerkorrektur ist nicht offen.")
    vorsteuerkonten = {str(k) for k in db.execute(text(
        "SELECT DISTINCT debit_account FROM domain_erp.tax_keys WHERE tenant_id = :t AND debit_account IS NOT NULL "
        "AND debit_account <> ''"), {"t": tenant_id}).scalars().fetchmany(500)}
    if gegenkonto in vorsteuerkonten:
        raise ValidationFailedError("Das Gegenkonto darf kein Vorsteuerkonto sein.")
    abgezogen: dict[str, Decimal] = {}
    if zeile["journal_entry_id"]:
        for konto, betrag in db.execute(text(
                "SELECT coa.account_number, COALESCE(SUM(jel.debit_amount), 0) - COALESCE(SUM(jel.credit_amount), 0) "
                "FROM domain_erp.journal_entry_lines jel "
                "JOIN domain_erp.journal_entries je ON je.id = jel.journal_entry_id AND je.tenant_id = :t "
                "JOIN domain_erp.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = :t "
                "WHERE je.id = :je AND coa.account_number = ANY(:konten) GROUP BY coa.account_number"),
                {"t": tenant_id, "je": zeile["journal_entry_id"], "konten": sorted(vorsteuerkonten)}).fetchmany(50):
            if Decimal(str(betrag)) > Decimal("0"):
                abgezogen[str(konto)] = Decimal(str(betrag)).quantize(Decimal("0.01"))
    journal_id = None
    if abgezogen:
        fin = FinanceTransactionService(db, tenant_id, commit_on_success=False)
        tag = zeile["widerspruch_am"].date() if hasattr(zeile["widerspruch_am"], "date") else zeile["widerspruch_am"]
        summe = sum(abgezogen.values(), Decimal("0"))
        zeilen = [{"account_id": fin.account_id_for_number(konto), "debit_amount": 0, "credit_amount": float(betrag),
                   "description": f"Vorsteuerkorrektur Widerspruch {zeile['invoice_number']}"}
                  for konto, betrag in sorted(abgezogen.items())]
        zeilen.append({"account_id": fin.account_id_for_number(gegenkonto), "debit_amount": float(summe),
                       "credit_amount": 0, "description": f"Gegenbuchung Vorsteuerkorrektur {zeile['invoice_number']}"})
        journal = fin.create(entry_number=f"WS-{zeile['invoice_number']}"[:20],
                             description=f"Vorsteuerkorrektur nach Widerspruch (§ 14 Abs. 2 Satz 3 UStG) "
                                         f"{zeile['invoice_number']}",
                             entry_date=tag, lines=zeilen, reference=str(zeile["invoice_number"]),
                             source="gutschrift_widerspruch", document_type="VST_KORREKTUR",
                             period=tag.strftime("%Y-%m"))
        fin.post(str(journal.id), wer)
        journal_id = str(journal.id)
    db.execute(text(
        "UPDATE domain_finance.self_billing_invoices SET vorsteuer_korrektur = 'erledigt', "
        "vorsteuer_korrektur_journal_id = :j, updated_at = now(), updated_by = :w WHERE tenant_id = :t AND id = :id"),
        {"t": tenant_id, "id": gutschrift_id, "j": journal_id, "w": wer})
    if zeile["docflow_header_id"]:
        from app.services.docflow_service import DocflowService

        DocflowService(db, tenant_id, wer or "system")._protokolliere(
            "gutschrift_vorsteuerkorrektur", str(zeile["docflow_header_id"]),
            {"gutschrift": gutschrift_id, "journal": journal_id,
             "vorsteuer": {k: str(v) for k, v in abgezogen.items()}})
    return {"gutschrift": gutschrift_id, "vorsteuer_korrektur": "erledigt", "journal_id": journal_id,
            "korrigiert": {k: str(v) for k, v in abgezogen.items()},
            "hinweis": None if abgezogen else "Die Gutschrift hatte keine gebuchte Vorsteuer - nichts zu buchen."}
