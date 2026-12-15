---
title: Lokales Setup / Local setup
type: how-to
audience: [entwickler, qa]
owner: Cursor
status: aktiv
last_reviewed: 2026-12-08
version: 3.0.0
---

# Lokales Setup / Local setup

[Deutsch](#deutsch) · [English](#english)

## Deutsch

### Voraussetzungen

- Python 3.11 (mindestens 3.11.5), Node.js mit Corepack und pnpm 9.12.0.
- Eine eingerichtete PostgreSQL-Entwicklungsdatenbank.
- Für optionale Containerdienste: Docker Compose. Bestehende Ressourcen wiederverwenden.

Konfigurieren Sie eine lokale `.env` anhand von [.env.example](../../.env.example) und die Frontend-Umgebung anhand der [Vorlage](../../packages/frontend-web/.env.example). Datenbank, Authentifizierung und Mandantenzuordnung müssen zur Umgebung passen. Zugangsdaten niemals committen. OIDC ist für den Produktivbetrieb verbindlich; lokale Entwicklungsoptionen sind ausschließlich für dafür konfigurierte Entwicklungsumgebungen bestimmt.

### Starten

Führen Sie die [gemeinsamen Befehle](#commands) im Repository-Stamm aus. Stimmen Sie Datenbankmigrationen vorher mit anderen Agenten ab. Die Entwicklungsdatenbank ist nicht der gemeinsame Prüfstand.

Frontend: http://localhost:3000 · API-Dokumentation: http://localhost:8000/docs.

### Prüfstand

Alle lokalen Branches, Arbeitsbäume und Agenten nutzen denselben Prüfstand `valeo_probe`. Keine zusätzliche Datenbank, kein zusätzlicher Container und kein zusätzliches Volume pro Branch. Das Werkzeug `scripts/pruefstand.py` bietet Status, synchronisierten Revisionsabgleich und gesperrte Testausführung. Details: [Prüfstand-Runbook](../quality-assurance/pruefstand-datenbank.md) und [Ressourcenregel](../quality-assurance/test-database-resource-policy-20261001.md). Nicht unkoordiniert migrieren oder neu erstellen.

## English

### Requirements

- Python 3.11 (3.11.5 or later), Node.js with Corepack and pnpm 9.12.0.
- A configured PostgreSQL development database.
- Docker Compose for optional container services. Reuse existing resources.

Configure a local `.env` from [.env.example](../../.env.example) and the frontend from its [template](../../packages/frontend-web/.env.example). Database, authentication and tenant assignment must match the environment. Never commit credentials. OIDC is mandatory in production; development authentication options are restricted to properly configured local environments.

### Start

Run the [shared commands](#commands) from the repository root. Coordinate database migrations with other agents first. The development database is not the shared test database.

Frontend: http://localhost:3000 · API reference: http://localhost:8000/docs.

### Shared test environment

All local branches, worktrees and agents share one test database, `valeo_probe`. Do not create a database, container or volume per branch. The `scripts/pruefstand.py` tool provides status, revision synchronization and locked test execution. See the [test environment runbook](../quality-assurance/pruefstand-datenbank.md) and [resource policy](../quality-assurance/test-database-resource-policy-20261001.md). Do not migrate or rebuild without coordination.

## Commands

Backend (repository root; configured development DB):

```sh
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Frontend (second terminal, repository root):

```sh
corepack enable
pnpm install --frozen-lockfile
pnpm --filter @valero-neuroerp/frontend-web dev --host 127.0.0.1 --port 3000
```

Alternative / Alternative: [Development Compose](../../docker-compose.dev.yml). For deployment, see [Deployment](../admin/deployment.md) and [Database migrations](../admin/datenbank-migrationen.md). Use existing services rather than launching a duplicate stack.

| Task / Aufgabe | Command / Befehl |
| --- | --- |
| Unit tests / Unit-Tests | `python -m pytest -m unit` |
| Shared DB status / Prüfstandstatus | `python scripts/pruefstand.py status` |
| Frontend build / Frontend-Build | `pnpm --filter @valero-neuroerp/frontend-web build` |
| Documentation / Dokumentation | `python -m pip install -r requirements-docs.txt` and `python -m mkdocs serve` |
| OpenAPI | `python scripts/generate_openapi.py` |

[AGENTS.md](../../AGENTS.md) · [CLAUDE.md](../../CLAUDE.md) · [Test strategy / Teststrategie](test-strategie.md)
