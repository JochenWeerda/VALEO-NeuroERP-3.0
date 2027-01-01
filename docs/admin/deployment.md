---
title: Deployment
type: how-to
audience: [betrieb]
owner: Cursor
status: aktiv
last_reviewed: 2026-06-25
version: 3.0.0
---

# Deployment

VALEO NeuroERP wird containerisiert über Docker Compose betrieben.

## Stacks

| Stack | Zweck |
|---|---|
| `docker compose up -d` | Vollständiger Stack (Postgres, Redis, NATS, Keycloak, Services). |
| `docker compose -f docker-compose.dev.yml up` | Leichter Dev-Stack (Postgres + Backend). |
| `docker compose -f docker-compose.production.yml up -d` | Produktion mit getrennten Datenbankrollen (siehe unten). |

## Datenbankrollen in der Produktion

Der Superuser (`POSTGRES_PASSWORD`) richtet nur ein: Der einmalige Dienst `db-einrichtung` legt die
Rollen an (`scripts/provision_db_roles.py`), migriert als `valeo_migrator` (`scripts/init_db.py`) und
uebertraegt danach Eigentum und Rechte der neuen Schemata. Erst wenn er erfolgreich endet, starten
Backend und Inventar-Dienst - als `valeo_app`. Als Superuser griffe keine Zeilenschutz-Policy: Die
Mandantentrennung waere still aus, deshalb verweigern beide mit `APP_ENV=production` dann den Start.
`valeo_system` (BYPASSRLS) bekommt nur das Backend fuer die freigegebenen mandantenuebergreifenden Worker.

Pflichtvariablen (Compose bricht ohne sie ab; nur aus Umgebung bzw. Secret-Speicher):
`POSTGRES_PASSWORD`, `VALEO_DB_PASSWORD_MIGRATOR`, `VALEO_DB_PASSWORD_APP`, `VALEO_DB_PASSWORD_AGENT`,
`VALEO_DB_PASSWORD_AUDIT`, `VALEO_DB_PASSWORD_SYSTEM`. Wache: `tests/test_produktion_db_rollen.py`.

## Wichtige Umgebungsvariablen

Konfiguration über Umgebungsvariablen (siehe `.env.example`):

| Variable | Bedeutung |
|---|---|
| `DATABASE_URL` | PostgreSQL-Verbindung. |
| `REDIS_URL` | Redis-Verbindung (Cache/Rate-Limit). |
| `API_DEV_TOKEN` | OIDC-Bypass **nur** für Entwicklung. |
| `OIDC_CLIENT_ID`, `OIDC_ISSUER_URL`, `OIDC_JWKS_URL` | OIDC-Provider. |
| `DEFAULT_TENANT_ID` | Fallback-Mandant. |

!!! danger "Secrets"
    Niemals echte Secrets ins Repository committen. `API_DEV_TOKEN` ausschließlich
    in Entwicklungsumgebungen verwenden, niemals in Produktion.

## Ablauf (Erstinstallation)

1. `.env` aus `.env.example` ableiten und befüllen.
2. `docker compose up -d` starten.
3. Datenbankmigrationen anwenden → siehe
   [Datenbank-Migrationen](datenbank-migrationen.md).
4. Health-Checks prüfen (`/healthz`).
5. OIDC-Login testen.

## Frontend

Das Web-Frontend (`packages/frontend-web`) wird separat gebaut
(`npm run build`) und über den Reverse-Proxy ausgeliefert; `/api/v1` proxyt zum
Backend.
