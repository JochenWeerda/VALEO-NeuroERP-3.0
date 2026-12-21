# M4 – PostgreSQL-Nachweis für inventory_lots

PR 441 ist integriert. Der neue Fall verwendet das vorhandene Lager-Fixture
mit äußerer Testtransaktion. 17 kg verfügbar, 100 kg abgelaufen. Bei 18 kg
Bedarf dürfen keine Ausgänge entstehen. Ein gezielter Fehler beim zweiten
Los prüft den Rollback des bereits sichtbaren ersten Ausgangs. Danach
muss die Wiederholung 5 und 3 kg in FEFO-Reihenfolge buchen.

64 isolierte Tests grün. Elf Integrationstests gesammelt, Ausführung über CI
noch offen. Die Route /lots/{lot_id}/consume verwendet consume_lot direkt.
Nächster Schritt ist der Abgleich der Einzelentnahme bei gesperrten Chargen
und Mengen unter der Datenbankauflösung von 0,001.
