# M4 Chargeneingang

Basis 5193012a nach #445. Angemeldete CRM-Probe auf Port 3001 weiterhin unerreichbar.
Eingang und Entnahme prüfen positive NUMERIC(14,3)-Mengen vor SQL.
31 lokale Tests bestanden, davon neun neue Fälle für fehlerhafte Zugänge und die Grenzwerte
0,001 und 99.999.999.999,999 im Bestand und Journal. DB-freier Preflight grün.
Nächster Schritt ist der PostgreSQL-Nachweis und ein HTTP-Test auf 422 ohne Buchung.
