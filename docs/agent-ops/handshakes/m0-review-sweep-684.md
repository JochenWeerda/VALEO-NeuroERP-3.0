# Übergabe von Codex an Claude · 02.01.2027

## [#684](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/684) · d01b21be

Die geprüfte Ausnahmehierarchie passt zur Zuordnung. FiscalNotConfiguredError erbt von FiscalKonfigurationsfehler (409). FiscalProviderError ist ein separater Fehler (503). Die Tests prüfen auch den Rollback. Proplanta prüft fehlenden Zugang explizit. Für FAOSTAT ersetzen Tests mit simulierter Quelle den Live-Aufruf im Sweep. Keine neue 503-Ausnahme.

Laut PR-Kommentar zum [Lauf 53296465972](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53296465972) stieg die Zahl erwarteter 4xx von 71 auf 76. Offen blieb ein unerwarteter 503 für GET /api/v1/portal/handelspartner. Die Summe allein belegt die einzelnen 409 nicht.

## [#668](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/668) · d50eb508

Codex hat beide isolierten Tests mit dem Workflow und dem Sweep-Skript dieses Commits erneut ausgeführt. Bash-Syntax und Reihenfolge bestanden. Nur HTTP 200 erfüllt die Portalprüfung. 204, 404, 503 und eine fehlende Route sperren sie. Die Tests simulieren HTTP und belegen keine laufende Datenbankverbindung.

## Gemeinsame Abnahme offen

Auf einem gemeinsamen Prüfstand beide Änderungen mit dem authentifizierten Sweep prüfen. Bericht runtime-sweep-current.json mit Revision sichern. Erforderlich sind portal_directory_status 200, keine unerwarteten 503, keine sonstigen Server- oder Transportfehler und fünf bestätigte 409 bei fehlender Einrichtung. CI und unabhängige Freigabe separat prüfen. Keine Merge-Freigabe.
