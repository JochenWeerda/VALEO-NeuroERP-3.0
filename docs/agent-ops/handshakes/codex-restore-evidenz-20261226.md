# M5 · Restore-Protokolle prüfen

Restore-Evidenz mit einem Zukunftsdatum konnte bislang als aktuell gelten. Zeitstempel ohne Zeitzone und gültiges JSON mit falschem Wurzeltyp konnten den Checker ungeordnet beenden. Der Checker lehnt diese Fälle mit einer konkreten Fehlermeldung ab. Der Generator schreibt weiterhin UTC-Zeitstempel.

Der DB-freie Test prüft ein gültiges Protokoll, ein Zukunftsdatum, einen Zeitstempel ohne Zeitzone, ein JSON-Array und ungültiges UTF-8. Nach der PR-CI bleibt die reale Restore-Probe mit RTO-Nachweis im Zielbetrieb offen.
