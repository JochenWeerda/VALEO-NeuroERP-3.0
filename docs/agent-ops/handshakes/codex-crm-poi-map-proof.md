# CRM Info-Karte nach Zustimmung

Die [Playwright-Prüfung](../../../playwright-tests/specs/crm/poi-karte-smoke.spec.ts) ergänzt die [lokale Vorschau](codex-crm-poi-evidenz-20261229.md). Bei 390 und 1366 Pixeln öffnet sie die Karte im Launchpad, blendet West aus und klickt nach der Zustimmung den verbliebenen Punkt Nord an. Die Beschreibung muss als Text erscheinen. Der Dialog darf horizontal nicht überlaufen.

Im Artefakt des CRM-Smoke die Aufnahmen `poi-map-390.png` und `poi-map-1366.png` auf lesbare Details und abgeschnittene Inhalte prüfen. Die Aufnahmen zeigen nur den Kartenbereich. Die lokal beantworteten Kachelanfragen ergeben einen einfarbigen Hintergrund. Die externe Kartenverfügbarkeit bleibt ungeprüft.

## Ergebnis vom 29.12.2026

Der [CRM-Smoke](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52437533848) auf Stand 93cd79b0 bestand. Beide [Kartenaufnahmen](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52437533848/artifacts/18110226344) wurden visuell geprüft. Bei 390 und 1366 Pixeln liegt das Popup vollständig innerhalb des Kartenausschnitts. Der Punkt Nord, der Schließknopf und der Quellenhinweis sind sichtbar. Die Zeichenfolge `<b>Nur Text</b>` erscheint wörtlich. Der Test belegt diese Fälle mit lokalen Kacheln. Eine Prüfung des externen Dienstes erfolgte nicht.
