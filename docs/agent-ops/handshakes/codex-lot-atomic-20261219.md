# M4 – FEFO im separaten Chargendienst

PR 440 integriert, Backend-Job 155731267863 belegt zehn grüne PostgreSQL-Fälle
für WMS und DocFlow. Der separate Dienst arbeitet auf inventory_lots.
Er sperrt aktive, verfügbare und nicht abgelaufene Chargen eines Artikels
im Lager und Mandanten in FEFO-Reihenfolge. Unterdeckung wird vor jeder
Änderung erkannt. Ein Commit nach allen Entnahmen, Rollback bei Fehlern.
Die Einzelentnahme sperrt die gelesene Mandantenzeile ebenfalls.

Drei Fälle vorab rot, danach elf isolierte Tests und DB-freie Prüfungen grün.
Die API in inventory_operations.py nutzt Liste und Einzelentnahme.
Für pick_lots_fefo fehlt ein direkter Aufrufer in app. Nächster Schritt
ist der PostgreSQL-Nachweis für inventory_lots und der Abgleich der
Einzelentnahme mit dem API-Vertrag. Keine neue Route eingeführt.
