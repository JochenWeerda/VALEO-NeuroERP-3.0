"""Rohertrag je Vorgang (Z2d-4, 08.12.2026) - Projektion aus Belegen und Buchungen, keine zweite Rohertragsrechnung.

Ein Vorgang ist ein Verkaufsauftrag mit seiner Streckenbestellung (Docflow ``order_to_drop_ship``). Je Auftragsposition:

* **erwartet**  = Auftragsnetto - Netto der Streckenbestellung (Kontrakt-/Bestellpreise),
* **vorlaeufig** = Verkauf (gebuchte Ausgangsrechnung, sonst Auftrag anteilig zur gelieferten Menge) - WE/RE-Wert der
  bestaetigten Lieferung,
* **endgueltig** = gebuchte Ausgangsrechnung - gebuchte Eingangsrechnung (inkl. der dort verrechneten Preis- und
  Qualitaetsdifferenzen und der aktivierungsfaehigen Anschaffungsnebenkosten; eigenstaendige Dienstleistungen stehen
  getrennt in ``dienstleistungen`` - Abrechnungsmodell A-D, keine Doppelzaehlung).

Der Stand je Position ist der weitestgehende: endgueltig, sobald beide Seiten vollstaendig berechnet sind. Sichten je
Vorgang, Artikel, Kontrakt, Kunde, Lieferant. Die periodische D5-Rechnung (``rohertrag.py``) bleibt die Gesamtsicht ueber
die Konten. Nachtraegliche Skonti und Boni kommen mit Z5 (Skonto aus dem Zahlungsplan) hinzu.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError

GRUPPEN = ("vorgang", "artikel", "kontrakt", "kunde", "lieferant")
NULL = Decimal("0.00")


def _d(wert: Any) -> Decimal:
    return Decimal(str(wert if wert is not None else 0)).quantize(Decimal("0.01"))


#: Warenpositionen gebuchter Eingangsrechnungen zur Auftragsposition ``ai`` (aus Bestellung oder Wareneingang).
_WAREN_DER_POSITION = """
    SELECT ei.id FROM domain_docflow.document_items ei
    JOIN domain_docflow.document_items bi ON bi.tenant_id = ei.tenant_id
         AND (bi.id = ei.source_line_id OR bi.id = (SELECT gi.source_line_id FROM domain_docflow.document_items gi
                                                  WHERE gi.tenant_id = ei.tenant_id AND gi.id = ei.source_line_id))
    WHERE ei.tenant_id = a.tenant_id AND bi.source_line_id = ai.id"""


def positionen(db: Session, tenant_id: str, *, von: Optional[str] = None,
               bis: Optional[str] = None) -> list[dict[str, Any]]:
    """Je Auftragsposition einer Strecke die drei Rohertragsstaende (Datum = Auftragsdatum, ``von``/``bis`` JJJJ-MM-TT)."""
    zeilen = db.execute(text("""
        WITH strecke AS (
            SELECT DISTINCT l.from_header_id AS auftrag, l.to_header_id AS bestellung
            FROM domain_docflow.document_links l
            JOIN domain_docflow.document_headers b ON b.tenant_id = l.tenant_id AND b.id = l.to_header_id
            WHERE l.tenant_id = :t AND l.relation_type = 'order_to_drop_ship'
              AND b.status NOT IN ('reversed', 'cancelled') AND b.deleted_at IS NULL
        )
        SELECT a.id AS auftrag_id, a.doc_number AS vorgang, a.document_date, a.customer_id AS kunde,
               ai.id AS position_id, ai.article_number AS artikel, ai.contract_ref AS kontrakt, ai.quantity AS menge,
               ai.line_total_net AS vk_auftrag,
               (SELECT max(b.supplier_id) FROM strecke s JOIN domain_docflow.document_headers b ON b.id = s.bestellung
                WHERE s.auftrag = a.id) AS lieferant,
               (SELECT coalesce(sum(bi.line_total_net), 0) FROM domain_docflow.document_items bi
                JOIN strecke s ON s.bestellung = bi.header_id
                WHERE bi.tenant_id = a.tenant_id AND bi.source_line_id = ai.id) AS ek_bestellung,
               (SELECT coalesce(sum(p.menge), 0) FROM domain_erp.we_re_positionen p
                JOIN domain_docflow.document_items gi ON gi.tenant_id = p.tenant_id AND gi.id = p.lieferung_position_id
                JOIN domain_docflow.document_items bi ON bi.tenant_id = gi.tenant_id AND bi.id = gi.source_line_id
                WHERE p.tenant_id = a.tenant_id AND bi.source_line_id = ai.id AND p.status <> 'storniert')
                   AS geliefert,
               (SELECT coalesce(sum(p.betrag), 0) FROM domain_erp.we_re_positionen p
                JOIN domain_docflow.document_items gi ON gi.tenant_id = p.tenant_id AND gi.id = p.lieferung_position_id
                JOIN domain_docflow.document_items bi ON bi.tenant_id = gi.tenant_id AND bi.id = gi.source_line_id
                WHERE p.tenant_id = a.tenant_id AND bi.source_line_id = ai.id
                  AND p.status IN ('gebucht', 'teilverrechnet', 'verrechnet')) AS we_re_wert,
               (SELECT count(*) FROM domain_erp.we_re_positionen p
                JOIN domain_docflow.document_items gi ON gi.tenant_id = p.tenant_id AND gi.id = p.lieferung_position_id
                JOIN domain_docflow.document_items bi ON bi.tenant_id = gi.tenant_id AND bi.id = gi.source_line_id
                WHERE p.tenant_id = a.tenant_id AND bi.source_line_id = ai.id AND p.status = 'klaerung') AS klaerungen,
               (SELECT row(coalesce(sum(ri.line_total_net), 0), coalesce(sum(ri.quantity), 0))
                FROM domain_docflow.document_items ri
                JOIN domain_docflow.document_headers r ON r.tenant_id = ri.tenant_id AND r.id = ri.header_id
                WHERE ri.tenant_id = a.tenant_id AND r.doc_type = 'sales_invoice' AND r.status = 'posted'
                  AND (ri.source_line_id = ai.id OR ri.source_line_id IN (
                        SELECT li.id FROM domain_docflow.document_items li WHERE li.tenant_id = a.tenant_id
                          AND li.source_line_id = ai.id))) AS _vk,
               (SELECT row(coalesce(sum(ei.line_total_net), 0), coalesce(sum(ei.quantity), 0))
                FROM domain_docflow.document_items ei
                JOIN domain_docflow.document_headers e ON e.tenant_id = ei.tenant_id AND e.id = ei.header_id
                JOIN domain_docflow.document_items bi ON bi.tenant_id = ei.tenant_id
                     AND (bi.id = ei.source_line_id OR bi.id = (SELECT gi.source_line_id FROM domain_docflow.document_items gi
                                                              WHERE gi.tenant_id = ei.tenant_id AND gi.id = ei.source_line_id))
                WHERE ei.tenant_id = a.tenant_id AND e.doc_type = 'purchase_invoice' AND e.status = 'posted'
                  AND bi.source_line_id = ai.id) AS _ek,
               (SELECT coalesce(sum(di.line_total_net) FILTER (
                           WHERE di.metadata->>'behandlung' = 'anschaffungsnebenkosten'), 0)
                FROM domain_docflow.document_items di
                JOIN domain_docflow.document_headers e ON e.tenant_id = di.tenant_id AND e.id = di.header_id
                WHERE di.tenant_id = a.tenant_id AND e.doc_type = 'purchase_invoice' AND e.status = 'posted'
                  AND di.metadata->>'kategorie' = 'D' AND di.metadata->>'bezug_position' IN ({WAREN_DER_POSITION}))
                   AS nebenkosten,
               (SELECT coalesce(sum(di.line_total_net) FILTER (WHERE di.metadata->>'behandlung' = 'dienstleistung'), 0)
                FROM domain_docflow.document_items di
                JOIN domain_docflow.document_headers e ON e.tenant_id = di.tenant_id AND e.id = di.header_id
                WHERE di.tenant_id = a.tenant_id AND e.doc_type = 'purchase_invoice' AND e.status = 'posted'
                  AND di.metadata->>'kategorie' = 'D' AND di.metadata->>'bezug_position' IN ({WAREN_DER_POSITION}))
                   AS dienstleistungen
        FROM domain_docflow.document_headers a
        JOIN domain_docflow.document_items ai ON ai.tenant_id = a.tenant_id AND ai.header_id = a.id
        WHERE a.tenant_id = :t AND a.doc_type = 'sales_order' AND a.id IN (SELECT auftrag FROM strecke)
          AND (CAST(:von AS date) IS NULL OR a.document_date::date >= :von)
          AND (CAST(:bis AS date) IS NULL OR a.document_date::date <= :bis)
        ORDER BY a.doc_number, ai.line_number
    """.replace("{WAREN_DER_POSITION}", _WAREN_DER_POSITION)),  # nosec B608 - Modulkonstante, Werte via Bind-Params
        {"t": tenant_id, "von": von, "bis": bis}).mappings().all()
    return [_staende(dict(z)) for z in zeilen]


def _paar(wert: Any) -> tuple[Decimal, Decimal]:
    """``row(netto, menge)`` aus PostgreSQL ('(8625.00,25.000)') als Decimal-Paar."""
    if wert is None:
        return NULL, Decimal(0)
    if isinstance(wert, str):
        netto, menge = wert.strip("()").split(",")
        return _d(netto), Decimal(menge)
    return _d(wert[0]), Decimal(str(wert[1]))


def _staende(z: dict[str, Any]) -> dict[str, Any]:
    vk_auftrag, ek_bestellung = _d(z["vk_auftrag"]), _d(z["ek_bestellung"])
    menge, geliefert = Decimal(str(z["menge"])), Decimal(str(z["geliefert"]))
    vk_fakturiert, vk_menge = _paar(z.pop("_vk"))
    ek_ware, ek_menge = _paar(z.pop("_ek"))
    # Abrechnungsmodell A-D: C steckt im Warenpreis; aktivierungsfaehige Nebenkosten gehoeren zum Wareneinsatz, eine
    # eigenstaendige Dienstleistung steht daneben - nie beides, keine Doppelzaehlung.
    nebenkosten, dienstleistungen = _d(z["nebenkosten"]), _d(z["dienstleistungen"])
    ek_fakturiert = ek_ware + nebenkosten
    erwartet = vk_auftrag - ek_bestellung
    vorlaeufig = None
    if geliefert > 0:
        verkauf = vk_fakturiert if vk_menge > 0 else _d(vk_auftrag * geliefert / menge) if menge else NULL
        vorlaeufig = verkauf - _d(z["we_re_wert"])
    endgueltig = vk_fakturiert - ek_fakturiert if vk_menge >= menge > 0 and ek_menge >= menge else None
    stand = "endgueltig" if endgueltig is not None else "vorlaeufig" if vorlaeufig is not None else "erwartet"
    return {**z, "menge": menge, "geliefert": geliefert, "vk_auftrag": vk_auftrag, "ek_bestellung": ek_bestellung,
            "we_re_wert": _d(z["we_re_wert"]), "vk_fakturiert": vk_fakturiert, "ek_fakturiert": ek_fakturiert,
            "nebenkosten": nebenkosten, "dienstleistungen": dienstleistungen,
            "erwartet": erwartet, "vorlaeufig": vorlaeufig, "endgueltig": endgueltig, "stand": stand,
            "aktuell": endgueltig if endgueltig is not None else vorlaeufig if vorlaeufig is not None else erwartet}


def gruppiert(db: Session, tenant_id: str, gruppe: str = "vorgang", *, von: Optional[str] = None,
              bis: Optional[str] = None) -> list[dict[str, Any]]:
    """Summen je Gruppe (Vorgang, Artikel, Kontrakt, Kunde, Lieferant). Vorlaeufig/endgueltig nur, wo vorhanden."""
    if gruppe not in GRUPPEN:
        raise ValidationFailedError(f"Gruppe muss eine von {', '.join(GRUPPEN)} sein.")
    summen: dict[Any, dict[str, Any]] = {}
    for z in positionen(db, tenant_id, von=von, bis=bis):
        s = summen.setdefault(z[gruppe], {"schluessel": z[gruppe], "positionen": 0, "vk_auftrag": NULL,
                                          "ek_bestellung": NULL, "erwartet": NULL, "vorlaeufig": NULL,
                                          "endgueltig": NULL, "aktuell": NULL, "nebenkosten": NULL,
                                          "dienstleistungen": NULL, "offene_staende": 0, "klaerungen": 0})
        s["positionen"] += 1
        for feld in ("vk_auftrag", "ek_bestellung", "erwartet", "aktuell", "nebenkosten", "dienstleistungen"):
            s[feld] += z[feld]
        s["vorlaeufig"] += z["vorlaeufig"] or NULL
        s["endgueltig"] += z["endgueltig"] or NULL
        s["offene_staende"] += z["stand"] != "endgueltig"
        s["klaerungen"] += int(z["klaerungen"] or 0)
    return [summen[k] for k in sorted(summen, key=lambda k: str(k))]
