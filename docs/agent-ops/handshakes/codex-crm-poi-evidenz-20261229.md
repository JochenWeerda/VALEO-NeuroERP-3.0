# CRM Info-Karte – Sichtprüfung vom 29.12.2026

Geprüft wurde die isolierte lokale Vorschau auf [bd4878c7](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/commit/bd4878c76ecd0be9c08b3abba27c4c20940c83a5). Der [CRM-Job](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52399184721/job/162082987058) erzeugte das [Bildarchiv](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52399184721/artifacts/18092034520) mit synthetischen Daten. Aufbewahrung laut Workflow sieben Tage.

| Ganzseitenaufnahme | Befund |
| --- | --- |
| details-390.png (390 × 1974) | Ebenen untereinander, umgebrochene Beschreibung und erreichbare Seitennavigation |
| details-1366.png (1366 × 1712) | Ebenen nebeneinander, aufgeklappter erster Punkt und Seitennavigation sichtbar |

Beide Bilder zeigen 21 gültige Punkte, eine Ablehnung wegen ungültiger Koordinaten bei Eintrag 22 und Seite 1 von 2. Die Beschreibung zeigt HTML als Text. Die Rohdaten wiederholen die Beschreibung. Der Hinweis zur Datenübertragung steht vor der Schaltfläche zum Laden von OpenStreetMap.

Der [Chromium-Test](../../../packages/frontend-web/tests/poi-visual.cjs) prüft zusätzlich horizontalen Überlauf, Ebenenwechsel, Seitenwechsel, ungültige Dateiendungen, beschädigtes GeoJSON, leeres KML, KML mit NetworkLink und Löschen der Vorschau. Die Testbeschreibung erzeugte keine aktiven HTML-Elemente oder externen Bildabrufe.

Die Sichtprüfung der lokalen Vorschau ist bestanden. Sie belegt weder die Darstellung nach Kartenfreigabe noch die Verfügbarkeit des externen Dienstes. Als Nächstes die integrierte Karte nach Zustimmung mit synthetischen Punkten auf beiden Breiten prüfen und den Befund mit dem OSM-Verantwortlichen abgleichen.
