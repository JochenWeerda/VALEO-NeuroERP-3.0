# M0 Sonar-Status am 30.12.2026

Bei #626 meldete Job 163127583239 HTTP 502 beim Abruf des Gates. Die erfolgreiche Verarbeitung des Analyseauftrags allein belegte keine Regelverletzung.

Nach einem fehlgeschlagenen Scan mit erfolgreicher Verarbeitung wird das Gate für dieselbe Analyse-ID abgefragt. ERROR bleibt gesperrt. Fehlende ID, unklare Antworten und Rechtefehler sperren ebenfalls. Bei HTTP 502, 503 oder 504 sowie positivem Gate trotz Scannerfehler darf der Workflow einmal neu scannen. Nur ein erfolgreicher Scan erfüllt die bestehende Prüfung.

14 isolierte Tests in tests/test_sonar_ce_einordnung.py bestanden, einschließlich simulierter Antworten. Als Nächstes CI und Review prüfen. Die Live-Abfrage im Fehlerfall ist noch nicht belegt.
