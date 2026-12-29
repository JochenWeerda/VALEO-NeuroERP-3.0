# CRM Info-Karte · 30.12.2026

GeoJSON ohne CRS bleibt zulässig. Explizite Angaben auf Sammlung, Feature und Punkt müssen zu den unterstützten WGS-84-Bezeichnungen gehören. Reihenfolge bleibt Länge, Breite. Keine Umrechnung. Ein unbekanntes, verlinktes oder leeres CRS stoppt die gesamte Vorschau. In diesem Fall die Quelle in WGS 84 exportieren. Ein normales Attribut namens crs bleibt erhalten.

Beide neuen Testfälle mit Node 24 und node:assert ausgeführt (18 Assertions). Vitest und Browserlauf stehen in CI aus. Nächster Schritt ist die Kontrolle der Fehlermeldung und der erneuten Dateiauswahl im Browser. Externe Kacheln wurden nicht abgerufen.

## Nachprüfung der Fehlermeldung

Die Vorschau ersetzte den WGS-84-Hinweis bisher durch einen Sammelfehler. Nur der typisierte CRS-Fehler darf seinen festen Hinweis anzeigen. Lesefehler und JSON-Fehler bleiben anonym. Acht Node-Prüfungen für Wechsel, Wiederholung und geschützte Fehlertexte bestanden. Der neue Komponententest prüft zusätzlich das Entfernen alter Ebenen und die erneute Auswahl unter gleichem Dateinamen. Vitest fehlt lokal. Nächster Schritt ist der Komponentenlauf und eine Sichtprüfung.

## Komponentenprüfung 30.12.2026 auf 514f6a9

Vier POI-Testdateien mit 45 Tests bestanden in isoliertem Vitest 4.1.12 und jsdom mit den Versionsbereichen aus dem Frontend-Paket. Die separat gebaute PoiPreview bestand zusätzlich in Chromium bei 390 und 1366 Pixel Breite folgende Sequenz unter jeweils gleichem Dateinamen:

1. Synthetischen Nordpunkt laden, einen sichtbaren Punkt bestätigen.
2. EPSG:3857 laden. WGS-84-Hinweis sichtbar, alte Details, Ebenenschalter und OSM-Ladeknopf entfernt.
3. Defektes JSON laden. Allgemeine Fehlermeldung ohne Quelldaten.
4. Korrigierte Datei öffnen. Beschreibung mit HTML-Markierung bleibt wörtlicher Text.
5. Vorschau löschen. Lokaler Ausgangshinweis erscheint wieder.

Keine externen Anfragen beobachtet. Isolierter Funktionstest ohne Anwendungsshell oder Projekt-Styles. Nächster Schritt ist der Abgleich mit dem integrierten CRM-Smoke und die gesonderte Prüfung der externen Kacheln.
