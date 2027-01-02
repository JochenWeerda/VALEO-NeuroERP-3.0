# M0 Portalverzeichnis im Runtime-Sweep

PR #668. Die Zielauswahl bleibt bei migration_database_url. Nur der bestehende lokale Sweep-Dienst erhält die Systemrolle mit gezielten SELECT-Rechten. Der Backend-Schritt setzt die Verbindung lokal. Der isolierte Vertragstest prüft Bash-Syntax und Reihenfolge.

Offen bleibt der reale Sweep auf dem PR-Zweig. Im Artefakt GET /api/v1/portal/handelspartner auf HTTP 200 prüfen und weitere 503 einzeln verfolgen. Die Allowlist bleibt unverändert.

## 02.01.2027 · M0-PORTAL-STATUS

[main-Sweep 53278606759](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/53278606759)
meldet sieben unerwartete 503. Neben dem Portalverzeichnis betreffen sie Proplanta
(Liste und Statistik), Kassenmeldung, Zertifikat, Kassentag und Nährstoffdaten für Kulturen.

Der Workflow verlangt jetzt HTTP 200 für das Portalverzeichnis. Der Bericht weist
portal_directory_status aus. Auch eine fehlende Route sperrt die Abnahme.
Isolierte Tests mit 200, 204, 404, 503 und fehlender Route bestanden.
Nächster Schritt ist der echte Nachweis auf dem Zweig. Die sechs weiteren Fehler
bleiben separat zu klären. Keine Änderung der Allowlist.
