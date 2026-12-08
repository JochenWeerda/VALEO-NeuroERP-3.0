# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

VALEO NeuroERP 3.0 is a multi-tenant enterprise ERP system for agricultural cooperatives and trading companies. The system is German-language-focused (UI labels, docs, domain terms are in German). It covers 12+ business domains: Agrar (harvest acceptance, contracts, drying rules), Sales, Procurement, Inventory, Finance, CRM, Logistics, Compliance, and more.

## Tech Stack

- **Backend:** Python 3.11+ / FastAPI, SQLAlchemy 2.0 (PostgreSQL 15+), Alembic migrations, Pydantic 2.x
- **Frontend:** React 18 / TypeScript 5.5 / Vite 5.4, Tailwind CSS, Radix UI, Zustand, TanStack React Query
- **Auth:** OIDC (Keycloak/Azure AD/Auth0) with bearer token enforcement and tenant isolation
- **Infrastructure:** Docker Compose, Redis 7, NATS JetStream (event bus), Paperless-ngx (DMS)

## Common Commands

### Backend
```bash
# Start backend with hot reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run all tests
pytest

# Run tests by marker
pytest -m unit
pytest -m integration

# Run a single test file
pytest tests/test_drying_rule_engine.py

# Run with coverage
pytest --cov=app --cov-report=term

# Database migrations
alembic upgrade head          # Apply all migrations (bei Neuinstallation/Clone ausführen → alle Tabellen)
alembic revision --autogenerate -m "description"  # Create migration
```

### Frontend
```bash
cd packages/frontend-web

npm install          # Install dependencies
npm run dev          # Dev server (port 3001, proxies /api/v1 → backend:8000)
npm run build        # Production build
npm run lint         # ESLint
npm run test         # Vitest unit tests
npm run storybook    # Storybook (port 6006)
npx playwright test  # E2E tests
```

### Monorepo — ERP domain (`packages/erp-domain`)

From the **repository root**:

```bash
pnpm test:erp-domain      # Jest for packages/erp-domain (*.spec.ts)
pnpm migrate:erp-finanz   # SQL: 001_finance_core + 003_finanz_tenant_id
```

Connection string precedence for the migration runner: `ERP_DATABASE_URL` → `DATABASE_URL` → `CRM_DATABASE_URL`. See `docs/erp-finanz-multitenancy.md` and `tools/migration/run_sql_migration.ts`.

### Docker
```bash
docker compose up -d                          # Full stack (postgres, redis, nats, keycloak, all services)
docker compose -f docker-compose.dev.yml up   # Lightweight dev stack (postgres + backend only)
```

## Architecture

### Backend Structure

```
app/
├── main.py                  # FastAPI app, middleware stack, lifespan
├── core/                    # Framework: config, database, security, RBAC, SSE, tenant context
├── api/v1/
│   ├── api.py               # Master router — includes 70+ sub-routers
│   └── endpoints/           # Route handlers grouped by domain
├── infrastructure/models/   # SQLAlchemy models (multi-schema: domain_shared, domain_*)
└── einkauf/                 # Procurement domain (router + schemas)

modules/
└── agrar/                   # Agrar vertical module
    ├── services/            # Domain services (harvest calc, drying rules, pricing, self-billing)
    ├── repositories/        # Data access layer
    └── config/              # Module configuration
```

**Key patterns:**
- Multi-tenancy via `X-Tenant-ID` header, enforced in middleware (`app/core/tenant_context.py`)
- Module registry (`app/core/module_registry.py`) controls per-tenant feature flags via `INSTALLED_MODULES` / `TENANT_MODULE_FLAGS`
- Dependency injection container in `app/core/container_config.py`
- Event-driven outbox pattern with NATS JetStream for reliable async events
- PostgreSQL schemas: `domain_shared` for cross-tenant data, domain-specific schemas per module
- Middleware stack order: Prometheus → Correlation ID → Bearer token → Request logging → Exception handling

### Frontend Structure

```
packages/frontend-web/src/
├── app/navigation/          # manifest.tsx (nav tree), route-aliases.json
├── components/
│   ├── mask-builder/        # Reusable ERP mask framework (ObjectPage, ListReport, Wizard, Worklist, OverviewPage)
│   ├── patterns/            # Shared UI patterns (ListReport, Wizard)
│   └── ui/                  # Radix-based primitives (data-table, etc.)
├── features/                # Feature modules (forms/FormBuilder, prospecting)
├── lib/api/                 # API client functions (admin.ts, meldewesen.ts)
├── pages/                   # File-based route pages grouped by domain
│   ├── agrar/               # Harvest, contracts, varieties, soil samples
│   ├── verkauf/             # Sales (delivery notes, orders)
│   ├── einkauf/             # Procurement
│   ├── lager/               # Inventory
│   └── ...                  # 30+ domain folders
└── components/navigation/   # AppShell with sidebar navigation
```

