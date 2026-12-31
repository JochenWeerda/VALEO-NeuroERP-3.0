---
title: Fahrplan bis zum Verkaufsprodukt
type: reference
audience: [management, produkt, agent, entwickler]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-22
version: 1.1.0
description: Verbindlicher Gesamtfahrplan der VALEO NeuroERP Suite - Meilensteine M0 bis M8 mit messbarer Abnahme, Arbeitsteilung der Agenten und Koordinationsregeln.
---

# Fahrplan VALEO NeuroERP 3.0 bis zum Verkaufsprodukt

[Fütterungsberatung und Rationsoptimierung – UML, Abhängigkeiten und Abnahme](../specs/feeding/gesamtmodell.md)

Dieser Fahrplan ist die eine Stelle, an der Reihenfolge, Abnahmekriterien und Arbeitsteilung stehen.
Das [Workboard](../agent-ops/active-workboard.md) führt die einzelnen Arbeitsschritte; jeder Eintrag dort
nennt die Meilenstein-ID aus diesem Dokument.

## Entscheidungen des Nutzers (15.11.2026)

- **Umfang 1.0:** alle Domänen.
- **Betrieb in drei Stufen:** (1) eigener Server, praxisnaher Testbetrieb, Vorgänge aus L3 werden gespiegelt,
  um zu sehen, ob alle Prozesse 1:1 abgedeckt sind → (2) On-Premises beim Kunden → (3) gehostetes SaaS.
- **Termin:** kriteriengetrieben, keine Kalenderzusagen.
- **Finanzen:** vollständige Fibu (führendes Hauptbuch); DATEV ist Schnittstelle.

## Iststand (main `2338578d0`, 15.11.2026)

| Bereich | Messwert | Quelle |
|---|---|---|
| Backend-Suite | 28.497 bestanden; PR-Checks und Sonar grün | `docs/agent-ops/handshakes/` (Codex, 15.11.) |
| CI auf main | rot: CI/CD Pipeline, Quality Gate `qg:push:main`, E2E Full UAT, Runtime API Sweep | `gh run list --branch main` |
| Masken | handgebaut 3, Altmuster 15, Aktionen nicht deklariert 293, nicht verfügbar 24, ohne CLI 6; 98 `*-legacy.tsx` | `config/mask_studio_ratchet.json` |
| BELEG-052 | Auftrag, Lieferschein, Gutschrift in main; Kontrakt, Rechnung (2a/2b), Einkauf (3a/3b) auf Branches; 19 Leser der Übergangssicht | `tests/test_sicht_auftraege_ratsche.py` |
| Altlast Code | `compat.py` 3.312 Zeilen, 13 Godfiles | `config/godfile_baseline.json` |
| Domänenreife | hoch: Verkauf, CRM, Lager, Agrar, Logistik, Kontrakte; mittel: Fibu, Compliance, POS, Portal; dünn: KI/MCP | `docs/gap/executive-summary-20261007.md` |
| Fibu-Lücken | Journal, Periodensteuerung, Kassen-/Tagesabschluss, Bankabgleich, Mahnwesen dreifach, DATEV-Automatikkonten | `docs/project-context/open-gaps-and-known-issues.md` |
| Betrieb | Compose, Helm, Monitoring vorhanden; kein Restore-Nachweis, kein Mandanten-Anlageweg, Vorgabepasswörter in Staging | `GO-LIVE-CHECKLIST.md` |
| Produkt | kein Lizenz-/Preismodell, keine AVV/TOM/AGB/SLA, kein Demo-Mandant, kein L3-Importwerkzeug | Bestandsaufnahme 15.11. |
| Koordination | rund 125 Workboard-Einträge nicht abgeschlossen, viele veraltet; Workboard 2,3 MB | Workboard |

In M0 zu klären: Stand ZUGFeRD, tatsächlicher Schalter der Agent-Schreibfreigabe, Mandanten-Anlageweg.

