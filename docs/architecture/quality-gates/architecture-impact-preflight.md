# Architecture Impact Preflight

Diff-basierte Zuordnung von geänderten Pfaden zu Architekturverträgen, Generatorpflichten und `vor_push.REGISTER`-IDs.

**Status:** P1 Map (auf main) + P2 CLI. Kein `vor_push`-Wire (das ist P3).  
**Slices:** `ARCH-IMPACT-PREFLIGHT-MAP`, `ARCH-IMPACT-PREFLIGHT-CLI`  
**Bezug:** PR #232 Generator-Drift (R1b, R2b, R3b, R4a, R5) — Feinplan/Vorschlag im Project-Store.

## Artefakte

| Pfad | Rolle |
| --- | --- |
| `config/architecture-impact-map.yaml` | Source of Truth für Impact-Klassen |
| `scripts/architecture_impact_map.py` | Laden, Schema-Validierung, `match_paths` |
| `scripts/architecture_impact_preflight.py` | CLI: `--print` / `--json` / `--check-dbfree` |
| `tests/test_architecture_impact_map.py` | Unit-Tests + JSON-Fixtures ohne DB |
| `tests/test_architecture_impact_preflight.py` | CLI-Tests, Diff-Reuse, Subprocess-Mocks, ohne DB |
| `docs/architecture/quality-gates/architecture-drift-checks.md` | bestehende Drift-Gates (Querverweis) |

## Map-Schema (Klasse)

Pflichtfelder pro Klasse:

- `id` (kebab-case, stabil)
- `description`
- `globs` (konservativ, keine Inhaltsheuristik in P1)
- `contracts`
- `generators` (Abhilfe ohne `--check`)
- `checks_dbfree` (CLI-Modus `--check-dbfree`; nur diese Befehle, kein automatisches `check_all`)
- `register_ids` — **exakte** Namen aus `scripts/vor_push.py` `REGISTER` (Spalte 0)
- `hints` (z. B. `pnpm arch:drift`, require_db-Hinweise)
- `requires_db` (bool)
- optional: `pr232_refs`

Ungültige Map (fehlende Pflichtfelder, unbekannte `register_ids`) → `ImpactMapError`.

## Pflichtklassen (P1)

| id | PR-232 | requires_db |
| --- | --- | --- |
| `api-router` | R2b | nein |
| `service-stem` | R4a (inkl. isoliertes `config/architecture-domain-prefixes.yaml`) | nein |
| `migration-schema` | R5 (Schema) | **ja** |
| `table-consumer` | R3b (`app/**/*.py`, `modules/**/*.py`, `services/**/*.py` = RLS `CODE_ROOTS`) | nein |
| `baseline-improvement` | R1b (auch produktives `app/**/*.py`, nicht nur Baseline-JSON) | nein |
| `frontend-masks` | — | nein |
| `status-process-studio` | R4b (Hinweis) | Hinweis require_db |
| `finance-gobd` | — | Hinweis Tests/CI |
| `c4-container-adr` | — | nein |
| `agent-handbuch-docs` | — | nein |

## Matcher-Regeln

1. Eine Datei → **Union** aller treffenden Klassen.
2. Unbekannte Pfade unter `app/`, `alembic/`, `modules/`, `packages/frontend-web/` → `unmapped_structural=true` (Fail-safe-Vorbereitung für P3; in P1 nur melden).
3. Keine SQL-/Inhaltsheuristik in P1.
4. DB-pflichtige Gates werden nur gemeldet, nie still als grün behandelt.

## API (Bibliothek)

```python
from architecture_impact_map import load_map, match_paths

impact_map = load_map()  # config/architecture-impact-map.yaml
report = match_paths(["app/api/v1/endpoints/foo.py"], impact_map)
# report.class_ids, report.generators, report.register_ids,
# report.requires_db, report.unmapped_structural
```

Smoke: `python scripts/architecture_impact_map.py` (lädt und validiert die Map).

