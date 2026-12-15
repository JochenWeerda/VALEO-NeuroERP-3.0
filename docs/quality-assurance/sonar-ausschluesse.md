---
title: Sonar - Ausschluesse, Begruendungen und Ersatzpruefungen
status: accepted
owner: Claude Code
type: reference
last_reviewed: 2026-12-04
---

# Sonar - Ausschluesse, Begruendungen und Ersatzpruefungen

Anlass: PR #281 (Steuer-Wave D1) scheiterte zweimal in der SonarCloud-Verarbeitung ("CE Task finished abnormally"),
der Scanner meldete dazu "Too many duplication references", mehrdeutige Coverage-Pfade, nicht aufloesbare LCOV-Pfade,
Kodierungsfehler und nicht lesbare tsconfig-Dateien. Die Steuerlogik war nicht die Ursache; diese Seite haelt fest, was
die CI-Haertung vom 04.12.2026 geaendert hat und warum jeder Ausschluss vertretbar ist.

## Analyse (`sonar.exclusions`)

| Muster | Begruendung | Ersatzpruefung |
|---|---|---|
| `node_modules`, `dist`, `__pycache__`, `storybook-static`, `playwright-report`, `coverage`, `htmlcov`, `*.min.*`, `vendor`, `.next`, `test-results` | Abhaengigkeiten und Build-Artefakte, kein eigener Code | pip-audit, pnpm audit, Trivy/Grype, Dependabot, dependency-review |
| `alembic/versions/*.py`, `migrations/**` | Migrationen sind Schema-Historie | Pruefstand (frische DB), Migrations-Inventar, RLS-Inventar, vor_push |
| `services/**/Dockerfile*` | Container-Definitionen | Trivy/Grype (security-scan.yml), Toolchain-Pins |
| `packages/frontend-web/src/components/ui/*.tsx` | Radix-Grundbausteine (Fremdmuster) | ESLint, Typecheck, Vitest; Coverage misst sie weiter (daher die "nicht aufloesbaren" LCOV-Pfade) |
| `src/stories/assets/**`, Bildformate (`png`, `jpg`, `jpeg`, `gif`, `webp`, `avif`, `ico`) | **neu**: Binaerdateien, vom Scanner als UTF-8-Text gelesen ("Invalid character") | keine noetig - kein Quelltext |

`sonar.typescript.tsconfigPaths=packages/frontend-web/tsconfig.json` (**neu**): ohne Angabe suchte der Scanner jede
`tsconfig.json` und scheiterte an archivierten unter `docs/_internal/archive/**`. Der Sonar-Quellbereich enthaelt nur
dieses eine TypeScript-Projekt (`packages/frontend-web/src`); die Pakete unter `packages/*` liegen ausserhalb.

## Coverage (`sonar.coverage.exclusions`)

Unveraendert: generierter Routenbaum (`*.gen.tsx`), Migrationen, Seeds, Skripte, Werkzeuge, `app/main.py`,
`conftest.py`. Produktive Fach-, Finanz- oder Steuerlogik ist nicht ausgeschlossen.

## Duplikate (`sonar.cpd.exclusions`)

| Muster | Begruendung |
|---|---|
| `*.gen.tsx`, `masks/capture-screens.ts` | erzeugt; gemessen wird die Quelle |
| `app/core/kontroll_worklist_legacy_payloads.py` | eingefrorene Altlast-Payloads (vorher in derselben Zeile wie `capture-screens.ts` mit zwei Leerzeichen - jetzt eigene Zeile) |
| `packages/frontend-web/src/app/route-builders/**/generated/**` | **neu**: deklarative Routentabellen (nur Eintraege, keine Logik), Konsistenz prueft `packages/frontend-web/scripts/check-routing-integrity.mjs`; ihre gleich gebauten Eintraege erzeugten je Datei ueber 100 Duplikat-Verweise. Analyse und Coverage bleiben. |
| `models/**`, `schemas/**`, `infrastructure/models/**`, `alembic/versions/**` | strukturelle Aehnlichkeit von Modellen/Schemas |

## Neue Pruefungen

- `scripts/sonar_coverage_preflight.py` (vor dem Scan): fehlende Dateien in `coverage.xml`/`lcov.info` sind Fehler;
  mehrdeutige Python-Pfade nur, wenn in `config/sonar_coverage_mehrdeutig.json` begruendet (heute
  `agrar/__init__.py`, `einkauf/__init__.py` - Paket-Initialisierungen unter `app/` und `modules/`); bewusst
  ausgeschlossene Frontend-Dateien werden gezaehlt.
- `tests/test_quellen_kodierung.py`: JSON im Sonar-Quellbereich ist UTF-8 ohne Ersatzzeichen U+FFFD
  (`mask-builder-customer.json` hatte zehn - "Außendienst", "Straße" ... sind wiederhergestellt).
- `test-results.xml` (JUnit) aus der Backend-Suite fuer `sonar.python.xunit.reportPath`.
- `scripts/sonar_ce_einordnung.py`: nach einem gescheiterten Scan wird der CE-Auftrag abgefragt; **nur** ein
  serverseitiger Abbruch oder eine nicht erreichbare SonarCloud fuehrt nach 120 s zu genau einer Wiederholung. Ein
  verletztes Quality Gate wird nie wiederholt; der Schritt "Quality Gate verbindlich" laesst den Job dann scheitern.

## Unabhaengig von Sonar (Supply Chain, Architektur)

- Supply Chain: pip-audit und pnpm audit (quality-gate.yml), gitleaks, SBOM CycloneDX, Trivy/Grype
  (security-scan.yml), dependency-review, Dependabot - ein Ausfall der SonarCloud-SCA laesst keine Luecke.
- Architektur und Mandantentrennung: repository-eigene Pruefungen (RLS-Inventar und RLS-Domaenenmatrix,
  Tabellenzuordnung der Domaenen, Core-Contamination-Check, Architektur-Index, Vertragstests fuer Identitaet und
  Mandantenbindung, Masken- und Aktionsvertraege) laufen in vor_push und CI.

## Offen (eigene Schritte, nicht in diesem PR)

1. **Mehrdeutige Python-Pfade an der Wurzel**: `coverage relative_files` wuerde sie beheben, aendert aber das
   Pfadformat, das `check_critical_backend_coverage.py`, `check_baseline_integrity.py` und die versiegelten
   Coverage-Belege erwarten (relativ zu `app/`). Bis dahin: begruendete Liste und Vorabpruefung.
2. **Sonar-Architekturmodell** ("No intended architecture defined"): die SonarCloud-Architektur-API antwortete mit
   HTTP 500; ein Sollmodell waere in SonarCloud zu pflegen - die verbindlichen Architekturpruefungen liegen im Repository.
3. **Fehlermeldung des CE-Auftrags** `AaJAJMTE7xt0IIf4VOyl`: ohne Sonar-Zugang nicht einsehbar; die neue Einordnung
   gibt sie kuenftig im Job-Protokoll aus.
