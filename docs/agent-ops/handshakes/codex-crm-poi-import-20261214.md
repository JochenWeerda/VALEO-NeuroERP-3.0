# CRM – lokaler POI-Importvertrag

## Ergebnis

`parsePoiImport` liest unkomprimiertes KML oder eine GeoJSON-FeatureCollection
für eine lokale Vorschau. KML-Ordner bleiben eigenständige Ebenen, auch bei
gleichen Namen oder ohne Punkte. Verschachtelte Ordner erhalten einen Pfad.
Punkte außerhalb eines Ordners erhalten eine eigene Ebene. GeoJSON verwendet
`properties.layer` oder den übergebenen Dateinamen.

Jeder Placemark bzw. jedes GeoJSON-Feature zählt als genau ein angenommener
oder abgewiesener Datensatz. Nicht unterstützte Linien, Flächen und
Mehrfachgeometrien erhalten einen Fehlergrund; gemischte Geometrien werden
nicht teilweise übernommen. Fehler enthalten ausschließlich Positionsnummer
und Kategorie, keine Betriebsdaten. Name und Beschreibung sind Klartext.
Weitere Attribute werden in diesem Vorschauvertrag noch nicht übernommen.

Grenzen: 20 MB Eingabe, 50.000 Datensätze einschließlich KML-Ordnern,
32 Ordnerebenen. Koordinaten sind endliche Zahlen in WGS84-Reihenfolge
Längengrad/Breitengrad innerhalb ±180/±90. Ein optionaler endlicher Höhenwert
wird für die 2D-Karte verworfen. Leere Koordinaten werden nie zu Nullpunkten.
DTD/Entitäten und NetworkLinks stoppen die gesamte Vorschau. Der Parser
führt keine Netzwerkanfrage, Geokodierung oder Speicherung aus.

## Nachweise

24 synthetische Parserfälle bestanden am 14.12.2026: vier Ebenen, doppelte
Namen, leere Ebene, verschachtelte Ordner, Nullkoordinate und Grenzwerte,
ungültige Positionen, beschädigtes XML, externe Referenz, gemischte Geometrie,
GeoJSON-Zählbilanz, Klartextbeschreibung und Eingabegrenzen.
ESLint und isolierte strenge TypeScript-Prüfung prüfen den Parser direkt.
Claim vor Implementierung: lokal `40a08097d`, auf GitHub `b870561e`.
Alle sieben DB-freien Masken-/Katalogchecks und das Agent-Handbuch sind grün.
`vor_push.py` stoppt mangels `TEST_DATABASE_URL` vor Datenbankzugriff.

## Nächster Schritt

M4-CRM-POI-OSM bleibt offen. Native Studio-Kartenoberfläche mit Dateiwahl,
Importvorschau, Punktbilanz und einzeln schaltbaren Ebenen an vorhandenes
MapLibre/OSM anbinden. Vor Übernahme KML-ExtendedData und zusätzliche
GeoJSON-Attribute verlustfrei nachziehen. Beschreibungen niemals als HTML
rendern. Große Punktmengen als GeoJSON-Quelle zeichnen, nicht tausende
DOM-Marker anlegen. KMZ derzeit vorab in KML entpacken; der Parser bietet
keinen ZIP-Leser und keine automatische Google-Synchronisierung.

Keine Echtdaten und keine Kundendatei wurden in Git aufgenommen. Der
historische Registerstand 2018 der geteilten Karte ist keine aktuelle
Kundeneigenschaft oder Verkaufsfreigabe. Die Darstellung auf OSM-Tiles lädt
keine POIs in die OpenStreetMap-Datenbank hoch.
