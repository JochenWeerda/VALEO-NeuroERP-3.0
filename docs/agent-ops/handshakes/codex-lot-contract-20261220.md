# M4 Inventur und API-Vertrag

SonarCloud meldete für #448 auf dde7acf9 fünf S8415-Befunde. Die fünf
503-Antworten sind jetzt im Router und im generierten OpenAPI-Snapshot enthalten.
Inventurkopf und Zählzeilen sind bei der Differenzbuchung nach Mandant gefiltert.
Beide neuen Regressionen waren zunächst rot. 55 lokale Tests und der DB-freie
Preflight sind grün. Der Test der Mandantenfilter prüft SQL und Parameter mit einer
simulierten Session. Nächster Schritt ist der Abgleich der CI einschließlich Sonar
und ein PostgreSQL-Test zur Mandantentrennung. CRM auf Port 3001 bleibt unerreichbar.
