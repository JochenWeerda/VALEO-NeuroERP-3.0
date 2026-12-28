---
title: CRM Info-Karte im Launchpad prüfen
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Browserprüfung von Startseite, Import und OpenStreetMap-Zustimmung.
---

# CRM Info-Karte im Launchpad prüfen

Der CRM-Smoke öffnet die POI-Karte aus CRM & Außendienst und lädt zwei synthetische GeoJSON-Punkte. Er prüft die Ebenenauswahl, wartet auf einen Kartenaufruf nach ausdrücklicher Zustimmung und kontrolliert, dass die lokale Vorschau nach dem Schließen des Dialogs gelöscht ist.

Chromium beantwortet die Kartenanfragen lokal mit einer PNG-Fixture. Die Prüfung umfasst die Karteninitialisierung und den Zeitpunkt der Anfragen. Die Verfügbarkeit des externen Kartenservers bleibt außerhalb dieses Tests.

TypeScript-Syntax und PNG-Fixture wurden lokal geprüft. Nächster Schritt ist der CRM-Smoke im vorhandenen CI-Prüfstand. Die vorangegangene [isolierte Sichtprüfung](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52213420379/artifacts/18017377562) belegt die Darstellung bei 390 und 1366 Pixeln.
