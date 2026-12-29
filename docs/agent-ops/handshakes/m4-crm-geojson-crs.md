# CRM Info-Karte · 30.12.2026

GeoJSON ohne CRS bleibt zulässig. Explizite Angaben auf Sammlung, Feature und Punkt müssen zu den unterstützten WGS-84-Bezeichnungen gehören. Reihenfolge bleibt Länge, Breite. Keine Umrechnung. Ein unbekanntes, verlinktes oder leeres CRS stoppt die gesamte Vorschau. In diesem Fall die Quelle in WGS 84 exportieren. Ein normales Attribut namens crs bleibt erhalten.

Beide neuen Testfälle mit Node 24 und node:assert ausgeführt (18 Assertions). Vitest und Browserlauf stehen in CI aus. Nächster Schritt ist die Kontrolle der Fehlermeldung und der erneuten Dateiauswahl im Browser. Externe Kacheln wurden nicht abgerufen.

## Nachprüfung der Fehlermeldung

Die Vorschau ersetzte den WGS-84-Hinweis bisher durch einen Sammelfehler. Nur der typisierte CRS-Fehler darf seinen festen Hinweis anzeigen. Lesefehler und JSON-Fehler bleiben anonym. Acht Node-Prüfungen für Wechsel, Wiederholung und geschützte Fehlertexte bestanden. Der neue Komponententest prüft zusätzlich das Entfernen alter Ebenen und die erneute Auswahl unter gleichem Dateinamen. Vitest fehlt lokal. Nächster Schritt ist der Komponentenlauf und eine Sichtprüfung.
