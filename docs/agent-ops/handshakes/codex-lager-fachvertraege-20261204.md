# Übergabe Aktionsverträge Lager

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-lager-fachvertraege-20261204`.

- Die Inventurmaske sendet Kontrolllauf und vorläufige Bewertung an die in der ScreenDefinition deklarierten Kommandos. Aufträge binden Inventur-ID, Begründung und Wiederholungsschlüssel. Der Wiederholungsschlüssel bleibt für dieselben Eingaben nach einem unklaren Ergebnis erhalten.
- Die Zählliste bindet zusätzlich die gelesene Revision. Beim Bestandsvortrag bleibt der vorhandene Formularweg bestehen. Die Maske meldet die Anlage erst nach bestätigter Stapel-ID.
- Bei Fremdware bricht ein Abbruch der Lagerortabfrage die Umlagerung ab. Beim Abschluss gelangen nur endliche, nicht negative Restmengen zum Server.

31 Frontend-Tests bestanden in `masken-kommandos-seiten.test.tsx` und `masken-kommandos-eingaben.test.tsx`. Der zusätzliche Backend-Lauf wurde vor Testbeginn wegen belegter Prüfstandssperre beendet. Vollständige Browser-Abnahme und End-to-End-Schreibmatrix der Lagerfamilie stehen aus.

## Nachlieferung zum Transferbefund aus dem Referenz-Audit

`POST /api/v1/warehouses/transfers/{transfer_id}/post` sperrt den Transferkopf. Parallele Aufrufe desselben Transfers erzeugen gemeinsam genau ein Bewegungspaar pro Position. Bereits gebuchte Transfers liefern eine Wiederholungsbestätigung, ihre Köpfe und Zeilen sind vor weiteren Änderungen geschützt. Die Buchung prüft die Lagerzugehörigkeit, den aktiven Artikel und den Eigenbestand im Quelllager je Charge. Abgang und Zugang tragen die Lagereinheit des Artikels, die berechneten Salden, den Transferbezug und den Urheber aus dem Token. Die Bestandsmenge des Artikels über alle Lager bleibt gleich.

Der PostgreSQL-Prüfvertrag deckt parallele Buchung, Wiederholung, Unveränderlichkeit und Chargenunterdeckung ab. Der Paralleltest verwendet einen eigenen synthetischen Mandanten und räumt dessen Datensätze gezielt auf. Es wurden keine Prüfstandsmigrationen ausgeführt.

Die Studio-Route `/lager/umlagerung` führt eine eigene Liste mit Anlage, Positionsansicht und bestätigter Buchung. Die Anlage speichert Kopf und Positionen gemeinsam. Quell- und Ziellager werden aus dem Mandantenstamm gewählt. Die Artikelsuche zeigt Nummer, Name und Lagereinheit. Die Maske übermittelt die ID des ausgewählten Artikels. Die PostgreSQL-Verträge prüfen die Weitergabe in die Buchung und den Ausschluss eines fremden Mandanten.

Die Browserabnahme, eine gemeinsame Sperrkonvention mit anderen Bestandsbuchungen und die Berücksichtigung von Lagerreservierungen bleiben offen. Der Transfer prüft gebuchten Eigenbestand.

Die Artikelprüfung gilt für alle Schreibwege der Umlagerung. Bei Kopfanlage mit Positionen, separater Anlage und Änderung von Positionen sowie bei der Buchung muss der Artikel aktiv sein, eine Lagereinheit haben und zum aktuellen Mandanten gehören. Der Abweisungsfall für deaktivierte Artikel greift auch, wenn der Artikel erst nach der Entwurfsanlage deaktiviert wird.
