# F24-M01 Mobile Ist-Fütterung

Teil von #649. Bei Mandanten- oder Benutzerwechsel wird die mobile Erfassung neu aufgebaut. Laufende Replays starten nach dem Aushängen keine weiteren Aufträge. Bereits gesendete Requests bleiben serverseitig zu prüfen. Beim Abschluss werden zwischenzeitlich eingereihte Daten erhalten.

Vier isolierte Node-Tests mit Speicheradapter bestanden (Erfolg, 403, 409, offline). Vitest und Browserprüfung offen. Nächster Schritt ist der Betriebswechsel unter derselben Identität mit Mandatswiderruf und Prüfung der Bestände im vorhandenen Prüfstand. Keine vollständige F24-Abnahme.
