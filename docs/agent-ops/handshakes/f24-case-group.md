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
