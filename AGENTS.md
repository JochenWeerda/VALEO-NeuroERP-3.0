# VALEO NeuroERP - Agent Operating Guide

## Zweck

Diese Datei ist der schnellste Einstieg fuer jeden Agenten, der in diesem Repository arbeitet.

Sie ersetzt nicht die fachliche Dokumentation, sondern legt die verbindliche Startreihenfolge und die Zusammenarbeit mit parallelen Agenten fest.

## Pflichtreihenfolge bei Session-Start

1. [docs/README.md](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/README.md)
2. Bei **strukturellen** Tasks (neue Services, Container, Domänen-Grenzen, API-Verträge):
   - [`config/architecture-index.yaml`](config/architecture-index.yaml) + betroffenes Domain Pack unter `docs/architecture/domains/`
   - [Architecture Agent Protocol](docs/architecture/agents/architecture-protocol.md)
   - [Architecture OS Rollout-Prompt](docs/architecture/agents/architecture-os-rollout-prompt.md) — Copy-Paste-Prompt für Agent-Sessions
   - Vor dem ersten Push: [Architecture Impact Preflight](docs/architecture/quality-gates/architecture-impact-preflight.md)
     (`python scripts/architecture_impact_preflight.py --base origin/main`); Anti-Loop im Abschnitt unten
3. [Process Kernel Status](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/architecture/process-kernel/STATUS.md)
4. [Agent Ops README](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/README.md)
5. [Active Workboard](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/active-workboard.md)
6. Bei **Mask Generator / UniversalMaskRuntime**-Arbeit: [`universal-mask-runtime-status.md`](docs/architecture/uix/universal-mask-runtime-status.md) und [`open-gaps-and-known-issues.md`](docs/project-context/open-gaps-and-known-issues.md) § UIX-RUNTIME
7. relevante Dateien unter `docs/project-context/`
8. relevante Dateien unter `docs/workflows/` und `docs/quality-assurance/`
9. Bei **API-, Prozess- oder Masken-Automatisierung:** [Agent-Handbuch](docs/agent-handbuch/index.md) (generiert; Drift-Gate: `python scripts/generate_agent_handbuch.py --check`)

## Nicht verhandelbare Regeln

- Source of Truth fuer Lieferstand ist `docs/architecture/process-kernel/STATUS.md` plus relevante `wave-*/STATUS.md`.
- Vor jeder Umsetzung zuerst Doku und bestehende Entscheidungen lesen.
- **Vor jedem Edit:** pruefen, ob die Umsetzung im Code, Workboard, Slice-YAML oder
  `docs/project-context/open-gaps-and-known-issues.md` bereits existiert — keine
  Doppelarbeit.
- **Nach jeder relevanten Aenderung:** Doku nachziehen (Workboard, Slices, Handshakes,
  Open-Gaps, Runbooks); Code ohne Doku-Update gilt nicht als abgeschlossen.
- Keine stillen Annahmen: Annahmen explizit machen und dokumentieren.
- Keine blinden Reverts fremder Aenderungen.
- Bei paralleler Arbeit immer einen klaren Dateibesitz oder Themenbesitz definieren.
- Nach jeder relevanten Aenderung Tests, Doku und Workboard aktualisieren.

## Architecture Impact Preflight und Generator-Anti-Loop

Vor dem **ersten Push** struktureller oder domänenübergreifender Änderungen
(API, Services, Migrationen, Tabellenverbrauch, Masken, Finance-Buchung, Baselines):

1. Diff gegen die Merge-Basis prüfen:
   `python scripts/architecture_impact_preflight.py --base origin/main`
2. Alle gelisteten **DB-freien** Generatoren/`--check` im **selben** Lieferstand
   nachziehen bzw. grün haben (`--check-dbfree`).
3. DB-pflichtige Gates (Tabellenkatalog-Schema, RLS-Inventar frisches Schema)
   nicht als lokal grün vortäuschen — Prüfstand/`vor_push`/CI nutzen.
