# CRM – Info-Karte

## Auftrag und Stand

Die Kachel **Info-Karte** unter **Handel & CRM → CRM & Außendienst** öffnet die
vom Nutzer geteilte Karte **Futtermittelbetriebe PLZ 26**. Das Ziel ist die
aufgelöste Google-My-Maps-Adresse mit Karten-ID
`1OGltJDjf14BQr5bDvx0CNtaXY6BZu9oP`. Trackingparameter des Kurzlinks entfallen.
Der Katalog und die App-Suche verwenden dasselbe Ziel. Externe HTTPS-Ziele
öffnen einen neuen Tab ohne Opener und ohne Referrer. Interne Ziele bleiben
beim bisherigen Router. Es werden keine CRM-Daten an die Karte übergeben.

## Prüfung

Am 14.12.2026 bestanden 23 Tests in fünf Navigationstestsuiten einschließlich
Katalogauflösung, Personalisierung, Board, Symbolen und externem Kartenlink.
Die Navigation nutzt vorhandene Katalog-Extras; keine neue ERP-Maske oder API.
ESLint, fokussierte TypeScript-Prüfung, Agent-Handbuch und alle sieben
DB-freien Masken-/Katalogchecks sind grün. `vor_push.py` stoppt mangels
`TEST_DATABASE_URL` vor dem Datenbankzugriff. Kein lokaler PostgreSQL-Nachweis.

## Offenes Folgepaket M4-CRM-POI-OSM

Die Quelle ist Google My Maps, nicht OpenStreetMap. Die vier sichtbaren Ebenen
heißen `Landwirte PLZ 26_2000_3999.xlsx`, `Landwirte PLZ 26_4000_5999.xlsx`,
`Landwirte PLZ 26_6000_7999.xlsx` und `Landwirte PLZ 26.xlsx`. Als Registerstand
nennt die Quelle den 12.12.2018. Daraus keine aktuelle Kundeneigenschaft oder
Verkaufsfreigabe ableiten.

Für die gewünschte gemeinsame OSM-Karte alle eigenen Ebenen aus KML/KMZ oder
GeoJSON als getrennt schaltbare POI-Ebenen übernehmen. Vor Umsetzung den
vorhandenen MapLibre-/OSM-Baustein und die native Studio-Oberfläche verwenden,
Koordinaten und Herkunft prüfen, Popup-Inhalte als Text behandeln und eine
eindeutige Importvorschau anbieten. Keine Kundendaten in OSM hochladen.
Der Kartenlink allein ist kein strukturierter Datenfeed und synchronisiert
keine Ebenen. Dieses Folgepaket bleibt ausdrücklich offen.

## Integration

Claim vor Implementierung: lokal `7d9530a53`, auf GitHub `4626e078`.
PR-CI und Merge-Commit im PR belegen.
Lokaler Windows-Monitor und autorisierte Probe sind hier nicht erreichbar.
Doc-Drift-Dispatch nach PR 343 bleibt mangels Workflow-Start im Connector offen.
