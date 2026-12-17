# CRM – lokale POI-Vorschau, 17.12.2026

Aufbau auf PR 416. PoiPreview im Studio-Verzeichnis bietet lokale Auswahl
von KML und GeoJSON bis 20 MB, Bilanz, schaltbare Ebenen und Textdetails
für jeweils 20 Punkte. Keine Netzabrufe oder Speicherung. Die Vorschau
ist noch nicht im CRM registriert. Keine fachliche Abnahme.

32 Tests (27 Parser, 5 UI), isolierte TypeScript-Prüfung und ESLint bestanden.
Die lokale DB-Prüfung bleibt der CI vorbehalten, da SQLAlchemy fehlt.
Nächster Schritt ist die Einbindung als native Studio-Komponente mit
MapLibre, expliziter Freigabe externer Rasterkacheln und lokaler Punktquelle.
Beim Wechsel der Datei oder Löschen auch die Kartenquelle entfernen.
Den externen Info-Karten-Link weiterhin zugänglich halten.