4. Erst danach `python scripts/vor_push.py` (wenn Prüfstand verfügbar) bzw. Push
   mit bewusster CI-Abnahme der DB-Gates.

`vor_push` druckt denselben Impact vor dem Prüfstand-Zwang, auch wenn
`TEST_DATABASE_URL` fehlt. Selektive Register sind standardmäßig aus.
`VOR_PUSH_SELECTIVE_REGISTERS=1` prüft nur die gemappten Register, wenn der Diff
vollständig abgedeckt ist. `unmapped_structural` oder ein Map-Fehler prüft alle Register.

### Anti-Loop (Generator-Drift)

- Kein zweiter Push derselben Drift-Klasse (OpenAPI, Inventare, Architecture Index,
  RLS-Matrix, Tabellenkatalog/Lineage, Business-Time-Baseline), ohne vorherigen
  lokalen bzw. `--check-dbfree`-Nachweis.
- CI ist kein Editor für Generator-Artefakte.
- Neue CI-Rotursache der Klasse Generator-Drift → Eintrag in
  `config/architecture-impact-map.yaml` (und bei Bedarf `vor_push.REGISTER`),
  nicht nur eine Checkliste in einem Handoff.
- Impact Notes bleiben Pflicht für strukturelle Architecture-OS-Änderungen;
  sie ersetzen den Preflight nicht.

Map und CLI: `docs/architecture/quality-gates/architecture-impact-preflight.md`.
Architecture OS After: `docs/architecture/agents/architecture-protocol.md`.

## Entwicklungsphase und Altlasten (User-Vorgabe, alle Agenten)

- Das Projekt befindet sich in der Entwicklungsphase, nicht im Produktivbetrieb.
  Saemtliche fachlich/technisch ueberholten Altlasten duerfen entfernt werden.
- Keine Archive, Adapter oder konkurrierenden Modelle allein zur Erhaltung
  historischer Entwicklungsdaten einfuehren. Die kanonische Form ist das Ziel.
- Abhaengigkeiten und vorhandene Verbraucher vor dem Rueckbau pruefen;
  Tests, Vertraege und Dokumentation gemeinsam aktualisieren.
- Die Freigabe betrifft Projektaltlasten; fremde laufende Aenderungen und
  Ressourcen bleiben geschuetzt. Die gemeinsame Testdatenbankregel gilt weiter.

## Testdatenbanken und Docker-Ressourcen (alle Agenten, verbindlich)

- **Keine neue PostgreSQL-Testdatenbank und keinen neuen Docker-Container pro
  Test, Testsuite, Slice oder Agent anlegen.** Keine aus Zeitstempeln, UUIDs oder
  Agenten-IDs abgeleiteten Datenbank-/Container-Namen. Diese User-Vorgabe gilt
  fuer alle Agenten und hat Vorrang vor aelteren Testanleitungen.
- Den vorhandenen gemeinsamen Pruefstand `valeo_probe` bzw. die bereits
  konfigurierte `TEST_DATABASE_URL` wiederverwenden. Vor Tests zuerst den
  Stand mit `python scripts/pruefstand_db.py --status` pruefen.
- Testdaten ueber Transaktionen/Savepoints oder eindeutig eigene Testdatensaetze
  isolieren. Nur die eigenen Daten aufraeumen; gemeinsame Datenbanken nicht
  pro Test zuruecksetzen. Keine Fachtests auf der Entwicklungsdatenbank schreiben.
- `pruefstand_db.py` **ohne Option setzt den Pruefstand zurueck**: nicht als
  Testvorbereitung aufrufen. `--keep` nur fuer einen abgestimmten Migrationsclaim
  verwenden. Frische-Schema-Abnahmen verwenden denselben Pruefstand in einem
  koordinierten Wartungsfenster, nicht zusaetzliche Kopien.
