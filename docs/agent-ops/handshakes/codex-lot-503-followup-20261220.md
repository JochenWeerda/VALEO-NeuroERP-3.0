# M4 Inventur und Storno

PR #448 auf ab7551ff hatte Sonar-Wartbarkeit B statt A. Die drei Chargenrouten
nutzen jetzt eine gemeinsame Fehlermeldung. Inventur und Storno geben keine
technischen Ausnahmetexte mehr als 503-Detail aus. Ein fehlgeschlagener
Differenzbeleg führt zum Rollback und HTTP 503. Fachliche Ablehnungen bleiben 422.

Drei neue Fälle zunächst rot. Danach 50 HTTP- und Lagertests und drei Journalprüfungen
grün, DB-freier Preflight einschließlich OpenAPI bestanden. Session simuliert.
Nächster Schritt ist der erneute Sonar-Nachweis auf dem neuen Commit vor Merge.
Die angemeldete CRM-Probe ist auf Port 3001 weiterhin unerreichbar.
