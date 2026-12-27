"""KS-22: NaWaRo-Drucke - Ernteerklaerung (Selbsterklaerung nach RED II), Erntemitteilung je Erzeuger, Uebersicht.

Mengen in dt. Die Ernteerklaerung enthaelt die Kernaussagen der Selbsterklaerung des Erzeugers nach Art. 29/31 RED II
und nennt das Zertifizierungssystem des Aufkaeufers (Mandanteneinstellung ``nawaro.zertifizierungssystem``); dessen
Wortlaut geht vor. Druckzeilen mit Umlauten.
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


#: Kernaussagen der Selbsterklaerung des landwirtschaftlichen Erzeugers nach RED II (KS-22, 26.12.2026).
ERKLAERUNG = (
    "Die Biomasse stammt nicht von Flächen, die am oder nach dem 1. Januar 2008 einen hohen Wert für die biologische "
    "Vielfalt hatten (Primärwald, Schutzgebiete, Grünland mit großer biologischer Vielfalt).",
    "Die Biomasse stammt nicht von Flächen mit hohem Kohlenstoffbestand, die am 1. Januar 2008 Feuchtgebiete oder "
    "kontinuierlich bewaldete Gebiete waren und diesen Status seitdem verloren haben.",
    "Die Biomasse stammt nicht von Flächen, die am 1. Januar 2008 Torfmoor waren, es sei denn, Anbau und Ernte "
    "erforderten keine Entwässerung bisher nicht entwässerter Flächen.",
    "Die Flächen werden nach den Vorgaben der Konditionalität der Gemeinsamen Agrarpolitik bewirtschaftet; "
    "Bodenqualität und Kohlenstoffgehalt des Bodens werden erhalten.",
    "Für die Treibhausgasemissionen des Anbaus gilt der Standardwert der NUTS-2-Region der Herkunft, sofern der "
    "Erzeuger keine eigene Berechnung vorlegt.",
    "Der Erzeuger gestattet den Auditoren des Zertifizierungssystems den Zugang zu den Flächen und Unterlagen und "
    "bewahrt die Nachweise mindestens fünf Jahre auf.",
)


def ernteerklaerung_pdf(d: dict[str, Any]) -> bytes:
    from reportlab.platypus import Spacer

    system = d.get("zertifizierungssystem")

    stile, tabelle, Paragraph, mm = _bausteine()
    inhalt = [
        Paragraph(f"Selbsterklärung nachhaltige Biomasse - Ernte {d['erntejahr']}", stile["titel"]), Spacer(1, 4 * mm),
        Paragraph(f"Erzeuger: <b>{_text(d['erzeuger'])}</b> ({_text(d['erzeuger_nr'])})<br/>"
                  f"Aufkäufer (Ersterfasser): {_text(d.get('aufkaeufer'))}<br/>"
                  f"Zertifizierungssystem: {_text(system or 'im Mandanten nicht hinterlegt')}<br/>"
                  f"Herkunft (NUTS-2): {_text(d['herkuenfte'])}",
                  stile["wert"]), Spacer(1, 4 * mm),
        _lieferungstabelle(tabelle, d["lieferungen"], d["summe_dt"]), Spacer(1, 5 * mm),
        Paragraph("Der Erzeuger erklärt für die oben aufgeführte Biomasse aus eigenem Anbau im genannten Erntejahr:",
                  stile["wert"]), Spacer(1, 2 * mm),
        *[Paragraph(f"{nr}. {satz}", stile["wert"]) for nr, satz in enumerate(ERKLAERUNG, start=1)],
        Spacer(1, 3 * mm),
        Paragraph("Grundlage: Art. 29 Abs. 2 bis 5 und Art. 31 der Richtlinie (EU) 2018/2001 (RED II) in der jeweils "
                  "geltenden Fassung, umgesetzt durch die Biomassestrom- und die Biokraftstoff-"
                  "Nachhaltigkeitsverordnung. "
                  + (f"Maßgeblich ist der Wortlaut des Systems {escape(system)}; abweichende oder zusätzliche "
                     "Pflichtangaben des Systems gehen dieser Vorlage vor." if system else
                     "Vor Verwendung das Zertifizierungssystem des Aufkäufers in den Mandanteneinstellungen "
                     "hinterlegen und den Wortlaut mit dessen Vorgaben abgleichen."), stile["klein"]),
        Spacer(1, 16 * mm),
        Paragraph("Ort, Datum ______________________ &nbsp;&nbsp; Unterschrift Erzeuger ______________________",
                  stile["wert"]),
    ]
    return _pdf(f"Selbsterklärung {d['erzeuger_nr']} {d['erntejahr']}", inhalt)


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
                       Paragraph("Mitteilung über die als nachhaltige Biomasse angenommenen Mengen (Nettogewicht der "
                                 "Ernteabrechnung).", stile["klein"])]
    return _pdf("NaWaRo-Erntemitteilung", inhalt)


def uebersicht_pdf(zeilen: list[dict[str, Any]], erntejahr: Any) -> bytes:
    from reportlab.platypus import Spacer

    stile, tabelle, Paragraph, mm = _bausteine()
    kopf = ["Erzeuger-Nr.", "Erzeuger", "Artikel", "Lieferungen", "Menge dt", "Herkunft NUTS-2"]
    werte = [[z["erzeuger_nr"], z["erzeuger"], z["artikel"], z["lieferungen"], z["menge_dt"], z["herkuenfte"]]
             for z in zeilen]
    inhalt = [Paragraph(f"NaWaRo-Übersicht - Ernte {_text(erntejahr)}", stile["titel"]), Spacer(1, 4 * mm),
              tabelle(kopf, werte, [24, 38, 30, 26, 24, 32])]  # "Lieferungen" passt ohne Silbenbruch
    return _pdf(f"NaWaRo-Übersicht {erntejahr}", inhalt)
