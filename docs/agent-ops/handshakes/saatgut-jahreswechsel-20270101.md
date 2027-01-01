# M0 · Saatgutaufzeichnungen zum Jahreswechsel

Im [PostgreSQL-Lauf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53057638962/job/164294648040) fehlte der erwartete Beleg. Das Testdatum folgte dem Host, die REST-Vorgabe dem Geschäftstag. Zwischen 23 und 24 Uhr UTC am 31.12. lag der Beleg dadurch außerhalb des neuen Berliner Kalenderjahrs.

Die Fixture verwendet business_today. test_csv_rest_und_maske prüft 22 und 23 Uhr UTC am 31.12.2026 mit den erwarteten Geschäftstagen 31.12. und 01.01. sowie Liste und CSV ohne explizite Datumsfilter. Die produktive Abfrage bleibt unverändert.

14 lokale Tests für Geschäftstag und Maskenvertrag bestanden. Auf dem PostgreSQL-Prüfstand beide Varianten ohne Skip nachweisen. Danach den betroffenen PR #653 mit dem korrigierten Hauptzweig aktualisieren.
