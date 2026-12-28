---
title: CRM – Sichtprüfung der lokalen Kartenvorschau
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Prüfumfang und Grenzen der visuellen POI-Abnahme.
---

# M4-CRM-POI-SICHT-20261227

Der CRM-Smoke-Job rendert PoiPreview isoliert mit synthetischen Dateien. Nach dem Lauf beide PNGs aus poi-review prüfen. Bei 390 und 1366 Pixeln müssen Dateiauswahl, Fehlerposition, Ebenenschalter, Detailtext und Seitenwechsel lesbar und erreichbar sein. Markup muss als Text erscheinen. Keine Freigabe bei Ladebild oder abgeschnittenem Inhalt.

Lokal nur Syntax und YAML geprüft. Offen bleiben die Sichtung der Bilder, reale CRM-Navigation, Tastatur und Touch, OSM-Zustimmung, Popups und Netzwerkfehler. Der Test vor Zustimmung ersetzt keine vollständige Sicherheitsprüfung.

Separater Handbuchpilot 52164845929 zeigt für POS und Rechnungstapel noch Ladezustände. Beide Bilder zurückhalten.

Der CRM-Smoke-Lauf 52165633009 hat das Bildartefakt 17997239513 erzeugt. Zuordnung, ungültige Koordinaten und reine Textdarstellung wurden im isolierten Browser geprüft. Die Sitzungsnavigation, das Laden der Basiskarte und die erneute Sichtprüfung nach #574 bleiben offen.
