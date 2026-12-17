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
