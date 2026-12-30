# CRM-Karte · 30.12.2026

Nach einem Kartenfehler kann der Anwender die Karte gezielt erneut laden. Der alte Kartenprozess wird beendet, die lokale Punktliste bleibt erhalten. Der neue Test prüft auch einen verspäteten Fehler der entfernten Karte und das Schließen.

43 Vitest-Fälle in vier POI-Dateien bestanden mit simuliertem Kartenfehler auf dem Stand vor #628. Keine externe Kachel angefordert. Nächster Schritt ist der integrierte CRM-Smoke mit anschließender Sichtprüfung bei gestörtem und wiederhergestelltem Kartenabruf. #628 bleibt separat.

## Browserfall nach #634

GeoJSON simuliert bei 390 und 1366 Pixeln HTTP 503 für Kartenkacheln. Nach dem manuellen Wiederholen müssen der alte Canvas entfernt, neue Kacheln angefordert und der Nordpunkt mit Klartext-Popup erreichbar sein. West bleibt deaktiviert. KML behält den direkten Erfolgsfall. Keine externen Kartenaufrufe vorgesehen.

43 lokale Vitest-Fälle bestanden. Playwright listet vier Smoke-Fälle. Nächster Schritt ist die Kontrolle des CRM-Jobs und der Bilder auf dem aktualisierten PR. Ein externer Verfügbarkeitsnachweis bleibt separat.
