# Release-Bericht – Einzelprüfungen

Der Bericht wertet die Einzelstatus zusätzlich zum Profilstatus aus. Ein expliziter Fehler hat Vorrang. Offene externe Prüfungen bleiben als Warnung sichtbar. Die Anzahl bezieht sich auf Prüfungen mit dem Status external_gate. Fehlende oder unvollständige Prüflisten können keinen grünen Profilnachweis liefern. Beim älteren Format führt auch ein ausdrücklich negatives Ergebnis zum Fehler.

Die Gegenprobe mit einem grünen Profil und einer fehlgeschlagenen Einzelprüfung ergab vor der Korrektur fälschlich grün. Mit der Änderung meldet sie einen Fehler. Die Simulation vom 29.12.2026 ergab sechs Profile unter Auflagen, null Einzelfehler und elf offene externe Nachweise. Eine Betriebsfreigabe liegt damit weiterhin nicht vor.

Die Regressionen laufen mit `python -m unittest discover -s scripts -p test_release_evidence_external.py`.
