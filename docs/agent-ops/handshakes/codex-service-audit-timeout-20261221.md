# M0 Service-Audit – PyPI-Zeitlimit

PR #456 nach erfolgreicher Wiederholung in main fe1a11dd. Im ersten Versuch von Job 156471617166
brach die PyPI-Abfrage nach 15 Sekunden ab. Der Scan lieferte keinen Bericht.
pip-audit 2.10.1 erhält 45 Sekunden Socket-Zeitlimit. Das Prozesslimit bleibt bei 1800 Sekunden.
Strict-Modus, transitive Auflösung und Freigabeprüfung bleiben erhalten.
10 Audit- und 9 Gate-Tests bestanden. Bei Scanner-Exit 1 ohne Bericht bleibt der Gate-Exit 2.
Matrix mit 20 Manifesten geprüft. Nächster Schritt ist der vollständige Service-Scan in der PR-CI.
Angemeldete CRM-Abnahme bleibt offen, Port 3001 war nicht erreichbar.