## Fail-safe (P3-Vorbereitung)

Wenn später `vor_push` selektiv Register filtert:

- `unmapped_structural` oder Map-Fehler → **alle** Register (heutiges Verhalten).
- Selective Register nur hinter explizitem Opt-in; Default off.

## Drift-Checks

Bestehende Generator-/Drift-Gates bleiben Owner:

- `docs/architecture/quality-gates/architecture-drift-checks.md`
- `bash scripts/check_all_doc_generators.sh --check`
- `pnpm arch:validate` / `pnpm arch:drift`

Neue CI-Rotursache der Klasse Generator-Drift → Eintrag in `config/architecture-impact-map.yaml` (analog Regel „neue Ursache → `vor_push.REGISTER`“).

## CLI (P2)

Einstieg: `scripts/architecture_impact_preflight.py`. Diff-Semantik ist `vor_push._geaenderte_dateien`: `base...HEAD` plus Working Tree (vorhandene und entfernte Pfade). Die CLI importiert nur diese Hilfen und `match_paths`; sie ruft `vor_push.main` nicht auf und filtert `REGISTER` nicht.

```bash
python scripts/architecture_impact_preflight.py --base origin/main
python scripts/architecture_impact_preflight.py --base origin/main --json
python scripts/architecture_impact_preflight.py --base origin/main --check-dbfree
python scripts/architecture_impact_preflight.py --base origin/main --json --check-dbfree
```

| Modus | Verhalten | Exit |
| --- | --- | --- |
| `--print` (Default) | Klassen, Generator-Abhilfe, `requires_db`, DB-Pflichten, `unmapped_structural` | 0, außer Basis oder Map kaputt → 2 |
| `--json` | Dieselbe Aussage als JSON (`classes`, `generators`, `register_ids`, `requires_db`, `unmapped_structural`, plus `db_obligations`) | wie `--print` |
| `--check-dbfree` | Führt nur die deduplizierten `checks_dbfree` der getroffenen Klassen aus. DB-Pflichten werden gelistet. | 1 wenn ein Check rot oder Timeout; 0 wenn alle DB-freien Checks grün |

Regeln:

- Kein stilles Grün für `requires_db`. Betroffene Klassen stehen unter `db_obligations` mit `executed: false` und `green: false`. `generate_table_catalog.py` und andere DB-Generatoren laufen in diesem Modus nicht, solange sie nicht selbst in `checks_dbfree` stehen.
- Keine Schreib-Artefakte. Es gibt kein `--write` und kein Auto-Commit. Subprocess-Ausgabe von URLs und Passwort-/Token-Zuweisungen wird als `[redacted]` ausgegeben.
- Timeout je Check: 600 Sekunden (`CHECK_TIMEOUT_S`). Bei schmalem Treffer wird nicht auf `bash scripts/check_all_doc_generators.sh --check` aufgebohrt. Der Meta-Check läuft nur, wenn die Map ihn ausdrücklich in `checks_dbfree` führt.
- `TEST_DATABASE_URL` ist für `--print` und `--check-dbfree` nicht erforderlich. DB-Gates bleiben Prüfstand, `vor_push` und CI.
- Ungültige Basis oder ungültige Map: Exit 2, bevor ein Check startet.
- Leerer Diff: Exit 0 und die Meldung, dass keine Pfade und keine Impact-Klassen vorliegen.

## Nicht in P2

- Kein Aufruf aus `vor_push.main` und keine Register-Filterung (P3)
- Kein `AGENTS.md`-Anti-Loop-Absatz (P3)
- Keine Änderung bestehender Generatoren
- Kein Ausführen echter Generatoren in den Unit-Tests (Subprocess ist gemockt)
- Kein `TEST_DATABASE_URL`-Zwang und kein Cloud-Prüfstand

## Folge-Slice

- **P3** `ARCH-IMPACT-PREFLIGHT-WIRE` — `vor_push`-Anbindung, Fail-safe, AGENTS-Anti-Loop
