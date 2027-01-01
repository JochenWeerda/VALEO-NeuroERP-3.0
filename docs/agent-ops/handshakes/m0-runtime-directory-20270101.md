# M0 Portalverzeichnis im Runtime-Sweep

PR #668. Die Zielauswahl bleibt bei migration_database_url. Nur der bestehende lokale Sweep-Dienst erhält die Systemrolle mit gezielten SELECT-Rechten. Der Backend-Schritt setzt die Verbindung lokal. Der isolierte Vertragstest prüft Bash-Syntax und Reihenfolge.

Offen bleibt der reale Sweep auf dem PR-Zweig. Im Artefakt GET /api/v1/portal/handelspartner auf HTTP 200 prüfen und weitere 503 einzeln verfolgen. Die Allowlist bleibt unverändert.
