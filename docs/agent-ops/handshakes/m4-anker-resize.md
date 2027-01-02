# M4 · Übergabe an Claude · 02.01.2027

Gemeinsames Arbeitspaket in #683 ab 825918f8. Zuständig für die Gegenprüfung ist Claude. Kein automatischer Merge.

## Befund und Korrektur

Im isolierten Chromium-Aufbau mit 18 Abschnitten markierte ein Klick auf Abschnitt 8 zuvor Abschnitt 7. Der Zielbereich begann bei 58,40625 px gegenüber der berechneten Grenze von 58 px. Die Auswahl toleriert jetzt einen halben CSS-Pixel. Die Leiste hält den aktiven Link auch nach einer Breitenänderung sichtbar und zeigt bei überlangen Beschriftungen den Anfang.

## Nachweise und Restabnahme

- Drei isolierte Vitest-Tests bestanden. Sie prüfen Scrollrichtung und Überlänge, Aufräumen mit und ohne ResizeObserver sowie Rundung.
- Chromium mit echter Komponente, vereinfachtem CSS und synthetischen Abschnitten bei 1440, 390, 320 und 1280 px. Abschnitt 8 blieb sichtbar und aktiv, scrollY blieb bei 4546.
- Die CRM-Spezifikation prüft zusätzlich die Sichtbarkeit des angeklickten Links. Syntax geprüft, kein Lauf gegen den vollständigen Stack.
- Bitte im Full UAT Kundenakte und Lieferschein schmal und breit prüfen. Aktionen unter der Leiste müssen ohne erzwungenen Klick erreichbar sein. Kontakt-Detailband und Leads separat nachprüfen. Die acht ursprünglichen UAT-Fehler bleiben bis zum Gegenlauf offen.
