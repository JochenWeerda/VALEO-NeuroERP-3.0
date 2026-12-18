---
title: Hybrid Enterprise Intelligence – Projektprofil und Demonstrationskonzept
type: explanation
audience: [product, entwickler, qa]
owner: Projektleitung
status: aktiv
last_reviewed: 2026-12-16
version: 1.0.0
description: Zweisprachiges öffentliches Projektprofil, Governance und überprüfbare Infrastrukturziele.
---

# Hybrid Enterprise Intelligence

**Human experience. Artificial intelligence. Deterministic automation. Shared business capabilities. Governed collaboration.**

## Deutsch

VALEO ist ein MIT-lizenziertes, selbst hostbares ERP in Entwicklung. Die Innovation besteht in der gemeinsamen fachlichen Handlungsebene: Menschen, KI-Agenten und klassische Automatisierungen bedienen dieselben Fachkommandos über UI, REST, CLI oder MCP, soweit der jeweilige Prozess integriert ist. Erfahrung und Intuition des Menschen ergänzen die Analysefähigkeit der KI und die Reproduzierbarkeit von Regeln. Das Ziel ist keine unkontrollierte Agentenautonomie, sondern risikogerechte Arbeitsteilung.

```mermaid
flowchart TD
 H["Mensch: Erfahrung und Urteil"] --> C["Gemeinsame Fachkommandos"]
 A["KI-Agent: Analyse und Vorschlag"] --> C
 R["Automatisierung: Regeln"] --> C
 C --> P["Rollen, Mandant, Risiko, Delegation"]
 P -->|Pflichtfreigabe| F["Unabhängige menschliche Freigabe"]
 P -->|Zulässige Routine| D["Fachliche Validierung und Ausführung"]
 F --> D
 D --> L["DocFlow, Warenwirtschaft, Buchhaltung"]
 D --> E["Audit und Qualitätsnachweis"]
 E --> H
```

**Sicherheitsgrenze:** Gemäß [ADR-086](../adr/adr-086-risk-based-autonomous-erp.md) dürfen Agenten niemals formale Freigaben erteilen. Sie können prüfen, empfehlen und Einwände erheben. Autonomes Ausführen zulässiger Routineaktionen setzt eine wirksam freigegebene Mandantenpolitik, menschlich delegierte Rechte, ausreichende Qualitätsnachweise und bestandene deterministische Prüfungen voraus. Pflichtfreigaben bleiben unabhängigen berechtigten Menschen vorbehalten; ein technisches Konto kann sie nicht ersetzen. Ein Agenteneinwand oder Prüferausfall führt zur menschlichen Prüfung. Die Architekturentscheidung ist keine pauschale Betriebsfreigabe.

### Synthetischer Demonstrationsfall: 500 t Getreide

Dieser Fall ist ein **Abnahmeplan**, keine Behauptung über bereits vollständig vorführbare Abläufe. Er orientiert sich am [Fahrplan M0–M8](../roadmap/fahrplan-verkaufsprodukt.md).

| Schritt | Zusammenarbeit | Erwarteter Nachweis |
|---|---|---|
| Kontrakt über 500 t | Mensch vereinbart Konditionen; KI weist auf Abweichungen hin | Kontrakt, Preis, Rollenprotokoll |
| Teilanlieferung, Waage, Feuchte/Besatz | Automatisierung erfasst und berechnet nach freigegebenen Regeln; Mensch bewertet Sonderfälle | Waagedaten, Qualitätsparameter, Restmenge |
| Abrechnung | KI erklärt Preis-/Mengenabweichungen; Fachlogik validiert; ggf. berechtigter Mensch gibt frei | Belegkette, unabhängige Freigabe |
| Buchung | Mensch oder ausdrücklich delegierter Agent führt zulässige Routine über dieselbe Fachaktion aus | Hauptbuch, Quellbeleg, Audit |
| Korrektur | Mensch entscheidet bei kritischen Abweichungen; KI prüft Auswirkungen | Nachvollziehbare Korrektur, Abstimmung |

Negativfälle: fehlende Delegation, nicht freigegebene Mandantenpolitik, fremder Mandant, Selbstfreigabe, Agenteneinwand, Ausfall des Prüfagenten und doppelte Ausführung. Erwartet: keine unzulässige Buchung, kein Mandantenübergriff, nachvollziehbare Ablehnung und keine doppelte Geschäftswirkung. Ergebnisse sind je Revision, Test-ID und CI-Lauf zu belegen.

