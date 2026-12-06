"""Belegbezogene Vorbereitung der Zusammenfassenden Meldung nach § 18a UStG."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, EntityNotFoundError, ValidationFailedError
from app.finance.steuerfindung.ust_id_pruefung import auslaendisch_eu, normalisieren
from app.finance.ustva import perioden

Meldeart = Literal["lieferung", "leistung", "dreieck"]


class ZmBestaetigung(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    position_id: str = Field(min_length=1, max_length=36)
    ausgefuehrt_am: date
    meldeart: Meldeart
    ust_id: str = Field(min_length=3, max_length=24)
    begruendung: str = Field(min_length=5, max_length=500)


class ZmZeile(BaseModel):
    ust_id: str
    meldeart: Meldeart
    bemessungsgrundlage: Decimal
    positionen: int


def meldemonat(meldeart: Meldeart, ausgefuehrt: date, rechnung: date) -> str:
    """§ 18a Abs. 8 UStG, Monatszuordnung zu einem bereits ausgeführten Umsatz."""
    if meldeart != "lieferung":
        return ausgefuehrt.isoformat()[:7]
    monat_rechnung = (rechnung.year, rechnung.month)
    folgemonat = (ausgefuehrt.year + (ausgefuehrt.month == 12), ausgefuehrt.month % 12 + 1)
    jahr, monat = min(monat_rechnung, folgemonat)
    return f"{jahr:04d}-{monat:02d}"


def bestaetigen(db: Session, tenant_id: str, daten: ZmBestaetigung, bearbeiter: str) -> str:
    position = db.execute(text("""
        SELECT h.document_date::date AS rechnungsdatum, h.currency, i.line_total_net, i.line_total_tax,
               i.metadata->'steuerentscheidung' AS steuerentscheidung
        FROM domain_docflow.document_items i
        JOIN domain_docflow.document_headers h ON (h.tenant_id, h.id) = (i.tenant_id, i.header_id)
        WHERE i.tenant_id = :t AND i.id = :position AND h.doc_type = 'sales_invoice'
          AND h.status = 'posted' AND h.deleted_at IS NULL
          AND EXISTS (
              SELECT 1 FROM domain_docflow.document_postings p
              JOIN domain_erp.journal_entries j ON j.tenant_id = p.tenant_id AND j.id = p.journal_entry_id
              WHERE p.tenant_id = h.tenant_id AND p.header_id = h.id
                AND p.posting_type = 'post' AND j.status = 'posted'
          ) FOR UPDATE OF h
    """), {"t": tenant_id, "position": daten.position_id}).mappings().one_or_none()
    if not position:
        raise EntityNotFoundError("Gebuchte Verkaufsrechnungsposition", daten.position_id)
    if position["currency"] != "EUR" or (position["line_total_net"] or 0) <= 0 or not position["rechnungsdatum"]:
        raise ValidationFailedError("ZM-Bestätigung erfordert ein Rechnungsdatum und einen positiven EUR-Nettobetrag.")
    if position["line_total_tax"] != 0:
        raise ValidationFailedError("Die Position enthält deutsche Umsatzsteuer und benötigt Klärung.")
    ust_id = normalisieren(daten.ust_id)
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{2,18}", ust_id) or not auslaendisch_eu(ust_id):
        raise ValidationFailedError("Eine ausländische EU-USt-IdNr. ist erforderlich.")
    entscheidung = position["steuerentscheidung"] or {}
    nachweis = entscheidung.get("zm_nachweis") or {}
    if daten.meldeart == "lieferung" and nachweis:
        if nachweis.get("ust_id") != ust_id or entscheidung.get("abweichung"):
            raise ValidationFailedError("Die EU-Lieferung weicht vom gespeicherten Steuerbelegnachweis ab.")
    monat = meldemonat(daten.meldeart, daten.ausgefuehrt_am, position["rechnungsdatum"])
    neu = db.execute(text("""
        INSERT INTO domain_erp.zm_belegnachweise
            (tenant_id, position_id, ust_id, meldeart, ausgefuehrt_am, meldemonat,
             bemessungsgrundlage, bearbeiter, begruendung)
        VALUES (:t, :position, :ust_id, :art, :datum, :monat, :betrag, :wer, :grund)
        ON CONFLICT (tenant_id, position_id) DO NOTHING RETURNING meldemonat
    """), {"t": tenant_id, "position": daten.position_id, "ust_id": ust_id, "art": daten.meldeart,
           "datum": daten.ausgefuehrt_am, "monat": monat, "betrag": position["line_total_net"],
           "wer": bearbeiter, "grund": daten.begruendung}).scalar_one_or_none()
    if neu is None:
        raise ConflictError("Diese Position ist bereits bestätigt. Änderungen gehören in die Berichtigung.")
    return neu


def vorschau(db: Session, tenant_id: str, zeitraum: str) -> list[ZmZeile]:
    try:
        monate = perioden(zeitraum)
    except ValueError as exc:
        raise ValidationFailedError(str(exc)) from exc
    zeilen = db.execute(text("""
        SELECT ust_id, meldeart, SUM(bemessungsgrundlage) AS bemessungsgrundlage, COUNT(*) AS positionen
        FROM domain_erp.zm_belegnachweise
        WHERE tenant_id = :t AND meldemonat = ANY(:monate)
        GROUP BY ust_id, meldeart ORDER BY ust_id, meldeart
    """), {"t": tenant_id, "monate": monate}).mappings()
    return [ZmZeile.model_validate(z) for z in zeilen]
