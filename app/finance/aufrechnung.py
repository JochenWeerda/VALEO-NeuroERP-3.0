"""Aufrechnung Kreditor gegen Debitor desselben Geschaeftspartners (ERS Schnitt 2, 10.12.2026).

In der Ernteabrechnung ist der Landwirt zugleich Lieferant (Gutschrift ueber die Ware) und Kunde (Rechnung ueber
Trocknung, Lagergeld, Fracht, Wiegegebuehr). Beide Posten werden gegeneinander aufgerechnet (§§ 387 ff. BGB) - der
Zahlungslauf zahlt nur den Saldo, das Mahnwesen mahnt nichts, was verrechnet ist.

Buchung: **Verbindlichkeit (Kreditor) an Forderung (Debitor)** ueber den zentralen Buchungsdienst, beide Personenkonten.
Beide Posten werden in ``domain_shared.op_auszifferungen`` (Zahlungsart ``aufrechnung``) mit derselben Buchung
ausgeziffert. Der Storno bucht gegen und oeffnet beide Posten wieder - vor jedem Storno einer der beiden Rechnungen.

``ers_aufrechnen`` ist der automatische Zugang: Beim Buchen der Leistungsrechnung zu einer Ernteannahme kennt das System
die Gutschrift derselben Annahme; der Anwender waehlt nichts.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationFailedError

CENT = Decimal("0.01")
ZAHLUNGSART = "aufrechnung"


def _posten(db: Session, tenant_id: str, rechnungsnr: str, konto_typ: str) -> Optional[dict[str, Any]]:
    zeile = db.execute(text(
        "SELECT id, rechnungsnr, kunde_id, lieferant_id, COALESCE(offen, 0) AS offen, COALESCE(op_status, 'offen') AS st "
        "FROM domain_erp.offene_posten WHERE tenant_id = :t AND rechnungsnr = :r AND konto_typ = :k FOR UPDATE"),
        {"t": tenant_id, "r": rechnungsnr, "k": konto_typ}).mappings().all()
    if len(zeile) > 1:
        raise ConflictError(f"Offener Posten {rechnungsnr} ({konto_typ}) ist nicht eindeutig.")
    return dict(zeile[0]) if zeile else None


def _auszifferung(db: Session, tenant_id: str, op: dict[str, Any], betrag: Decimal, tag: date, journal_id: str,
                  gegen: str, bediener: str) -> None:
    neu = (Decimal(str(op["offen"])) - betrag).quantize(CENT)
    db.execute(text(
        "INSERT INTO domain_shared.op_auszifferungen (id, tenant_id, op_id, rechnungsnr, zahlungsdatum, "
        "zahlungsbetrag_eur, skonto_betrag_eur, skonto_prozent, gesamtbetrag_eur, zahlungsart, buchungstext, status, "
        "storniert, journal_entry_id) VALUES (:id, :t, :op, :r, :tag, :b, 0, 0, :b, :za, :txt, :st, false, :j)"),
        {"id": str(uuid.uuid4()), "t": tenant_id, "op": str(op["id"]), "r": op["rechnungsnr"], "tag": tag, "b": betrag,
         "za": ZAHLUNGSART, "txt": f"Aufrechnung {op['rechnungsnr']} gegen {gegen} ({bediener})"[:500],
         "st": "vollausgleich" if neu == 0 else "teilausgleich", "j": journal_id})
    db.execute(text(
        "UPDATE domain_erp.offene_posten SET offen = :neu, open_amount = :neu, op_status = :st, updated_at = NOW() "
        "WHERE tenant_id = :t AND id = :id"),
        {"neu": neu, "st": "ausgeziffert" if neu == 0 else "teilweise", "t": tenant_id, "id": op["id"]})


def rechne_auf(db: Session, tenant_id: str, *, kreditor_rechnungsnr: str, debitor_rechnungsnr: str, tag: date,
               bediener: str) -> Optional[dict[str, Any]]:
    """Rechnet die offenen Betraege beider Posten bis zum kleineren auf. Nichts offen -> ``None`` (nichts gebucht).

    Ohne eigenen Commit - der Aufrufer besitzt die Transaktion.
    """
    from app.finance.personenkonto import debitorkonto_fuer_kunde, kreditorkonto_fuer_lieferant
    from app.finance.zahlungsbuchung import _fin, _kreditorenkonto
    from app.services.sales_posting_service import SalesPostingService

    kreditor = _posten(db, tenant_id, kreditor_rechnungsnr, "kreditoren")
    debitor = _posten(db, tenant_id, debitor_rechnungsnr, "debitoren")
    if kreditor is None or debitor is None:
        raise ValidationFailedError("Aufrechnung braucht den Kreditor- und den Debitorposten.")
    if str(kreditor["lieferant_id"] or "") != str(debitor["kunde_id"] or "") or not debitor["kunde_id"]:
        raise ValidationFailedError("Aufgerechnet wird nur zwischen Posten desselben Geschaeftspartners.")
    offen = [Decimal(str(p["offen"])) for p in (kreditor, debitor) if p["st"] in {"offen", "teilweise"}]
    if len(offen) < 2 or min(offen) <= 0:
        return None
    betrag = min(offen).quantize(CENT)
    kreditorkonto = kreditorkonto_fuer_lieferant(db, tenant_id, kreditor["lieferant_id"])
    debitorkonto = debitorkonto_fuer_kunde(db, tenant_id, debitor["kunde_id"])
    if not kreditorkonto or not debitorkonto:
        raise ValidationFailedError("Aufrechnung braucht Kreditoren- und Debitorenkonto des Geschaeftspartners - "
                                    "fehlendes Personenkonto am Partner anlegen.")
    fin = _fin(db, tenant_id)
    eintrag = fin.create(
        entry_number=f"AUF-{debitor_rechnungsnr}"[:20],
        description=f"Aufrechnung {kreditor_rechnungsnr} gegen {debitor_rechnungsnr}", entry_date=tag,
        lines=[
            {"account_id": fin.account_id_for_number(_kreditorenkonto(db, tenant_id)), "debit_amount": float(betrag),
             "credit_amount": 0, "description": f"Aufrechnung Gutschrift {kreditor_rechnungsnr}",
             "partner_konto": kreditorkonto},
            {"account_id": fin.account_id_for_number(SalesPostingService.ACCOUNT_RECEIVABLES), "debit_amount": 0,
             "credit_amount": float(betrag), "description": f"Aufrechnung Rechnung {debitor_rechnungsnr}",
             "partner_konto": debitorkonto},
        ],
        reference=debitor_rechnungsnr, source="aufrechnung", document_type="AUFRECHNUNG", period=tag.isoformat()[:7])
    fin.post(str(eintrag.id), bediener)
    journal_id = str(eintrag.id)
    _auszifferung(db, tenant_id, kreditor, betrag, tag, journal_id, debitor_rechnungsnr, bediener)
    _auszifferung(db, tenant_id, debitor, betrag, tag, journal_id, kreditor_rechnungsnr, bediener)
    return {"journal_entry_id": journal_id, "betrag": str(betrag), "kreditor": kreditor_rechnungsnr,
            "debitor": debitor_rechnungsnr}


def storniere_aufrechnungen(db: Session, tenant_id: str, rechnungsnr: str, *, grund: str) -> list[str]:
    """Bucht jede noch wirksame Aufrechnung eines Postens gegen und oeffnet **beide** beteiligten Posten wieder.

    Vor dem Storno einer aufgerechneten Rechnung oder Gutschrift aufrufen; liefert die gegengebuchten Buchungen.
    """
    from app.finance.zahlungsbuchung import _fin

    journale = db.execute(text(
        "SELECT DISTINCT a.journal_entry_id FROM domain_shared.op_auszifferungen a "
        "WHERE a.tenant_id = :t AND a.rechnungsnr = :r AND a.zahlungsart = :za AND NOT a.storniert"),
        {"t": tenant_id, "r": rechnungsnr, "za": ZAHLUNGSART}).scalars().all()
    for journal_id in journale:
        teile = db.execute(text(
            "SELECT a.id, a.op_id, a.gesamtbetrag_eur FROM domain_shared.op_auszifferungen a "
            "WHERE a.tenant_id = :t AND a.journal_entry_id = :j AND a.zahlungsart = :za AND NOT a.storniert FOR UPDATE"),
            {"t": tenant_id, "j": journal_id, "za": ZAHLUNGSART}).mappings().all()
        _fin(db, tenant_id).reverse(str(journal_id), reason=f"Storno Aufrechnung: {grund}"[:300])
        for teil in teile:
            db.execute(text(
                "UPDATE domain_erp.offene_posten SET offen = COALESCE(offen, 0) + :b, "
                "open_amount = COALESCE(offen, 0) + :b, op_status = CASE WHEN COALESCE(offen, 0) + :b >= betrag "
                "THEN 'offen' ELSE 'teilweise' END, updated_at = NOW() WHERE tenant_id = :t AND id = :id"),
                {"b": Decimal(str(teil["gesamtbetrag_eur"])), "t": tenant_id, "id": teil["op_id"]})
            db.execute(text(
                "UPDATE domain_shared.op_auszifferungen SET storniert = true, status = 'storniert' "
                "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": teil["id"]})
    return [str(j) for j in journale]


def gutschrift_der_annahme(db: Session, tenant_id: str, acceptance_id: str) -> Optional[str]:
    """Rechnungsnummer des Kreditorpostens der gebuchten Gutschrift zur Ernteannahme (DocFlow, Selbstfakturierung)."""
    return db.execute(text(
        "SELECT h.doc_number FROM domain_docflow.document_headers h "
        "WHERE h.tenant_id = :t AND h.doc_type = 'purchase_invoice' AND h.source_system = 'self_billing' "
        "AND h.source_ref = :r AND h.status = 'posted' AND h.deleted_at IS NULL"),
        {"t": tenant_id, "r": f"HA:{acceptance_id}"}).scalar()


def ers_aufrechnen(db: Session, tenant_id: str, header: dict[str, Any], *, tag: date,
                   bediener: str) -> Optional[dict[str, Any]]:
    """Beim Buchen einer Leistungsrechnung aus der Ernteannahme: gegen deren Gutschrift aufrechnen."""
    from app.services.ers_ernte import QUELLE_LEISTUNG

    referenz = str(header.get("source_ref") or "")
    if str(header.get("source_system") or "") != QUELLE_LEISTUNG or not referenz.startswith("HA:"):
        return None
    gutschrift = gutschrift_der_annahme(db, tenant_id, referenz[3:])
    if not gutschrift:
        raise ValidationFailedError("Leistungsrechnung ohne gebuchte Gutschrift der Ernteannahme - erst freigeben.")
    return rechne_auf(db, tenant_id, kreditor_rechnungsnr=gutschrift, debitor_rechnungsnr=str(header["doc_number"]),
                      tag=tag, bediener=bediener)


#: Bedingung je Kreditorposten (``domain_erp.offene_posten`` ohne Alias): Gutschrift einer Ernteannahme, deren
#: Leistungsrechnung noch nicht gebucht ist. Bis dahin zahlt der Zahlungslauf nicht - sonst ginge der volle Warenwert
#: hinaus, obwohl Leistungen aufzurechnen sind.
ERS_ZURUECKGEHALTEN = """EXISTS (
    SELECT 1 FROM domain_docflow.document_headers g
    JOIN domain_docflow.document_headers h ON h.tenant_id = g.tenant_id AND h.doc_type = 'sales_invoice'
         AND h.source_system = 'ernte_leistung' AND h.source_ref = g.source_ref AND h.deleted_at IS NULL
         AND h.status NOT IN ('posted', 'reversed', 'cancelled')
    WHERE g.tenant_id = offene_posten.tenant_id AND g.doc_type = 'purchase_invoice'
      AND g.source_system = 'self_billing' AND g.deleted_at IS NULL AND g.doc_number = offene_posten.rechnungsnr)"""

#: Gutschrift mit offenem Einwand (Widerspruch oder Beanstandung): bis zur Klaerung keine Zahlung.
EINWAND_OFFEN = """EXISTS (
    SELECT 1 FROM domain_docflow.document_headers g
    JOIN domain_docflow.gutschrift_einwaende e ON e.tenant_id = g.tenant_id AND e.header_id = g.id
         AND e.stand = 'offen'
    WHERE g.tenant_id = offene_posten.tenant_id AND g.doc_type = 'purchase_invoice'
      AND g.source_system = 'self_billing' AND g.deleted_at IS NULL AND g.doc_number = offene_posten.rechnungsnr)"""


def pruefe_zahlbar(db: Session, tenant_id: str, *, op_ids: list[str], rechnungsnummern: list[str]) -> None:
    """Zahlungslauf: keine Ernte-Gutschrift, deren Leistungsrechnung noch nicht gebucht (und aufgerechnet) ist."""
    if not op_ids and not rechnungsnummern:
        return
    gesperrt = db.execute(text(  # nosec B608 - Bedingung ist ein Code-Literal, Werte sind gebunden
        "SELECT rechnungsnr FROM domain_erp.offene_posten WHERE tenant_id = :t AND konto_typ = 'kreditoren' "
        "AND (id = ANY(:ids) OR rechnungsnr = ANY(:nr)) AND " + ERS_ZURUECKGEHALTEN),
        {"t": tenant_id, "ids": op_ids, "nr": rechnungsnummern}).scalars().all()
    if gesperrt:
        raise ValidationFailedError("Gutschrift " + ", ".join(sorted(set(gesperrt))) + " wird erst bezahlt, wenn die "
                                    "Leistungsrechnung der Ernteannahme gebucht und aufgerechnet ist.")
    strittig = db.execute(text(  # nosec B608 - Bedingung ist ein Code-Literal, Werte sind gebunden
        "SELECT rechnungsnr FROM domain_erp.offene_posten WHERE tenant_id = :t AND konto_typ = 'kreditoren' "
        "AND (id = ANY(:ids) OR rechnungsnr = ANY(:nr)) AND " + EINWAND_OFFEN),
        {"t": tenant_id, "ids": op_ids, "nr": rechnungsnummern}).scalars().all()
    if strittig:
        raise ValidationFailedError("Gutschrift " + ", ".join(sorted(set(strittig))) + " hat einen offenen Einwand "
                                    "(Widerspruch oder Beanstandung) und wird bis zur Klaerung nicht bezahlt.")
