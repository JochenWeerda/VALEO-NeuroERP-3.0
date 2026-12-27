---
title: Release Notes
description: Änderungsprotokoll und Release-History für VALEO NeuroERP 3.0.
type: reference
audience: [alle]
owner: Claude Code
status: aktiv
last_reviewed: 2026-06-29
version: 3.1.0
---

# Release Notes — VALEO NeuroERP 3.0

## Änderungen bis 26. Dezember 2026

Der [Vergleich von 520 Commits](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/compare/640e874ae7c78a2e2e9c6cc0a471423a209ffcfa...6ac57a3e97a6636ed5619764f16aeeec87eef9c6) endet mit #549. Die folgenden Kapitel beschreiben den integrierten Stand. Die fachliche Freigabe erfolgt je Prozesskette.

- [Sammelfakturierung](verkauf.md) · [#542](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/542)
- [Rückforderungen im Rechnungsabgleich](einkauf.md) · [#546](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/546)
- [Kundenakte und Info-Karte](crm.md) · [#549](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/549)
- [Chargen und Inventur](lager.md) · [#531](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/531)
- [Touren und Frachtabrechnung](logistik.md) · [#534](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/534)
- [Bon und Geldtransit](pos-kasse.md) · [#508](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/508)
- [Bareinzahlungen abstimmen](finanzbuchhaltung.md) · [#501](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/501)
- [Mischfutter zurückverfolgen](futtermittel-produktion.md) · [#533](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/533)
- [Partie und Anerkennung](artikel-stammdaten.md) · [#461](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/461)
- [Lizenzabrechnung für Z-Saatgut](agrar-warenwirtschaft.md) · [#462](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/462)
- [Scrollverhalten prüfen](masken-plattform.md) · [#459](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/459)
- [Streckenakte und Marge](strecke-handelsgeschaeft.md) · [#538](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/538)
- [Zweitwiegung in der Hofliste](annahme.md)

Für die Kartenebenen siehe auch [#458](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/458). Anschließend kam die [Screenshot-Pipeline MUSE](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/552) hinzu. Der erste Bildlauf braucht eine gesonderte Sichtprüfung.


## Version 3.2.0 — 2026-07-08 — Moderne Bedienung (Omnibox, Sprache, Workspaces)

Ausfuehrliche Anleitung: [Moderne Bedienung](moderne-bedienung.md).

### Added — Benutzeroberfläche

- **Omnibox / Kommandoleiste (Strg+K):** natuerlichsprachige Eingabe fuehrt in
  einem Schritt zur Maske/gefilterten Liste; „Verstanden als"-Vorschau mit
  Filter-Chips und Konfidenz. Filter u. a. `ueberfaellig`, `heute`,
  `naechste Woche`, `> N Tage`, Freitextsuche.
- **Aktion vorbereiten:** ein Aktions-Verb in der Omnibox bereitet eine Aktion
  vor und fuellt Felder vor — **ohne Auto-Ausfuehrung**. Bestaetigungspflichtige
  Aktionen laufen in das bestehende Ritual; hochriskante Aktionen sind ueber die
  Omnibox nicht ausloesbar (nur Navigation zur Maske).
- **Rollen-Workspaces:** cockpitartige Startseiten (Einkauf/Verkauf/Lager/FIBU/
  Leitung) mit Kennzahlen und Worklist-Kacheln (Durchstich in die Maske);
  optionaler rollenbasierter Start nach der Anmeldung.
- **Sprach-Eingabe & Diktat (VoiceBar):** Push-to-talk/Alt+V, editierbares
  Transkript, Uebernahme erst bei Bestaetigung. Per Stimme nur Navigation/
  Vorbefuellen — nie eine gefaehrliche Aktion. Kein Audio-Persist.
- **Persoenliche Ansichten:** Spalten/Varianten/Dichte/Kachel-Reihenfolge je
  Nutzer ohne Masken-Kopie; Sicherheitsfelder bleiben unveraenderbar.
- **Prozessband:** Prozesskette als navigierbares Band unter dem Maskenkopf.
- **Notizen & @-Erwaehnungen** am Datensatz (Kontext-Leiste).
- **Planungskalender:** Termine als Projektion aus dem System; E-Mail-Termine
  erscheinen als Vorschlag (nie Auto-Bestaetigung).
- **Leitstand-Belegungsplan (Twin-Panel):** interaktive Silo-/Hofbelegung mit
  Klick-Durchstich zur Zelle.
- **ESG-Kachel:** auditierbarer CO₂e-Fussabdruck je Charge mit Faktor-Quellen und
  Beleg-Verweisen; sichtbarer Faktorstand.
- **Hinweis-Agenten (Ambient-Worklists):** naechtliche, erklaerte Hinweise
  (Kontrakt-Untererfuellung, Preisabweichung, OP-Eskalation, ablaufende
  Zertifikate) — Agenten schlagen nur vor und buchen nie.

### Sicherheit

- Grundsatz durchgehend: **kein Auto-Submit**. Sprach-, Vorschlags- und
  Agenten-Pfade koennen navigieren/vorbefuellen, aber Aktionen mit Wirkung
  durchlaufen immer das Bestaetigungs-Ritual der Maske; Gefahrenstufen,
  Confirmation und Freigaben bleiben unveraendert.

## Version 3.1.0 — 2026-06-29 — Universal Mask Runtime & AgentMaskContract

### Added — Benutzeroberfläche

- **CRM Kundenstamm 360°-Cockpit** (`/crm/kunden/:id`): neue Tabs (Stammdaten,
  Kontakte, Aufträge, Aktivitäten, Dokumente), Kennzahlen-Leiste (Umsatz 12M,
  offene Posten, Aktivitäten 90T, Kreditstatus), Workflow-Panel mit farbiger
  Statusanzeige und Sperrgründen.
- **Sortieren in Tabellen:** Klick auf Spaltenheader sortiert auf- oder absteigend.
  Pfeile zeigen die aktive Sortierrichtung. Nur freigegebene Spalten sind sortierbar.
- **Filtern in Tabellen:** Filter-Chips für vordefinierte Spalten (Status, Typ u. a.),
  Freitextsuche und Entfernen einzelner Filter per ×.
- **Sticky Submit Bar:** beim Bearbeiten von Stammdaten erscheint eine klebrige
  Fußleiste mit Speichern/Zurücksetzen-Buttons; Speichern ist solange deaktiviert
  wie Pflichtfelder fehlen oder ein Speichervorgang läuft.
- **Workflow-Panel:** farbiges Statusfeld zeigt Prozesszustand, nächste erlaubte
  Aktionen und Klärungsbedarf (grün/gelb/rot je nach Eskalationsstufe).
- **Universal Mask Rollout Waves 42–51:** 10 weitere Domänen-Piloten (Lager-Eingang,
  Finance-Beleg, Einkauf-Bestellung, CRM-Opportunity, Sales-Lieferschein u. a.)
  sind über `/mask-rollout/{screenId}/{entityId}` erreichbar (Feature-Flag
  `VITE_ENABLE_UNIVERSAL_MASK_ROLLOUTS=true`).

### Added — Technisch / Agenten

- **AgentMaskContract** (`GET /api/v1/masks/{id}/agent-contract`): maschinenlesbarer
  Kontrakt je Maske mit lesbaren/editierbaren/sensiblen Feldern, Action-Policies,
  Validierungsregeln und Audit-Anforderungen. Wird deterministisch aus der
  ScreenDefinition abgeleitet.
- **Generator-Readiness-Gates** (`GET /api/v1/masks/{id}/readiness`): 6-Gate-Report
  (Schema, Sort-Whitelist, Filterbare Spalten, AgentContract, DataSources,
  Non-Temporary) zeigt ob eine Maske vollständig native-fähig ist.
- **ActionRuntime:** Aktionen unterstützen jetzt `dryRun`, `validate` und `propose`
  als Ausführungsmodi — AI-Agenten können Vorschläge generieren ohne Seiteneffekte.
- **Strukturierte FilterPlan-API:** Agenten können Tabellendaten strukturiert filtern
  (8 Operatoren: eq/neq/contains/lt/lte/gt/gte/in/between) via JSON-Parameter.

### Changed

- CRM Kundenstamm-Pilot wechselt automatisch auf nativen Runtime-Pfad wenn die
  ScreenDefinition `adapter.temporary: false` trägt (bisherige Legacy-Pfade bleiben
  vollständig erhalten).

## Version Unreleased

### Added
- Docs-as-Code-Fundament: MkDocs + Material, Diátaxis-Taxonomie, Frontmatter-Standard,
  CI-Build-Gate (`DOC-FOUNDATION-001`).
- Schnittstellenhandbuch: OpenAPI-Generator, MCP-Tool-Referenz, Event-Katalog,
  Swagger-UI-Einbettung (`DOC-INTERFACES-001`).
- Benutzerhandbuch: aufgabenorientierte How-tos, Glossar, In-App-Hilfe-Konzept
  (`DOC-USER-MANUAL-001`).
- Administrations- & Betriebshandbuch (`DOC-ADMIN-OPS-001`).
- Agent-Dokumentation: Capability-/Tool-Katalog, Guardrails, ai_harness-Verträge
  (`DOC-AGENT-CATALOG-001`).
- Doku-Governance: CODEOWNERS, Staleness-Check, mike-Release-Workflow, dieses
  Changelog (`DOC-GOVERNANCE-001`).
### Changed
- Multi-User-Performance: HTTP-Middleware auf reine ASGI umgestellt, Logging
  entschlackt (`PERF-MULTIUSER-001`).
- Doku-Checks erlauben optionalen YAML-Frontmatter-Block vor der H1.

## Version 3.0.0 — 2026-06-25

### Added
- Basisversion VALEO NeuroERP 3.0 (Mehrmandanten-ERP für Agrar/Landhandel).

## Abgeschlossene Slices (2026 · 16 Stück)

| Slice | Titel | Datum |
|---|---|---|
| `COVERAGE-RATCHET-002` | Coverage-Ratchet Schwellwert-Erhöhung | 2026-06-26 |
| `DOC-ASYNCAPI-001` | AsyncAPI 2.6 Event-Katalog | 2026-06-26 |
| `DOC-DRIFT-DASHBOARD-002` | Doku-Code-Drift-Dashboard in MkDocs | 2026-06-26 |
| `DOC-DRIFT-GATE-002` | Doku-Code-Drift-Gate in CI | 2026-06-26 |
| `DOC-INAPP-HELP-002` | In-App-Hilfe Route → Dokumentation Mapping | 2026-06-26 |
| `DOC-OPENAPI-CI-001` | OpenAPI-Drift-Gate in CI | 2026-06-26 |
| `DOC-RELEASE-NOTES-001` | Release-Notes-Generator aus CHANGELOG + Slices | 2026-06-26 |
| `DOCS-CODE-SYNC-002` | Docs-Code-Sync Mapping-Härtung | 2026-06-26 |
| `EXTERNAL-MOCK-WORKFLOW-001` | Playwright External-Mock-Workflow Verträge | 2026-06-26 |
| `INTEGRATION-EVIDENCE-BOARD-001` | Qualitäts-Cockpit: Backend-API + Frontend | 2026-06-26 |
| `MCP-ERP-TOOLS-002` | MCP-Tools Erweiterung: Agrar, Lager, Einkauf, Agent | 2026-06-26 |
| `OPERATOR-AGENT-002` | Operator-Agent DB-Persistenz für Proposals | 2026-06-26 |
| `RELEASE-EVIDENCE-GATE-001` | Release-Evidence Freigabe-Aggregator | 2026-06-26 |
| `SEMANTIC-ACTION-MATRIX-002` | Semantische Action-Matrices YAML + Report | 2026-06-26 |
| `SEMANTIC-E2E-STRICT-001` | Playwright @critical Tags für Kern-Pfade | 2026-06-26 |
| `TRACEABILITY-MATRIX-001` | Slice↔Test↔Doku Traceability-Matrix | 2026-06-26 |

*Generiert 2026-06-26 · 111 Slices · Slice: DOC-RELEASE-NOTES-001*
