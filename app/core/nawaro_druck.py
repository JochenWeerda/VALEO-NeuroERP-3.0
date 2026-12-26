"""KS-22: NaWaRo-Drucke - Ernteerklaerung (Vorlage zur Selbsterklaerung), Erntemitteilung je Erzeuger, Uebersicht.

Mengen in dt. Die Ernteerklaerung ist eine Vorlage: Wortlaut und Pflichtangaben gibt das Zertifizierungssystem vor,
unter dem der Aufkaeufer nachhaltige Biomasse in Verkehr bringt (z. B. REDcert, ISCC); das Dokument nennt das.
"""
from __future__ import annotations

from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from app.core.frachtbrief_druck import _text

_SPALTEN = (("annahme_nr", "Annahme"), ("datum", "Datum"), ("artikel", "Artikel"), ("menge_dt", "Menge dt"),
            ("nuts2", "Herkunft NUTS-2"), ("herkunft_ort", "Ort"))


def dateiname(art: str, schluessel: Any) -> str:
    sauber = "".join(z if z.isalnum() or z in "-_" else "_" for z in str(schluessel or art))
    return f"NaWaRo_{art}_{sauber}.pdf"


def _bausteine():
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, Table, TableStyle

    ink = colors.HexColor("#15354A")
    stile = {
        "titel": ParagraphStyle("titel", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=ink),
        "wert": ParagraphStyle("wert", fontName="Helvetica", fontSize=9.5, leading=12, textColor=ink),
        "klein": ParagraphStyle("klein", fontName="Helvetica", fontSize=8, leading=10,
                                textColor=colors.HexColor("#4A6272")),
    }

    def tabelle(kopf: list[str], zeilen: list[list[Any]], breiten: list[float]) -> Table:
        daten = [[Paragraph(f"<b>{escape(k)}</b>", stile["klein"]) for k in kopf]]
        daten += [[Paragraph(_text(w), stile["wert"]) for w in z] for z in zeilen]
        t = Table(daten, colWidths=[b * mm for b in breiten], repeatRows=1)
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, ink),
                               ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9DB2BF")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    return stile, tabelle, Paragraph, mm


def _lieferungstabelle(tabelle, lieferungen: list[dict[str, Any]], summe: Any):
    zeilen = [[z.get(k) for k, _ in _SPALTEN] for z in lieferungen]
    zeilen.append(["Summe", "", "", summe, "", ""])
    return tabelle([t for _, t in _SPALTEN], zeilen, [30, 24, 34, 24, 30, 32])


def _pdf(titel: str, inhalt) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate

    stream = BytesIO()
    SimpleDocTemplate(stream, pagesize=A4, title=titel, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                      bottomMargin=16 * mm).build(inhalt)
    return stream.getvalue()


def ernteerklaerung_pdf(d: dict[str, Any]) -> bytes:
    from reportlab.platypus import Spacer

    stile, tabelle, Paragraph, mm = _bausteine()
    inhalt = [
        Paragraph(f"Ernteerklaerung nachhaltige Biomasse - Ernte {d['erntejahr']}", stile["titel"]), Spacer(1, 4 * mm),
        Paragraph(f"Erzeuger: <b>{_text(d['erzeuger'])}</b> ({_text(d['erzeuger_nr'])})<br/>"
                  f"Aufkaeufer: {_text(d.get('aufkaeufer'))}<br/>Herkunft (NUTS-2): {_text(d['herkuenfte'])}",
                  stile["wert"]), Spacer(1, 4 * mm),
        _lieferungstabelle(tabelle, d["lieferungen"], d["summe_dt"]), Spacer(1, 6 * mm),
        Paragraph("Der Erzeuger erklaert, dass die oben aufgefuehrte Biomasse aus eigenem Anbau im genannten Erntejahr "
                  "stammt und die Nachhaltigkeitsanforderungen des Zertifizierungssystems erfuellt, unter dem der "
                  "Aufkaeufer sie in Verkehr bringt.", stile["wert"]), Spacer(1, 3 * mm),
        Paragraph("Vorlage: Wortlaut und Pflichtangaben der Selbsterklaerung richten sich nach dem jeweiligen "
                  "Zertifizierungssystem (z. B. REDcert, ISCC) und sind vor Verwendung abzugleichen.", stile["klein"]),
        Spacer(1, 16 * mm),
        Paragraph("Ort, Datum ______________________ &nbsp;&nbsp; Unterschrift Erzeuger ______________________",
                  stile["wert"]),
    ]
    return _pdf(f"Ernteerklaerung {d['erzeuger_nr']} {d['erntejahr']}", inhalt)


def erntemitteilungen_pdf(mitteilungen: list[dict[str, Any]]) -> bytes:
    """Ein PDF mit je Erzeuger einer Seite (Kopien als Wiederholung)."""
    from reportlab.platypus import PageBreak, Spacer

    stile, tabelle, Paragraph, mm = _bausteine()
    inhalt: list = []
    for m in mitteilungen:
        for _ in range(m["kopien"]):
            if inhalt:
                inhalt.append(PageBreak())
            inhalt += [Paragraph(f"{escape(m['titel'])} - Ernte {m['erntejahr']}", stile["titel"]), Spacer(1, 4 * mm),
                       Paragraph(f"Erzeuger: <b>{_text(m['erzeuger'])}</b> ({_text(m['erzeuger_nr'])})", stile["wert"]),
                       Spacer(1, 4 * mm), _lieferungstabelle(tabelle, m["lieferungen"], m["summe_dt"]),
                       Spacer(1, 4 * mm),
                       Paragraph("Mitteilung ueber die als nachhaltige Biomasse angenommenen Mengen (Nettogewicht der "
                                 "Ernteabrechnung).", stile["klein"])]
    return _pdf("NaWaRo-Erntemitteilung", inhalt)


def uebersicht_pdf(zeilen: list[dict[str, Any]], erntejahr: Any) -> bytes:
    from reportlab.platypus import Spacer

    stile, tabelle, Paragraph, mm = _bausteine()
    kopf = ["Erzeuger-Nr.", "Erzeuger", "Artikel", "Lieferungen", "Menge dt", "Herkunft NUTS-2"]
    werte = [[z["erzeuger_nr"], z["erzeuger"], z["artikel"], z["lieferungen"], z["menge_dt"], z["herkuenfte"]]
             for z in zeilen]
    inhalt = [Paragraph(f"NaWaRo-Uebersicht - Ernte {_text(erntejahr)}", stile["titel"]), Spacer(1, 4 * mm),
              tabelle(kopf, werte, [24, 44, 30, 20, 24, 32])]
    return _pdf(f"NaWaRo-Uebersicht {erntejahr}", inhalt)