## Qualitätsmaßstab: Referenz-ERP (Vorgabe des Nutzers, 15.11.2026)

Grundlage ist der Architekturvergleich VALEO gegen ERPNext, metasfresh und Open Mercato vom 15.11.2026.

- VALEO behält seine KI-native Architektur: eine Fachaktion für Maske, REST, CLI und MCP, DocFlow als Belegspeicher,
  risikobasierte Agentenfreigaben.
- Die fachliche Prozessreife etablierter ERP-Systeme ist der Maßstab für die Abnahme. ERPNext dient als Referenz für
  Finanzbuchhaltung, Bestandsführung und Bewertung; metasfresh für Beschaffung, Kontrakte, Logistik und Qualität;
  Open Mercato für Agenten-Skills, Werkzeugverträge und Freigaben.
- Der Hebel liegt in der Zuverlässigkeit der vorhandenen Module, nicht in weiteren Modulen.
- Abgenommen wird an vollständigen Belegketten, nicht an Einzelfunktionen. Strukturelle Abdeckung (Katalog, Ratsche)
  ersetzt keine Ende-zu-Ende-Abnahme mit Browser und Datenbank.
- Fremder Code wird nicht übernommen, bevor Lizenz, Abhängigkeiten und Folgen geprüft sind.

### Referenzketten (Pflichtfälle der Abnahme)

| Kette | Referenz | Prüfschwerpunkt | Meilenstein |
|---|---|---|---|
| Bestellung → Wareneingang → Eingangsrechnung | ERPNext | Drei-Wege-Abgleich, Preis- und Mengenabweichung, Zwischenkonto | M1, M3 |
| Auftrag → Teillieferung → Rechnung | ERPNext, metasfresh | Restmengen, Storno, Belegbezüge je Position | M1 |
| Hauptbuch, Nebenbuch, offene Posten | ERPNext | Buchungsgleichheit, Abstimmung, Zahlungszuordnung | M3 |
| Lager und Warenbewertung | ERPNext, metasfresh | Menge, Wert und Quellbeleg abstimmbar; Korrektur, Rückdatierung, Umbuchung, Charge | M3, M4 |
| Getreideannahme und Abrechnung | VALEO-Fachmodell | Waage, Feuchte, Besatz, Schwund, Kontrakt, Fremdware, Silovermischung | M4 |
| Agentenaktion | Open Mercato | Rechte, Freigabe, Idempotenz, Protokoll | Strang A |
| Kontrakt, Tour und Kommissionierung, Qualität | metasfresh | Teilabrufe, Mengenbindung, Picklisten, Sperrung und Freigabe | M4 |

Musterfall für M4 und M6: ein Kontrakt über 500 t Getreide mit mehreren Teilanlieferungen, Qualitätsabzügen,
Rechnungsabweichung und späterer Korrektur, vollständig durchgebucht.

### Arbeitspaket VALEO-ERP-REFERENCE-AUDIT-001 (offen, noch nicht vergeben)

Lesendes, datei- und testgenaues Gap-Audit gegen die drei Referenzsysteme. Ergebnis unter
`docs/architecture/erp-reference-audit/`: Zusammenfassung, Gap-Matrix je Domäne, Finanz-, Lieferketten- und
Studio/KI-Audit, priorisierte Umsetzungsliste mit den zehn kleinsten Maßnahmen größten Nutzens. Keine Änderung an
Code oder Schema; Code und reproduzierbare Tests zählen mehr als Dokumentation. Das Audit speist die Abnahmeblätter
aus M4 und die Integritätspunkte aus M3.

## Meilensteine

Die Reihenfolge bildet die Abhängigkeit ab. Ein Meilenstein gilt erst mit seiner Abnahme als erreicht.

### M0 Ordnung und grüne Basis

