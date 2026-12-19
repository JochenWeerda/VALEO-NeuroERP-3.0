# M4 Chargen-API

Basis d2cc5cbd nach #446. Sechs HTTP-Fälle mit FastAPI 0.136.3 und HTTPX 0.28.1
belegen 422 vor SQL und Commit für Eingang und Entnahme. Session und Berechtigung
sind im Test isoliert. 37 lokale Tests bestanden, 13 PostgreSQL-Fälle gesammelt.
Der neue Datenbanktest prüft 0,0001 abgelehnt und genau einen Zugang über 0,001.
Nächster Schritt ist der Nachweis aller 13 Fälle im Backend-Job und die Prüfung der main-CI.
Die angemeldete CRM-Probe ist auf Port 3001 weiterhin unerreichbar.
