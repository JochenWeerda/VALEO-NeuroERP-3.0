# M4 Inventur – Bestätigung der Zählliste

Basis f84a4bb5 nach #454. Der Dialog prüft Aktion, Ausführung und genau eine Stapel-ID.
Die Rückmeldung unterscheidet neue und vorhandene Listen anhand der aktuellen Servertexte.
Unbekannte Texte erhalten eine neutrale Bestätigung. Bei unklarer Antwort bleibt der Wiederholungsschlüssel erhalten.
60 Vitest-Fälle mit simulierten Antworten, ESLint und DB-freier Preflight grün.
MapLibre lokal über temporären Vite-Pfad, Generatoren mit Pydantic 2.11.7. DB-Gates über CI.
Nächster Schritt ist der Abgleich auf dem angemeldeten Prüfstand mit wiederholtem Auftrag und derselben ID.
Auch CRM-Browserabnahme offen, da Chromium und Port 3001 hier fehlen.
