# M4-COUNT-PATCH-20261220

PR #452, Job 156270245065. PATCH konvertiert beide Mengeneingaben vor der Differenzbildung in Decimal.
Drei Regressionstests vorher rot, danach mit Domänenabnahme 13 grün. Lagerblatt und Index neu erzeugt.
DB-freie Architekturchecks grün. 37 CRM-Kartentests grün mit temporär erlaubtem lokalem MapLibre-Paketpfad.
Nächster Schritt ist der PostgreSQL-Nachweis für die Teiländerung in #452 und die angemeldete CRM-Probe (Port 3001 hier nicht erreichbar).