- main vollständig grün: die vier roten Workflows diagnostizieren und beheben.
- Workboard: veraltete Claims schließen, erledigte Einträge nach `docs/agent-ops/archive/` auslagern,
  Statuswörter festlegen (`offen`, `reserviert`, `in Arbeit`, `abgeschlossen`, `verworfen`).
- Gemergte Arbeitsbäume und Branches entfernen.
- **Abnahme:** `gh run list --branch main` ohne rote Läufe; Workboard unter 300 KB; jeder offene Eintrag trägt eine Meilenstein-ID.

### M1 BELEG-052: DocFlow einziger Belegspeicher

- Pull Requests in fester Reihenfolge: Kontrakt → Rechnung 2a → 2b → Einkauf 3a → 3b.
- Alte Gutschrifttabellen entfernen; Übergangssichten abbauen; Alttabellen per Migration entfernen.
- Fachreste: Bestellung versenden, Rechnungsprüfung, ZUGFeRD aus DocFlow, DocFlow-Akteur als lokaler Nutzer.
- **Abnahme:** Ratsche der Sicht-Leser bei 0; Ratsche „Schreiber in Altspeicher“ bei 0; keine alten Belegrouter mehr.

### M2 Alle Masken in Studio-Qualität

- Ratschen auf null: handgebaut, Altmuster (Annahme und Waage als Familie mit Varianten), Aktionen nicht verfügbar,
  nicht deklariert, ohne CLI. Legacy-Seiten entfernen oder ersetzen. `compat.py` auflösen.
- **Abnahme:** `python scripts/mask_studio_inventory.py --check` mit leerer Baseline; je Maske Abnahme nach
  `docs/architecture/studio-release-standard.md`.

### M3 Vollständige Fibu

- Integrität: Journal, Periodensteuerung für alle Schreiber, echter Kassen-/Tagesabschluss, Bankabgleich mit Nachweis.
- Ein Mahnweg statt drei; offene Posten; Zahlungsverkehr.
- Hauptbuch: Saldenvortrag, Jahresabschluss (Bilanz, GuV), UStVA mit ELSTER, Anlagenbuchhaltung.
- DATEV-Export als Schnittstelle (Automatikkonten geprüft, keine doppelte Steuer).
- GoBD-Verfahrensdokumentation.
- Kasse nach [ADR-FIN-CASH-001](../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md) (Vorgabe 22.12.2026): Geldtransit
  zweistufig mit Referenz (GT-01 bis GT-04), Karte auf eigenem Verrechnungskonto (FIBU-03), SKR03/SKR04 (FIBU-01),
  keine Doppelumsätze (FIBU-02), Kassenabschluss und Stornoprotokoll, Verfahrensdokumentation Kasse (GOBD-01/02).
- **Abnahme:** ein Musterjahr mit Monats- und Jahresabschluss läuft durch; Summen- und Saldenliste stimmt mit dem
  Journal überein. Externe Tore: Abnahme durch den Steuerberater (GOBD-04), wahlweise Softwaretestat.

### M4 Domänenabnahme für alle Domänen

- Je Domäne ein Abnahmeblatt: Prozessliste aus der L3-Referenz, Maskenabnahme, keine Demo- oder Festwerte,
  Rollen geprüft.
- Reihenfolge: zuerst alles, was im L3-Betrieb genutzt wird (Verkauf, Einkauf, Lager, Annahme/Waage, Kontrakte,
  Strecke, Produktion/Mühle, Logistik, CRM), dann POS/TSE, Portal, Personal, Compliance/EUDR, Fütterung,
  Ackerschlagkartei, KI/MCP.
- **Abnahme:** Reifematrix unter `docs/gap/` neu erhoben, alle Zeilen „hoch“; Lückenliste ohne P0 und P1.

### M5 Betriebsreife Stufe 1 (eigener Server)

