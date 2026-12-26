"""KS-20: Frachtauftrag der Strecke als PDF - Auftrag des Mandanten an die Spedition.

Die Spedition holt beim Lieferanten (Beladestelle) ab und liefert direkt zum Kunden (Entladestelle); der Mandant hat
keinen eigenen Bestand. Gut und Menge kommen aus dem Verkaufsauftrag, die Fracht aus der Streckenakte (Fracht Soll).
Lieferschein und Rechnungen bleiben eigene Belege; der Frachtauftrag nennt nur die Bezuege.
"""
from __future__ import annotations

from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from app.core.frachtbrief_druck import _text


def dateiname(auftrag: dict[str, Any]) -> str:
    nummer = "".join(z if z.isalnum() or z in "-_" else "_" for z in str(auftrag.get("nummer") or "strecke"))
    return f"Frachtauftrag_{nummer}.pdf"


def frachtauftrag_pdf(auftrag: dict[str, Any]) -> bytes:
    """PDF im Speicher; schreibt nichts."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    stream = BytesIO()
    doc = SimpleDocTemplate(stream, pagesize=A4, title=f"Frachtauftrag {auftrag.get('nummer')}",
                            leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=18 * mm)
    ink = colors.HexColor("#15354A")
    label = ParagraphStyle("label", fontName="Helvetica", fontSize=7.5, leading=9, textColor=colors.HexColor("#4A6272"))
    wert = ParagraphStyle("wert", fontName="Helvetica", fontSize=10.5, leading=13, textColor=ink)
    titel = ParagraphStyle("titel", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=ink)

    def feld(bezeichnung: str, inhalt: Any) -> list:
        return [Paragraph(escape(bezeichnung), label), Paragraph(_text(inhalt), wert)]

    def kasten(zeilen: list[list], breiten: list[float]) -> Table:
        tabelle = Table(zeilen, colWidths=[b * mm for b in breiten])
        tabelle.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, ink), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9DB2BF")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return tabelle

    a = auftrag
    kopf = Table([[Paragraph("Frachtauftrag Strecke", titel),
                   Paragraph(f"Strecke <b>{_text(a.get('nummer'))}</b><br/>Datum {_text(a.get('datum'))}", wert)]],
                 colWidths=[110 * mm, 64 * mm])
    parteien = kasten([
        [feld("Auftraggeber", a.get("auftraggeber")), feld("Spedition", a.get("spedition"))],
        [feld("Beladestelle (Lieferant)", a.get("beladestelle")), feld("Entladestelle (Kunde)", a.get("entladestelle"))],
    ], [87, 87])
    kopfzeile = [Paragraph("<b>Gut</b>", label), Paragraph("<b>Menge</b>", label), Paragraph("<b>Einheit</b>", label)]
    gut = kasten([kopfzeile] + [[Paragraph(_text(p.get("artikel")), wert), Paragraph(_text(p.get("menge")), wert),
                                 Paragraph(_text(p.get("einheit")), wert)] for p in a.get("positionen") or []],
                 [110, 34, 30])
    bezuege = kasten([
        [feld("Verkaufsauftrag", a.get("auftrag_nr")), feld("Streckenbestellung", a.get("bestellung_nr"))],
        [feld("Tour", a.get("tour")), feld("Fracht vereinbart (netto EUR)", a.get("fracht_soll_eur"))],
        [feld("Bemerkung", a.get("bemerkung")), feld("", None)],
    ], [87, 87])

    def rahmen(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#4A6272"))
        canvas.drawString(18 * mm, 10 * mm,
                          "Streckengeschaeft: Abholung beim Lieferanten, Zustellung direkt beim Kunden, kein Lager.")

    doc.build([kopf, Spacer(1, 6 * mm), parteien, Spacer(1, 4 * mm), gut, Spacer(1, 4 * mm), bezuege],
              onFirstPage=rahmen, onLaterPages=rahmen)
    return stream.getvalue()
