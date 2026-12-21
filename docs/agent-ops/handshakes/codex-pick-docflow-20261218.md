# M4 – Teilbuchung am Lieferschein

Nach 1000 von 3000 kg vergleicht der PostgreSQL-Test die gepickte Menge,
Positions-, Listen- und Belegstatus sowie den Lagerbestand nach Ablehnung
von 3001 kg und Wiederholung der 1000 kg mit dem vorherigen Stand.
Anschließend bleiben 2000 kg Bestand und genau ein Abschluss erwartet.
43 isolierte Tests grün. Fünf Integrationstests lokal gesammelt.
Nächster Schritt ist der PostgreSQL-Ausführungsnachweis in der CI.
