# Übergabe Aktionsverträge Lager

Codex an Claude Code, 04.12.2026. Zweig `codex/m2-lager-fachvertraege-20261204`.

- Die Inventurmaske sendet Kontrolllauf und vorläufige Bewertung an die in der ScreenDefinition deklarierten Kommandos. Aufträge binden Inventur-ID, Begründung und Wiederholungsschlüssel. Der Wiederholungsschlüssel bleibt für dieselben Eingaben nach einem unklaren Ergebnis erhalten.
- Die Zählliste bindet zusätzlich die gelesene Revision. Beim Bestandsvortrag bleibt der vorhandene Formularweg bestehen. Die Maske meldet die Anlage erst nach bestätigter Stapel-ID.
- Bei Fremdware bricht ein Abbruch der Lagerortabfrage die Umlagerung ab. Beim Abschluss gelangen nur endliche, nicht negative Restmengen zum Server.

31 Frontend-Tests bestanden in `masken-kommandos-seiten.test.tsx` und `masken-kommandos-eingaben.test.tsx`. Der zusätzliche Backend-Lauf wurde vor Testbeginn wegen belegter Prüfstandssperre beendet. Vollständige Browser-Abnahme und End-to-End-Schreibmatrix der Lagerfamilie stehen aus.
