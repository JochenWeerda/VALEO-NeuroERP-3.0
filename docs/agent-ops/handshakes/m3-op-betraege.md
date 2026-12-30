# M3 – Beträge beim Zahlungseingang

Der Zahlungsdienst akzeptiert endliche Beträge in ganzen Cent. Negative Skontobeträge werden abgewiesen. Für positive Skontobeträge bleibt die vorhandene Klärung vor der Buchung bestehen. Keine Kontenfreigabe und keine Änderung der bisherigen Ausgleichstoleranz.

Die isolierten Tests in tests/test_payment_amount_guard.py prüfen, dass abgelehnte Beträge weder eine Bankkontenauswahl noch eine Journalbuchung oder OP-Änderung auslösen. Die positive Gegenprobe mit 19,99 Euro auf einen offenen Posten von 100 Euro ergibt 80,01 Euro Rest. Datenzugriff und Buchung sind simuliert. Die Prüfung mit PostgreSQL bleibt dem vorhandenen CI-Prüfstand vorbehalten.
