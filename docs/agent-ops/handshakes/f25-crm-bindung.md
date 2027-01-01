# F25 CRM-Zuordnung im Beraterentwurf

#665 enthält die Korrektur für den Befund in #653. Die Kunden-ID bezeichnet domain_crm.customers.id. Die Verknüpfung zum Betrieb erfolgt über business_partner_id im selben Mandanten. Inaktive und gelöschte Kunden bleiben ausgeschlossen. Der zweite Zugriff sperrt die Kundenzeile mit.

Sperrtest mit unterschiedlichen Kunden- und Partner-IDs. Syntax und SQL-Bedingungen statisch geprüft. PostgreSQL-Lauf für beide Sperrzeitpunkte und Gegenprobe mit einem anderen Kunden offen. #653 allein enthält diese Korrektur noch nicht.
