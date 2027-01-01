# F25 CRM-Zuordnung im Beraterentwurf

#665 enthält die Korrektur für den Befund in #653. Die Kunden-ID bezeichnet domain_crm.customers.id. Die Verknüpfung zum Betrieb erfolgt über business_partner_id im selben Mandanten. Inaktive und gelöschte Kunden bleiben ausgeschlossen. Der zweite Zugriff sperrt die Kundenzeile mit.

Sperrtest mit unterschiedlichen Kunden- und Partner-IDs. Syntax und SQL-Bedingungen statisch geprüft. PostgreSQL-Lauf für beide Sperrzeitpunkte und Gegenprobe mit einem anderen Kunden offen. #653 allein enthält diese Korrektur noch nicht.


## Gegenprobe in beiden Sperrvarianten

Der zweite aktive Kunde gehört im selben Mandanten zu einem anderen Partner. Seine Kunden-ID entspricht absichtlich der Partner-ID des geprüften Betriebs. Erwartet wird GROUP_WRITE_REQUIRED vor Berechnung und Speicherung sowie ein Rollback. Anschließend wird der Mandantenkontext für die positive Zuordnung neu gesetzt.

Python-Syntax und sechs isolierte SQL-Prüfungen im flüchtigen SQLite-Speicher bestanden. Keine Aussage zu PostgreSQL-Sperren. Nach Freigabe des bestehenden Prüfstands beide Fälle von tests/test_customer_mandate_lock.py::test_advisor_grant_race ohne Skip ausführen und Head sowie Ergebnis dokumentieren. #665 enthält den Head a27ed7b von #653. Nur den kombinierten Stand nach Review und grünen Gates übernehmen.
