"""Gruende einer Bestandskorrektur (LG-04) - eine Quelle fuer Buchungsweg und Maske.

Eigenes Modul ohne Abhaengigkeiten: Der Maskenbau laeuft auch in Generatoren ohne die Endpunkt-Schemas
(der Handbuch-Generator der Doku-CI hat kein email-validator).
"""

REASON_CODES = {
    "schwund": "Lagerschwund",
    "bruch": "Bruch / Beschädigung",
    "mhd_verfall": "MHD-Verfall / Ablauf",
    "diebstahl": "Diebstahl / Verlust",
    "messdifferenz": "Messdifferenz / Zählfehler",
    "qualitaetsmangel": "Qualitätsmangel",
    "sonstige": "Sonstige Korrektur",
}
