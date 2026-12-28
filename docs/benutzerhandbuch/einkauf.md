---
title: Einkauf – Bestellung, Wareneingang, Rechnungsabgleich
type: how-to
audience: [endnutzer, power-user]
owner: Cursor
status: aktiv
last_reviewed: 2026-06-25
version: 3.0.0
---

# Einkauf – Bestellung, Wareneingang, Rechnungsabgleich

Der Beschaffungsprozess folgt der Belegkette **Bestellvorschlag → Bestellung →
Wareneingang → Rechnungsabgleich (3-Wege-Match)**. Die Masken sind rollenfokus-
geführt und zeigen jederzeit die nächste nötige Aktion.

![Bestellübersicht mit Rollenfokus, Belegfähigkeits-Prüfung und Bestell-Follow-up-Plan](img/einkauf-bestellungen.webp)

## Voraussetzungen

- Modul **Einkauf** ist für den Mandanten freigeschaltet.
- Lieferant und Artikel sind als Stammdaten vorhanden.

## Lieferantenstamm 360° (native)

Der **Lieferantenstamm** ist die zweite native Maske auf der Universal Mask Runtime
(nach CRM Kundenstamm 360°). Aufbau analog zum CRM-Cockpit:

| Bereich | Inhalt |
|---------|--------|
| **Kopf / Stammdaten** | Lieferantennummer, Firma, Adresse, Zahlungsbedingungen, Lieferzeit, Status |
| **Tab Bestellungen** | Offene und abgeschlossene Bestellungen — Sort/Filter, serverseitige Paginierung |
| **Tab Ansprechpartner** | Kontakte zum Lieferanten |

**Zugang:** Legacy-Route *Lieferanten Stamm* oder Rollout-Pilot
`/mask-rollout/einkauf__supplier/{id}` (Feature-Flag `VITE_ENABLE_UNIVERSAL_MASK_ROLLOUTS`).

Speichern und Folgebelege (z. B. *Neue Bestellung*) folgen in den nächsten Wellen (UIX-041/042).
Details: [Masken-Plattform](masken-plattform.md).

## 1. Bestellvorschlag prüfen

1. Bereich *Einkauf* → *Bestellvorschläge* (Lager, Verkauf oder Rohware).
2. Vorschlagsmengen prüfen (Bedarf, Mindestbestand, offene Aufträge).
3. Vorschläge übernehmen oder anpassen.

## 2. Bestellung anlegen

1. *Einkauf* → *Bestellungen* → *Neue Bestellung*.
2. Lieferant wählen, Positionen erfassen (Artikel, Menge, Preis, Liefertermin).
3. **Speichern** und anschließend **Freigeben**.

## 3. Wareneingang buchen

1. Wareneingang zur Bestellung öffnen.
2. Gelieferte Mengen erfassen (Teil- oder Komplettlieferung).
3. **Buchen**. Der Bestand wird erhöht und die Bestellposition aktualisiert.

## 4. Rechnungseingang & 3-Wege-Match

1. *Einkauf* → *Rechnungseingang* → Rechnung erfassen.
2. Abgleich **Bestellung ↔ Wareneingang ↔ Rechnung** (Menge, Preis).
3. Bei Übereinstimmung freigeben; Abweichungen klären (Gutschrift/Belastung).

**Ergebnis:** Eine durchgängige, prüfbare Beschaffungskette mit korrekter
Bestandsführung und freigegebener Eingangsrechnung.

## Häufige Fehler

- **Wareneingang ohne Bestellbezug:** zuerst Bestellung freigeben.
- **Rechnung blockiert:** Mengen-/Preisabweichung im 3-Wege-Match prüfen.
- **Bestellvorschlag leer:** Mindestbestände/Bedarfe an den Artikeln prüfen.

## Rückforderungen im Rechnungsabgleich

Vergleichen Sie Bestellung, Wareneingang und Rechnung je Position. Prüfen Sie Einheit, Währung und Lieferantentoleranz. Bei einer Mehrberechnung dient eine Eingangsgutschrift zur jeweiligen Rechnung als Folgebeleg. Bei gemischten Einheiten klären Sie die Summe vorab manuell. Beispielsweise ergeben 5 dt und 1 t zusammen 1,5 t.

## Maskenregister

Vollständige Abdeckung: **82** App-Routen
(0 explizit in der Sidebar-Navigation).

