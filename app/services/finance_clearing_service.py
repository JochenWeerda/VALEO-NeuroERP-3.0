"""Zahlungseingang / OP-Auszifferung (DOM-FIN-004.3).

Erfasst einen Zahlungseingang gegen einen offenen Posten (domain_erp.offene_posten),
ziffert ihn aus (offene Menge reduzieren, optional Skonto) und protokolliert die
Auszifferung in domain_shared.op_auszifferungen. Schließt die Lücke der bestehenden
isolierten Skonto-Auszifferung, die den OP-Saldo im Aging-Cockpit nicht reduzierte.

Der Kreditoren-Zahlungslauf (SEPA) ist bereits über `payment_runs.py` abgedeckt und
wird hier nicht dupliziert.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

_TOL = Decimal("0.01")


def _f(v):
    return float(v) if isinstance(v, Decimal) else v


def clearing_result(offen, zahlung, skonto_betrag=0) -> dict:
    """Reine Auszifferungs-Rechnung: Ausgleich (Zahlung + Skonto), Restsaldo, Status."""
    offen = Decimal(str(offen or 0))
    z = Decimal(str(zahlung or 0))
    sk = Decimal(str(skonto_betrag or 0))
    gesamt = z + sk
    neu = offen - gesamt
    return {
        "ausgleich": float(gesamt.quantize(Decimal("0.01"))),
        "neu_offen": float((neu if neu > 0 else Decimal("0")).quantize(Decimal("0.01"))),
        "voll_ausgeziffert": neu <= _TOL,
        "ueberzahlt": neu < -_TOL,
    }


class ClearingError(Exception):
    """Fachlicher Fehler bei der Auszifferung (→ HTTP 422)."""


def _cent_amount(value: object, label: str) -> Decimal:
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and amount == amount.quantize(Decimal("0.01")):
            return amount
    except InvalidOperation:
        pass
    raise ClearingError(f"{label} muss ein gültiger Betrag in ganzen Cent sein.")


class FinanceClearingService:
    def __init__(self, db: Session, tenant_id: Optional[str] = None) -> None:
        self.db = db
        if not tenant_id:  # kein Rueckfall auf den Standardmandanten (bis 28.10.2026)
            raise ValueError("Mandant fehlt")
        self.tenant_id = tenant_id

    def _op(self, rechnungsnr: str) -> Optional[dict]:
        r = self.db.execute(
            text("SELECT id, rechnungsnr, konto_typ, kunde_id, kunde_name, "
                 "COALESCE(offen, open_amount, betrag) AS offen, COALESCE(op_status,'offen') AS op_status "
                 "FROM domain_erp.offene_posten WHERE tenant_id = :t AND rechnungsnr = :r LIMIT 1"),
            {"t": self.tenant_id, "r": rechnungsnr},
        ).mappings().first()
        return dict(r) if r else None

    def record_payment(self, rechnungsnr: str, betrag: float, skonto_betrag: float = 0.0,
                       zahlungsdatum: Optional[date] = None, zahlungsart: str = "ueberweisung",
                       bediener: str = "KIM", bank_account_id: Optional[str] = None) -> dict[str, Any]:
        """Zahlungseingang: OP ausziffern **und** in der Fibu buchen (Bank an Forderung, ``app/finance/zahlungsbuchung``).

        Skonto ist bis zur Freigabe der Skontokonten durch die Kanzlei eine Klaerung (Entscheidung 07.12.2026).
        """
        from app.core.business_time import business_today
        from app.core.exceptions import DomainError
        from app.finance.zahlungsbuchung import SKONTO_KLAERUNG, bank_sachkonto, buche_zahlungseingang

        op = self._op(rechnungsnr)
        if not op:
            raise ClearingError(f"Offener Posten nicht gefunden: {rechnungsnr}")
        if op.get("konto_typ") not in (None, "debitoren"):
            raise ClearingError("Zahlungseingang nur fuer Debitorenposten - Kreditoren werden im Zahlungslauf bezahlt.")
        sk = _cent_amount(0 if skonto_betrag is None else skonto_betrag, "Skonto")
        if sk < 0:
            raise ClearingError("Skonto darf nicht negativ sein.")
        if sk > 0:
            raise ClearingError(SKONTO_KLAERUNG)
        offen = Decimal(str(op["offen"] or 0))
        if offen <= 0:
            raise ClearingError("Posten ist bereits ausgeziffert.")
        z = _cent_amount(betrag, "Zahlungsbetrag")
        if z <= 0:
            raise ClearingError("Zahlungsbetrag muss größer 0 sein.")
        res = clearing_result(offen, z, sk)
        if res["ueberzahlt"]:
            raise ClearingError(
                f"Ausgleich {res['ausgleich']:.2f} übersteigt offenen Betrag {float(offen):.2f}."
            )
        skonto_pct = (sk / offen * 100).quantize(Decimal("0.01")) if offen > 0 and sk > 0 else Decimal("0")
        today = zahlungsdatum or business_today()
        try:
            bankkonto = bank_sachkonto(self.db, self.tenant_id, bank_account_id=bank_account_id)
            journal_id = buche_zahlungseingang(self.db, self.tenant_id, rechnungsnr=rechnungsnr,
                                               kunde_id=op.get("kunde_id"), betrag=z, tag=today, bankkonto=bankkonto,
                                               bediener=bediener)
        except DomainError as abgelehnt:  # Bankkonto unklar, Periode gesperrt, Konto fehlt - nichts wird ausgeziffert
            self.db.rollback()
            raise ClearingError(str(abgelehnt)) from abgelehnt
        aid = str(uuid.uuid4())
        self.db.execute(
            text("INSERT INTO domain_shared.op_auszifferungen "
                 "(id, tenant_id, op_id, rechnungsnr, zahlungsdatum, zahlungsbetrag_eur, "
                 "skonto_betrag_eur, skonto_prozent, gesamtbetrag_eur, zahlungsart, buchungstext, "
                 "status, storniert, journal_entry_id) "
                 "VALUES (:id, :t, :op, :rnr, :zd, :zb, :sk, :skp, :ges, :za, :txt, "
                 ":st, false, :journal)"),
            {"id": aid, "t": self.tenant_id, "op": str(op["id"]), "rnr": rechnungsnr, "zd": today,
             "zb": z, "sk": sk, "skp": skonto_pct, "ges": Decimal(str(res["ausgleich"])),
             "za": zahlungsart, "txt": f"Zahlungseingang {rechnungsnr} ({bediener})",
             "st": "vollausgleich" if res["voll_ausgeziffert"] else "teilausgleich", "journal": journal_id},
        )
        new_status = "ausgeziffert" if res["voll_ausgeziffert"] else op["op_status"]
        self.db.execute(
            text("UPDATE domain_erp.offene_posten SET offen = :neu, op_status = :st "
                 "WHERE id = :id AND tenant_id = :t"),
            {"neu": Decimal(str(res["neu_offen"])), "st": new_status, "id": op["id"], "t": self.tenant_id},
        )
        self.db.commit()
        return {
            "ok": True,
            "rechnungsnr": rechnungsnr,
            "auszifferung_id": aid,
            "ausgleich": res["ausgleich"],
            "skonto": _f(sk),
            "neu_offen": res["neu_offen"],
            "voll_ausgeziffert": res["voll_ausgeziffert"],
            "op_status": new_status,
            "journal_entry_id": journal_id,
        }

    def storniere(self, auszifferung_id: str, bediener: str = "KIM") -> dict[str, Any]:
        """Auszifferung stornieren: Zahlungsbuchung gegenbuchen (falls vorhanden) und den OP wieder oeffnen.

        Bis 08.12.2026 setzte der Storno nur ein Kennzeichen - der OP blieb ausgeziffert, die Fibu unveraendert.
        """
        from app.core.exceptions import DomainError
        from app.services.finance_transaction_service import FinanceTransactionService

        zeile = self.db.execute(text(
            "SELECT id, op_id, gesamtbetrag_eur, storniert, journal_entry_id FROM domain_shared.op_auszifferungen "
            "WHERE id = :id AND tenant_id = :t FOR UPDATE"), {"id": auszifferung_id, "t": self.tenant_id}).mappings().first()
        if not zeile:
            raise ClearingError("Auszifferung nicht gefunden.")
        if zeile["storniert"]:
            raise ClearingError("Bereits storniert.")
        try:
            if zeile["journal_entry_id"]:
                FinanceTransactionService(self.db, self.tenant_id, commit_on_success=False).reverse(
                    str(zeile["journal_entry_id"]), reason=f"Storno Auszifferung {auszifferung_id} ({bediener})")
        except DomainError as abgelehnt:  # z. B. Periode gesperrt - nichts wird geaendert
            self.db.rollback()
            raise ClearingError(str(abgelehnt)) from abgelehnt
        self.db.execute(text(
            "UPDATE domain_erp.offene_posten SET offen = offen + :b, op_status = 'offen', updated_at = NOW() "
            "WHERE id = :op AND tenant_id = :t"), {"b": zeile["gesamtbetrag_eur"], "op": zeile["op_id"], "t": self.tenant_id})
        self.db.execute(text(
            "UPDATE domain_shared.op_auszifferungen SET storniert = true, status = 'storniert' WHERE id = :id "
            "AND tenant_id = :t"), {"id": auszifferung_id, "t": self.tenant_id})
        self.db.commit()
        return {"ok": True, "auszifferung_id": auszifferung_id, "gegenbuchung": bool(zeile["journal_entry_id"])}

    def clearings(self, rechnungsnr: str) -> list[dict]:
        rows = self.db.execute(
            text("SELECT zahlungsdatum, zahlungsbetrag_eur, skonto_betrag_eur, gesamtbetrag_eur, "
                 "zahlungsart, status, storniert FROM domain_shared.op_auszifferungen "
                 "WHERE tenant_id = :t AND rechnungsnr = :r ORDER BY zahlungsdatum DESC"),
            {"t": self.tenant_id, "r": rechnungsnr},
        ).mappings().all()
        return [{"datum": r["zahlungsdatum"].isoformat() if r["zahlungsdatum"] else None,
                 "betrag": _f(r["zahlungsbetrag_eur"]), "skonto": _f(r["skonto_betrag_eur"]),
                 "ausgleich": _f(r["gesamtbetrag_eur"]), "zahlungsart": r["zahlungsart"],
                 "status": r["status"], "storniert": bool(r["storniert"])} for r in rows]
