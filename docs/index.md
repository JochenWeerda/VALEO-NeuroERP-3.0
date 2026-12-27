---
title: VALEO NeuroERP 3.0 – Dokumentation
type: explanation
audience: [endnutzer, tenant-admin, betrieb, entwickler, integrator, ki-agent]
owner: Cursor
status: aktiv
last_reviewed: 2026-12-08
version: 3.1.0
---

# VALEO NeuroERP 3.0 – Dokumentation

Willkommen in der zentralen Dokumentation für VALEO NeuroERP 3.0 — das
Multi-Mandanten-ERP für Agrar-, Landhandels- und Handelsunternehmen.

Diese Site ist nach dem [Diátaxis](https://diataxis.fr/)-Prinzip aufgebaut:
Lernen (Tutorials), Aufgaben (How-to), Nachschlagen (Reference) und Verstehen
(Explanation). Grundlage ist das
[Dokumentationskonzept](dokumentation/dokumentationskonzept.md).

[Deutsch](#deutsch) · [English](#english)

## Deutsch

Seit Dezember können Anwender gebuchte Lieferscheine je Kunde und Währung fakturieren, Rückforderungen aus dem Rechnungsabgleich ableiten und Rohwaren bis zum Abnehmer einer Fertigcharge verfolgen. Die Kundenakte verbindet Angebote, Aufträge und offene Posten. Die Info-Karte zeigt lokale KML- und GeoJSON-Ebenen. [Änderungen und Arbeitsabläufe](benutzerhandbuch/release-notes.md)

Aktueller Entwicklungsstand, Lieferungen und offene Abnahmen: [Projektübersicht](README.md). Für den L3-Spiegelbetrieb, On-Premises und später SaaS gilt der [Fahrplan](roadmap/fahrplan-verkaufsprodukt.md). Die Freigabe erfolgt pro vollständiger Prozesskette, nicht allein anhand der Zahl vorhandener Masken.

### Wohin möchten Sie?

| Sie sind … | Starten Sie hier |
|---|---|
| Sachbearbeiter:in (Annahme, Verkauf, Lager, FiBu) | [Benutzerhandbuch](benutzerhandbuch/index.md) |
| Mandanten- oder System-Admin | [Administration & Betrieb](admin/index.md) |
| Entwickler:in | [Entwicklerdokumentation](entwickler/index.md) |
| Integrator:in / Partner | [Schnittstellen](schnittstellen/index.md) |
| KI-Agent (Hermes & Co.) | [Agent-Dokumentation](agent-docs/index.md) · [Agent-Handbuch](agent-handbuch/index.md) (generiert) |
| Compliance / Audit | [Compliance](compliance/index.md) |
| Nachschlagen (Masken, Datenmodell, Glossar) | [Referenz](referenz/index.md) |

### Grundlagen

- [Dokumentationskonzept](dokumentation/dokumentationskonzept.md) — Ziele,
  Beteiligte, Versionierung, Governance.
- [Frontmatter-Standard](dokumentation/frontmatter-standard.md) — verbindliche
  Metadaten je Seite.

!!! note "Historischer Migrationsstand (26.06.2026)"
    Bulk-Migration abgeschlossen (`DOC-MIGRATION-001…009`, Stand 2026-06-26).
    Code-Inventare (Endpoints, Services, Migrationen) werden per Generator gepflegt.
    Altbestände liegen unter `docs/_internal/archive/`; Lieferstand siehe
    [Process Kernel STATUS](architecture/process-kernel/STATUS.md) und
    [Migrationsplan](dokumentation/migrationsplan.md).

## English

Users can now invoice posted delivery notes by customer and currency, request credits after invoice matching and trace raw materials to finished batches and customers. The customer file links quotes, orders and open items. The map previews local KML and GeoJSON layers. [Workflow changes (German)](benutzerhandbuch/release-notes.md)

VALEO NeuroERP is a multi-tenant ERP for agricultural merchants and cooperatives. This portal organizes documentation according to the Diátaxis framework: tutorials, how-to guides, reference and explanation. The detailed guides may be in German.

See the [current development overview](README.md#english) for recent deliveries and outstanding acceptance, and the [roadmap](roadmap/fahrplan-verkaufsprodukt.md) for the planned L3 parallel run, on-premises deployment and later SaaS. Acceptance is based on complete business workflows, not the number of screens.

### Where to start

| Audience | Documentation |
| --- | --- |
| Business users | [User guide](benutzerhandbuch/index.md) |
| Tenant and system administrators | [Administration and operations](admin/index.md) |
| Developers | [Developer guide](entwickler/index.md) · [Local setup](entwickler/lokales-setup.md#english) |
| Integrators and partners | [Integrations](schnittstellen/index.md) |
| AI agents | [Agent documentation](agent-docs/index.md) · [Generated agent handbook](agent-handbuch/index.md) |
| Compliance and audit | [Compliance](compliance/index.md) |
| Reference | [Screens, data model and glossary](referenz/index.md) |

### Documentation practice

- [Documentation concept](dokumentation/dokumentationskonzept.md): governance, versioning and ownership.
- [Frontmatter standard](dokumentation/frontmatter-standard.md): page metadata.
- [Process Kernel status](architecture/process-kernel/STATUS.md): delivery evidence and dated measurements.
- [Production readiness](operations/production-readiness-runbook.md): separate release and operational approval gates.
