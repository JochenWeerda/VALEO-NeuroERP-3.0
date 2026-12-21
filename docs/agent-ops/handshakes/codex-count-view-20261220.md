# Inventurpositionen im Lesedialog

PR #452 auf 36fa5490 wurde durch Gitleaks vor dem Backend-Job gestoppt.
Der lokale Scan mit Projektregeln reproduzierte den Befund in der synthetischen
Testschleife. Mit article_id als Variablenname entfällt er ohne Regelausnahme.
Die Listenmaske zeigt Lager-ID und Abweichungen sowie pro Inventur eine GET-Ansicht
mit Artikel-ID, Charge, Soll, gezählter Menge, Differenz und Lagereinheit.
49 Python- und 13 Dialogtests grün. Ein zusätzlicher Renderlauf mit der generierten
Definition zeigte kg und t. Prüfung mit synthetischen Daten, keine Live-Abnahme.
Nächster Schritt ist der CI-Nachweis für die PostgreSQL-Fälle und der Abgleich
der angemeldeten Inventur- und CRM-Ansichten. Port 3001 war nicht erreichbar.
