"""Steuerlicher Widerspruch gegen eine Gutschrift (Selbstfakturierung) - Vorgabe 03.12.2026, Abschnitt 4.

§ 14 Abs. 2 Satz 3 UStG: Widerspricht der leistende Unternehmer der Gutschrift, verliert sie ihre Wirkung als Rechnung.
Das ist etwas anderes als eine kaufmaennische Beanstandung (Menge, Qualitaet, Betrag - ``self_billing.dispute``): Der
Vorsteuerabzug aus der Gutschrift entfaellt und ist zu korrigieren.

Hier wird der Widerspruch festgehalten (Zeitpunkt, Grund, wer) und die Vorsteuerkorrektur als offen markiert. Die
Gutschrift selbst und ihr Dokument bleiben unveraendert (GoBD); die Korrekturbuchung folgt mit dem Kontenmapping
(Wave D) und schliesst ``vorsteuer_korrektur`` auf ``erledigt``.
"""
from __future__ import annotations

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
