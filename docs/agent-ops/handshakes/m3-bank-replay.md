# Bankabgleich nach #611 und #612

Auf Basis 40ad1313 prüfen zwei synthetische Szenarien den manuellen Abgleich über match_payment. Zwei getrennte Zeilen über je 100 Euro Ausgang oder je 250 Euro Eingang müssen den jeweiligen OP in zwei Schritten schließen. Wiederholungen derselben Zeile nach Teilzahlung und nach Abschluss dürfen weder Salden noch Journalanzahl oder OP verändern. Die äußere Transaktion der vorhandenen Fixture wird zurückgerollt.

21 isolierte Regressionstests bestanden. Beide neuen Fälle sind für needs_live_db ausgewählt. Nächster Schritt ist der Nachweis beider Ausführungen ohne Skip im vorhandenen PostgreSQL-Prüfstand. Gleichzeitige Zugriffe sind separat zu prüfen.
