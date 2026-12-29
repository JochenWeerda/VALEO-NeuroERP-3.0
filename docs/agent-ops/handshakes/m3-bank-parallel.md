# M3 – Gleichzeitiger Bankabgleich

Nach #615 starten zwei PostgreSQL-Sitzungen mit derselben Bankzeile über 40 Euro. Beim gleichen Ziel sollen beide Aufrufe denselben OP bestätigen. Bei zwei verschiedenen Zielen darf genau einer erfolgreich sein. Der andere muss HTTP 409 erhalten und sein OP muss unverändert offen bleiben. In beiden Fällen sind genau eine Buchungsanforderung und ein Audit-Eintrag zulässig.

Die vorhandene Testumgebung simuliert den Journalaufruf. Den realen Buchungsweg prüft test_bankabgleich_bucht.py separat. 21 isolierte Tests bestanden. Beide Parallelfälle werden mit needs_live_db ausgewählt. Nächster Schritt ist der Nachweis beider Ausführungen in der PostgreSQL-CI ohne Skip.
