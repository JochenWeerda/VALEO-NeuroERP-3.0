"""Kompakte Druckfassung der Fahrzeugstammdaten."""
from io import BytesIO
from typing import Any, Mapping

from reportlab.lib.pagesizes import A4
from reportlab.lib.textsplit import wordSplit
from reportlab.pdfgen.canvas import Canvas


_FIELDS = (
    ("kennzeichen", "Kennzeichen"),
    ("typ", "Typ"),
    ("marke", "Marke"),
    ("modell", "Modell"),
    ("baujahr", "Baujahr"),
    ("kilometerstand", "Kilometerstand"),
    ("status", "Status"),
)


def fahrzeugakte_pdf(stammdaten: Mapping[str, Any]) -> bytes:
    """Erzeugt ein PDF mit ausgewählten Fahrzeugdaten."""
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4, invariant=1)
    canvas.setTitle("Fahrzeugakte")
    canvas.setFont("Helvetica-Bold", 18)
    canvas.drawString(48, 786, "Fahrzeugakte")
    canvas.setFont("Helvetica", 11)
    y = 752
    for key, label in _FIELDS:
        value = stammdaten.get(key)
        if value is not None and value != "":
            canvas.drawString(48, y, label)
            text = " ".join(str(value).split())
            lines = wordSplit(text, A4[0] - 175 - 48, "Helvetica", 11)
            for index, (_, line) in enumerate(lines):
                canvas.drawString(175, y - 14 * index, line)
            y -= 22 + 14 * max(0, len(lines) - 1)
    canvas.save()
    return output.getvalue()
