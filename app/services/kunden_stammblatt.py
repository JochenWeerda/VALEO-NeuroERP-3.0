"""Kundenstammblatt als PDF (M4 CRM-Paritaet "Kundenakte drucken", 24.12.2026).

Das Blatt fasst zusammen, was in der Akte steht: Identitaet, Anschrift, Kontakt, Steuer- und Zahlungsangaben und
die Ansprechpartner. Bankverbindungen druckt es bewusst nicht. Ein ausgedrucktes Stammblatt liegt am Tresen oder im
Aussendienstordner; eine IBAN gehoert dort nicht hin (Datenminimierung, Art. 5 Abs. 1 lit. c DSGVO).

Die Funktion ist rein: Sie bekommt das gelesene Profil und die Ansprechpartner und liefert Bytes. Lesen und
Mandantenbindung bleiben am Endpunkt. ``invariant`` haelt das PDF bei gleichen Daten bytegleich.
"""
from __future__ import annotations

import io
import re
from datetime import date
from typing import Any, Iterable

# Abschnitte des Blatts: (Ueberschrift, [(Feld im Profil, Beschriftung)]).
ABSCHNITTE: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Kunde", (("customer_number", "Kunden-Nr."), ("company_name", "Firma"), ("name", "Name"),
               ("betriebsnummer", "Betriebsnummer"), ("mitgliedsnummer", "Mitglieds-Nr."))),
    ("Anschrift", (("address", "Strasse"), ("postal_code", "PLZ"), ("city", "Ort"), ("country", "Land"))),
    ("Kontakt", (("contact_person", "Ansprechpartner"), ("phone", "Telefon"), ("email", "E-Mail"),
                 ("website", "Internet"))),
    ("Steuer und Zahlung", (("ust_id", "USt-IdNr."), ("steuernummer", "Steuernummer"),
                            ("payment_terms", "Zahlungsbedingungen"), ("credit_limit", "Kreditlimit"),
                            ("price_group", "Preisgruppe"))),
)
# Nie auf das Blatt, auch wenn ein spaeterer Abschnitt sie aufzaehlen wollte.
NIE_DRUCKEN = frozenset({"iban", "bic", "bankname", "kontoinhaber"})


def _text(wert: Any) -> str:
    if wert is None:
        return ""
    if isinstance(wert, bool):
        return "ja" if wert else "nein"
    return str(wert).strip()


def zeilen(profil: dict[str, Any]) -> list[tuple[str, list[tuple[str, str]]]]:
    """Die gefuellten Zeilen je Abschnitt; leere Felder fallen weg, leere Abschnitte auch."""
    ergebnis = []
    for titel, felder in ABSCHNITTE:
        gefuellt = [(label, _text(profil.get(feld))) for feld, label in felder
                    if feld not in NIE_DRUCKEN and _text(profil.get(feld))]
        if gefuellt:
            ergebnis.append((titel, gefuellt))
    return ergebnis


def dateiname(profil: dict[str, Any]) -> str:
    kennung = _text(profil.get("customer_number")) or _text(profil.get("id")) or "kunde"
    return f"Kundenstammblatt_{re.sub(r'[^A-Za-z0-9_-]+', '_', kennung).strip('_') or 'kunde'}.pdf"


def stammblatt_pdf(profil: dict[str, Any], ansprechpartner: Iterable[dict[str, Any]], stand: date) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    stile = getSampleStyleSheet()
    ausgabe = io.BytesIO()
    titel = _text(profil.get("company_name")) or _text(profil.get("name")) or "Kunde"
    dokument = SimpleDocTemplate(ausgabe, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                                 bottomMargin=16 * mm, title=f"Kundenstammblatt {titel}", invariant=1)
    raster = TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                         ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#555555")),
                         ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 2)])
    inhalt: list[Any] = [Paragraph(escape(f"Kundenstammblatt {titel}"), stile["Title"]),
                         Paragraph(escape(f"Stand {stand.strftime('%d.%m.%Y')}"), stile["Normal"]), Spacer(1, 6 * mm)]
    for abschnitt, felder in zeilen(profil):
        inhalt.append(Paragraph(escape(abschnitt), stile["Heading3"]))
        tabelle = Table([[label, Paragraph(escape(wert), stile["BodyText"])] for label, wert in felder],
                        colWidths=[45 * mm, None])
        tabelle.setStyle(raster)
        inhalt += [tabelle, Spacer(1, 3 * mm)]
    kontakte = [[_text(" ".join(filter(None, (_text(k.get("firstName")), _text(k.get("name")))))),
                 _text(k.get("position")), _text(k.get("phone1")), _text(k.get("email"))] for k in ansprechpartner]
    kontakte = [zeile for zeile in kontakte if any(zeile)]
    if kontakte:
        inhalt.append(Paragraph("Ansprechpartner", stile["Heading3"]))
        tabelle = Table([["Name", "Funktion", "Telefon", "E-Mail"]] + kontakte, repeatRows=1)
        tabelle.setStyle(TableStyle([*raster.getCommands(), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                     ("TEXTCOLOR", (0, 0), (0, -1), colors.black),
                                     ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.grey)]))
        inhalt.append(tabelle)
    dokument.build(inhalt)
    return ausgabe.getvalue()
