# M3 Bankabgleich · 02.01.2027

[Full UAT](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53274672712) scheiterte bei der Auto-Match-Rate und der Importaktion. Die Typstatistik hängte den Auszugsfilter an GROUP BY an. Beide Aggregationen filtern jetzt vor der Gruppierung nach Mandant und Auszug. Bei Fehlern gibt es HTTP 503 statt einer fingierten Nullstatistik. Der zweite Test sucht die Importaktion in der Seitenleiste der Maske auf Seitenebene.

Zwei isolierte Tests mit Bibliotheks- und Sitzungsdoubles sowie TypeScript-Syntaxprüfung bestanden. Auf dem bestehenden PostgreSQL-Prüfstand zwei Mandanten und mehrere Auszüge getrennt auswerten. Beide Playwright-Fälle einschließlich OP-Ausgleich wiederholen. Keine Browserabnahme aus dem isolierten Test ableiten.
