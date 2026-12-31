# M0 · Abruf der Backend-Nachweise

Am 31.12.2026 scheiterte auf Basis c52061b der [Nachweisabruf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52928228271/job/163864413945) um 09:35 Uhr Berlin mit URLError. Die genaue Ursache ist im Log nicht aufgeschlüsselt. Der Backend-Job im [Quality Gate](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52928228193) war erst um 09:51 Uhr erfolgreich.

Der Abruf wiederholt reine Lesezugriffe nach einer und zwei Sekunden bei Verbindungsabbrüchen, Zeitüberschreitung, temporärer DNS-Störung, unvollständiger Übertragung und HTTP 408, 500, 502, 503 oder 504. Beim Artefakt beginnt der Abruf wieder bei der GitHub-API. Anmeldefehler, Zertifikatsfehler, unklassifizierte URL-Fehler, ungültige Archive und fehlende Nachweise bleiben blockierend. Die Wiederholungsmeldung enthält nur Fehlerklasse und Versuch.

46 Tests der zwei Vertragsdateien bestanden im Modus des Quality-Gate-Jobs mit `python -m pytest tests/test_consume_backend_evidence.py tests/test_fsx003_quality_gate_wiring.py --noconftest -p no:cacheprovider -q -o addopts=""`. Ein allgemeiner Teststart mit Anwendungsfixtures scheiterte lokal am fehlenden Paket slowapi.

Als Nächstes den PR-Lauf auf identische Quellrevision, erfolgreichen Backend-Job und bestätigte Archivprüfung kontrollieren. Die frühere Störung ist damit noch nicht live reproduziert. Der Runtime Sweep mit sieben unerwarteten 503 und die elf fehlgeschlagenen UAT-Fälle sind getrennte Befunde.

## M0-EVIDENCE-CARRY

[Teilwiederholung auf main](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52979834860) kopierte den erfolgreichen Job nach dessen Ende mit neuer ID und Versuchsnummer. Das Archiv gehört zu Versuch 1. Bei abweichendem Versuch werden Ursprung, Ausführungszeit, Runner, SHA und Schritte gegen die Jobhistorie geprüft. Ein neu ausgeführter Job darf das alte Archiv nicht verwenden.
52 Skripttests bestanden. Nächster Schritt ist der CI-Nachweis am neuen PR-Stand einschließlich einer Teilwiederholung. Keine Änderung der Freigabekriterien.