**Key patterns:**
- **Mask Builder Framework** (`components/mask-builder/`): Config-driven ERP screens. Use `ObjectPage` for detail views with tabs, `ListReport` for filterable lists, `Wizard` for multi-step forms. Screens are defined declaratively via config objects, not custom JSX.
- **Design rules** (details: `docs/design/frontend-design-skill-audit.md`): tab strips are always ARIA tabs via `components/ui/tabs.tsx` — `TabsList variant="register"` for document/file registers, default variant for view switchers; never hand-built `<button>` rows. One `h1` per mask = object identity. Micro labels use `text-2xs tracking-wide uppercase` (no `text-[10px]` arbitraries). Semantic colors only through central variants (Badge/Button) or the theme-aware status utilities `text-status-success|warning|error|info` — never raw palette classes like `text-green-600` (WCAG AA contrast). Chart colors only from `components/charts/chart-palette.ts` (token-based, CVD-validated) — never raw hex in chart code. Color raw values live in `styles/tokens/palette.css` (single source); Tailwind bridge aliases stay in `index.css`. Layer rule: config-driven master/document masks → `mask-builder/*`; free-form process/step masks with custom JSX → `patterns/*` (they are two expression layers, not duplicates). Toasts render exclusively via sonner (`ToastBootstrap`); `use-toast` and the legacy `push()` API delegate to it. Prozessstand in Fachmasken laeuft ueber `ProcessBand` (`mask-builder/renderers`), gespeist aus `workflow.phases` der ScreenDefinition (statische Prozessdefinition) und dem `WorkflowState` zur Laufzeit (Stand, eine naechste Aktion, Blocker) — nie interne Prozessschluessel in der Maske zeigen; Kriterien in `docs/design/flow-spine-ebene1-kriterienkatalog.md`. **`ProcessBand` und `ProcessRibbonRenderer` sind nicht dasselbe und duerfen nicht zusammengefuehrt werden:** das Band zeigt den *Stand eines Vorgangs* (Phasen, eine naechste Aktion, Blocker — keine Navigation), das Ribbon (UIX-091) navigiert die *Belegkette* (Schritte mit Zielmasken). Beide zeichnen eine Chevron-Reihe; das ist der einzige Gemeinsamkeit.
- Path alias: `@/*` → `src/*`
- Vite proxy: `/api/v1` → backend (port 8000), `/api/mcp` → BFF (port 4001), `/api/events` → SSE (port 5174)
- State: Zustand for client state, TanStack React Query for server state
- Auth: `oidc-client-ts` with OIDC flow; dev mode uses `API_DEV_TOKEN`
- i18n: `i18next` / `react-i18next`

### Document Consistency Principle (Gewohnheits-Prinzip)

Documents in a document chain (e.g., Sales Order → Delivery Note → Invoice) must share the same layout structure: header area (doc number, branch, date), customer/supplier area with tabs, positions grid, position details, totals, and bottom toolbar. See `docs/MASKEN.md` for the full standard.

### Entwicklungsphase ohne Produktivdaten (verbindlich, 08.12.2026)

Es gibt **keine produktiven Geschäftsvorfälle und keine produktiven Buchhaltungsdaten**. Fachlich falsche Testdaten,
redundante Tabellen, Legacy-Router und parallele Wege werden **entfernt**, nicht mit Kompatibilitätsschichten
erhalten — über Folgemigrationen (gemergte Migrationen nie ändern), Stammdaten/Kontenpläne/Konfiguration bleiben.
Destruktive Bereinigungen respektieren die Produktivmarke (`app/core/produktivmarke.py`); vorher prüfen, dass keine
wirtschaftlich entstandene Verpflichtung unsichtbar wird. GoBD, Storno statt Löschen und Mandantentrennung gelten
weiter. ADR: `docs/adr/adr-entwicklungsphase-ohne-produktivdaten-20261208.md`.

## Environment Variables

Key variables (see `.env.example`):
- `DATABASE_URL` — PostgreSQL connection (default: `postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_neuro_erp`)
- `REDIS_URL` — Redis connection
- `API_DEV_TOKEN` — Bypass OIDC in development
- `OIDC_CLIENT_ID`, `OIDC_ISSUER_URL`, `OIDC_JWKS_URL` — OIDC provider config

