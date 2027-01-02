# F25 CRM-Zuordnung im Beraterentwurf

#665 enthält die Korrektur für den Befund in #653. Die Kunden-ID bezeichnet domain_crm.customers.id. Die Verknüpfung zum Betrieb erfolgt über business_partner_id im selben Mandanten. Inaktive und gelöschte Kunden bleiben ausgeschlossen. Der zweite Zugriff sperrt die Kundenzeile mit.

Sperrtest mit unterschiedlichen Kunden- und Partner-IDs. Syntax und SQL-Bedingungen statisch geprüft. Beide Sperrzeitpunkte mit Fremdkundenprobe bestanden auf e0531ea. #653 allein enthält diese Korrektur noch nicht.


## Gegenprobe in beiden Sperrvarianten

Der zweite aktive Kunde gehört im selben Mandanten zu einem anderen Partner. Seine Kunden-ID entspricht absichtlich der Partner-ID des geprüften Betriebs. Erwartet wird GROUP_WRITE_REQUIRED vor Berechnung und Speicherung sowie ein Rollback. Anschließend wird der Mandantenkontext für die positive Zuordnung neu gesetzt.

Python-Syntax und sechs isolierte SQL-Prüfungen im flüchtigen SQLite-Speicher bestanden. Keine Aussage zu PostgreSQL-Sperren.  #665 enthält den Head a27ed7b von #653. Nur den kombinierten Stand nach Review und grünen Gates übernehmen.


## PostgreSQL-Abnahme am 01.01.2027

[Strict-Job für e0531ea](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53169951304/job/164649546220) meldet um 17:05:37 UTC zwei bestandene Fälle in tests/test_customer_mandate_lock.py. Beide prüfen den fremden Kunden. Widerruf vor erneuter Prüfung und Sperre während des Speicherns sind belegt. Insgesamt 1025 bestanden, drei andere übersprungen.

Nach Abgleich mit b580237 CI erneut prüfen. Berechnung und Speicherung waren im Sperrtest ersetzt. Als Nächstes echten Entwurf mit Versionsereignis und atomarem Rollback prüfen.


## F26 – Speicherung und Rollback

Nach Abgleich mit a1dc090 ergänzen persist und rollback den Sperrtest. Der echte Rationsdienst schreibt innerhalb einer äußeren Testtransaktion. Nach dem Audit-INSERT wird im Fehlerfall gezielt abgebrochen. Die separate Leseprüfung erwartet dann keine Ration für die Testgruppe. Im Erfolgsfall müssen Mandat, Kunde und Berater zum gespeicherten Entwurf passen. Die äußere Transaktion wird verworfen. Syntax geprüft, vier PostgreSQL-Fälle in CI nachweisen. Die Auswertung des Editors ist weiterhin ersetzt, vollständige Berechnung separat prüfen.


## F26 – Editorbewertung

[PostgreSQL d2b4e5a](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53184193579/job/164694568039) bestätigt vier Fälle einschließlich Speicherung und Rollback. Der Folgestand nutzt den echten Editor mit synthetischen Katalog- und Bedarfsdaten. Isoliert nachgerechnet ergeben 2 kg Frischmasse bei 35 % TM genau 0,7 kg TM, 7,7 MJ ME, 105 g Rohprotein und 0,14 EUR. Fehlende NDF bleibt unvollständig. Dies ist eine Rechenprobe, keine Fütterungsempfehlung. Beim Speichern auch Profil-ID und Komponenten prüfen. Als Nächstes vier CI-Fälle erneut belegen und persistierte Katalog- und Profildaten anbinden.


## F26 – Katalogzugriff

[PostgreSQL bc21c7d](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53191898971/job/164718942325) bestätigt alle vier Editorfälle. Für persist und rollback legt jetzt eine eigene Sitzung im äußeren Testvorgang ein synthetisches Futtermittel über den Katalogdienst an. Der Editor liest es in der Schreibsitzung. 70 EUR/t Frischmasse bei 35 % TM ergeben 0,20 EUR/kg TM. Konvertierung für Preis, TM, Energie und Protein isoliert geprüft. Sperrfälle verwenden weiterhin feste Futterdaten. Nächster Schritt nach CI ist der Ersatz des simulierten Bedarfsprofils durch ein gruppengebundenes Profil mit Systemversion.


## F26 – gespeicherter Gruppenbedarf

[PostgreSQL ed6f378](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53199424103/job/164742874098) bestätigt vier Fälle mit Katalogzugriff in persist und rollback. Der Folgestand erzeugt für diese beiden Fälle über FeedingRequirementsService ein Profil mit 680 kg Körpermasse und 32 kg Tagesmilch. Isolierter Modelllauf mit den übrigen Standardwerten ergibt 226,00 MJ ME und 21,8 kg Ziel-TM. Synthetische Rechenprobe ohne fachliche Freigabe. Der Test prüft Gruppenzuordnung, Mandant, Systemversion, Schätzkennzeichen, Editorziele und Profil-ID im Entwurf. Die beiden Sperrfälle behalten feste Eingaben. Nächster Schritt nach CI ist die Gegenprobe mit einem Profil einer anderen Gruppe vor F28.


## F26 – Tiergruppen desselben Betriebs

[PostgreSQL 4657ef2](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53206487140/job/164765280717) bestätigt alle vier Fälle inklusive gespeicherter Bedarfsprofile in persist und rollback. Am 02.01.2027 wurden diese beiden Fälle um eine zweite Gruppe im selben Betrieb ergänzt. Deren Profil muss für die eigene Gruppe lesbar sein. Die Zielgruppe darf es weder automatisch ohne eigenes Profil noch explizit mit vorhandenem eigenem Profil übernehmen. Die Energieziele unterscheiden sich. Syntax und SQL-Filter statisch geprüft. Nächster Schritt ist der CI-Nachweis, dann F28 mit serverseitig gebundener Kundenfreigabe. Die Mandatsauflösung ist im Test noch vorgegeben.
