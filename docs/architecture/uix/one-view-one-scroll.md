---
title: One View – One Scroll
type: reference
owner: Codex
status: aktiv
last_reviewed: 2026-12-21
---

# 18. One View – One Scroll

P0 für bestehende und neue Masken. Der [Designvertrag](one-view-one-scroll.json) ergänzt den Forschungsbericht zur Maskenergonomie.
Je Ansicht ist höchstens ein vertikaler Scrollbereich erlaubt. Kurze Belege brauchen keinen.
Tabellen wachsen zunächst mit ihren Positionen. Nur fachlich breite Tabellen dürfen horizontal scrollen.
Ein Dialog übernimmt das Scrollen und sperrt den Hintergrund.

## Layoutvertrag

ScreenDefinition.layout.scrollPolicy steuert die Ausgabe des Compilers über die UniversalMaskRuntime.
Der UniversalMaskRenderer berücksichtigt die Definition auch ohne kompilierten Plan.
Bei mehreren Tabellen bestimmt ownerKey den fachlichen Hauptbereich. Fehlt der Schlüssel,
dient die erste Haupttabelle als Vorgabe. Bei fehlendem Ziel gilt der Seitenmodus.

| Familie | Vertikaler Bereich |
| --- | --- |
| Verkauf und Einkauf | Positionstabelle |
| Artikel und Kunden | Aktives Register, Position je Register bewahren |
| Finanzbuchhaltung | Buchungstabelle |
| Offene Posten und Bestand | Haupttabelle |
| Kontrakte und Auswertungen | Arbeitsbereich bzw. Ergebnisse |
| Mobile Erfassung und Dashboard | Seite |
| Modal | Dialoginhalt |

Für Angebot, Auftrag, Lieferschein und Rechnung bleiben Belegnummer, Kunde, Summen und Abschlussaktionen sichtbar.
Navigation und Kundeninformationen dürfen kompakt oder einklappbar sein. Titel und Tabellenkopf sind fixierbar.
Positionsbearbeitung nur bei genügend Platz fixieren. Bei weniger als 160 px Resthöhe oder unter 768 px Breite
wechselt die erste Implementierung zur Seite. Diese Schwellen müssen auf realen Geräten kalibriert werden.

## Nachweis und Freigabe

Aus packages/frontend-web den Befehl `node scripts/check-mask-scroll.mjs` mit Playwright Chromium ausführen.
Die Testansicht nutzt die echte virtuelle Tabelle mit vereinfachter Umgebung.
1, 5 und 12 Positionen sind Testbeispiele ohne Aussage zur Häufigkeit. 150 Positionen sind ein Belastungstest.
Der Meridian-Audit protokolliert die sieben Prüfungen pro Oberfläche. Nach Kalibrierung blockieren
Befunde mit `VALEO_SCROLL_CALIBRATED=1`. Bis dahin gilt die P0-Regel fachlich, der Browserbericht ist beobachtend.
Vor Aktivierung jede Familie mit Tastatur, Touch, Zoom, Dialog und Registerwechsel prüfen.
Insbesondere für eigene Renderer, Sondertabellen und Altmasken steht der flächendeckende Nachweis aus.
