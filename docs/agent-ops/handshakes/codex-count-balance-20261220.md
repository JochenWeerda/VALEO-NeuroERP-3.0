# M4 Inventur und Storno

Basis fabb598e nach #449. Job 156058560541 bestätigt vier PostgreSQL-Tests.
Der Differenzdienst nutzt InventoryService mit dem Buchungsschlüssel des regulären
Inventurabschlusses. Alte Belegreferenzen werden weiter erkannt. Der bisherige
Direktschreiber entfällt, die zulässige Anzahl direkter Journalschreiber sinkt.
Neue Bewegungen verwenden adjustment mit Vorzeichen. Der bisherige kg-Standard
bleibt im Differenzdienst erhalten. Die reguläre Route setzt t, der Einheitenabgleich ist offen.

56 lokale Tests grün. Tabellenkatalog neu erzeugt und DB-freier Preflight grün.
Sechs PostgreSQL-Tests gesammelt. Nächster Schritt ist der CI-Nachweis für Storno,
Artikelbestand und Wiederholung über beide Wege. CRM-Port 3001 bleibt unerreichbar.
