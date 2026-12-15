"""Gutschriftsverfahren (Selbstfakturierung, § 14 Abs. 2 Satz 2 UStG) in DocFlow: purchase_invoice ist der Beleg.

Seit 15.12.2026 (ERS ueber Docflow, Schnitt 3) stellt die Erntefreigabe die Gutschrift ueber ``stelle_gutschrift_aus``
aus: Entwurf, Freigabe (Belegnummer aus dem Nummernkreis) und Buchung (Journal, Kreditorposten) in DocFlow, in der
Transaktion der Freigabe. Einwaende (Widerspruch, Beanstandung) haengen am DocFlow-Kopf (``gutschrift_einwaende``).

Wichtig: Die Anlage hier darf die Aufrufer-Transaktion nicht committen (Erntefreigabe
läuft in ``begin_nested``). Deshalb kein ``DocflowService.create_document`` /
``create_snapshot`` (die committen), sondern ``_apply_create`` + ``flush``.
"""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal
from hashlib import sha256
from typing import Optional, Union

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.belegvertrag import BELEGARTEN
from app.core.exceptions import ConflictError, ValidationFailedError
from app.services.beleg_anlage import Position, _belegtag

QUELLE = "self_billing"
ART = "purchase_invoice"


def lege_self_billing_beleg_an(
    db: Session,
    tenant_id: str,
    *,
    supplier_id: str,
    invoice_number: str,
    tax_code: str,
    net_amount: Decimal,
    description: str,
    harvest_acceptance_id: Optional[str],
    akteur: str,
    document_date: Optional[Union[date, datetime]] = None,
    ware: Optional[dict] = None,
    bausteine: Optional[dict] = None,
) -> str:
    """Legt DocFlow-``purchase_invoice``-Entwurf an; ohne Session-Commit.

    ``document_date`` steuert historische Steuerschlüssel (Lieferdatum); Default: Geschäftstag.
    ``ware`` (Erntefreigabe, ``app.services.ers_ernte.warenposition``): echte Warenposition mit Abrechnungsmenge B,
    Preis je t und Nachweis statt der Pauschalzeile; ihr Netto muss ``net_amount`` treffen.
    """
    from app.api.v1.schemas.docflow_schemas import DocflowCreateRequest, DocflowLineInput
    from app.services.docflow_create_command import _apply_create
    from app.services.docflow_service import DocflowService

    if harvest_acceptance_id:
        existing = db.execute(
            text(
                "SELECT id FROM domain_docflow.document_headers "
                "WHERE tenant_id = :t AND doc_type = :a AND source_system = :q "
                "AND source_ref = :r AND deleted_at IS NULL LIMIT 1"
            ),
            {"t": tenant_id, "a": ART, "q": QUELLE, "r": f"HA:{harvest_acceptance_id}"},
        ).scalar()
        if existing:
            raise ConflictError("DocFlow-Self-Billing-Beleg für diese Annahme existiert bereits.")
        referenz = f"HA:{harvest_acceptance_id}"
    else:
        referenz = invoice_number

    netto = Decimal(str(net_amount)).quantize(Decimal("0.01"))
    if netto <= 0:
        raise ValidationFailedError("Self-Billing-Netto muss positiv sein.")

    idempotenz = f"self_billing:{tenant_id}:{referenz}"
    variante = BELEGARTEN[ART]
    anhang = sha256(idempotenz.encode()).hexdigest()[:6]
    entwurf = f"{invoice_number}"[:72] + f"-{anhang}"
    partner = (
        {"supplier_id": supplier_id}
        if variante.partnerrolle == "lieferant"
        else {"customer_id": supplier_id}
    )
    position = Position(
        artikel_nr="SELF-BILLING",
        bezeichnung=(description or f"Self-Billing {invoice_number}")[:500],
        menge=1.0,
        einzelpreis=float(netto),
        steuerschluessel=tax_code,
    )
    if document_date is None:
        belegdatum = _belegtag()
    elif isinstance(document_date, datetime):
        belegdatum = document_date
    else:
        belegdatum = datetime.combine(document_date, time(), tzinfo=timezone.utc)
    if ware is not None:
        zeile = DocflowLineInput(**{k: v for k, v in ware.items() if k != "metadata"}, tax_code=tax_code)
    else:
        zeile = DocflowLineInput(
            article_number=position.artikel_nr,
            description=position.bezeichnung,
            quantity=position.menge,
            unit=position.einheit,
            unit_price=position.einzelpreis if variante.mit_preisen else 0,
            tax_code=position.steuerschluessel,
        )
    anfrage = DocflowCreateRequest(
        doc_type=ART,
        doc_number=entwurf,
        status="draft",
        source_system=QUELLE[:40],
        source_ref=referenz[:80],
        currency="EUR",
        document_date=belegdatum,
        idempotency_key=None,  # Aufrufer (Ernte-_run) besitzt Idempotenz; kein create_snapshot-Commit
        **partner,
        items=[zeile],
        bausteine=bausteine or {},
    )
    service = DocflowService(db, tenant_id, akteur or "self_billing")
    doc_id = _apply_create(service, anfrage, None)
    db.flush()
    if ware is not None:
        from app.services.ers_ernte import schreibe_positionsmetadaten

        summe = db.execute(text("SELECT total_net FROM domain_docflow.document_headers WHERE tenant_id = :t AND id = :d"),
                           {"t": tenant_id, "d": str(doc_id)}).scalar()
        if summe is None or Decimal(str(summe)) != netto:
            raise ConflictError("Warenposition der Gutschrift trifft den Warenwert der Berechnung nicht.")
        schreibe_positionsmetadaten(db, tenant_id, str(doc_id), ware.get("metadata") or {})
    return str(doc_id)


