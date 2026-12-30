# Bankabgleich – gespeicherte Eingaben

Vor der Änderung akzeptierte der Vergleich zwei aus Leerraum bestehende Kontokennungen. Ein nicht lesbarer Betrag und ein zu großer Exponent führten zu einer unbehandelten Dezimalausnahme. Fünf der zehn neuen Gegenproben schlugen fehl.

Der Vergleich weist leere Kennungen und ungültige Dezimalwerte nun mit HTTP 409 zurück. Bei übereinstimmenden formatierten Kennungen und fehlender Hauptbuchverbindung bleibt die Differenz unbekannt. Die Prüfung ersetzt keine IBAN-Prüfsummenvalidierung.

Am 29.12.2026 bestanden 18 isolierte Tests in tests/test_bank_comparison_inputs.py und tests/test_bank_reconciliation_api.py. Die Ergebniszeilen wurden simuliert. Die Konten- und Mandantenbindung bleibt im vorhandenen PostgreSQL-Prüfstand über tests/test_bank_reconciliation_proof.py zu bestätigen.
