# M0 · Verlässliche Quittung für Einwilligungen

Bei NC-004 gaben Erteilung und Widerruf trotz Datenbankfehler und Rollback eine erfolgreiche Änderung zurück. Beide Schreibwege melden jetzt HTTP 503 ohne SQL-Parameter oder positive Quittung. Bei einem Verbindungsabbruch während des Commits bleibt der tatsächliche Zustand offen. Zuerst den Status prüfen und nicht automatisch erneut schreiben.

Zehn isolierte HTTP-Tests am 01.01.2027 mit simulierter Sitzung prüfen beide Erfolgsfälle sowie Fehler beim Schreiben, Audit, Commit und Rollback. Nächster Schritt ist der Abgleich auf dem bestehenden PostgreSQL-Prüfstand. Die Versionierung von Beratermandaten bleibt separat. Keine Migration.
