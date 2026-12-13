"""VK-05: unverbindliche Mengenkontrolle vor der Sammelfakturierung."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from app.core.business_time import business_date_at


def _menge(value: Decimal) -> str:
    return format(value, "f").replace(".", ",")


def kontrollpositionen(
    rows: list[dict[str, Any]], customer_id: str,
) -> Iterator[tuple[dict[str, Any], str, str, str]]:
    """Gemeinsame Prüfung für Liste und Probedruck. Positions-IDs sind mandantenweit eindeutig."""
    seen = set()
    for row in rows:
        item = row["item_id"]
        if row["customer_id"] != customer_id or not item or not str(item).strip() or item in seen:
            raise ValueError("Fremde oder doppelte Lieferposition")
        seen.add(item)
        currency = (row["currency"] or "").strip()
        unit = (row["unit"] or "").strip()
        article = (row["article_number"] or "").strip()
        if not currency or not unit or not article:
            raise ValueError("Währung, Einheit und Artikelnummer sind zur Mengenkontrolle erforderlich")
        delivered, allocated, rest = (row[key] for key in ("delivered_quantity", "allocated_quantity", "open_quantity"))
        if not all(isinstance(q, Decimal) and q.is_finite() for q in (delivered, allocated, rest)):
            raise ValueError("Ungültige Mengenangabe")
        if allocated < 0 or rest <= 0 or delivered - allocated != rest:
            raise ValueError("Widersprüchliche Restmenge")
        yield row, currency, article, unit


def kontrollgruppen(rows: list[dict[str, Any]], customer_id: str) -> dict:
    """Einheiten nie konvertieren. Nur offene Mengen desselben Artikels summieren."""
    groups = {}
    for row, currency, article, unit in kontrollpositionen(rows, customer_id):
        delivered, allocated, rest = row["delivered_quantity"], row["allocated_quantity"], row["open_quantity"]
        if currency not in groups:
            groups[currency] = ([], defaultdict(Decimal))
        lines, totals = groups[currency]
        lines.append([
            business_date_at(row["document_date"]).strftime("%d.%m.%Y"),
            row["doc_number"], row["line_number"], article, unit,
            _menge(delivered), _menge(allocated), _menge(rest),
        ])
        totals[article, unit] += rest
    return groups


def kontroll_pdf(
    rows: list[dict[str, Any]], *, customer_id: str, branch_number: int, start: date, end: date,
) -> bytes:
    """PDF nur im Speicher erstellen. Keine Belegnummer und kein Druckvermerk."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        LongTable,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        TableStyle,
    )

    groups = kontrollgruppen(rows, customer_id)
    stream = BytesIO()
    doc = SimpleDocTemplate(
        stream, pagesize=landscape(A4), title="Sammelfakturierung | Mengenkontrolle",
        leftMargin=15 * mm, rightMargin=15 * mm, topMargin=22 * mm, bottomMargin=18 * mm,
    )
    ink = colors.HexColor("#15354A")
    cell = ParagraphStyle("cell", fontSize=9, leading=12, textColor=ink)
    number = ParagraphStyle("number", parent=cell, alignment=2)
    title = ParagraphStyle("title", parent=cell, fontName="Helvetica-Bold", fontSize=13, leading=17, spaceAfter=8)

    def frame(canvas, document):
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(15 * mm, 197 * mm, "Sammelfakturierung  /  Mengenkontrolle")
        canvas.drawRightString(282 * mm, 197 * mm, "PROBEDRUCK  |  KEINE RECHNUNG")
        canvas.setFont("Helvetica", 9)
        canvas.drawString(15 * mm, 10 * mm, "Keine Reservierung. Restmengen vor Übernahme erneut prüfen.")
        canvas.drawRightString(282 * mm, 10 * mm, f"Seite {document.page}")

    def table(heading, labels, values, widths, numeric):
        cells = [[Paragraph(heading, title)] + [""] * (len(labels) - 1), labels]
        for line in values:
            cells.append([Paragraph(escape(str(value)), number if i >= numeric else cell)
                          for i, value in enumerate(line)])
        result = LongTable(cells, colWidths=[w * mm for w in widths], repeatRows=2, hAlign="LEFT")
        result.setStyle(TableStyle([
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 1), (-1, 1), ink),
            ("TEXTCOLOR", (0, 1), (-1, 1), colors.white),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, 1), 9),
            ("ALIGN", (numeric, 1), (-1, 1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, colors.HexColor("#EDF4F6")]),
        ]))
        return result

    context = (f"Kunde {escape(customer_id)} · Niederlassung {branch_number} · "
               f"Belegdatum {start:%d.%m.%Y} bis {end:%d.%m.%Y}")
    story = []
    if not groups:
        story.extend([Paragraph(context, title), Paragraph("Keine offenen Lieferpositionen.", cell)])
    for currency, (lines, totals) in sorted(groups.items()):
        if story:
            story.append(PageBreak())
        heading = f"{context} · {escape(currency)}"
        story.append(table(
            heading,
            ["Datum", "Lieferschein", "Pos.", "Artikel", "Einheit", "Geliefert", "Zugeordnet", "Offen"],
            lines, [25, 45, 14, 53, 21, 33, 35, 34], 5,
        ))
        story.append(Spacer(1, 6 * mm))
        story.append(table(
            heading,
            ["Artikel", "Einheit", "Offen gesamt"],
            [[article, unit, _menge(qty)] for (article, unit), qty in sorted(totals.items())],
            [70, 32, 45], 2,
        ))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
