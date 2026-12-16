"""Synthetische Sortenliste als PDF (gedrehte Spaltenkoepfe wie die Beschreibende Sortenliste; K4c-Tests).
Alle Sortennamen und Noten sind erfunden."""
from __future__ import annotations

import io

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

KOEPFE = ["Reife", "Lager", "Netzflecken", "Kornertrag Stufe 1", "2024"]
X0, ABSTAND = 160, 18


def pdf(abschnitte: list[tuple[str, list[tuple[str, list[str]]]]]) -> bytes:
    """``abschnitte``: (Abschnittszeile, [(Sorte, Werte je Kopf)]) - eine Seite je Abschnitt."""
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=landscape(A4))
    breite, hoehe = landscape(A4)
    for titel, zeilen in abschnitte:
        c.setFont("Helvetica", 8)
        for i, kopf in enumerate(KOEPFE):
            c.saveState()
            c.translate(X0 + i * ABSTAND + 6, hoehe - 120)
            c.rotate(90)
            c.drawString(0, 0, kopf)
            c.restoreState()
        y = hoehe - 140
        c.drawString(40, y, titel)
        y -= 14
        c.drawString(40, y, "Mit Voraussetzung des landeskulturellen Wertes in Deutschland zugelassen")
        for sorte, werte in zeilen:
            y -= 14
            c.drawString(40, y, sorte)
            for i, wert in enumerate(werte):
                c.drawString(X0 + i * ABSTAND, y, wert)
        c.showPage()
    c.save()
    return puffer.getvalue()


def standard() -> bytes:
    return pdf([
        ("Wintergerste - mehrzeilig - (Hordeum vulgare L. sensu lato)", [
            ("neu Probegerste", ["5", "3", "4", "8", "107"]),
            ("Musterkorn*", ["6", "5", "-", "7", "99"]),
            ("Leerprobe", ["-", "-", "-", "-", "-"]),
        ]),
        ("Phazelie (Phacelia tanacetifolia Benth.)", [
            ("Probegerste", ["4", "5", "6", "5", "100"]),
        ]),
    ])
