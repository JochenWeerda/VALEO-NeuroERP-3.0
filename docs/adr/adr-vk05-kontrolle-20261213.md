---
title: Lesende Mengenkontrolle der Sammelfakturierung
status: proposed
type: adr
owner: Codex
last_reviewed: 2026-12-13
---

# VK-05 – Mengenkontrolle vor der Sammelfakturierung

**Status:** Proposed
**Datum:** 2026-12-13

## Kontext

Die Verkaufsmaske benötigt eine strukturierte Vorschau und einen unverbindlichen
Probedruck. Eine Mengenkontrolle darf keine Rechnung auslösen.

## Entscheidung

Beide Ausgaben lesen dieselbe DocFlow-Auswahl über den vorhandenen O2C-Dienst.
Zwei POST-Abfragen halten Kundenkennung und Zeitraum aus der URL. Das JSON
enthält weder Preise noch beliebige Zusatzfelder aus der Abfrage. Dezimalmengen
bleiben als Zeichenketten exakt. Die Antworten sind mit no-store gekennzeichnet.

Der verifizierte Mandant und die Rollen stammen aus der Anmeldung. Für beide
Ausgaben gelten Lieferschein-Leserecht und Rechnungs-Bearbeitungsrecht.

## Konsequenzen

Ein eigenes Buchungsrecht entsteht dadurch nicht. Es gibt keine Beleganlage,
Reservierung oder Nummernvergabe. Beide Abrufe sind unabhängig. Ändert sich
ein Beleg zwischen ihnen, kann der Probedruck von der Anzeige abweichen.

Für die Übernahme muss DocFlow unter Sperre den Rechnungsweg, die Quellversion
und die Restmenge erneut prüfen. Ein späterer Sammellauf benötigt einen eigenen
idempotenten Ausführungsvertrag gemäß [ADR-088](adr-088-vorschau-ohne-wirkung.md).