## Database

- PostgreSQL 15+ with multi-schema design
- ORM: SQLAlchemy 2.0 with `declarative_base()` from `app.core.database`
- Migrations: Alembic (`alembic/versions/`)
- Default dev DB: `valeo_neuro_erp` on localhost:5432
- All models import `Base` from `app.core.database`

## Testing

- **pytest** with markers: `unit`, `integration`, `e2e`, `slow`
- Config in `pytest.ini`, tests in `tests/` directory
- Frontend unit tests: Vitest
- Frontend E2E: Playwright
- Coverage reports: terminal + HTML + XML

### Prüfstand-Datenbank (verbindlich)

**Für das Schema ist eine frische Datenbank der Prüfstand, für die Daten die
gewachsene.** Die Entwicklungsdatenbank `valeo_neuro_erp` weicht in **beide**
Richtungen von einer frischen Installation ab: Sie hat Fremdschlüssel,
Prüfbedingungen und NOT-NULL-Regeln **verloren** und Spalten und Tabellen
**gewonnen**, die keine Migration anlegt. Am 29.09.2026 verdeckte das
neunundfünfzig rote Tests und drei echte Fehler — darunter eine Löschung nach
Art. 17 DSGVO, die nichts tat und 503 meldete.

```bash
export TEST_DATABASE_URL=postgresql://valeo_dev:…@127.0.0.1:5432/valeo_probe
python scripts/pruefstand_db.py                                   # drop, create, migrate
DATABASE_URL="$TEST_DATABASE_URL" python -m pytest tests/… -q     # so prüfen
```