- Vor Reset, Migration oder Ressourcenbereinigung aktiven Workboard-Besitz und
  laufende Nutzung pruefen. Keine fremden Datenbanken, Container, Images oder
  Volumes loeschen; kein pauschales Docker-Prune.
- CI nutzt die vom Job bereits bereitgestellte Datenbank. Tests erzeugen darin
  keine weiteren Datenbanken oder Dockerinstanzen.
- Direkte Datenbanksitzungen von Agenten (psql, Skripte, Treiber) setzen
  `PGAPPNAME=agent:<agentname>`, damit `governance.ddl_events` ihre
  Schemaaenderungen zuordnen kann ([DB-Governance](docs/architecture/db-governance-20261026.md)).
- Wo die Rollen aus `scripts/provision_db_roles.py` eingerichtet sind, verbinden sich
  Agenten als `valeo_agent` (Daten, kein DDL); Schemaaenderungen nur ueber
  `valeo_migrator` bzw. Alembic/`migrate:apply` im abgestimmten Wartungsfenster.

Runbook: [Gemeinsamer Testpruefstand](docs/quality-assurance/test-database-resource-policy-20261001.md).

### Cloud-Agenten ohne lokalen Pruefstand

Zuerst Agententyp und Erreichbarkeit der autorisierten Probe pruefen. Nur wenn
die Probe von der Sitzung aus nicht erreichbar ist (typisch Cursor-Cloud-VM),
gilt verbindlich Alternative A (CI-only Evidence):

- Keine neue Datenbank oder Container in der Cloud-VM anlegen.
- Keine Portoeffnung und keine Remote-Zugangsdaten zum Entwicklerhost.
- PostgreSQL-Verhaltenstests (`needs_live_db`) schreiben; Nachweis ueber PR gegen
  `main`/`develop` und die zugehoerigen Jobs
  (`.github/workflows/pytest-postgres-require-db.yml`, Quality-Gate-Backend).
- Pro gefordertem P0-Fall Test-ID, PostgreSQL-Fixture und Ergebnis im verlinkten
  Lauf belegen; Skip oder fehlende Auswahl laesst den Fall offen.
- Schema-/Katalog-Drift ueber CI-Artifacts des konkreten PR-Laufs beheben
  (Artifact-SHA ≠ Checkout-Head), nicht ueber lokalen Harvest.
- Fehlende lokale Probe ist kein Grund, P0-Postgres-Nachweise auszulassen oder
  herabzustufen.

Runbook: [Cloud-Agent PostgreSQL-Pruefstand](docs/quality-assurance/cloud-agent-postgres-pruefstand.md).
Host-Agenten mit vorhandenem `valeo_probe` folgen weiterhin dem gemeinsamen
Pruefstand-Runbook unveraendert.

## Parallelbetrieb mit zwei oder mehr Agenten

- Ein Agent ist `Lead` fuer Priorisierung und Integration.
- Jeder Agent arbeitet auf einem klar abgegrenzten Slice.
- Jeder Slice bekommt:
  - Ziel
  - Dateibesitz
  - Abnahmekriterien
  - offene Risiken
- Gemeinsamer Koordinationspunkt ist:
  - [Active Workboard](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/active-workboard.md)

### Claim-Pflicht (verbindlich)

Bevor ein Agent mit einem Slice beginnt:

1. Workboard lesen — Slice muss `offen` sein.
2. Slice auf `reserviert` setzen + Owner eintragen.
3. **Sofort committen:** `chore(workboard): claim SLICE-ID`
4. Erst danach mit der Arbeit beginnen.

Kein Agent darf einen Slice mit Status `reserviert` oder `in arbeit` uebernehmen.

Vollstaendiges Protokoll: [Parallel Work Protocol](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/parallel-work-protocol.md)

## Restart-Regel

Wenn eine Session neu startet:

