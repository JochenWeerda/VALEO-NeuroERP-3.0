# M2 – Pickbestätigung am 18.12.2026

Vor der ersten Bestandsbewegung werden alle Positionen gegen Mandant,
Pickliste und Lagerplatz geprüft. Leere Listen, doppelte Positionen,
fremde Zeilen und fehlende Plätze führen über den bestehenden Fehlerpfad
zu HTTP 422. Die Zeilensperre serialisiert Bestätigungen derselben Liste.

38 isolierte Tests und datenbankfreie Architekturprüfungen grün.
RLS-Matrix neu erzeugt. Kein lokaler PostgreSQL-Prüfstand konfiguriert.
Nächster Schritt ist der CI-Nachweis für die neue DocFlow-Regression
und den bestehenden Teilmengen- und Abschlussfall.