Frisch prüfen: jede neue Alembic-Migration (auch eine, die lokal „schon läuft"),
jedes Testfixture mit rohem SQL, Vertragstests, Ratschen, Inventare.
Gewachsen prüfen: Maskenabnahme, Statuswörterbücher, Altbestände. Eine Migration
braucht **beide** — Schema frisch, Daten gewachsen.

Runbook: `docs/quality-assurance/pruefstand-datenbank.md`.

#### Ein gemeinsamer Prüfstand für alle Branches (verbindlich, 08.12.2026)

`valeo_probe` ist **die eine** Prüfstanddatenbank für alle Arbeitsbäume, Branches und Agenten (Docker-Speicher des
Entwicklungsrechners). Keine Datenbank, kein Container, kein Volume je Branch/Worktree/Agent. Datenbankabhängige
Prüfungen laufen **nur** unter der gemeinsamen Sperre und auf dem Schemakopf des eigenen Branches:

```bash
python scripts/pruefstand.py status                          # Revision, Branch-Kopf, Sperre (lesend)
python scripts/pruefstand.py run -- python -m pytest tests/… -q   # sperren, abgleichen, prüfen, freigeben
python scripts/pruefstand.py sync [--neuaufbau]              # nur abgleichen
```

`sync` bringt den Prüfstand auf den Branch-Kopf; die Migration eines **anderen** Branches holt es aus Git (auch
gelöschte Fassungen) und migriert über den gemeinsamen Vorfahren zurück. Nur wenn das nicht geht, baut `--neuaufbau`
ausschließlich `valeo_probe` neu auf (jede andere Datenbank wird abgelehnt). Die Sperre (`scripts/pruefstand_sperre.py`,
PID-Datei im Temp-Verzeichnis) teilen Push-Hook, `vor_push.py` und `pruefstand.py`; eine verwaiste Sperre übernimmt der
nächste Halter. Datenbankunabhängige Tests laufen ohne Sperre parallel.

### Vor jedem Push: `python scripts/vor_push.py` (verbindlich)

Ein Lauf prueft den ausdruecklich mit `TEST_DATABASE_URL` konfigurierten gemeinsamen Pruefstand lesend.
Fehlende Bereitschaft stoppt vor Registern und Tests. Migrationen, Reset, Seed und Rechte-/Eigentumswechsel
erfolgen ausschliesslich separat im abgestimmten Wartungsfenster; keine automatische Einrichtung beim Push.
Danach prueft der Lauf alle Register und Verzeichnisse (OpenAPI, Doc-Generatoren, Tabellenkatalog-Lineage, RLS-Inventar und -Matrix,
Pflichtstruktur, Masken-/Familien-/Studio-Versionen, Baseline, Improvement-Pipelines, Docs-Governance) und faehrt die
betroffenen Tests gestaffelt; ein Skip mangels Datenbank zaehlt als Fehler. Neue Rotursache aus CI -> Pruefung in
`scripts/vor_push.py` ergaenzen, nicht in eine Liste schreiben.

## Error Handling Invariant

- No empty catch blocks.
- Removing `console.*` must not remove error semantics.
- In user-triggered UI flows (save, load, approve, reject, login, trigger, import, export, delete):
  - catch blocks must either show user feedback (`toast()`), set error state (`setError()`), rethrow, or use the existing project error-handling pattern.
- Best-effort failures may be swallowed only with a concrete comment explaining why the failure is non-critical (e.g. secondary data, optional pre-fill, non-blocking background cache).
- Do not add dummy comments just to satisfy lint.

## Async UI Handler Invariant

Mutation-critical user actions must be protected against duplicate execution.

**Applies to:** save, create, update, delete, approve/reject/release, trigger, submit, convert/generate follow-up documents, import/export if it mutates server state.

**Required:**
- Local loading/saving/submitting state or mutation pending state
- Triggering button `disabled` while pending
- Loading state reset in `finally`
- Visible error feedback on failure

**Exempt:** idempotent reads, pure downloads, navigation-only actions, handlers already guarded by a parent form or mutation component.

### Nested Async Handler Guard Invariant

If one mutation handler calls another mutation helper internally, pending-state ownership must be held by the outermost user-triggered handler.

- Shared worker functions must not set or reset loading/saving state.
- Direct button handlers may wrap worker functions with loading guards.
- Composed handlers must keep the guard active until all nested awaits and follow-up mutations are complete.
- Avoid short false-windows where a button becomes enabled before the full mutation chain has finished.

**Pattern:** extract the work into `persistX()` (no guard), wrap with `handleXClick()` for direct button use, and call `persistX()` directly from composed handlers that own the guard.

> **Rule of thumb:** event handlers own UI state; worker functions do work only.

## Mutation Lifecycle Invariant

Every user-triggered mutation must have a complete UI lifecycle.

**Applies to:** create, update, save, delete, approve, reject, release, block, archive, submit, trigger, import, convert/generate follow-up documents, any non-idempotent server-side action.

**Required:**
- A duplicate-submit guard using `loading`/`saving`/`submitting`/`isPending` state
- The triggering control `disabled` while pending
- Reliable pending-state cleanup, preferably in `finally`
- Visible error feedback via `toast()`, `setError()`, `throw`, or the established page-level error pattern
- A visible success outcome via `toast()`, `navigate()`, dialog close, list refresh, or visible state update

**Worker functions:** must not own UI pending state; must not set or reset loading/saving/submitting; should perform work only.

**Nested mutations:** the outermost user-triggered handler owns the guard; composed handlers must keep the guard active until all nested awaits and follow-up mutations are complete; avoid false-windows where controls become enabled before the full mutation chain is finished.

**Exempt:** idempotent reads, pure downloads, navigation-only actions, handlers already guarded by a parent form or mutation component.

### Mask Builder Action Invariant

Mask-builder actions that trigger non-idempotent work must use a pending action key.

- `useMaskActions` owns `loadingActionKey` — pages must not manage it separately.
- Pages using `useMaskActions` must pass `loadingActionKey` into `ObjectPage`.
- `ObjectPage` action errors must not be swallowed silently — toast or rethrow.
- Action handlers must keep the pending key active until the full async chain completes.
- `useMaskActions.handleAction` blocks concurrent actions via `loadingRef` (a ref guard, not state, to avoid stale closure).
- Save-only form submits may rely on the react-hook-form `isSubmitting` guard (EXEMPT).
- Navigation-only, idempotent reads, and pure downloads are EXEMPT.

**Pattern:**
```tsx
const { handleAction, loadingActionKey } = useMaskActions(async (action, data) => {
  // page-specific logic with own try/catch and toast
})

<ObjectPage onAction={handleAction} loadingActionKey={loadingActionKey} />
```

### Per-Entity Pending State Invariant

For row-level or item-level mutations in lists and tables, pending state must be tracked per entity/action key — not with a single global boolean.

Use a keyed pending structure (`Set<string>`, `Record<string, boolean>`, or `loadingActionKey`) when:
- Multiple rows can trigger the same mutation independently
- Disabling all rows would be unnecessary or misleading
- The UI needs row-level disabled states or spinners

A single boolean is acceptable only when the whole page or form must be blocked (e.g., bulk operations, page-level saves).

**Pattern:** `withPending(key, fn)` — a helper that checks, sets, executes, and finally-resets a `Set<string>` guard keyed by `entityId + actionType`.
