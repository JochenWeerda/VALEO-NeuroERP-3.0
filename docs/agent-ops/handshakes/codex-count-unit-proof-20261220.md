# Inventur und Zählblatt

Backend-Job 156123116683 zu #451 bestätigte sechs PostgreSQL-Zählblattfälle.
Der Test zur fehlenden Bewertung erwartete eine Buchung ohne hinterlegte Einheit.
Der positive Fall verwendet jetzt kg und prüft die Bewegung über zwei kg.
Ein separater Test verlangt bei leerer Einheit HTTP 422 ohne Bewegung oder Hauptbuchzeile.

Zählblattrevision und gespeicherte Zeile berücksichtigen die Artikeleinheit.
Kontrolllauf, vorläufige Bewertung und Bestandsvortrag behalten ihr Datenformat.
79 DB-freie Tests und Architekturcheck grün. Elf PostgreSQL-Fälle gesammelt.
Nächster Schritt ist der CI-Nachweis für beide Module und die Prüfung der Einheitenanzeige
in der Erfassung. CRM-Port 3001 weiterhin unerreichbar.
