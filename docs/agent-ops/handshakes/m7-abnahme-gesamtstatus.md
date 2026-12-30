# M7 – Widersprüchliche Gesamtangaben

Ein positives passed konnte ein rotes overall_status verdecken. Bei vorhandenen Profilen wurden beide Gesamtangaben ignoriert. Der Bericht berücksichtigt jetzt alle vorliegenden Ergebnisse. Ein ausdrücklicher Fehler hat Vorrang, ein ungeklärter Gesamtstatus verhindert Grün. Bestehende Berichte ohne Gesamtangaben werden weiterhin anhand der Profile und Einzelprüfungen bewertet.

Am 29.12.2026 schlugen vor der Korrektur sechs Gegenproben fehl. Danach bestanden alle sieben Tests mit python -m unittest discover -s scripts -p test_release_evidence_external.py. Die neue Simulation auf Basis fff0abbd ergab sechs Profile unter Auflagen, null Einzelfehler und elf offene externe Nachweise. Nächster Schritt ist der Abgleich der offenen Nachweise mit den zuständigen Prüfern. Keine Betriebsfreigabe.
