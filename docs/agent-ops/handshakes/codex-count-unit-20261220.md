# M4 Inventur in Artikel-Lagereinheiten

Basis cb05d8db nach #450. Backend-Job 156089848273 bestätigt alle sechs PostgreSQL-Fälle.
Zählzeilen enthalten keine eigene Einheit. Bewertung, Inventurabschluss und separater
Differenzbeleg verwenden daher die Einheit des Artikels im jeweiligen Mandanten.
Es erfolgt keine Umrechnung und keine Änderung früherer Belege. Ohne Lagereinheit
wird eine neue Differenzbuchung abgewiesen. Bereits gebuchte Zeilen bleiben wiederholbar.

62 lokale Tests einschließlich kg, t, Stk und fehlender Einheit grün. DB-freier
Preflight bestanden. Sechs PostgreSQL-Fälle gesammelt, Prüfung der Journaleinheit
über CI. Als Nächstes die Einheit im Zählblatt und bei der Eingabe abgleichen.
Die angemeldete CRM-Probe ist auf Port 3001 weiterhin unerreichbar.