| Maske | Route | Modul |
|-------|-------|-------|
| Disposition | `/disposition` | `@/pages/disposition/liste` |
| Frmcoveragemonitor | `/disposition/FrmCoverageMonitor` | `@/pages/disposition/FrmCoverageMonitor` |
| Frmpositionrules | `/disposition/FrmPositionRules` | `@/pages/disposition/FrmPositionRules` |
| Lstcommoditypositionmatrix | `/disposition/LstCommodityPositionMatrix` | `@/pages/disposition/LstCommodityPositionMatrix` |
| Coverage Monitor | `/disposition/coverage-monitor` | `@/pages/disposition/FrmCoverageMonitor` |
| Liste | `/disposition/liste` | `@/pages/disposition/liste` |
| Position Matrix | `/disposition/position-matrix` | `@/pages/disposition/LstCommodityPositionMatrix` |
| Regeln | `/disposition/regeln` | `@/pages/disposition/FrmPositionRules` |
| Einkauf | `/einkauf` | `@/pages/einkauf/bestellungen-liste` |
| Anfrage | `/einkauf/anfrage` | `@/pages/einkauf/anfrage-stamm` |
| Anfrage Erfassung | `/einkauf/anfrage-erfassung` | `@/pages/einkauf/anfrage-erfassung` |
| Anfrage Stamm | `/einkauf/anfrage-stamm` | `@/pages/einkauf/anfrage-stamm` |
| Einkaufsanfrage prüfen | `/einkauf/anfrage/:id` | `@/pages/einkauf/anfrage-native` |
| Neu | `/einkauf/anfrage/neu` | `@/pages/einkauf/anfrage-stamm` |
| Anfragen | `/einkauf/anfragen` | `@/pages/einkauf/anfragen-liste` |
| Anfragen Liste | `/einkauf/anfragen-liste` | `@/pages/einkauf/anfragen-liste` |
| Einkaufsanfrage prüfen | `/einkauf/anfragen/:id` | `@/pages/einkauf/anfrage-erfassung` |
| Angebot | `/einkauf/angebot` | `@/pages/einkauf/angebot-stamm` |
| Angebot Stamm | `/einkauf/angebot-stamm` | `@/pages/einkauf/angebot-stamm` |
| Lieferantenangebot prüfen | `/einkauf/angebot/:id` | `@/pages/einkauf/angebot-native` |
| Neu | `/einkauf/angebot/neu` | `@/pages/einkauf/angebot-stamm` |
| Angebote | `/einkauf/angebote` | `@/pages/einkauf/angebote-liste` |
| Angebote Liste | `/einkauf/angebote-liste` | `@/pages/einkauf/angebote-liste` |
| Lieferantenangebot prüfen | `/einkauf/angebote/:id` | `@/pages/einkauf/angebot-stamm` |
| Anlieferavis | `/einkauf/anlieferavis` | `@/pages/einkauf/anlieferavis` |
| Anlieferavis Liste | `/einkauf/anlieferavis-liste` | `@/pages/einkauf/anlieferavis-liste` |
| Anlieferavis prüfen | `/einkauf/anlieferavis/:id` | `@/pages/einkauf/anlieferavis-native` |
| Neu | `/einkauf/anlieferavis/neu` | `@/pages/einkauf/anlieferavis` |
| Audit Drilldown | `/einkauf/audit-drilldown` | `@/pages/einkauf/audit-drilldown` |
| Auftragsbestaetigung | `/einkauf/auftragsbestaetigung` | `@/pages/einkauf/auftragsbestaetigung` |
| Auftragsbestätigung im Einkauf prüfen | `/einkauf/auftragsbestaetigung/:id` | `@/pages/einkauf/auftragsbestaetigung-native` |
| Neu | `/einkauf/auftragsbestaetigung/neu` | `@/pages/einkauf/auftragsbestaetigung` |
| Auftragsbestaetigungen | `/einkauf/auftragsbestaetigungen` | `@/pages/einkauf/auftragsbestaetigungen-liste` |
| Auftragsbestaetigungen Liste | `/einkauf/auftragsbestaetigungen-liste` | `@/pages/einkauf/auftragsbestaetigungen-liste` |
| Auftragsbestätigung im Einkauf prüfen | `/einkauf/auftragsbestaetigungen/:id` | `@/pages/einkauf/auftragsbestaetigung` |
| Bestellung Anlegen | `/einkauf/bestellung-anlegen` | `@/pages/einkauf/bestellung-anlegen` |
| Bestellung Stamm | `/einkauf/bestellung-stamm` | `@/pages/einkauf/bestellung-stamm` |
| Einkaufsbestellung prüfen | `/einkauf/bestellung/:id` | `@/pages/einkauf/bestellung-native` |
| Bestellungen | `/einkauf/bestellungen` | `@/pages/einkauf/bestellungen-liste` |
| Bestellungen Liste | `/einkauf/bestellungen-liste` | `@/pages/einkauf/bestellungen-liste` |
| Einkaufsbestellung prüfen | `/einkauf/bestellungen/:id` | `@/pages/einkauf/bestellung-stamm` |
| Neu | `/einkauf/bestellungen/neu` | `@/pages/einkauf/bestellung-anlegen` |
| Bestellvorschlaege | `/einkauf/bestellvorschlaege` | `@/pages/einkauf/bestellvorschlaege` |
| Bestellvorschlag Lager | `/einkauf/bestellvorschlag-lager` | `@/pages/einkauf/bestellvorschlag-lager` |
| Bestellvorschlag Rohware | `/einkauf/bestellvorschlag-rohware` | `@/pages/einkauf/bestellvorschlag-rohware` |
| Bestellvorschlag Verkauf | `/einkauf/bestellvorschlag-verkauf` | `@/pages/einkauf/bestellvorschlag-verkauf` |
| Edi Portal | `/einkauf/edi-portal` | `@/pages/einkauf/edi-portal` |
| Frachtauftraege Eingang | `/einkauf/frachtauftraege-eingang` | `@/pages/einkauf/frachtauftraege-eingang` |
| Frachtauftrag in der Liste finden | `/einkauf/frachtauftrag/:id` | `@/pages/einkauf/frachtauftraege-eingang` |
| Gutschriften Belastungen | `/einkauf/gutschriften-belastungen` | `@/pages/einkauf/gutschriften-belastungen` |
| Gutschrift oder Belastung zuordnen | `/einkauf/gutschriften-belastungen/:type` | `@/pages/einkauf/gutschriften-belastungen` |
| Lieferantenstamm prüfen | `/einkauf/lieferant/:id` | `@/pages/einkauf/lieferanten-stamm` |
| Neu | `/einkauf/lieferant/neu` | `@/pages/einkauf/lieferanten-stamm` |
| Lieferanten | `/einkauf/lieferanten` | `@/pages/einkauf/lieferanten-liste` |
| Lieferanten Dokumente | `/einkauf/lieferanten-dokumente` | `@/pages/einkauf/lieferanten-dokumente` |
| Lieferanten Liste | `/einkauf/lieferanten-liste` | `@/pages/einkauf/lieferanten-liste` |
| Lieferanten Stamm | `/einkauf/lieferanten-stamm` | `@/pages/einkauf/lieferanten-stamm` |
| Lieferantenstamm prüfen | `/einkauf/lieferanten/:id` | `@/pages/einkauf/lieferanten-stamm` |
| Lieferantenbewertung | `/einkauf/lieferantenbewertung` | `@/pages/einkauf/lieferantenbewertung` |
| Lieferschein Erfassung | `/einkauf/lieferschein-erfassung` | `@/pages/einkauf/lieferschein-erfassung` |
| Lieferschein Frachtauftrag | `/einkauf/lieferschein-frachtauftrag` | `@/pages/einkauf/lieferschein-frachtauftrag` |
| Rechnung Abgleich | `/einkauf/rechnung-abgleich` | `@/pages/einkauf/rechnung-abgleich` |
| Rechnungsabgleich über einen Beleglink | `/einkauf/rechnung-abgleich/:invoiceId` | `@/pages/einkauf/rechnung-abgleich` |
| Rechnung Eingang Erfassung | `/einkauf/rechnung-eingang-erfassung` | `@/pages/einkauf/rechnung-eingang-erfassung` |
| Eingangsrechnung prüfen | `/einkauf/rechnungen/:id` | `@/pages/einkauf/rechnung-eingang-erfassung` |
| Rechnungseingaenge | `/einkauf/rechnungseingaenge` | `@/pages/einkauf/rechnungseingaenge-liste` |
| Rechnungseingaenge Liste | `/einkauf/rechnungseingaenge-liste` | `@/pages/einkauf/rechnungseingaenge-liste` |
| Eingangsrechnung prüfen | `/einkauf/rechnungseingaenge/:id` | `@/pages/einkauf/rechnungseingang` |
| Rechnungseingang | `/einkauf/rechnungseingang` | `@/pages/einkauf/rechnungseingang` |
| Neu | `/einkauf/rechnungseingang/neu` | `@/pages/einkauf/rechnungseingang` |
| Reports | `/einkauf/reports` | `@/pages/einkauf/reports` |
| Retouren | `/einkauf/retouren` | `@/pages/einkauf/retouren` |
| Retoure zum Wareneingang finden | `/einkauf/retouren/:grId` | `@/pages/einkauf/retouren` |
| Rfq Bids | `/einkauf/rfq-bids` | `@/pages/einkauf/rfq-bids` |
| Angebote zu einer Anfrage vergleichen | `/einkauf/rfq-bids/:rfqId` | `@/pages/einkauf/rfq-bids` |
| Service Entry Sheets | `/einkauf/service-entry-sheets` | `@/pages/einkauf/service-entry-sheets` |
| Wareneingang | `/einkauf/wareneingang` | `@/pages/einkauf/wareneingang` |
| Wareneingang zur Bestellung finden | `/einkauf/wareneingang/:poId` | `@/pages/einkauf/wareneingang` |
| Wareneingangsabgleich | `/einkauf/wareneingangsabgleich` | `@/pages/einkauf/wareneingangsabgleich` |
| Warengruppen | `/einkauf/warengruppen` | `@/pages/einkauf/warengruppen` |
| Zahlungsbedingungen | `/einkauf/zahlungsbedingungen` | `@/pages/einkauf/zahlungsbedingungen` |
| Inbox | `/inbox` | `@/pages/inbox/index` |

