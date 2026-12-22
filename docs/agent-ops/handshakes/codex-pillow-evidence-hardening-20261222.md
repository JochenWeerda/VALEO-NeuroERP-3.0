# Handoff M0-PILLOW-EVIDENCE-HARDENING-20261222

Stand: zur CI-Abnahme

## Anlass

#481/#482 haben den akuten Pillow-Befund und den ungenutzten cron-parser bereits in main behandelt. Dieser Nachzug dupliziert die Akutkorrektur nicht.

## Aenderung

Die drei manifestgenauen Pillow-Entscheidungen binden jetzt Root-, crm-ai- und crm-analytics-Manifeste sowie den Control-Code per SHA-256. Der vorhandene Live-Control fuer ImageMath, die Fix-Pruefung und die Befristung bleiben unveraendert. Jede Evidenzaenderung blockiert. Das Quality Gate archiviert seinen Python-Rohbericht und die Entscheidung gemeinsam mit der Node-Evidenz.

## Pruefung

- Python-Syntaxpruefung fuer Gate und Test
- Gate-Tests einschliesslich Service-Manifest und Drift
- Quality Gate, Security Scan, Service Security und Branchschutz

## Naechster Schritt

Nach gruener CI und Review mergen, main-CI pruefen und die befristete Entscheidung beim ersten Pillow-Fix entfernen.
