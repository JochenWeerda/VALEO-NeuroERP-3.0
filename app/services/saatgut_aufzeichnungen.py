"""Aufzeichnungen ueber Ein- und Ausgaenge von Saatgut nach der Saatgutaufzeichnungsverordnung (Schritt S1a, 17.12.2026).

§ 1 Abs. 1 SaatAufzV: Wer Saatgut gewerbsmaessig in den Verkehr bringt, abfuellt oder fuer andere bearbeitet, zeichnet
alle Ein- und Ausgaenge systematisch auf - Tag, Lieferant bzw. Empfaenger, Menge, Art, Kategorie, Sortenbezeichnung
und die kennzeichnende Nummer (Anerkennungsnummer bei anerkanntem Saatgut). Elektronisch gefuehrte Aufzeichnungen
werden mit den Belegen (Lieferscheine, Rechnungen, Wiegescheine) sechs Jahre aufbewahrt (§ 1 Abs. 5).

Die Aufzeichnung wird nicht doppelt gefuehrt, sondern aus den freigegebenen Belegen gelesen (ADR artikelvarianten-
katalogquellen, Punkt 26): Belege sind nach der Freigabe unveraenderlich und werden nach GoBD laenger als sechs Jahre
aufbewahrt. Eingang ist der Wareneingang; Ausgang sind Lieferschein, Kassenbon und die Rechnung ohne vorausgehende
Lieferung. Saatgut ist eine Position, deren Artikel eine Sorte traegt (Referenzmerkmal), die ein Saatgutabbild hat
oder deren Charge zu einer Saatgutpartie gehoert. Ein stornierter Beleg bleibt sichtbar, mit Kennzeichen.

Jede Zeile nennt, welche Pflichtangabe fehlt - eine Aufzeichnung ohne Sortenbezeichnung oder Anerkennungsnummer faellt
so vor der Kontrolle auf, nicht in ihr. Nicht abgebildet: die Erleichterung fuer Kleinpackungen an Letztverbraucher
(§ 1 Abs. 3) und die Angaben zur Bearbeitung und Mischung (§ 1 Abs. 1 Nr. 8, 9).
"""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

#: Eine Rueckgabe an der Kasse ist ein Eingang; ein stornierter Bon bleibt als storniert stehen.
EINGANG = ("goods_receipt", "pos_retoure")
AUSGANG = ("sales_delivery", "pos_receipt", "sales_invoice")
RICHTUNGEN = ("eingang", "ausgang")
MAX_ZEILEN = 5000

_SQL = (
    "SELECT h.id AS beleg_id, h.doc_type, h.doc_number AS beleg_nr, h.status, "
    "       (h.document_date AT TIME ZONE 'Europe/Berlin')::date AS datum, "
    "       CASE WHEN h.doc_type IN ('goods_receipt', 'pos_retoure') THEN 'eingang' ELSE 'ausgang' END AS richtung, "
    "       COALESCE(l.firmenname, NULLIF(bps.name_1, ''), NULLIF(bp.name_1, ''), c.company_name) AS partner, "
    "       COALESCE(l.lieferantennummer, bps.partner_number, c.customer_number, h.supplier_id, h.customer_id) "
    "       AS partner_nr, "
    "       i.line_number AS position, i.article_number AS artikelnummer, i.description AS bezeichnung, "
    "       i.quantity AS menge, i.unit AS einheit, (i.saatgut->>'kg')::numeric AS kg, "
    "       so.sorte_id, COALESCE(so.name, p.sorte_bezeichnung) AS sortenbezeichnung, "
    "       COALESCE(so.art_botanisch, so.crop_type, p.art_code) AS art, p.z_stufe AS kategorie, "
    "       p.anerkennungsnr, p.partie_nr, COALESCE(i.saatgut->'partie'->>'charge', i.charge) AS charge "
    "FROM domain_docflow.document_items i "
    "JOIN domain_docflow.document_headers h ON h.id = i.header_id AND h.tenant_id = i.tenant_id "
    "LEFT JOIN domain_einkauf.lieferanten l ON h.doc_type = 'goods_receipt' AND l.tenant_id = h.tenant_id "
    "     AND (l.id::text = h.supplier_id OR l.lieferantennummer = h.supplier_id) "
    "LEFT JOIN domain_crm.business_partners bps ON h.doc_type = 'goods_receipt' AND l.id IS NULL "
    "     AND bps.tenant_id = h.tenant_id AND bps.partner_id::text = h.supplier_id "
    "LEFT JOIN domain_crm.customers c ON h.doc_type <> 'goods_receipt' AND c.tenant_id = h.tenant_id "
    "     AND (c.id = h.customer_id OR c.customer_number = h.customer_id) "
    "LEFT JOIN domain_crm.business_partners bp ON bp.partner_id = c.business_partner_id AND bp.tenant_id = c.tenant_id "
    "LEFT JOIN LATERAL (SELECT s.id AS sorte_id, s.name, s.crop_type, s.art_botanisch FROM domain_inventory.merkmal_definitionen m "
    "     JOIN domain_shared.agrar_sorten s ON s.tenant_id = m.tenant_id "
    "      AND s.id = i.artikel_abbild->'merkmale'->>m.schluessel "
    "     WHERE m.tenant_id = i.tenant_id AND m.referenz_auf = 'sorte' LIMIT 1) so ON TRUE "
    "LEFT JOIN LATERAL (SELECT sp.sorte_bezeichnung, sp.art_code, sp.z_stufe, sp.anerkennungsnr, sp.partie_nr "
    "     FROM domain_inventory.inventory_lots lot "
    "     JOIN domain_agrar.saatgut_partien sp ON sp.id = lot.saatgut_partie_id AND sp.tenant_id = lot.tenant_id "
    "     WHERE lot.tenant_id = i.tenant_id AND lot.article_id = i.article_id "
    "       AND (lot.id = i.batch_id OR lot.lot_number = COALESCE(i.saatgut->'partie'->>'charge', i.charge)) "
    "     ORDER BY (lot.id = i.batch_id) DESC LIMIT 1) p ON TRUE "
    "LEFT JOIN domain_docflow.document_items qi ON qi.tenant_id = i.tenant_id AND qi.id = i.source_line_id "
    "LEFT JOIN domain_docflow.document_headers q ON q.tenant_id = qi.tenant_id AND q.id = qi.header_id "
    "WHERE i.tenant_id = :t AND h.doc_type IN ('goods_receipt', 'pos_retoure', 'sales_delivery', 'pos_receipt', "
    "      'sales_invoice') "
    "  AND h.status NOT IN ('draft', 'cancelled') AND h.deleted_at IS NULL "
    "  AND (h.document_date AT TIME ZONE 'Europe/Berlin')::date BETWEEN :von AND :bis "
    "  AND (CAST(:richtung AS text) IS NULL "
    "       OR (h.doc_type IN ('goods_receipt', 'pos_retoure')) = (CAST(:richtung AS text) = 'eingang')) "
    # Rechnung aus einem Lieferschein oder Bon: der Ausgang steht schon beim Vorgaenger.
    # COALESCE: ohne Vorgaenger ist q NULL - NOT (... AND NULL) waere NULL und striche die Zeile.
    "  AND NOT COALESCE(h.doc_type = 'sales_invoice' AND q.doc_type IN ('sales_delivery', 'pos_receipt') "
    "                   AND q.status NOT IN ('draft', 'cancelled'), FALSE) "
    "  AND (so.name IS NOT NULL OR i.saatgut IS NOT NULL OR p.partie_nr IS NOT NULL) "
    "ORDER BY h.document_date, h.doc_number, i.line_number LIMIT :limit")

