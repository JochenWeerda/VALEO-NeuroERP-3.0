# POI-Attribute – 17.12.2026

GeoJSON-Eigenschaften bleiben unter `properties.sourceProperties` vollständig
erhalten: verschachtelte Werte, Arrays, Null, Boolesche Werte und Zahlen.
Die bisherigen Klartextfelder name/description bleiben für die Anzeige bestehen.
Ein gleichnamiges Quellfeld sourceProperties bleibt innerhalb des Quellobjekts.
Keine Netzwerkabfrage, Persistenz oder Übernahme von Echtdaten.

Claim: 76fbc473b auf codex/poi-attribute-20261217, Basis main 640e874ae.
25 Parserfälle und isolierte strenge TypeScript-Prüfung bestanden.
Noch offen: KML-ExtendedData, native OSM-Oberfläche und fachliche Abnahme.
Quellattribute niemals als HTML rendern. Der neue Vertrag ist eine Vorbereitung
der lokalen Importvorschau, keine Freigabe zur Übernahme in CRM-Stammdaten.

Git-Fetch funktioniert mit explizitem Proxy-CA-Bundle und System-CA-Pfad;
TLS-Verifikation bleibt aktiv. Windows-Monitor ist nicht erreichbar.
