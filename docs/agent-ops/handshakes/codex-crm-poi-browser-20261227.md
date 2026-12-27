---
title: CRM – POI-Import im Browser
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Isolierter Test der Importlogik und verbleibende Schritte zur Kartenabnahme.
---

# M4-CRM-POI-BROWSER-IMPORT-20261227

Nach Installation der Frontend-Abhängigkeiten und des Playwright-Chromiums im Repository ausführen

`node --test packages/frontend-web/tests/poi-import.browser.cjs`

Zwei Node-Tests lokal grün. Chromium und das Frontend-Testpaket fehlen im lokalen Arbeitsbereich. Der vorhandene E2E-Smoke-Job führt die Prüfung nach der Browserinstallation aus. Er lädt den echten Parser ohne Server und prüft synthetische KML- und GeoJSON-Daten sowie ausgehende Anfragen.

Offen bleiben die Sichtprüfung der CRM-Kachel, Ebenenschalter, Detailanzeige als Text und die OSM-Zustimmung in der angemeldeten Anwendung. Der Importtest allein genügt dafür nicht.