_PFLICHT = (("partner", "Lieferant bzw. Empfaenger"), ("menge", "Menge"), ("art", "Art"),
            ("kategorie", "Kategorie"), ("sortenbezeichnung", "Sortenbezeichnung"), ("nummer", "Anerkennungsnummer"))

_CSV_SPALTEN = ("datum", "richtung", "beleg_nr", "partner", "partner_nr", "artikelnummer", "bezeichnung", "menge",
                "einheit", "kg", "art", "kategorie", "sortenbezeichnung", "nummer", "charge", "storniert", "fehlt")


def aufzeichnungen(db: Session, tenant_id: str, von: date, bis: date, richtung: Optional[str] = None,
                   limit: int = MAX_ZEILEN) -> list[dict[str, Any]]:
    """Ein- und Ausgaenge von Saatgut im Zeitraum, je Belegposition, mit fehlenden Pflichtangaben."""
    if richtung is not None and richtung not in RICHTUNGEN:
        raise ValueError(f"Unbekannte Richtung {richtung!r}. Erlaubt: {', '.join(RICHTUNGEN)}")
    if von > bis:
        raise ValueError("Der Zeitraum beginnt nach seinem Ende.")
    zeilen = []
    for z in db.execute(text(_SQL), {"t": tenant_id, "von": von, "bis": bis, "richtung": richtung,
                                     "limit": max(1, min(limit, MAX_ZEILEN))}).mappings():
        zeile = dict(z)
        # Anerkanntes Saatgut fuehrt die Anerkennungsnummer, sonst die Partienummer (Behelfs-/Standardsaatgut).
        zeile["nummer"] = zeile["anerkennungsnr"] or zeile["partie_nr"]
        zeile["storniert"] = zeile["status"] == "reversed"
        zeile["fehlt"] = [name for feld, name in _PFLICHT if zeile.get(feld) in (None, "")]
        zeilen.append(zeile)
    return zeilen


def _csv_wert(spalte: str, wert: Any) -> str:
    if spalte == "fehlt":
        return ", ".join(wert or [])
    if spalte == "storniert":
        return "ja" if wert else ""
    if wert is None:
        return ""
    return _ohne_formel(wert.isoformat() if isinstance(wert, date) else str(wert))


def als_csv(zeilen: list[dict[str, Any]]) -> str:
    """Aufzeichnung fuer die Saatgutverkehrskontrolle: Semikolon, deutsche Spaltennamen wie in der Maske."""
    puffer = io.StringIO()
    schreiber = csv.writer(puffer, delimiter=";", lineterminator="\r\n")
    schreiber.writerow(_CSV_SPALTEN)
    schreiber.writerows([_csv_wert(spalte, z.get(spalte)) for spalte in _CSV_SPALTEN] for z in zeilen)
    return puffer.getvalue()


def _ohne_formel(wert: str) -> str:
    """Kein Tabellen-Formelbeginn aus Stammdaten (CSV-Injektion)."""
    return "'" + wert if wert[:1] in ("=", "+", "-", "@") and not _zahl(wert) else wert


def _zahl(wert: str) -> bool:
    try:
        float(wert)
    except ValueError:
        return False
    return True
