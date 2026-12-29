# CRM Info-Karte nach Zustimmung

Die [Playwright-Prüfung](../../../playwright-tests/specs/crm/poi-karte-smoke.spec.ts) ergänzt die [lokale Vorschau](codex-crm-poi-evidenz-20261229.md). Bei 390 und 1366 Pixeln öffnet sie die Karte im Launchpad, blendet West aus und klickt nach der Zustimmung den verbliebenen Punkt Nord an. Die Beschreibung muss als Text erscheinen. Der Dialog darf horizontal nicht überlaufen.

Im Artefakt des CRM-Smoke die Aufnahmen `poi-map-390.png` und `poi-map-1366.png` auf lesbare Details und abgeschnittene Inhalte prüfen. Die Aufnahmen zeigen nur den Kartenbereich. Die lokal beantworteten Kachelanfragen ergeben einen einfarbigen Hintergrund. Die externe Kartenverfügbarkeit bleibt ungeprüft.

Lokal wurde die Syntax geprüft. Browserergebnis und Bildabnahme stehen aus.
