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


#: Vorspalten (aufrecht) und gedrehte Koepfe wie im Bericht der Landessortenversuche; zweizeilige Koepfe als Liste
LWK_VORN = [("Resistenz-", 130), ("Reife", 180), ("einge-", 210), ("Züchter/", 250), ("Vermehrungs-", 300)]
LWK_KOEPFE = [["Marsch"], ["Lehmstandorte", "Nordwest"], ["Mehltau"], ["Netzflecken"], ["Rhynchosporiu", "m"]]
LWK_X0, LWK_ABSTAND = 370, 24


def lwk(zeilen: list[tuple[str, list[tuple[float, str]], list[str]]], titel: str) -> bytes:
    """``zeilen``: (Sorte, [(x, Vorspaltenwert)], Werte je gedrehtem Kopf); eine Seite."""
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer, pagesize=landscape(A4))
    _breite, hoehe = landscape(A4)
    c.setFont("Helvetica", 8)
    c.drawString(46, hoehe - 58, titel)
    for wort, x in LWK_VORN:
        c.drawString(x, hoehe - 110, wort)
    for i, kopf in enumerate(LWK_KOEPFE):
        for j, teil in enumerate(kopf):
            c.saveState()
            c.translate(LWK_X0 + i * LWK_ABSTAND + 6 + j * 9, hoehe - 150)
            c.rotate(90)
            c.drawString(0, 0, teil)
            c.restoreState()
    y = hoehe - 170
    for sorte, vorn, werte in zeilen:
        c.drawString(46, y, sorte)
        for x, wert in vorn:
            c.drawString(x, y, wert)
        for i, wert in enumerate(werte):
            if wert:
                c.drawString(LWK_X0 + i * LWK_ABSTAND + (4 if len(LWK_KOEPFE[i]) > 1 else 0), y, wert)
        y -= 18
    c.showPage()
    c.save()
    return puffer.getvalue()


def lwk_standard() -> bytes:
    return lwk([
        ("Probegerste", [(131, "2xGMV"), (181, "m"), (210, "2022"), (236, "Probezucht"), (309, "12"), (335, "340")],
         ["x", "(x)", "+ +", "o", "–"]),
        ("Musterkorn* Hy", [(131, "GMV"), (181, "msp"), (210, "2025"), (236, "Musterhof"), (309, "-"), (335, "51")],
         ["", "P", "o", "+", "+"]),
    ], "LSV Wintergerste 2025 – Eigenschaften der Sorten und Empfehlungen für den Anbau")
