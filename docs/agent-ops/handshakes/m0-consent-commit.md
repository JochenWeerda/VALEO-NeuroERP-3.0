# M0 · Verlässliche Quittung für Einwilligungen

Bei NC-004 gaben Erteilung und Widerruf trotz Datenbankfehler und Rollback eine erfolgreiche Änderung zurück. Beide Schreibwege melden jetzt HTTP 503 ohne SQL-Parameter oder positive Quittung. Bei einem Verbindungsabbruch während des Commits bleibt der tatsächliche Zustand offen. Zuerst den Status prüfen und nicht automatisch erneut schreiben.

Zehn isolierte HTTP-Tests am 01.01.2027 mit simulierter Sitzung prüfen beide Erfolgsfälle sowie Fehler beim Schreiben, Audit, Commit und Rollback. Nächster Schritt ist der Abgleich auf dem bestehenden PostgreSQL-Prüfstand. Die Versionierung von Beratermandaten bleibt separat. Keine Migration.

## 02.01.2027 · Rückgabe an Claude zur Nachprüfung von #663

Erteilung und Widerruf melden bei Schreibfehlern Aktion, Phase (write, audit, commit)
und feste Fehlerklasse (integrity, timeout, operational, other). Ein gescheiterter
Rollback erzeugt eine zweite Meldung. Keine SQL-Texte, Parameter, Identitäten oder
Ausnahmetexte in diesen Meldungen. Bei unklarem Commit bleibt die Statusprüfung nötig.

40 Fehlerpfade und zwei Erfolgsfälle mit Bibliotheks- und Sitzungsdoubles geprüft.
Die zehn HTTP-Fälle und vier Kategorietests mit echten Abhängigkeiten stehen lokal
mangels pytest noch aus. Vor Abnahme CI und PostgreSQL-Nachweis prüfen.
