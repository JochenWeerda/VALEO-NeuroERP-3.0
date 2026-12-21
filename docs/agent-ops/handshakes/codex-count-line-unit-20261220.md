# M4 Inventurpositionen

Basis c598df1f nach #451. Backend-Job 156155680561 bestätigt vier Buchungs- und sieben Zählblattfälle.
GET, POST und PATCH liefern unit aus dem Artikelstamm des Mandanten oder null.
Die Inventurliste filtert Lesen, Abschließen und Löschen explizit nach Mandant.
81 lokale Tests und DB-freier Preflight grün. Zwei zusätzliche PostgreSQL-Fälle für CI.
Nächster Schritt ist der Abgleich der fünf Buchungs- und acht Zählblattfälle in CI.
Die native Inventurliste zeigt nur Köpfe. Positionsansicht mit Einheit noch ergänzen.
CRM-Probe auf Port 3001 weiterhin unerreichbar.
