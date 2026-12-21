# M4 – FEFO und ungedeckter Bedarf

PR 438 ist integriert. Backend-Job 155664104624 belegt sieben bestandene
Fälle der Datei test_lieferschein_pickliste_docflow.py.
WMS-Vorschläge schließen vergangene MHD aus. Der aktuelle Datenbanktag
ist eingeschlossen, fehlendes MHD bleibt nachrangig zulässig. Eine
Unterdeckung erzeugt eine offene Position ohne Lagerplatz, damit die
Teilmenge allein den Auftrag nicht abschließt.

Restmengentest vorab rot, danach 52 isolierte Tests und alle DB-freien
Prüfungen grün. Acht PostgreSQL-Fälle gesammelt. Nächster Schritt ist der
CI-Nachweis des achten Falls und die erneute MHD-Prüfung bei Bestätigung
bereits angelegter Picklisten. Der separate Lot-Dienst bleibt zu prüfen.
