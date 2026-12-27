# Changelog

Alle nennenswerten Änderungen an VALEO NeuroERP werden hier dokumentiert.

Das Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
die Versionierung an [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

### Dezember 2026

- Seit Dezember können Anwender gebuchte Lieferscheine je Kunde und Währung fakturieren, Rückforderungen aus dem Rechnungsabgleich ableiten und Rohwaren bis zum Abnehmer einer Fertigcharge verfolgen. Die Kundenakte verbindet Angebote, Aufträge und offene Posten. Die Info-Karte zeigt lokale KML- und GeoJSON-Ebenen.
- Z-Saatgut mit Partie, Anerkennung und Lizenzabrechnung. Inventur in Lagereinheiten und Frachtabrechnung über mehrere Touren.
- Geldtransit mit Bankbestätigung, getrennte Kartenverrechnung und DSFinV-K-Export 2.4.
- MUSE erstellt Handbuchbilder mit Testanmeldung und separatem Teilmanifest.

[Anleitungen und zugehörige Pull Requests](docs/benutzerhandbuch/release-notes.md)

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

## [3.0.0] - 2026-06-25

### Added

- Basisversion VALEO NeuroERP 3.0 (Mehrmandanten-ERP für Agrar/Landhandel).