## Masken im Detail

Für jede Route: Navigation, Bearbeitung, Ergebnis und typische Fehler.

### Disposition

**Route:** `/disposition` · **Modul:** `@/pages/disposition/liste`

**Ziel:** Disposition in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Disposition — Bedienoberfläche](img/disposition.webp)


**Schritte:**

1. Sidebar oder Suche: **Disposition** öffnen (`/disposition`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Frmcoveragemonitor

**Route:** `/disposition/FrmCoverageMonitor` · **Modul:** `@/pages/disposition/FrmCoverageMonitor`

**Ziel:** Frmcoveragemonitor in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Frmcoveragemonitor — Bedienoberfläche](img/disposition__frmcoveragemonitor.webp)


**Schritte:**

1. Sidebar oder Suche: **Frmcoveragemonitor** öffnen (`/disposition/FrmCoverageMonitor`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Frmpositionrules

**Route:** `/disposition/FrmPositionRules` · **Modul:** `@/pages/disposition/FrmPositionRules`

**Ziel:** Frmpositionrules in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Frmpositionrules — Bedienoberfläche](img/disposition__frmpositionrules.webp)


**Schritte:**

1. Sidebar oder Suche: **Frmpositionrules** öffnen (`/disposition/FrmPositionRules`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lstcommoditypositionmatrix

**Route:** `/disposition/LstCommodityPositionMatrix` · **Modul:** `@/pages/disposition/LstCommodityPositionMatrix`

**Ziel:** Lstcommoditypositionmatrix in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lstcommoditypositionmatrix — Bedienoberfläche](img/disposition__lstcommoditypositionmatrix.webp)


**Schritte:**

1. Sidebar oder Suche: **Lstcommoditypositionmatrix** öffnen (`/disposition/LstCommodityPositionMatrix`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Coverage Monitor

**Route:** `/disposition/coverage-monitor` · **Modul:** `@/pages/disposition/FrmCoverageMonitor`

**Ziel:** Coverage Monitor in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Coverage Monitor — Bedienoberfläche](img/disposition__coverage-monitor.webp)


**Schritte:**

