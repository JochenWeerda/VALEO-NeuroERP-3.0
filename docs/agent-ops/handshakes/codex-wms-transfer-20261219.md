# M4 – Lagerplatztransfer am 19.12.2026

Abgang und Zugang verwenden dieselbe Transaktion. Erst nach beiden
Bewegungen erfolgt ein Commit. Fehler bei Abgang, Zugang oder Commit
lösen einen Rollback-Versuch aus und werden weitergegeben.
Identische Platz-IDs sowie nicht positive oder nicht endliche Mengen
werden vor der Buchung abgewiesen.
Neun Transferfälle vor der Änderung rot, danach 51 isolierte WMS-Tests
grün. Datenbankfreie Architekturprüfungen bestanden. Nächster Schritt
ist der PostgreSQL-Nachweis bei fehlendem Zielplatz mit Kontrolle
von Quellbestand und Bewegungsjournal. Keine lokale DB angelegt.