- Produktions-Compose ohne Vorgabepasswörter und ohne Dev-Token; Geheimnisse rotiert.
- Sicherung mit nachgewiesenem Restore; Überwachung und Alarme im Betrieb; Update-Verfahren mit Migration.
- Mandanten-Anlageweg (Mandant, Keycloak, RLS, Erstdaten) als ein Kommando.
- Übernahme aus L3: Kunden, Lieferanten, Artikel, Preise, Kontrakte, Bestände, offene Posten, Saldenvortrag.
- Agent-Schreibfreigabe: Entwicklungsschalter schließen; Autonomie nur über die Politik nach ADR-086 je Mandant.
- **Abnahme:** Neuinstallation aus dem Repo auf leerem Server nach Handbuch; Restore-Probe protokolliert.

### M6 Spiegelbetrieb (Stufe 1)

- Start, sobald M1, die Integritätspunkte aus M3, M5 und der im L3-Betrieb genutzte Teil von M4 stehen.
  Die übrigen Domänen laufen parallel weiter.
- Jeder L3-Vorgang wird in VALEO nachvollzogen. Abgleich täglich (Belege, Beträge, Bestände) und monatlich
  (offene Posten, Journal, UStVA-Werte). Jede Abweichung wird ein Workboard-Eintrag.
- Hardware-Tore: Waage, MDE, Tankanlage, TSE (KASSE-04). Für die Kasse gilt die Freigabeliste aus
  [ADR-FIN-CASH-001](../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md): echte zertifizierte TSE (TSE-01 bis
  TSE-04), rechtskonforme Belegausgabe auf Papier oder digital (BON-01 bis BON-04; ein Thermobondrucker ist kein
  Tor), mandantenspezifische steuerfachliche Abnahme (ABN-01). Kein Produktivbetrieb ohne eingerichtete TSE.
- **Abnahme:** ein voller Monat einschließlich Monatsabschluss ohne ungeklärte Abweichung; Ernteannahme als Lastprobe.
  Danach Ablösung von L3.

### M7 Verkaufsprodukt On-Premises (Stufe 2)

- Installationspaket, Update-Verfahren, Fernwartungskonzept, Installations- und Betriebshandbuch.
- Modul- und Lizenzsteuerung auf `app/core/module_registry.py`; Preismodell.
- Unterlagen: AVV, TOM, Verarbeitungsverzeichnis, Löschkonzept, AGB, SLA, Supportprozess.
- Demo-Mandant, Schulungsunterlagen, In-App-Hilfe; Lasttest, Barrierefreiheitsbericht, SBOM, Penetrationstest.
- **Abnahme:** Installation bei einem fremden Betrieb durch eine Person, die nicht entwickelt hat.

### M8 SaaS (Stufe 3)

- Betrieb auf Helm/ArgoCD, Mandanten-Selbstanlage, Abo-Abrechnung, Rufbereitschaft, ISO-27001-Lücken geschlossen.
- **Abnahme:** zweiter Mandant produktiv auf derselben Instanz; Isolation durch Fremdtoken-Probe nachgewiesen.

### Strang A: Orchestrator und Trust & Autonomy (ab M2)

Ereignisgesteuerte Ausführung bestehender Fachprozesse und risikobasierte Agentenautonomie auf der vorhandenen
Freigabe-Engine, DocFlow und den vorhandenen Kommandowegen. Keine zweite ERP-Kernlogik. Der Strang blockiert M6 nicht.

### Strang B: Artikelmodell und Katalogquellen (ab 15.12.2026)

Nutzerentscheidung 15.12.2026 (Plan-Pakete 2.3/2.4): Artikelgruppe › Artikelvorlage › Handelsartikel › Charge in
der vorhandenen Artikeltabelle; Datenquellen- und Lizenzregister mit Catalog-Providern (BVL PSM-API, STV,
Bundessortenamt, EU-Sortenkatalog, LWK, Hersteller- und Lieferantenlisten, KI-Extraktion, GS1 optional). Fehlende
Datenrechte sperren nur die produktive Freischaltung einer Quelle, nicht die Entwicklung. Schritte K1–K6, A1–A4, S1:
`docs/adr/adr-artikelvarianten-katalogquellen-20261215.md`; Abnahme: `docs/abnahme/domaenen/stammdaten-artikel.md`.
Der Strang speist M6 (Artikelübernahme aus L3) und M7 (Ersteinrichtung mit Artikelvorschlägen).

