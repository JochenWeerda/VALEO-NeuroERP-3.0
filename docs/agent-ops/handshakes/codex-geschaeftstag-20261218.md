# Geschäftstag am 18.12.2026

Auf main af2796348 und PR 418 scheiterten dieselben zwei Tests.
Um 23:36 UTC war der vermeintliche Folgetag in Berlin bereits heute.
PSM verwendet nun den Geschäftstag des Dienstes als Bezug für gestern,
heute und morgen. Der zulässige Abschluss eines Pflichtdokuments setzt
das Ende auf den gespeicherten Beginn statt auf den UTC-Datenbanktag.
Keine Produktivlogik oder Negativprüfung geändert.

Python-Kompilierung und drei Berliner Datumswechsel geprüft. Lokal fehlt
SQLAlchemy für vor_push. PostgreSQL-Nachweis durch CI erforderlich.
Nach Übernahme PR 418 mit main aktualisieren und Sonar erneut prüfen.