### Nachweise und Grenzen

- [Lizenz](../../LICENSE), [README](../../README.md), [Entwicklungsstand vom 08.12.2026](../README.md), [ADR-086](../adr/adr-086-risk-based-autonomous-erp.md), [Abnahmeroadmap](../roadmap/fahrplan-verkaufsprodukt.md).
- Historischer Entwicklungsbericht 15.11.2026: 28.497 bestandene Backend-Tests laut Roadmap; keine aktuelle Vollsuite-Messung.
- Aktuelle CI-Läufe: [GitHub Actions](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions). Ein grüner Einzelworkflow ersetzt keine fachliche Gesamtfreigabe.
- Offene Nachweise: frische Installation mit reproduzierbarer Anleitung, aktuelle Vollsuite mit Revision und Umfang, Browser-Screenshots mit synthetischen Daten, ausgeführter Demo-Fall samt Negativfällen, Ressourcenmessung und Betriebsabnahme.

### Infrastruktur und vorgeschlagene Förderziele

Gesucht wird eine zwölfmonatige Infrastrukturpartnerschaft für offene Entwicklung, Tests und Demo: bevorzugt 16 vCPU, 64 GB RAM und 500 GB Speicher, Linux/Docker, optional bedarfsgerechte Erweiterung. Dies ist eine beantragte Zielgröße, keine gemessene Mindestanforderung und keine Zusage. Kleinere Einstiegskonfigurationen sind willkommen.

Vorgeschlagene Ergebnisse nach Bereitstellung: dokumentiertes Setup (30 Tage), reproduzierbare Integrationstests (60 Tage), öffentliche Demo und technischer Erfahrungsbericht (90 Tage), Qualitäts- und Ressourcenbericht (180 Tage), Jahresbericht (365 Tage). Termine sind Zielwerte, keine verbindliche Zusage. Nur synthetische Daten in der öffentlichen Demo; kommerzielle Kundenworkloads bleiben getrennt. CI-Runner für öffentliche PRs werden nicht auf persistenten Demo-Systemen mit Secrets betrieben. Der gemeinsame Prüfstand und die Ressourcenregeln aus [AGENTS.md](../../AGENTS.md) bleiben verbindlich. Sponsorennennung nur nach Vereinbarung, kein bestehendes Sponsoring behauptet.

## English

VALEO is an MIT-licensed, self-hostable ERP in active development. Its architectural innovation is a shared business-action layer for human users, AI agents and deterministic automation through UI, REST, CLI and MCP where integrated. Human experience, intuition and judgement complement AI analysis and predictable rule-based execution.

The same risk policy governs business actions irrespective of interface. Under [ADR-086](../adr/adr-086-risk-based-autonomous-erp.md), agents may propose, review and object, but never formally approve. Autonomous routine execution requires explicit tenant policy approval, human delegation, quality evidence and deterministic checks. Mandatory independent approval remains human. This is a governed architecture, not a claim of full production readiness.

The proposed public demonstration uses a synthetic 500-tonne grain contract, partial deliveries, weighing, quality assessment, settlement, ledger posting and correction. Negative cases cover unauthorized actions, cross-tenant access, missing policy/delegation, self-approval, reviewer objection/failure and duplicate execution. The demonstration remains an acceptance plan until evidenced by versioned test results and browser validation.

We seek a twelve-month infrastructure partnership for open development, reproducible testing and a public synthetic-data demo, preferably 16 vCPUs, 64 GB RAM and 500 GB storage with a smaller starting configuration acceptable. This is a requested configuration rather than a measured minimum. Commercial customer workloads remain separate. Proposed public outcomes include installation documentation, test evidence, a demonstration and periodic resource/quality reports. Any sponsor acknowledgement is subject to agreement.

Evidence: [MIT license](../../LICENSE), [development overview](../README.md), [roadmap](../roadmap/fahrplan-verkaufsprodukt.md), [ADR-086](../adr/adr-086-risk-based-autonomous-erp.md), [CI](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions). Historical test counts must not be represented as current measurements.
