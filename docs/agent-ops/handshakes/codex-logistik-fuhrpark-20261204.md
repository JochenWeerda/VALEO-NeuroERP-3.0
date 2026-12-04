# Übergabe Aktionsverträge Logistik und Fuhrpark

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-logistik-fuhrpark-20261204`.

- Versandprofil deaktivieren fragt die tatsächliche Begründung ab. Der Browser bindet Begründung und angezeigte Profil-ID an den vorhandenen Deaktivierungscommand. Bei gleichem Inhalt bleibt der Wiederholungsschlüssel nach einem Fehler erhalten. Ein Erfolg verlangt die erwartete Profil-ID und eine Audit-ID aus der Antwort.
- Frachttabelle deaktivieren meldet HTTP 204, sobald eine aktive Tabelle des aktuellen Mandanten deaktiviert wurde. Eine unbekannte oder bereits inaktive Tabelle erhält HTTP 404. Der SQL-Verhaltenstest prüft zwei Mandanten mit derselben Tabellennummer.
- Fahrzeugakte drucken läuft über den bestehenden Browser-Druckdialog. Der ungenutzte POST, der einen ausgeführten Druck meldete, und sein ungenutzter Frontend-Client sind entfernt. Die gespeicherte Druckerzuordnung dokumentiert den bevorzugten Drucker. Die konkrete Druckerauswahl liegt beim Browser und Betriebssystem.

Backend: 48 bestanden aus `test_mcp_mask_ce_sanctions_fracht.py`, `test_versandprofil_commands.py`, `test_tourenplanung_definition.py` und `test_fuhrpark_vertiefung.py` unter der gemeinsamen Sperre. Der gemeinsame Prüfstand stand beim erfolgreichen Lauf bereits auf der passenden Revision. Frontend: 3 bestanden aus `versandprofil-deactivate.test.tsx` und `frachtprobe.test.tsx`. Vollständige Browser-Abnahme und CI verbleiben in der Integration.

Diese Übergabe belegt die genannten Aktionen und fokussierten Tests. Eine vollständige Ausführungsmatrix aller Logistikmasken ist noch offen.
