# M0 – ZAP Full Scan

In Lauf 50370915361 scheiterte der Containerdownload. Die vorbereitete
leere Datei führte danach zu einem leeren Zähler. Der Workflow prüft
nun den Scannerstatus und genau einen strukturell gültigen Bericht.
Mittlere und hohe Befunde bleiben blockierend. Keine Änderung am Baseline-Scan.
34 Kombinationen aus synthetischem Bericht und Scannerstatus lokal bestanden.
Nächster Schritt ist der Abgleich mit dem echten GitHub-Scan.
Der unabhängige Backend-Job 155396036214 bestätigt alle fünf Tests aus
test_lieferschein_pickliste_docflow.py für PR 432.

## Nachlauf zu PR 434

Lauf 50384206342 scheiterte beim Upload von zap_scan. Die neue Sperre
griff. Full Scan auf den Commit von v0.13.0 mit @actions/artifact 2.3.2
festgelegt und den Namen je Lauf und Versuch getrennt. Der unabhängige
Berichtsupload bleibt bestehen. 34 lokale Fälle und Konfigurationsprüfung
bestanden. Nächster Nachweis ist der erfolgreiche Upload im CI-Lauf.