Stand 16.12.2026: K1, A1, K2, A2a, A2b gemergt (#386–#390); K2 fachlich nachgeprüft (Fristen getrennt, Tag der
Abgabe maßgeblich). Nachtrag zur ADR (Punkte 27–32): Rechteklärungs-Register mit Rechtestatus und Nachweisen (R1),
Herstellerkatalog-Framework „Manufacturer Catalog Intelligence“ branchenneutral im Kern (K3), BSA-Sortendaten im
UPOV-Format als Open Data (K4), Artikeldokumente als Belegbeilage (D1). Folge: A3, R1, K3, K4, K5, D1, A4, S1, K6.
Verkaufsargument für M7: Ein neuer Mandant baut seinen Artikelstamm aus Herstellerkatalogen und eigenen
Lieferantenpreislisten auf, statt Tausende Artikel einzeln anzulegen.

## Arbeitsteilung

| Agent | Bahn |
|---|---|
| Claude | M1 vollständig; M3 Integrität und Hauptbuch; Migrationen und RLS; M5 Übernahme aus L3 |
| Codex | M0 CI; M2 Masken und Aktionsparität; Sicherheitsbefunde; M5 Laufzeit und Bereitstellung |
| Cursor (phasenweise) | abgeschlossene Pakete ohne Folgeabhängigkeit: M4-Abnahmeblätter, Benutzerhandbuch, UIX-Feinschliff, M7-Unterlagen |

Fällt ein Kontingent weg, darf kein anderer Strang stehen bleiben. Deshalb gilt:

- Jeder Workboard-Eintrag nennt Meilenstein-ID, Besitzer, Dateibesitz und Abnahme. Der Claim-Commit kommt zuerst.
- Bei Kontingentende: Resume-Paket nach `docs/agent-ops/resume-packet-template.md` unter
  `docs/agent-ops/handshakes/`, Eintrag zurück auf `offen`.
- Ein Claim ohne Commit seit sieben Tagen gilt als frei.
- Ein Ressourcenfenster: nur ein großer Testlauf oder Image-Bau gleichzeitig, im Workboard angemeldet.
- Ungemergte Migrationen kommen nie auf `valeo_neuro_erp` oder `valeo_probe`.
- Fortschritt wird an Ratschen und Abnahmen gemessen, nicht an Meldungen.

## Messung

| Meilenstein | Prüfung |
|---|---|
| M0 | `gh run list --branch main --limit 30`; `python scripts/check_baseline_integrity.py --base origin/main` |
| M1, M2 | Ratschentests; `python scripts/mask_studio_inventory.py --check`; `python scripts/generate_mask_family_versions.py --check`; `python scripts/generate_document_screen_versions.py --check` |
| Migrationen | Schema frisch (`python scripts/pruefstand_db.py`), Daten gewachsen in zurückgerollter Transaktion |
| M3 | Abschlusslauf des Musterjahrs als automatischer Test, dazu Sichtprüfung der Auswertungen |
| M5, M6 | Installations- und Restore-Protokoll; Abgleichsbericht L3 gegen VALEO je Tag und Monat |

## Risiken

- Alle Domänen plus vollständige Fibu ist der längste Weg. Der Spiegelbetrieb startet deshalb vor Abschluss von M4.
- Externe Tore liegen nicht in Agentenhand: Steuerberater, TSE, Waagen-Hardware, ELSTER-Zulassung, Penetrationstest.
- Die lokale Maschine ist der Engpass; schwere Läufe laufen strikt nacheinander.
