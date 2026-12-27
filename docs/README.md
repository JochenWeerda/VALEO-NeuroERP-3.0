---
title: VALEO NeuroERP 3.0 – Dokumentation / Documentation
type: explanation
audience: [entwickler, agent, product, qa]
owner: Cursor
status: aktiv
last_reviewed: 2026-12-08
version: 3.1.0
description: Zweisprachiger Einstieg und aktueller Lieferstand / Bilingual entry point and delivery overview.
---

# VALEO NeuroERP 3.0 – Dokumentation / Documentation

[Deutsch](#deutsch) · [English](#english) · [Dokumentationsportal / Documentation portal](index.md)

## Deutsch

Seit Dezember können Anwender gebuchte Lieferscheine je Kunde und Währung fakturieren, Rückforderungen aus dem Rechnungsabgleich ableiten und Rohwaren bis zum Abnehmer einer Fertigcharge verfolgen. Die Kundenakte verbindet Angebote, Aufträge und offene Posten. Die Info-Karte zeigt lokale KML- und GeoJSON-Ebenen. [Änderungen und Arbeitsabläufe](benutzerhandbuch/release-notes.md)

VALEO ist ein integriertes ERP für Landhandel und Agrargenossenschaften. Diese Seite ist der verbindliche Einstieg für Agenten und Mitwirkende. Das [Dokumentationsportal](index.md) bietet die Navigation nach Zielgruppe.

### Aktueller Entwicklungsstand (26.12.2026)

| Bereich | In main integriert | Weiterführende Quellen |
| --- | --- | --- |
| Einkauf und Verkauf | DocFlow-Belegketten, Sammelrechnung aus mehreren Quellbelegen, Korrektur von Preis/Menge vor Buchung | [Belegmasken](design/belegmaske-varianten-masterplan.md), [Einkaufsabnahme](abnahme/domaenen/einkauf.md) |
| Direktlieferung | Bestätigung ohne Lagerzugang, Wareneinsatz an WE/RE, Rechnungsverrechnung und Stichtagsabstimmung; Studio-Arbeitsliste | [WE/RE-Konzept](specs/finanz/z2-referenzanalyse-we-re.md), [PR #322](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/322) |
| Zahlungsverkehr | Bankabgleich mit Hauptbuchbuchung und OP-Ausgleich; Zahlungslauf-Bankbestätigung; Auszifferung mit Gegenbuchung beim Storno | [Bankabgleich](specs/finanz/bankabgleich-bucht-z3.md), [Konsolidierungsplan](specs/finanz/zahlungsverkehr-bestand-gap.md) |
| KI & Studio | Versionierte Masken, Fachkommandos und risikobasierte Agentenpolitik; autonome Buchung verlangt explizite wirksame Mandantenfreigabe | [Runtime](architecture/uix/universal-mask-runtime-status.md), [ADR-086](adr/adr-086-risk-based-autonomous-erp.md) |
| Qualität | Ein gemeinsamer Prüfstand für alle lokalen Agenten und Branches mit Sperre und Revisionsabgleich | [Prüfstand](quality-assurance/pruefstand-datenbank.md), [PR #324](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/324) |

Die Übersicht beschreibt integrierte Lieferungen, keine vollständige Abnahme. Insbesondere bleiben fachliche Browser-Abnahmen, offene Zahlungsverkehrsreste (u. a. Skonto-Freigaben), der L3-Spiegelbetrieb und der Monatsabschluss eigene Freigabeschritte. Historische Kennzahlen werden nicht als aktuelle Messung ausgegeben.

### Quellen und Einstieg

| Thema | Dokumentation |
| --- | --- |
| Entwicklung | [AGENTS.md](../AGENTS.md) · [Lokales Setup](entwickler/lokales-setup.md) · [Agent Ops](agent-ops/README.md) |
| Architektur | [Architekturindex](architecture/index.md) · [arc42](architecture/arc42/01-einfuehrung.md) · [C4 Kontext](architecture/views/c4-01-system-context.md) · [C4 Container](architecture/views/c4-02-containers.md) |
| Entscheidungen | [ADRs](adr/README.md) · [Stakeholder](architecture/views/stakeholder-concerns.md) · [Viewpoints](architecture/views/viewpoint-catalog.md) · [Enterprise-Landkarte](architecture/views/enterprise-landscape.md) |
| Agenten | [Agent-Handbuch](agent-handbuch/index.md) (generiert) · [Studio-Bedienwege](design/uix-anwender-bedienwege.md) · [Launchpad](design/launchpad-spaces.md) · [Informationshierarchie](design/launchpad-informationshierarchie.md) |
| Projektstand | [Process Kernel](architecture/process-kernel/STATUS.md) · [Workboard](agent-ops/active-workboard.md) · [Offene Lücken](project-context/open-gaps-and-known-issues.md) · [Gap-Hub](gap/README.md) · [Fahrplan](roadmap/fahrplan-verkaufsprodukt.md) |
| Sicherheit & Betrieb | [Dependency-Gate](adr/adr-071-security-dependency-gate.md) · [Security-Status (15.09.)](quality-assurance/security-dependency-status-2026-09-15.md) · [Security-Policy](quality-assurance/security-dependency-policy-2026-09-15.md) · [Produktionsfreigabe](operations/production-readiness-runbook.md) |

## English

Users can now invoice posted delivery notes by customer and currency, request credits after invoice matching and trace raw materials to finished batches and customers. The customer file links quotes, orders and open items. The map previews local KML and GeoJSON layers. [Workflow changes (German)](benutzerhandbuch/release-notes.md)

VALEO is an integrated ERP for agricultural merchants and cooperatives. This page is the entry point for contributors and agents. The [documentation portal](index.md) provides role-based navigation. Detailed source documents may be in German.

### Current development status (26 December 2026)

| Area | Integrated in main | Further reading |
| --- | --- | --- |
| Purchasing and sales | DocFlow document chains, combined invoices from multiple sources, corrections to price and quantity before posting | [Document screens](design/belegmaske-varianten-masterplan.md), [Purchasing acceptance](abnahme/domaenen/einkauf.md) |
| Direct delivery | Confirmation without warehouse receipt, cost of goods sold against goods received/invoice received (GR/IR), invoice clearing and reconciliation by reporting date; Studio worklist | [GR/IR design](specs/finanz/z2-referenzanalyse-we-re.md), [PR #322](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/322) |
| Payments | Bank matching with ledger postings and open-item clearing, payment run bank confirmation, reversal of clearing entries | [Bank reconciliation](specs/finanz/bankabgleich-bucht-z3.md), [Consolidation plan](specs/finanz/zahlungsverkehr-bestand-gap.md) |
| AI & Studio | Versioned screens, domain commands and risk-based agent policy; autonomous posting requires explicit effective tenant approval | [Runtime](architecture/uix/universal-mask-runtime-status.md), [ADR-086](adr/adr-086-risk-based-autonomous-erp.md) |
| Quality | One shared test database across local agents and branches, with locking and revision alignment | [Test environment](quality-assurance/pruefstand-datenbank.md), [PR #324](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/324) |

This overview records integrated changes, not full acceptance. Browser-based business validation, remaining payment gaps (including cash discount approvals), the L3 parallel run and month-end closing remain separate acceptance steps. Historical metrics are not presented as current measurements.

### Sources and starting points

| Topic | Documentation |
| --- | --- |
| Development | [AGENTS.md](../AGENTS.md) · [Local setup](entwickler/lokales-setup.md) · [Agent Ops](agent-ops/README.md) |
| Architecture | [Architecture index](architecture/index.md) · [arc42](architecture/arc42/01-einfuehrung.md) · [C4 context](architecture/views/c4-01-system-context.md) · [C4 containers](architecture/views/c4-02-containers.md) |
| Decisions | [ADRs](adr/README.md) · [Stakeholders](architecture/views/stakeholder-concerns.md) · [Viewpoints](architecture/views/viewpoint-catalog.md) · [Enterprise landscape](architecture/views/enterprise-landscape.md) |
| Agents | [Agent handbook](agent-handbuch/index.md) (generated) · [Studio workflows](design/uix-anwender-bedienwege.md) · [Launchpad](design/launchpad-spaces.md) · [Information hierarchy](design/launchpad-informationshierarchie.md) |
| Project status | [Process Kernel](architecture/process-kernel/STATUS.md) · [Workboard](agent-ops/active-workboard.md) · [Open gaps](project-context/open-gaps-and-known-issues.md) · [Gap hub](gap/README.md) · [Roadmap](roadmap/fahrplan-verkaufsprodukt.md) |
| Security & operations | [Dependency gate](adr/adr-071-security-dependency-gate.md) · [Security status (15 September)](quality-assurance/security-dependency-status-2026-09-15.md) · [Security policy](quality-assurance/security-dependency-policy-2026-09-15.md) · [Production readiness](operations/production-readiness-runbook.md) |
