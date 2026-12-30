# M3 – Direkte Kreditorenzahlungen

Die bisherige Kürzung auf 20 Zeichen erzeugte bei wiederholter Rechnungsreferenz und bei unterschiedlichen Rechnungen mit langem gemeinsamem Präfix dieselbe Journalnummer. Der isolierte Test reproduzierte den Fehler auf 6252721b. Jede direkte Zahlung erhält nun eine eigene ZA-Nummer mit 64 zufälligen Bits. Rechnungsreferenz und eindeutiger Datenbankindex bleiben erhalten. Die Nummer dient nicht zur Erkennung doppelter Bankzeilen.

Sechs isolierte Tests bestanden. Nächster Schritt ist der Abgleich zweier Bankzeilen im bestehenden PostgreSQL-Prüfstand einschließlich Wiederholschutz. Der Zahlungslauf bleibt unverändert.

Nach Integration von #611 prüft test_direkte_kreditorenzahlungen_getrennt_im_journal zwei Buchungen über 350,19 und 649,81 Euro gegen dieselbe Rechnungsreferenz. Erwartet werden zwei gebuchte Journale mit getrennten Nummern und jeweils Verbindlichkeit an Bank. Die CI muss den Datenbankfall noch bestätigen. Der Test deckt die Buchungsfunktion ab. Die Wiederholung derselben Bankzeile bleibt separat zu prüfen.