1. Sidebar oder Suche: **Coverage Monitor** öffnen (`/disposition/coverage-monitor`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Liste

**Route:** `/disposition/liste` · **Modul:** `@/pages/disposition/liste`

**Ziel:** Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Liste — Bedienoberfläche](img/disposition__liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Liste** öffnen (`/disposition/liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Position Matrix

**Route:** `/disposition/position-matrix` · **Modul:** `@/pages/disposition/LstCommodityPositionMatrix`

**Ziel:** Position Matrix in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Position Matrix — Bedienoberfläche](img/disposition__position-matrix.webp)


**Schritte:**

1. Sidebar oder Suche: **Position Matrix** öffnen (`/disposition/position-matrix`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Regeln

**Route:** `/disposition/regeln` · **Modul:** `@/pages/disposition/FrmPositionRules`

**Ziel:** Regeln in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Regeln — Bedienoberfläche](img/disposition__regeln.webp)


**Schritte:**

1. Sidebar oder Suche: **Regeln** öffnen (`/disposition/regeln`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Einkauf

**Route:** `/einkauf` · **Modul:** `@/pages/einkauf/bestellungen-liste`

**Ziel:** Einkauf in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Einkauf — Bedienoberfläche](img/einkauf.webp)


**Schritte:**

1. Sidebar oder Suche: **Einkauf** öffnen (`/einkauf`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anfrage

**Route:** `/einkauf/anfrage` · **Modul:** `@/pages/einkauf/anfrage-stamm`

**Ziel:** Anfrage in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anfrage — Bedienoberfläche](img/einkauf__anfrage.webp)


**Schritte:**

1. Sidebar oder Suche: **Anfrage** öffnen (`/einkauf/anfrage`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anfrage Erfassung

**Route:** `/einkauf/anfrage-erfassung` · **Modul:** `@/pages/einkauf/anfrage-erfassung`

**Ziel:** Anfrage Erfassung in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anfrage Erfassung — Bedienoberfläche](img/einkauf__anfrage-erfassung.webp)


**Schritte:**

1. Sidebar oder Suche: **Anfrage Erfassung** öffnen (`/einkauf/anfrage-erfassung`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anfrage Stamm

**Route:** `/einkauf/anfrage-stamm` · **Modul:** `@/pages/einkauf/anfrage-stamm`

**Ziel:** Anfrage Stamm in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anfrage Stamm — Bedienoberfläche](img/einkauf__anfrage-stamm.webp)


**Schritte:**

1. Sidebar oder Suche: **Anfrage Stamm** öffnen (`/einkauf/anfrage-stamm`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Einkaufsanfrage prüfen

**Route:** `/einkauf/anfrage/:id` · **Modul:** `@/pages/einkauf/anfrage-native`

![Einkaufsanfrage prüfen — Bedienoberfläche](img/einkauf__anfrage__demo-1.webp)

1. Vergleichen Sie Artikel, Spezifikation, Menge und gewünschten Liefertermin mit dem Bedarf.
2. Synthetisches Beispiel: Für 10 t Dünger werden 20 Big Bags zu 500 kg benötigt.
3. Fordern Sie bei abweichender Gebindegröße ein vergleichbares Angebot an.

### Neu

**Route:** `/einkauf/anfrage/neu` · **Modul:** `@/pages/einkauf/anfrage-stamm`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__anfrage__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/anfrage/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anfragen

**Route:** `/einkauf/anfragen` · **Modul:** `@/pages/einkauf/anfragen-liste`

**Ziel:** Anfragen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anfragen — Bedienoberfläche](img/einkauf__anfragen.webp)


**Schritte:**

1. Sidebar oder Suche: **Anfragen** öffnen (`/einkauf/anfragen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anfragen Liste

**Route:** `/einkauf/anfragen-liste` · **Modul:** `@/pages/einkauf/anfragen-liste`

**Ziel:** Anfragen Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anfragen Liste — Bedienoberfläche](img/einkauf__anfragen-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Anfragen Liste** öffnen (`/einkauf/anfragen-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Einkaufsanfrage prüfen

**Route:** `/einkauf/anfragen/:id` · **Modul:** `@/pages/einkauf/anfrage-erfassung`

![Einkaufsanfrage prüfen — Bedienoberfläche](img/einkauf__anfragen__demo-1.webp)

1. Vergleichen Sie Artikel, Spezifikation, Menge und gewünschten Liefertermin mit dem Bedarf.
2. Synthetisches Beispiel: Für 10 t Dünger werden 20 Big Bags zu 500 kg benötigt.
3. Fordern Sie bei abweichender Gebindegröße ein vergleichbares Angebot an.

### Angebot

**Route:** `/einkauf/angebot` · **Modul:** `@/pages/einkauf/angebot-stamm`

**Ziel:** Angebot in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Angebot — Bedienoberfläche](img/einkauf__angebot.webp)


**Schritte:**

1. Sidebar oder Suche: **Angebot** öffnen (`/einkauf/angebot`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Angebot Stamm

**Route:** `/einkauf/angebot-stamm` · **Modul:** `@/pages/einkauf/angebot-stamm`

**Ziel:** Angebot Stamm in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Angebot Stamm — Bedienoberfläche](img/einkauf__angebot-stamm.webp)


**Schritte:**

1. Sidebar oder Suche: **Angebot Stamm** öffnen (`/einkauf/angebot-stamm`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferantenangebot prüfen

**Route:** `/einkauf/angebot/:id` · **Modul:** `@/pages/einkauf/angebot-native`

![Lieferantenangebot prüfen — Bedienoberfläche](img/einkauf__angebot__demo-1.webp)

1. Prüfen Sie Bezug zur Anfrage, Preisbasis, Gültigkeit und Lieferbedingungen.
2. Synthetisches Beispiel: 32 €/dt entsprechen 320 €/t.
3. Vergleichen Sie Angebote erst nach Umrechnung auf dieselbe Einheit und Frachtbasis.

### Neu

**Route:** `/einkauf/angebot/neu` · **Modul:** `@/pages/einkauf/angebot-stamm`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__angebot__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/angebot/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Angebote

**Route:** `/einkauf/angebote` · **Modul:** `@/pages/einkauf/angebote-liste`

**Ziel:** Angebote in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Angebote — Bedienoberfläche](img/einkauf__angebote.webp)


**Schritte:**

1. Sidebar oder Suche: **Angebote** öffnen (`/einkauf/angebote`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Angebote Liste

**Route:** `/einkauf/angebote-liste` · **Modul:** `@/pages/einkauf/angebote-liste`

**Ziel:** Angebote Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Angebote Liste — Bedienoberfläche](img/einkauf__angebote-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Angebote Liste** öffnen (`/einkauf/angebote-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferantenangebot prüfen

**Route:** `/einkauf/angebote/:id` · **Modul:** `@/pages/einkauf/angebot-stamm`

![Lieferantenangebot prüfen — Bedienoberfläche](img/einkauf__angebote__demo-1.webp)

1. Prüfen Sie Bezug zur Anfrage, Preisbasis, Gültigkeit und Lieferbedingungen.
2. Synthetisches Beispiel: 32 €/dt entsprechen 320 €/t.
3. Vergleichen Sie Angebote erst nach Umrechnung auf dieselbe Einheit und Frachtbasis.

### Anlieferavis

**Route:** `/einkauf/anlieferavis` · **Modul:** `@/pages/einkauf/anlieferavis`

**Ziel:** Anlieferavis in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anlieferavis — Bedienoberfläche](img/einkauf__anlieferavis.webp)


**Schritte:**

1. Sidebar oder Suche: **Anlieferavis** öffnen (`/einkauf/anlieferavis`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anlieferavis Liste

**Route:** `/einkauf/anlieferavis-liste` · **Modul:** `@/pages/einkauf/anlieferavis-liste`

**Ziel:** Anlieferavis Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Anlieferavis Liste — Bedienoberfläche](img/einkauf__anlieferavis-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Anlieferavis Liste** öffnen (`/einkauf/anlieferavis-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Anlieferavis prüfen

**Route:** `/einkauf/anlieferavis/:id` · **Modul:** `@/pages/einkauf/anlieferavis-native`

![Anlieferavis prüfen — Bedienoberfläche](img/einkauf__anlieferavis__demo-1.webp)

1. Vergleichen Sie angekündigten Termin, Entladestelle und Menge mit der Bestellung.
2. Synthetisches Beispiel: Angekündigt sind 8 t von 10 t.
3. Klären Sie die übrigen 2 t mit dem Lieferanten. Das Avis ersetzt keinen Wareneingang.

### Neu

**Route:** `/einkauf/anlieferavis/neu` · **Modul:** `@/pages/einkauf/anlieferavis`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__anlieferavis__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/anlieferavis/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Audit Drilldown

**Route:** `/einkauf/audit-drilldown` · **Modul:** `@/pages/einkauf/audit-drilldown`

**Ziel:** Audit Drilldown in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Audit Drilldown — Bedienoberfläche](img/einkauf__audit-drilldown.webp)


**Schritte:**

1. Sidebar oder Suche: **Audit Drilldown** öffnen (`/einkauf/audit-drilldown`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Auftragsbestaetigung

**Route:** `/einkauf/auftragsbestaetigung` · **Modul:** `@/pages/einkauf/auftragsbestaetigung`

**Ziel:** Auftragsbestaetigung in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Auftragsbestaetigung — Bedienoberfläche](img/einkauf__auftragsbestaetigung.webp)


**Schritte:**

1. Sidebar oder Suche: **Auftragsbestaetigung** öffnen (`/einkauf/auftragsbestaetigung`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Auftragsbestätigung im Einkauf prüfen

**Route:** `/einkauf/auftragsbestaetigung/:id` · **Modul:** `@/pages/einkauf/auftragsbestaetigung-native`

![Auftragsbestätigung im Einkauf prüfen — Bedienoberfläche](img/einkauf__auftragsbestaetigung__demo-1.webp)

1. Vergleichen Sie Bestellnummer, Menge, Preis und Termin mit der Bestellung.
2. Synthetisches Beispiel: Bei 10 t zu bestätigten 323 statt bestellten 320 €/t beträgt die Differenz 30 € netto.
3. Klären Sie die Abweichung vor der Annahme der Konditionen.

### Neu

**Route:** `/einkauf/auftragsbestaetigung/neu` · **Modul:** `@/pages/einkauf/auftragsbestaetigung`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__auftragsbestaetigung__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/auftragsbestaetigung/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Auftragsbestaetigungen

**Route:** `/einkauf/auftragsbestaetigungen` · **Modul:** `@/pages/einkauf/auftragsbestaetigungen-liste`

**Ziel:** Auftragsbestaetigungen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Auftragsbestaetigungen — Bedienoberfläche](img/einkauf__auftragsbestaetigungen.webp)


**Schritte:**

1. Sidebar oder Suche: **Auftragsbestaetigungen** öffnen (`/einkauf/auftragsbestaetigungen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Auftragsbestaetigungen Liste

**Route:** `/einkauf/auftragsbestaetigungen-liste` · **Modul:** `@/pages/einkauf/auftragsbestaetigungen-liste`

**Ziel:** Auftragsbestaetigungen Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Auftragsbestaetigungen Liste — Bedienoberfläche](img/einkauf__auftragsbestaetigungen-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Auftragsbestaetigungen Liste** öffnen (`/einkauf/auftragsbestaetigungen-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Auftragsbestätigung im Einkauf prüfen

**Route:** `/einkauf/auftragsbestaetigungen/:id` · **Modul:** `@/pages/einkauf/auftragsbestaetigung`

![Auftragsbestätigung im Einkauf prüfen — Bedienoberfläche](img/einkauf__auftragsbestaetigungen__demo-1.webp)

1. Vergleichen Sie Bestellnummer, Menge, Preis und Termin mit der Bestellung.
2. Synthetisches Beispiel: Bei 10 t zu bestätigten 323 statt bestellten 320 €/t beträgt die Differenz 30 € netto.
3. Klären Sie die Abweichung vor der Annahme der Konditionen.

### Bestellung Anlegen

**Route:** `/einkauf/bestellung-anlegen` · **Modul:** `@/pages/einkauf/bestellung-anlegen`

**Ziel:** Bestellung Anlegen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellung Anlegen — Bedienoberfläche](img/einkauf__bestellung-anlegen.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellung Anlegen** öffnen (`/einkauf/bestellung-anlegen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellung Stamm

**Route:** `/einkauf/bestellung-stamm` · **Modul:** `@/pages/einkauf/bestellung-stamm`

**Ziel:** Bestellung Stamm in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellung Stamm — Bedienoberfläche](img/einkauf__bestellung-stamm.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellung Stamm** öffnen (`/einkauf/bestellung-stamm`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Einkaufsbestellung prüfen

**Route:** `/einkauf/bestellung/:id` · **Modul:** `@/pages/einkauf/bestellung-native`

![Einkaufsbestellung prüfen — Bedienoberfläche](img/einkauf__bestellung__demo-1.webp)

1. Vergleichen Sie Lieferant, Lieferort und Bestellpositionen mit dem angenommenen Angebot.
2. Synthetisches Beispiel: 10 t zu 320 €/t ergeben 3.200 € netto vor Zuschlägen.
3. Prüfen Sie bei abweichendem Betrag zuerst die Preiseinheit. Lösen Sie keine zweite Bestellung aus.

### Bestellungen

**Route:** `/einkauf/bestellungen` · **Modul:** `@/pages/einkauf/bestellungen-liste`

**Ziel:** Bestellungen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellungen — Bedienoberfläche](img/einkauf__bestellungen.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellungen** öffnen (`/einkauf/bestellungen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellungen Liste

**Route:** `/einkauf/bestellungen-liste` · **Modul:** `@/pages/einkauf/bestellungen-liste`

**Ziel:** Bestellungen Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellungen Liste — Bedienoberfläche](img/einkauf__bestellungen-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellungen Liste** öffnen (`/einkauf/bestellungen-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Einkaufsbestellung prüfen

**Route:** `/einkauf/bestellungen/:id` · **Modul:** `@/pages/einkauf/bestellung-stamm`

![Einkaufsbestellung prüfen — Bedienoberfläche](img/einkauf__bestellungen__demo-1.webp)

1. Vergleichen Sie Lieferant, Lieferort und Bestellpositionen mit dem angenommenen Angebot.
2. Synthetisches Beispiel: 10 t zu 320 €/t ergeben 3.200 € netto vor Zuschlägen.
3. Prüfen Sie bei abweichendem Betrag zuerst die Preiseinheit. Lösen Sie keine zweite Bestellung aus.

### Neu

**Route:** `/einkauf/bestellungen/neu` · **Modul:** `@/pages/einkauf/bestellung-anlegen`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__bestellungen__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/bestellungen/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellvorschlaege

**Route:** `/einkauf/bestellvorschlaege` · **Modul:** `@/pages/einkauf/bestellvorschlaege`

**Ziel:** Bestellvorschlaege in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellvorschlaege — Bedienoberfläche](img/einkauf__bestellvorschlaege.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellvorschlaege** öffnen (`/einkauf/bestellvorschlaege`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellvorschlag Lager

**Route:** `/einkauf/bestellvorschlag-lager` · **Modul:** `@/pages/einkauf/bestellvorschlag-lager`

**Ziel:** Bestellvorschlag Lager in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellvorschlag Lager — Bedienoberfläche](img/einkauf__bestellvorschlag-lager.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellvorschlag Lager** öffnen (`/einkauf/bestellvorschlag-lager`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellvorschlag Rohware

**Route:** `/einkauf/bestellvorschlag-rohware` · **Modul:** `@/pages/einkauf/bestellvorschlag-rohware`

**Ziel:** Bestellvorschlag Rohware in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellvorschlag Rohware — Bedienoberfläche](img/einkauf__bestellvorschlag-rohware.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellvorschlag Rohware** öffnen (`/einkauf/bestellvorschlag-rohware`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Bestellvorschlag Verkauf

**Route:** `/einkauf/bestellvorschlag-verkauf` · **Modul:** `@/pages/einkauf/bestellvorschlag-verkauf`

**Ziel:** Bestellvorschlag Verkauf in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Bestellvorschlag Verkauf — Bedienoberfläche](img/einkauf__bestellvorschlag-verkauf.webp)


**Schritte:**

1. Sidebar oder Suche: **Bestellvorschlag Verkauf** öffnen (`/einkauf/bestellvorschlag-verkauf`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Edi Portal

**Route:** `/einkauf/edi-portal` · **Modul:** `@/pages/einkauf/edi-portal`

**Ziel:** Edi Portal in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Edi Portal — Bedienoberfläche](img/einkauf__edi-portal.webp)


**Schritte:**

1. Sidebar oder Suche: **Edi Portal** öffnen (`/einkauf/edi-portal`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Frachtauftraege Eingang

**Route:** `/einkauf/frachtauftraege-eingang` · **Modul:** `@/pages/einkauf/frachtauftraege-eingang`

**Ziel:** Frachtauftraege Eingang in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Frachtauftraege Eingang — Bedienoberfläche](img/einkauf__frachtauftraege-eingang.webp)


**Schritte:**

1. Sidebar oder Suche: **Frachtauftraege Eingang** öffnen (`/einkauf/frachtauftraege-eingang`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Frachtauftrag in der Liste finden

**Route:** `/einkauf/frachtauftrag/:id` · **Modul:** `@/pages/einkauf/frachtauftraege-eingang`

![Frachtauftrag in der Liste finden — Bedienoberfläche](img/einkauf__frachtauftrag__demo-1.webp)

1. Suchen Sie in der Liste nach dem Frachtauftrag. Vergleichen Sie Abholort, Ziel und Termin mit der Disposition.
2. Synthetisches Beispiel: TEST-F-17 und TEST-F-18 haben dasselbe Ziel, aber unterschiedliche Ladetage.
3. Ordnen Sie die Fahrt anhand der Auftragsnummer zu. Eine identische Zieladresse reicht nicht aus.

### Gutschriften Belastungen

**Route:** `/einkauf/gutschriften-belastungen` · **Modul:** `@/pages/einkauf/gutschriften-belastungen`

**Ziel:** Gutschriften Belastungen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Gutschriften Belastungen — Bedienoberfläche](img/einkauf__gutschriften-belastungen.webp)


**Schritte:**

1. Sidebar oder Suche: **Gutschriften Belastungen** öffnen (`/einkauf/gutschriften-belastungen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Gutschrift oder Belastung zuordnen

**Route:** `/einkauf/gutschriften-belastungen/:type` · **Modul:** `@/pages/einkauf/gutschriften-belastungen`

![Gutschrift oder Belastung zuordnen — Bedienoberfläche](img/einkauf__gutschriften-belastungen__demo-1.webp)

1. Prüfen Sie in der Liste Belegart und Bezug zur Eingangsrechnung.
2. Synthetisches Beispiel: Eine Preisminderung von 2 €/t für 10 t entlastet den Einkauf um 20 € netto.
3. Prüfen Sie die Richtung der Korrektur am Ursprungsbeleg. Der Link allein bestätigt die Belegart nicht.

### Lieferantenstamm prüfen

**Route:** `/einkauf/lieferant/:id` · **Modul:** `@/pages/einkauf/lieferanten-stamm`

![Lieferantenstamm prüfen — Bedienoberfläche](img/einkauf__lieferant__demo-1.webp)

1. Vergleichen Sie Lieferantennummer, Firmierung und Ort mit der Bestellung.
2. Synthetisches Beispiel: TEST-L-17 und TEST-L-71 sind zwei verschiedene Lieferanten.
3. Klären Sie Abweichungen vor der Belegzuordnung. Übernehmen Sie keine geänderten Zahlungsdaten ungeprüft.

### Neu

**Route:** `/einkauf/lieferant/neu` · **Modul:** `@/pages/einkauf/lieferanten-stamm`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__lieferant__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/lieferant/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferanten

**Route:** `/einkauf/lieferanten` · **Modul:** `@/pages/einkauf/lieferanten-liste`

**Ziel:** Lieferanten in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferanten — Bedienoberfläche](img/einkauf__lieferanten.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferanten** öffnen (`/einkauf/lieferanten`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferanten Dokumente

**Route:** `/einkauf/lieferanten-dokumente` · **Modul:** `@/pages/einkauf/lieferanten-dokumente`

**Ziel:** Lieferanten Dokumente in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferanten Dokumente — Bedienoberfläche](img/einkauf__lieferanten-dokumente.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferanten Dokumente** öffnen (`/einkauf/lieferanten-dokumente`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferanten Liste

**Route:** `/einkauf/lieferanten-liste` · **Modul:** `@/pages/einkauf/lieferanten-liste`

**Ziel:** Lieferanten Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferanten Liste — Bedienoberfläche](img/einkauf__lieferanten-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferanten Liste** öffnen (`/einkauf/lieferanten-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferanten Stamm

**Route:** `/einkauf/lieferanten-stamm` · **Modul:** `@/pages/einkauf/lieferanten-stamm`

**Ziel:** Lieferanten Stamm in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferanten Stamm — Bedienoberfläche](img/einkauf__lieferanten-stamm.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferanten Stamm** öffnen (`/einkauf/lieferanten-stamm`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferantenstamm prüfen

**Route:** `/einkauf/lieferanten/:id` · **Modul:** `@/pages/einkauf/lieferanten-stamm`

![Lieferantenstamm prüfen — Bedienoberfläche](img/einkauf__lieferanten__demo-1.webp)

1. Vergleichen Sie Lieferantennummer, Firmierung und Ort mit der Bestellung.
2. Synthetisches Beispiel: TEST-L-17 und TEST-L-71 sind zwei verschiedene Lieferanten.
3. Klären Sie Abweichungen vor der Belegzuordnung. Übernehmen Sie keine geänderten Zahlungsdaten ungeprüft.

### Lieferantenbewertung

**Route:** `/einkauf/lieferantenbewertung` · **Modul:** `@/pages/einkauf/lieferantenbewertung`

**Ziel:** Lieferantenbewertung in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferantenbewertung — Bedienoberfläche](img/einkauf__lieferantenbewertung.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferantenbewertung** öffnen (`/einkauf/lieferantenbewertung`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferschein Erfassung

**Route:** `/einkauf/lieferschein-erfassung` · **Modul:** `@/pages/einkauf/lieferschein-erfassung`

**Ziel:** Lieferschein Erfassung in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferschein Erfassung — Bedienoberfläche](img/einkauf__lieferschein-erfassung.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferschein Erfassung** öffnen (`/einkauf/lieferschein-erfassung`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Lieferschein Frachtauftrag

**Route:** `/einkauf/lieferschein-frachtauftrag` · **Modul:** `@/pages/einkauf/lieferschein-frachtauftrag`

**Ziel:** Lieferschein Frachtauftrag in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Lieferschein Frachtauftrag — Bedienoberfläche](img/einkauf__lieferschein-frachtauftrag.webp)


**Schritte:**

1. Sidebar oder Suche: **Lieferschein Frachtauftrag** öffnen (`/einkauf/lieferschein-frachtauftrag`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Rechnung Abgleich

**Route:** `/einkauf/rechnung-abgleich` · **Modul:** `@/pages/einkauf/rechnung-abgleich`

**Ziel:** Eine Eingangsrechnung finden und die Prüfung gegen Bestellung und Wareneingang vorbereiten.

![Rechnung Abgleich — Bedienoberfläche](img/einkauf__rechnung-abgleich.webp)

**Schritte:**

1. Öffnen Sie **Rechnungsabgleich** und filtern Sie nach **Rechnung-Nr.** und **Lieferant**. Kontrollieren Sie den **Status** vor der Bearbeitung.
2. Prüfen Sie im Rechnungsbeleg die Positionen gegen die Bestellung und die zugehörigen Wareneingänge. Vergleichen Sie Artikel, Menge, Preiseinheit und vereinbarten Nettopreis.
3. Unverbindliches Rechenbeispiel mit synthetischen Daten: Für 10 t Dünger zum Preis von 320 €/t liegen Wareneingänge über 8 t vor. Bei einer Rechnung über 10 t fehlen Nachweise für 2 t. Das entspricht 640 € netto vor Zu- und Abschlägen.

**Ergebnis:** Die Mengendifferenz ist beziffert. Der Listenstatus allein belegt weder einen vollständigen Abgleich noch eine Zahlungsfreigabe.

**Bei Abweichungen:** Suchen Sie nach weiteren Wareneingängen und prüfen Sie die Preiseinheit. Bleibt die Differenz bestehen, klären Sie sie mit Einkauf und Lager vor der Freigabe.

### Rechnungsabgleich über einen Beleglink

**Route:** `/einkauf/rechnung-abgleich/:invoiceId` · **Modul:** `@/pages/einkauf/rechnung-abgleich`

**Ziel:** Die richtige Rechnung nach dem Öffnen eines Beleglinks identifizieren.

1. Der Link führt zur Abgleichliste. Prüfen Sie die **Rechnung-Nr.** und den **Lieferanten**. Verlassen Sie sich nicht auf eine automatische Vorauswahl.
2. Suchen Sie die Rechnung bei Bedarf über die Listenfilter. Beispiel mit synthetischen Daten: Rechnung TEST-EK-017 des Lieferanten Musterhandel Nord über 10 t Dünger.
3. Fehlt der Beleg oder weicht der Lieferant ab, prüfen Sie den Mandanten und die Rechnungsvorlage. Geben Sie keine ähnlich nummerierte Rechnung frei.

**Ergebnis:** Die Rechnung ist eindeutig identifiziert oder zur Klärung zurückgestellt. Der Link allein bestätigt keinen Wareneingang.

### Rechnung Eingang Erfassung

**Route:** `/einkauf/rechnung-eingang-erfassung` · **Modul:** `@/pages/einkauf/rechnung-eingang-erfassung`

**Ziel:** Rechnung Eingang Erfassung in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rechnung Eingang Erfassung — Bedienoberfläche](img/einkauf__rechnung-eingang-erfassung.webp)


**Schritte:**

1. Sidebar oder Suche: **Rechnung Eingang Erfassung** öffnen (`/einkauf/rechnung-eingang-erfassung`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Eingangsrechnung prüfen

**Route:** `/einkauf/rechnungen/:id` · **Modul:** `@/pages/einkauf/rechnung-eingang-erfassung`

![Eingangsrechnung prüfen — Bedienoberfläche](img/einkauf__rechnungen__demo-1.webp)

1. Vergleichen Sie externe Rechnungsnummer, Lieferant und Positionen mit Bestellung und Wareneingang.
2. Synthetisches Beispiel: Berechnet sind 10 t zu 320 €/t. Für 8 t liegen Wareneingänge vor.
3. Prüfen Sie die fehlenden 2 t im Wert von 640 € netto vor der Zahlungsfreigabe.

### Rechnungseingaenge

**Route:** `/einkauf/rechnungseingaenge` · **Modul:** `@/pages/einkauf/rechnungseingaenge-liste`

**Ziel:** Rechnungseingaenge in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rechnungseingaenge — Bedienoberfläche](img/einkauf__rechnungseingaenge.webp)


**Schritte:**

1. Sidebar oder Suche: **Rechnungseingaenge** öffnen (`/einkauf/rechnungseingaenge`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Rechnungseingaenge Liste

**Route:** `/einkauf/rechnungseingaenge-liste` · **Modul:** `@/pages/einkauf/rechnungseingaenge-liste`

**Ziel:** Rechnungseingaenge Liste in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rechnungseingaenge Liste — Bedienoberfläche](img/einkauf__rechnungseingaenge-liste.webp)


**Schritte:**

1. Sidebar oder Suche: **Rechnungseingaenge Liste** öffnen (`/einkauf/rechnungseingaenge-liste`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Eingangsrechnung prüfen

**Route:** `/einkauf/rechnungseingaenge/:id` · **Modul:** `@/pages/einkauf/rechnungseingang`

![Eingangsrechnung prüfen — Bedienoberfläche](img/einkauf__rechnungseingaenge__demo-1.webp)

1. Vergleichen Sie externe Rechnungsnummer, Lieferant und Positionen mit Bestellung und Wareneingang.
2. Synthetisches Beispiel: Berechnet sind 10 t zu 320 €/t. Für 8 t liegen Wareneingänge vor.
3. Prüfen Sie die fehlenden 2 t im Wert von 640 € netto vor der Zahlungsfreigabe.

### Rechnungseingang

**Route:** `/einkauf/rechnungseingang` · **Modul:** `@/pages/einkauf/rechnungseingang`

**Ziel:** Rechnungseingang in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rechnungseingang — Bedienoberfläche](img/einkauf__rechnungseingang.webp)


**Schritte:**

1. Sidebar oder Suche: **Rechnungseingang** öffnen (`/einkauf/rechnungseingang`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Neu

**Route:** `/einkauf/rechnungseingang/neu` · **Modul:** `@/pages/einkauf/rechnungseingang`

**Ziel:** Neu in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Neu — Bedienoberfläche](img/einkauf__rechnungseingang__neu.webp)


**Schritte:**

1. Sidebar oder Suche: **Neu** öffnen (`/einkauf/rechnungseingang/neu`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Reports

**Route:** `/einkauf/reports` · **Modul:** `@/pages/einkauf/reports`

**Ziel:** Reports in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Reports — Bedienoberfläche](img/einkauf__reports.webp)


**Schritte:**

1. Sidebar oder Suche: **Reports** öffnen (`/einkauf/reports`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Retouren

**Route:** `/einkauf/retouren` · **Modul:** `@/pages/einkauf/retouren`

**Ziel:** Retouren in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Retouren — Bedienoberfläche](img/einkauf__retouren.webp)


**Schritte:**

1. Sidebar oder Suche: **Retouren** öffnen (`/einkauf/retouren`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Retoure zum Wareneingang finden

**Route:** `/einkauf/retouren/:grId` · **Modul:** `@/pages/einkauf/retouren`

![Retoure zum Wareneingang finden — Bedienoberfläche](img/einkauf__retouren__demo-1.webp)

1. Prüfen Sie in der Retourenliste den Bezug zum Wareneingang und vergleichen Sie Artikel und Menge.
2. Synthetisches Beispiel: Von 20 Säcken zu 25 kg gehen 2 Säcke zurück.
3. Gleichen Sie 50 kg Rücksendung mit dem Rücksendebeleg ab. Prüfen Sie vor einer Neuerfassung auf vorhandene Retouren.

### Rfq Bids

**Route:** `/einkauf/rfq-bids` · **Modul:** `@/pages/einkauf/rfq-bids`

**Ziel:** Rfq Bids in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Rfq Bids — Bedienoberfläche](img/einkauf__rfq-bids.webp)


**Schritte:**

1. Sidebar oder Suche: **Rfq Bids** öffnen (`/einkauf/rfq-bids`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Angebote zu einer Anfrage vergleichen

**Route:** `/einkauf/rfq-bids/:rfqId` · **Modul:** `@/pages/einkauf/rfq-bids`

![Angebote zu einer Anfrage vergleichen — Bedienoberfläche](img/einkauf__rfq-bids__demo-1.webp)

1. Ordnen Sie die Angebote in der Liste derselben Anfrage zu. Prüfen Sie Lieferort und Preisbasis.
2. Synthetisches Beispiel: 310 €/t ab Werk plus 15 €/t Fracht ergeben 325 €/t frei Ziel.
3. Vergleichen Sie mit einem Frei-Haus-Angebot nur bei gleicher Ware, Menge und Lieferfrist.

### Service Entry Sheets

**Route:** `/einkauf/service-entry-sheets` · **Modul:** `@/pages/einkauf/service-entry-sheets`

**Ziel:** Service Entry Sheets in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Service Entry Sheets — Bedienoberfläche](img/einkauf__service-entry-sheets.webp)


**Schritte:**

1. Sidebar oder Suche: **Service Entry Sheets** öffnen (`/einkauf/service-entry-sheets`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Wareneingang

**Route:** `/einkauf/wareneingang` · **Modul:** `@/pages/einkauf/wareneingang`

**Ziel:** Wareneingang in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Wareneingang — Bedienoberfläche](img/einkauf__wareneingang.webp)


**Schritte:**

1. Sidebar oder Suche: **Wareneingang** öffnen (`/einkauf/wareneingang`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Wareneingang zur Bestellung finden

**Route:** `/einkauf/wareneingang/:poId` · **Modul:** `@/pages/einkauf/wareneingang`

![Wareneingang zur Bestellung finden — Bedienoberfläche](img/einkauf__wareneingang__demo-1.webp)

1. Prüfen Sie **Lieferant**, **Beleg-Nr.**, **Status** und **Referenz**. Verlassen Sie sich nicht auf eine Vorauswahl. Öffnen Sie die passenden Wareneingänge und vergleichen Sie die Positionen mit Bestellung und Lieferscheinen.
2. Synthetisches Beispiel: Zur Bestellung TEST-B-17 über 10 t liegen Eingänge über 6 t und 2 t vor.
3. Prüfen Sie die offenen 2 t gegen weitere Belege. Erfassen Sie die erwartete Restmenge erst bei tatsächlichem Eingang.

### Wareneingangsabgleich

**Route:** `/einkauf/wareneingangsabgleich` · **Modul:** `@/pages/einkauf/wareneingangsabgleich`

**Ziel:** Wareneingangsabgleich in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Wareneingangsabgleich — Bedienoberfläche](img/einkauf__wareneingangsabgleich.webp)


**Schritte:**

1. Sidebar oder Suche: **Wareneingangsabgleich** öffnen (`/einkauf/wareneingangsabgleich`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Warengruppen

**Route:** `/einkauf/warengruppen` · **Modul:** `@/pages/einkauf/warengruppen`

**Ziel:** Warengruppen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Warengruppen — Bedienoberfläche](img/einkauf__warengruppen.webp)


**Schritte:**

1. Sidebar oder Suche: **Warengruppen** öffnen (`/einkauf/warengruppen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Zahlungsbedingungen

**Route:** `/einkauf/zahlungsbedingungen` · **Modul:** `@/pages/einkauf/zahlungsbedingungen`

**Ziel:** Zahlungsbedingungen in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Zahlungsbedingungen — Bedienoberfläche](img/einkauf__zahlungsbedingungen.webp)


**Schritte:**

1. Sidebar oder Suche: **Zahlungsbedingungen** öffnen (`/einkauf/zahlungsbedingungen`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

### Inbox

**Route:** `/inbox` · **Modul:** `@/pages/inbox/index`

**Ziel:** Inbox in VALEO NeuroERP öffnen, Daten prüfen oder erfassen und das Ergebnis in Liste bzw. Folgebeleg kontrollieren.

![Inbox — Bedienoberfläche](img/inbox.webp)


**Schritte:**

1. Sidebar oder Suche: **Inbox** öffnen (`/inbox`).
2. Filter und Spalten nach Bedarf setzen; bei ListReport Zeilen per Doppelklick oder Aktion öffnen.
3. Bei Belegen: Kopfdaten prüfen, Positionen erfassen oder ändern, **Speichern** bzw. workflowgebundene Aktion (Freigabe, Folgebeleg) ausführen.
4. Ergebnis in Liste, Detailansicht oder Folgebeleg verifizieren; bei Fehlern Meldungstext und Status prüfen.

**Ergebnis:** Datensatz gespeichert, Liste aktualisiert oder Folgeprozess ausgelöst.

**Häufige Fehler:**

| Symptom | Ursache | Maßnahme |
|---------|---------|----------|
| Maske lädt nicht | Modul nicht freigeschaltet oder fehlende Berechtigung | Administrator: Modul/RBAC prüfen |
| Speichern fehlgeschlagen | Pflichtfeld, Status oder Validierung | Meldung lesen, Pflichtfelder ergänzen |
| Aktion ausgegraut | Workflow-Status oder Sperre | Vorbeleg freigeben oder Berechtigung klären |

## Quellen und Reverse-Pflege

- `packages/frontend-web/src/app/navigation/domains/*.tsx` — Sidebar-Navigation.
- `packages/frontend-web/src/app/routing/route-inventory.gen.json` — Routen-Inventar.
- `docs/MASKEN.md` — Layout-Standard (Gewohnheits-Prinzip).

Reverse-Pflege: Bei neuen Routen Generator `scripts/generate_benutzerhandbuch_full.py`
ausführen; `mkdocs.yml`, `index.md` und `generate_inapp_help_map.py` mitziehen.