def pflichttexte(taxation_type: str, satz: Decimal) -> dict[str, str]:
    """Pflichtangaben der Gutschrift als Kopfbaustein ``texte`` - stehen auf Druck und Beleg.

    § 14 Abs. 4 Satz 1 Nr. 10 UStG: die Angabe "Gutschrift". § 24 UStG: der Durchschnittssatz des Landwirts.
    § 19 UStG: Hinweis auf die Kleinunternehmerregelung (keine Steuer ausgewiesen).
    """
    satz_text = f"{Decimal(str(satz)).normalize():f}".replace(".", ",")
    if taxation_type == "ustg24_flat_rate":
        kopf = f"Durchschnittssatzbesteuerung nach § 24 UStG, Steuersatz {satz_text} %."
    elif taxation_type == "small_business":
        kopf = "Kleinunternehmer nach § 19 UStG - keine Umsatzsteuer ausgewiesen."
    else:
        kopf = f"Umsatzsteuer {satz_text} %."
    return {
        "betreff": "Gutschrift",
        "kopftext": kopf,
        "fusstext": "Gutschrift im Sinne des § 14 Abs. 2 Satz 2 UStG. Abrechnung durch den Leistungsempfaenger "
                    "aufgrund vorheriger Vereinbarung.",
    }


def stelle_gutschrift_aus(
    db: Session,
    tenant_id: str,
    *,
    supplier_id: str,
    tax_code: str,
    taxation_type: str,
    satz: Decimal,
    netto: Decimal,
    ware: dict,
    acceptance_id: str,
    acceptance_number: str,
    akteur: str,
    belegdatum: Union[date, datetime],
    steuerkontext: Optional[dict] = None,
) -> dict:
    """Gutschrift zur Ernteannahme: anlegen, freigeben, buchen - ohne eigenen Abschluss (Transaktion der Freigabe).

    ``steuerkontext`` (Besteuerungsart und Ergebnis der Steuerfindung zum Lieferdatum) steht an der Warenposition
    (``metadata.gutschriftsverfahren``) - nach der Buchung unveraenderlich; ein Storno rechnet nie neu.
    Gibt den gebuchten Kopf zurueck (id, doc_number, total_net, total_tax, total_gross)."""
    from app.api.v1.schemas.docflow_schemas import DocflowPostRequest
    from app.services.docflow_service import DocflowService

    kontext = {"taxation_type": taxation_type, "tax_code": tax_code, "rate": str(satz),
               **{k: str(v) if isinstance(v, (Decimal, date)) else v for k, v in (steuerkontext or {}).items()}}
    ware = {**ware, "metadata": {**(ware.get("metadata") or {}), "gutschriftsverfahren": kontext}}
    doc_id = lege_self_billing_beleg_an(
        db, tenant_id, supplier_id=supplier_id, invoice_number=f"GS-{acceptance_number}", tax_code=tax_code,
        net_amount=netto, description=f"Gutschrift Ernteannahme {acceptance_number}",
        harvest_acceptance_id=acceptance_id, akteur=akteur, document_date=belegdatum, ware=ware,
        bausteine={"texte": pflichttexte(taxation_type, satz)})
    svc = DocflowService(db, tenant_id, akteur)
    svc.release(doc_id, f"ers-gutschrift-freigeben-{acceptance_id}", None, akteur, commit=False)
    tag = belegdatum.date() if isinstance(belegdatum, datetime) else belegdatum
    svc.post_document(doc_id, DocflowPostRequest(idempotency_key=f"ers-gutschrift-buchen-{acceptance_id}",
                                                 posting_date=tag, posted_by=akteur), commit=False)
    kopf = db.execute(text(
        "SELECT id, doc_number, status, total_net, total_tax, total_gross FROM domain_docflow.document_headers "
        "WHERE tenant_id = :t AND id = :id"), {"t": tenant_id, "id": doc_id}).mappings().one()
    if kopf["status"] != "posted":
        raise ConflictError("Gutschrift der Ernteannahme ist nicht gebucht.")
    return dict(kopf)


