# VALEO NeuroERP 3.0

**Hybrid Enterprise Intelligence – Open-Source-ERP für Landhandel und Agrargenossenschaften.**  
**Hybrid Enterprise Intelligence – open-source ERP for agricultural merchants and cooperatives.**

[Deutsch](#deutsch) · [English](#english) · [Dokumentation / Documentation](docs/index.md) · [MIT License](LICENSE)

## Deutsch

Seit Dezember können Anwender gebuchte Lieferscheine je Kunde und Währung fakturieren, Rückforderungen aus dem Rechnungsabgleich ableiten und Rohwaren bis zum Abnehmer einer Fertigcharge verfolgen. Die Kundenakte verbindet Angebote, Aufträge und offene Posten. Die Info-Karte zeigt lokale KML- und GeoJSON-Ebenen. [Änderungen und Arbeitsabläufe](docs/benutzerhandbuch/release-notes.md)

VALEO verbindet die Warenwirtschaft des Agrarhandels mit Finanzbuchhaltung und kontrollierter KI-Automatisierung. Geschäftsbelege, Warenbewegungen und Buchungen sind über gemeinsame Fachprozesse miteinander verbunden.

### Mensch, KI und Automatisierung – eine gemeinsame Handlungsebene

Menschliche Erfahrung, Intuition und Urteilsvermögen ergänzen die Analysefähigkeit von KI-Agenten und die Zuverlässigkeit regelbasierter Automatisierung. Alle greifen auf gemeinsame Fachkommandos zu, soweit integriert. Rollen, Mandantengrenzen und risikobasierte Kontrollen bestimmen die zulässigen Aktionen. Agenten können Vorschläge prüfen und Einwände erheben; formale Pflichtfreigaben bleiben unabhängigen berechtigten Menschen vorbehalten. Autonome Routineaktionen erfordern eine wirksame Mandantenpolitik, menschliche Delegation und Qualitätsnachweise.

[Innovationsprofil, Architektur und Demonstrationskonzept](docs/project-context/hybrid-enterprise-intelligence.md) · [Autonomie-Governance (ADR-086)](docs/adr/adr-086-risk-based-autonomous-erp.md)

### Anwendungen

| Bereich | Funktionen |
| --- | --- |
| Agrarhandel | Kontrakte, Ernteannahme, Waage, Qualitätsbewertung, Abrechnung |
| Einkauf & Verkauf | Angebote, Bestellungen, Aufträge, Teil- und Direktlieferungen, Rechnungen, Gutschriften |
| Lager & Logistik | Chargen, Bestandsbewegungen, Kommissionierung, Touren und Fuhrpark |
| Finanzen | Haupt- und Nebenbuch, offene Posten, Zahlungsverkehr, Bankabgleich, Steuern, DATEV-Schnittstelle |
| Unternehmensorganisation | CRM, Stammdaten, Dokumente, Personal und Auswertungen |

Der Funktionsumfang wird schrittweise integriert und fachlich abgenommen.

### Eine Plattform für Menschen und KI

- **DocFlow:** verknüpfte Belege mit Positionsbezug, Restmengen und nachvollziehbaren Korrekturen.
- **Studio:** versionierte, deklarative Oberflächen für gemeinsame Bedienmuster.
- **Fachkommandos:** gemeinsame Geschäftslogik für UI, REST, CLI und MCP, soweit der jeweilige Prozess integriert ist.
- **Kontrollierte Autonomie:** Rollen, Mandantengrenzen, risikobasierte Freigaben und Auditprotokolle.

### Einstieg

[Benutzerhandbuch](docs/benutzerhandbuch/index.md) · [Entwicklung](docs/entwickler/index.md) · [Betrieb](docs/admin/index.md) · [Schnittstellen](docs/schnittstellen/index.md)

Für die lokale Entwicklung werden Python 3.11, Node.js mit Corepack/pnpm und PostgreSQL verwendet. Die [Entwicklerdokumentation](docs/entwickler/index.md), [.env-Vorlage](.env.example) und der [Compose-Entwicklungsstack](docker-compose.dev.yml) beschreiben die Konfiguration. Vor Beiträgen sind [AGENTS.md](AGENTS.md) und die [Prüfstandregeln](docs/quality-assurance/pruefstand-datenbank.md) zu beachten.

### Projektstatus

VALEO ist in aktiver Entwicklung. Ein integrierter Workflow ist noch keine fachliche oder betriebliche Freigabe. Der [Fahrplan](docs/roadmap/fahrplan-verkaufsprodukt.md), die [Abnahmen](docs/abnahme/domaenen/einkauf.md) und der [aktuelle Überblick](docs/README.md) unterscheiden Umsetzung und Nachweis. GoBD-relevante Kontrollen sind Teil der Entwicklung; die Software allein ersetzt keine Prüfung des tatsächlichen Betriebsverfahrens.

## English

Users can now invoice posted delivery notes by customer and currency, request credits after invoice matching and trace raw materials to finished batches and customers. The customer file links quotes, orders and open items. The map previews local KML and GeoJSON layers. [Workflow changes (German)](docs/benutzerhandbuch/release-notes.md)

VALEO connects agricultural trade and inventory operations with accounting and governed AI automation. Business documents, goods movements and financial postings are linked through shared domain processes.

### Human experience, AI and automation – one shared action layer

Human experience, intuition and judgement complement AI analysis and reliable rule-based automation. All use shared domain commands where integrated. Roles, tenant boundaries and risk-based controls govern permitted actions. Agents can review proposals and raise objections; formal mandatory approvals remain with independent authorized humans. Autonomous routine execution requires an effective tenant policy, human delegation and quality evidence.

[Innovation profile, architecture and demonstration plan](docs/project-context/hybrid-enterprise-intelligence.md) · [Autonomy governance (ADR-086)](docs/adr/adr-086-risk-based-autonomous-erp.md)

### Applications

| Area | Capabilities |
| --- | --- |
| Agricultural trade | Contracts, harvest intake, weighing, quality assessment and settlement |
| Purchasing & sales | Quotes, purchase and sales orders, partial and direct deliveries, invoices and credit notes |
| Inventory & logistics | Lots, stock movements, picking, transport and fleet |
| Finance | General and subsidiary ledgers, open items, payments, bank reconciliation, taxes and DATEV integration |
| Business organization | CRM, master data, documents, human resources and reporting |

Capabilities are integrated and validated incrementally.

### One platform for people and AI

- **DocFlow:** linked documents with line-level references, remaining quantities and traceable corrections.
- **Studio:** versioned, declarative screens with shared interaction patterns.
- **Domain commands:** shared business logic for UI, REST, CLI and MCP where the workflow is integrated.
- **Governed autonomy:** roles, tenant boundaries, risk-based approvals and audit logs.

### Getting started

[User guide](docs/benutzerhandbuch/index.md) · [Development](docs/entwickler/index.md) · [Operations](docs/admin/index.md) · [Integrations](docs/schnittstellen/index.md)

Local development uses Python 3.11, Node.js with Corepack/pnpm and PostgreSQL. See the [developer documentation](docs/entwickler/index.md), [.env template](.env.example) and [development Compose stack](docker-compose.dev.yml) for configuration. See [AGENTS.md](AGENTS.md) and the [shared test environment rules](docs/quality-assurance/pruefstand-datenbank.md) before contributing.

### Project status

VALEO is in active development. Integration does not imply business or production approval. The [roadmap](docs/roadmap/fahrplan-verkaufsprodukt.md), [purchasing acceptance sheet](docs/abnahme/domaenen/einkauf.md) and [current overview](docs/README.md) distinguish implementation from evidence. The project incorporates controls relevant to German GoBD requirements; the software alone does not establish compliance for an actual deployment.

---

[Sicherheit / Security](SECURITY.md) · [MIT-Lizenz / MIT License](LICENSE)
