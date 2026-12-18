# M4 – Mengen bei der Pickbestätigung

Die kumulierte Pickmenge muss endlich sein und zwischen null und der
Sollmenge liegen. Mehrmengen werden abgewiesen, da eine separate Freigabe
im Bestätigungsweg fehlt. Bestehende Wiederholungslogik bleibt erhalten.
Fünf neue Fälle prüfen eine ungültige zweite Position ohne Buchung oder Commit.
43 isolierte Tests bestanden. Datenbankfreie Prüfungen bestanden, Lineage nach
Installation von psycopg separat erfolgreich wiederholt. PostgreSQL über CI.
Nächster Schritt ist der DocFlow-Nachweis für den unveränderten Bestand
bei Übermenge sowie die Prüfung fachlich freigegebener Mengentoleranzen.
