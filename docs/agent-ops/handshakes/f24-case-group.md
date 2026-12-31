# F24 – Gruppe und Betrieb beim Beratungsfall

Teil von [#649](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/issues/649), Basis 0ef76f0.
Bei Gruppenbezug liest create_case den zugehörigen Betrieb im Mandanten unter FOR SHARE.
Eine abweichende explizite Betriebsangabe ergibt über den bestehenden Router 404.
Bei fehlender Angabe wird der Gruppenbetrieb übernommen. Gruppen ohne Zuordnung
bleiben ohne expliziten Betrieb wie bisher zulässig. Solche Fälle dürfen vor einer
separaten Zugriffsprüfung nicht für die delegierte Portalansicht freigegeben werden.

Sechs isolierte Fälle in tests/test_feeding_case_group.py bestanden.
test_case_group_postgres prüft mit require_db zwei Betriebe, unveränderte Fallzahl
nach Ablehnung und Übernahme des korrekten Betriebs. Äußere Transaktion mit Rollback.
Im PR den Lauf mit needs_live_db prüfen. Lokaler Prüfstand fehlt.

Weiter offen sind betriebsbezogene Beraterrechte für Liste, Detail und Schreiben,
zwei Mandanten mit je zwei Kunden, Widerruf sowie die Behandlung alter Fälle ohne Betrieb.

## F24-ACTOR

[PostgreSQL-Nachweis der Gruppenbindung auf 1e79643](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52991423960/job/164074699645).
Fall- und Berichtsrouten lehnen fehlende, nicht druckbare oder uneindeutige
Benutzerkennungen mit 403 ab. Die bisherige Sammelkennung unknown ist reserviert.
Gültige Kennungen bleiben unverändert. 50 isolierte Identitäts- und Routertests
sowie sechs Gruppenprüfungen und fünf Rollenprüfungen bestanden. Alle DB-freien
Architekturprüfungen gegen 0ef76f0 sind grün. PostgreSQL-Abnahme des neuen Stands per CI.

Nächster Schritt ist der Abgleich der Betriebsfreigabe je Aktion.
Ein gültiges sub allein belegt weder Kundenzustimmung noch Beraterzuständigkeit.
Widerruf auch bei selbst erstellten Berichten prüfen.
