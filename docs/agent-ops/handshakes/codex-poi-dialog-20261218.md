# M4 – lokale Vorschau im CRM-Dialog

Der LaunchpadBoard-Test öffnet die POI-Karte, lädt einen synthetischen
KML-Punkt und schließt mit Escape. Das Dateifeld wird aus dem DOM entfernt.
Nach erneutem Öffnen ist die Auswahl leer und der Punkt verschwunden.
50 Tests in fünf Vitest-Dateien bestanden (LaunchpadBoard, launchpad-spaces,
poi-map, poi-preview, poi-import). Kein Nachweis einer Speicherlöschung.
Nächster Schritt ist der Test im vollständigen CRM mit echten OSM-Kacheln
und ausschließlich synthetischen Punkten.
