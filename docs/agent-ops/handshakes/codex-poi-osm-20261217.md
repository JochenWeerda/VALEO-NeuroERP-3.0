# CRM – Info-Karte und OpenStreetMap am 17.12.2026

Aufbau auf PR 415, 416 und 417. In der gruppierten Übersicht und in der
Kachelansicht öffnet POI-Karte einen lokalen Dialog. Der Google-Link bleibt
unverändert. Kein automatischer Abruf der My-Maps-Daten. Eine vollständige
KML- oder GeoJSON-Datei wird lokal benötigt.

## Abnahme am laufenden System

1. CRM & Außendienst öffnen. Info-Karte muss die bisherige externe Quelle öffnen.
2. POI-Karte wählen und synthetische KML mit zwei Ebenen laden. Bis zum
   ausdrücklichen Laden von OpenStreetMap dürfen keine Rasteranfragen erfolgen.
3. Hinweise zu IP und Ausschnitt prüfen. Karte laden und Attribution prüfen.
   Nur Rasterkacheln extern laden. Punktquelle bleibt lokal, enthält Geometrie
   und Index. Auf Punkt klicken und Text mit Sonderzeichen kontrollieren.
4. Eine Ebene ausblenden, Bilanz, Liste und Karte vergleichen. Datei löschen,
   Dialog schließen und erneut öffnen. Keine alten Punkte dürfen verbleiben.
5. Ohne WebGL oder bei Kachelfehler muss die Liste weiter nutzbar sein.

47 Vitest-Fälle in fünf Dateien bestanden, darunter simuliertes MapLibre.
Live-WebGL, fachliche Abnahme und CI stehen aus. Keine Echtdaten verwendet.

## Nachprüfung am 18.12.2026

PR 415 (5be8082c6), 416 (a473c4000) und 417 (af2796348) nach grüner
PR-CI in main übernommen. Nachgelagerte main-Prüfungen angelaufen.
PR 418 bleibt offen. Sonar S2137 meldete die Überschattung des globalen
Map-Konstruktors. Import lokal in MapLibreMap umbenannt. 47 Tests und
ESLint bestanden. Nächster Schritt ist die erneute Sonar- und CI-Prüfung
des korrigierten Standes, danach die Live-Abnahme gemäß obiger Anleitung.

## Zusammenführung am 18.12.2026

Die PostgreSQL-Fehler aus main und PR 418 betrafen den Geschäftstag.
PR 419 wurde nach zehn erfolgreichen Prüfungen als c547ec483 übernommen.
Beide Workboard-Einträge bleiben beim Abgleich erhalten. Nächster Schritt
ist der erneute Nachweis der Datenbank- und Sonar-Prüfungen auf PR 418.
Die WebGL-Abnahme bleibt separat offen.