def gutschrift_der_annahme(db: Session, tenant_id: str, acceptance_id: str) -> Optional[dict]:
    """Der gebuchte (oder stornierte) DocFlow-Kopf der Gutschrift zu einer Ernteannahme."""
    zeile = db.execute(text(
        "SELECT id, doc_number, status, total_gross FROM domain_docflow.document_headers "
        "WHERE tenant_id = :t AND doc_type = :a AND source_system = :q AND source_ref = :r AND deleted_at IS NULL "
        "ORDER BY created_at DESC LIMIT 1"),
        {"t": tenant_id, "a": ART, "q": QUELLE, "r": f"HA:{acceptance_id}"}).mappings().first()
    return dict(zeile) if zeile else None


def verknuepfe_erweiterung(
    db: Session,
    tenant_id: str,
    *,
    self_billing_invoice_id: str,
    docflow_header_id: str,
) -> None:
    """Schreibt DocFlow-Kopf-ID an die Agrar-Erweiterung."""
    updated = db.execute(
        text(
            "UPDATE domain_finance.self_billing_invoices "
            "SET docflow_header_id = :d, updated_at = NOW() "
            "WHERE id = :id AND tenant_id = :t AND docflow_header_id IS NULL"
        ),
        {"d": docflow_header_id, "id": self_billing_invoice_id, "t": tenant_id},
    )
    if updated.rowcount == 0:
        # bereits verknüpft oder fehlende Zeile — bei Idempotenz ok wenn gleiche ID
        current = db.execute(
            text(
                "SELECT docflow_header_id FROM domain_finance.self_billing_invoices "
                "WHERE id = :id AND tenant_id = :t"
            ),
            {"id": self_billing_invoice_id, "t": tenant_id},
        ).scalar()
        if current != docflow_header_id:
            raise ConflictError(
                "Self-Billing-Erweiterung ist bereits mit einem anderen DocFlow-Beleg verknüpft."
            )


def assert_fuehrender_beleg_ist_docflow(
    db: Session, tenant_id: str, self_billing_invoice_id: str
) -> None:
    """Ratsche: gebuchte Self-Billing-Erweiterung braucht DocFlow-Kopf."""
    row = db.execute(
        text(
            "SELECT docflow_header_id, journal_entry_id FROM domain_finance.self_billing_invoices "
            "WHERE id = :id AND tenant_id = :t"
        ),
        {"id": self_billing_invoice_id, "t": tenant_id},
    ).mappings().first()
    if not row:
        raise ValidationFailedError("Self-Billing-Erweiterung nicht gefunden.")
    if row["journal_entry_id"] and not row["docflow_header_id"]:
        raise ValidationFailedError(
            "Gebuchte Self-Billing ohne DocFlow-Führungsbeleg — Doppelbelegführung verboten."
        )
