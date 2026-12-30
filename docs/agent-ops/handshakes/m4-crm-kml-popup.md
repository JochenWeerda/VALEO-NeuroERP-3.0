# CRM – KML und GeoJSON im Kartendialog

Die Browserprüfung deckt beide Formate bei 390 und 1366 Pixeln ab. Für KML zuerst einen externen NetworkLink ablehnen und danach mit derselben Dateiauswahl zwei lokale Ordner laden. West ausblenden, Nord öffnen und die CDATA-Beschreibung als wörtlichen Text prüfen. Die Kacheln werden im Test lokal ersetzt.

Playwright listet vier Fälle. XML-Struktur, Ebenennamen und Text der Testdaten lokal geprüft. Die Chromium-Programmdatei fehlt hier. Nächster Schritt ist der CRM-Smoke mit Sichtprüfung von poi-map-390-kml.png und poi-map-1366-kml.png. Die früheren GeoJSON-Aufnahmen bleiben separat. Kein Nachweis der externen Kachelverfügbarkeit.

## Sichtprüfung vom 29.12.2026

[CRM-Smoke von #620](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52582199253/job/162701758103) auf aaca140a bestand für beide Formate bei 390 und 1366 Pixeln. In den [vier Kartenaufnahmen](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52582199253/artifacts/18168774686) sind KML und GeoJSON je Breite bytegleich. Die beiden KML-Bilder zeigen den Nordpunkt mit vollständig sichtbarem Popup, Schließknopf und Quellenhinweis. Die Beschreibung erscheint wörtlich als `<b>Nur Text</b>`. Die einfarbige Fläche stammt von lokalen Testkacheln.

Die Folgeprüfung verlangt volle Sichtbarkeit von Popup und Schließknopf. Nach einem Klick muss das Popup verschwinden und die Karte geöffnet bleiben. Diese zusätzlichen Prüfungen sind im nächsten CRM-Smoke nachzuweisen. Die Erreichbarkeit externer OSM-Kacheln bleibt offen.
