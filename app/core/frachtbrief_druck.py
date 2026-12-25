"""LO-06: Frachtbrief als PDF - Transportbeleg fuer Fahrer, Spediteur und Empfaenger.

Gliederung nach dem CMR-Frachtbrief: Absender, Empfaenger, Uebernahme, Fahrzeug, Gut und Menge, Bezuege
(Lieferschein, Tour) und die drei Unterschriftsfelder Absender, Frachtfuehrer, Empfaenger. Der Lieferschein bleibt der
Warenbeleg; der Frachtbrief nennt ihn nur.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape


def _text(wert: Any) -> str:
    if wert is None or wert == "":
        return "—"
    if isinstance(wert, date):
        return wert.strftime("%d.%m.%Y")
    if isinstance(wert, Decimal):
        return format(wert.normalize(), "f").replace(".", ",")
    return escape(str(wert))


def dateiname(frachtbrief: dict[str, Any]) -> str:
    nummer = "".join(z if z.isalnum() or z in "-_" else "_" for z in str(frachtbrief.get("nummer") or "frachtbrief"))
    return f"Frachtbrief_{nummer}.pdf"


def frachtbrief_pdf(frachtbrief: dict[str, Any]) -> bytes:
    """PDF im Speicher; schreibt nichts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, title=f"Frachtbrief {frachtbrief.get('nummer')}",
                            leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=18 * mm)
    ink = colors.HexColor("#15354A")
    label = ParagraphStyle("label", fontName="Helvetica", fontSize=7.5, leading=9, textColor=colors.HexColor("#4A6272"))
    wert = ParagraphStyle("wert", fontName="Helvetica", fontSize=10.5, leading=13, textColor=ink)
    titel = ParagraphStyle("titel", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=ink)

    def feld(nr: int, bezeichnung: str, inhalt: Any) -> list:
        return [Paragraph(f"{nr} &nbsp; {escape(bezeichnung)}", label), Paragraph(_text(inhalt), wert)]

    def kasten(zeilen: list[list], breiten: list[float], hoehen: list[float | None] | None = None) -> Table:
        tabelle = Table(zeilen, colWidths=[b * mm for b in breiten],
                        rowHeights=[h * mm if h else None for h in hoehen] if hoehen else None)
        tabelle.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, ink), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9DB2BF")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return tabelle

    f = frachtbrief
    kopf = Table([[Paragraph("Frachtbrief", titel),
                   Paragraph(f"Nr. <b>{_text(f.get('nummer'))}</b><br/>Datum {_text(f.get('datum'))}", wert)]],
                 colWidths=[110 * mm, 64 * mm])
    parteien = kasten([[feld(1, "Absender / Uebernahmeort", f.get("absender")),
                        feld(2, "Empfaenger", f.get("empfaenger"))]], [87, 87])
    transport = kasten([
        [feld(3, "Transportgut", f.get("artikel")), feld(4, "Menge", f.get("menge"))],
        [feld(5, "Kennzeichen Zugmaschine", f.get("kennzeichen")), feld(6, "Status", f.get("status"))],
        [feld(7, "Lieferschein", f.get("lieferschein_ref")), feld(8, "Tour", f.get("tour_id"))],
    ], [87, 87])
    unterschrift = ParagraphStyle("u", parent=label, fontSize=8)
    unterschriften = kasten([[Paragraph("22 &nbsp; Unterschrift und Stempel des Absenders", unterschrift),
                              Paragraph("23 &nbsp; Unterschrift und Stempel des Frachtfuehrers", unterschrift),
                              Paragraph("24 &nbsp; Gut empfangen - Ort, Datum, Unterschrift", unterschrift)],
                             ["", "", ""]], [58, 58, 58], [None, 28])

    def rahmen(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#4A6272"))
        canvas.drawString(18 * mm, 10 * mm, "Der Lieferschein bleibt der Warenbeleg. Mengen nach Ausgangswaegung netto.")

    doc.build([kopf, Spacer(1, 6 * mm), parteien, Spacer(1, 4 * mm), transport, Spacer(1, 8 * mm), unterschriften],
              onFirstPage=rahmen, onLaterPages=rahmen)
    return stream.getvalue()
