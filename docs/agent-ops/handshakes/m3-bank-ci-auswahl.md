# M3 Bankabgleich – Auswahl im PostgreSQL-Job

Der [Prüfstandslauf zu #606](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52479000188) meldete 980 bestandene Tests. Der Filter des Jobs schloss die 32 Fälle aus tests/test_bank_reconciliation_proof.py auf diesem Stand aus.

Mit `python -m pytest --collect-only -o addopts= -q -m needs_live_db tests/test_bank_reconciliation_proof.py` wurden am 29.12.2026 vor der Änderung null und nach der Änderung alle 32 Fälle ausgewählt. Dazu gehören die vier Konten- und Mandantenprüfungen für reconcile, summary, differences und balance-comparison.

Die Auswahl folgt der bestehenden require_db-Fixture. Lokal ist kein Prüfstand konfiguriert. Erst der bestehende PostgreSQL-Job kann das Verhalten bestätigen. Bei Fehlern die betroffenen Fälle prüfen und den Filter beibehalten.

## Abgleich vom 29.12.2026 nach Integration von #606

Der [PostgreSQL-Job](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52487412157/job/162376788777) auf abff6c44 meldete 1012 bestandene und drei übersprungene Tests. Der Zuwachs um 32 entspricht der lokalen Auswahl. Der Summenbericht weist die einzelnen Testnamen nicht aus.

Vier zusätzliche Fälle prüfen auf Basis df2ee33c, ob die vier Bankansichten auch bei übereinstimmenden Leerwerten in Konto und Auszug einen IBAN-Konflikt melden. Lokal sind jetzt 36 Fälle ausgewählt. Die 18 isolierten Banktests bestehen. Die Ausführung der vier neuen Fälle erfordert den bestehenden PostgreSQL-Job.