- zuerst `AGENTS.md`
- dann `docs/agent-ops/session-start-checklist.md`
- dann `docs/agent-ops/active-workboard.md`
- dann den letzten passenden Handoff / Resume-Block lesen

## Nuetzliche Repo-Befehle (ERP-Domain / Finanz)

- **`pnpm arch:render`** — C4 Context/Container aus `workspace.dsl` generieren.
- **`pnpm arch:validate`** — Architecture-Generatoren (C4, Index, Container) prüfen.
- **`pnpm arch:drift`** — Domänen-Drift-Check (strict, CI).
- **`pnpm test:erp-domain`** — Jest nur fuer `packages/erp-domain` (`*.spec.ts`).
- **`pnpm migrate:erp-finanz`** — SQL `001_finance_core` + `003_finanz_tenant_id` (Verbindung: `ERP_DATABASE_URL` → `DATABASE_URL` → `CRM_DATABASE_URL`; `.env`-Laden siehe `tools/migration/run_sql_migration.ts`). Fachlich: [docs/erp-finanz-multitenancy.md](docs/erp-finanz-multitenancy.md).

## Verweise

- [Architecture OS Rollout-Prompt](docs/architecture/agents/architecture-os-rollout-prompt.md) — Agenten-Prompt für strukturelle Arbeit
- [Agent Ops README](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/README.md)
- [Parallel Work Protocol](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/parallel-work-protocol.md)
- [Handoff Template](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/handoff-template.md)
- [Resume Packet Template](c:/Users/Jochen/VALEO-NeuroERP-3.0/docs/agent-ops/resume-packet-template.md)

## Verbindlicher MCP-Schreibstandard

Fuer alle schreibenden MCP-Adapter gilt [MCP-WRITE-001 bis 015](docs/architecture/mcp-write-standard.md).
Integrationsreihenfolge: Ausfuehrung absichern, bestehende Register vereinheitlichen,
Kanalvertraege pruefen, Masken und MCP ableiten. Unabgenommene Writes bleiben deaktiviert;
Freischaltung erfolgt ausdruecklich pro Capability und Agentenrolle.

## Aufgabenangepasste Subagenten und Modellwahl (Nutzerfreigabe)

- Parallele Subagenten und eine der Schwierigkeit angepasste Modellwahl sind fuer
  die Projektarbeit ausdruecklich erlaubt. Innerhalb des freigegebenen Auftrags
  autonom bis zur vollstaendigen, belegten Abnahme weiterarbeiten.
- Fuer klar begrenzte Inventar-, Recherche-, Generator- und Routineaufgaben das
  kleinste ausreichend leistungsfaehige verfuegbare Modell verwenden. Fuer
  komplexe Fachketten, Mandanten-/Rechtegrenzen, Architektur und schwierige
  Integration eine entsprechend hoehere Modell- und Denkleistung waehlen.
- Nicht vorsorglich alle Aufgaben an das groesste Modell geben. Bei nachgewiesenen
  Qualitaetsproblemen oder hoeherer Komplexitaet gezielt eskalieren; zuerst
  Aufgabenbeschreibung, Eingaben und vorhandene Belege pruefen.
- Delegation mit engem Kontext, eindeutigen Dateien/Themen und konkreten
  Abnahmekriterien. Keine konkurrierenden Aenderungen an denselben Dateien,
  keine doppelten Builds/Tests und keine neuen Testdatenbanken pro Agent.
- Der Lead integriert und prueft Ergebnisse gegen Fachvertraege, Tests und
  reale Bedienbarkeit. Tokenersparnis rechtfertigt weder reduzierte
  Funktionsparitaet noch schwaechere Sicherheits- oder Qualitaetsgates.
- Gepruefte groessere Zwischenstaende committen und auf den vorgesehenen
  GitHub-Zweig pushen. Die jeweilige Claim-, Datenschutz- und Ressourcenregel
  bleibt verbindlich; eine erneute allgemeine Genehmigung ist nicht erforderlich.
