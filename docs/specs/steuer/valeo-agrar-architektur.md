---
title: VALEO AGRAR - Architekturentscheidung D4b-D4d (Kontenrahmen, Bilanzausweis, Reporting-Engine, Rollenkatalog)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-05
---

# VALEO AGRAR – Architekturentscheidung D4b/D4c (Entwurf)
Stand: 2026-12-04. Grundlage: PR #284, Commit ff9376df40141f54dec54f96872483ebef36c64d.
## Referenzen (Architekturmuster, keine Codeübernahme)
- ERPNext: https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/doctype/account/chart_of_accounts/chart_of_accounts.py ; https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/doctype/account/account.json ; https://github.com/frappe/erpnext/blob/develop/erpnext/accounts/report/financial_statements.py
- Odoo: https://github.com/odoo/odoo/blob/20.0/addons/account/models/account_report.py ; https://www.odoo.com/documentation/18.0/applications/finance/accounting/reporting/customize.html
- Tryton: https://docs.tryton.org/latest/modules-account/index.html ; https://github.com/tryton/account/blob/develop/account.xml
- Dolibarr: https://github.com/Dolibarr/dolibarr/blob/develop/htdocs/product/card.php
- HGB §246: https://www.gesetze-im-internet.de/hgb/__246.html
## Entscheidung
Bestehende D4a-Komponenten app/finance/kontenplan_vorlage.py und kontenplan_vorlagen API/Migration wiederverwenden. Globaler, neutraler, versionierter Branchenrollen-Katalog (kein betrieblicher L3-Export, keine DATEV-Kontennummern als behaupteter Standard). Mandanten importieren/zuordnen explizit; Kanzleizuordnungen bleiben maßgebend. Kontenrahmen, Sachkonto, Kontierungsregel, Berichtsschema und steuerliche Zuordnung sind getrennte Konzepte. Ein Hauptbuch bleibt maßgeblich; keine zweite Buchungsengine.
## Inkremente
D4b: Bilanzregeln mit explizitem Ausweisverfahren je freigegebener Zuordnung: FIXED, SWITCH_ACCOUNT (nur sachlich zulässige Einzelkonten), GROSS_SUBLEDGER (zulässige rechtliche Ausweiseinheit, keine Sammelkontennettierung). Soll minus Haben als kanonisches Vorzeichen. Stichtag, Geschäftsjahr, Währung und Version explizit; Gegenkonten/Korrekturposten nicht pauschal umklassifizieren. Unklare Ausweise blockieren Abschlussfreigabe. Storno/Eröffnung/Jahresergebnis und Abstimmung auf Hauptbuch testen.
D4c: Berichtsschema mit stabiler ID, Typ, Version, Status, Gültigkeit; Zeilenhierarchie, Konten-/Rollen-/Dimensionsselektoren, Vorzeichenregeln, sichere deklarative Formeln (kein eval), zyklusfreie Abhängigkeiten, Doppelzählungsprüfung, Drilldown und reproduzierbare Berichtsläufe. HGB Bilanz/GuV, BWA, E-Bilanz und UStVA bleiben separate fachliche Schemata; vorhandene Steuerzuordnungen nicht ersetzen. Keine unbelegten L3-BWA-Codes oder E-Bilanz-Taxonomieelemente erzeugen.
D4d: Rollen-Katalog AGRAR mit Sparten Getreide, Ölsaaten, Futtermittel, Dünger, PSM, Saatgut, Betriebsmittel, Dienstleistungen, Logistik. Je Sparte Umsatz, Erlösschmälerung, Wareneinsatz, Bestand und direkte Kosten nach fachlicher Eignung. Dimensionen statt Kontenexplosion. Genossenschaftsprofil separat: Geschäftsguthaben, Rücklagen, Rückvergütungen und Ergebnisverwendung (fachliche/steuerliche Prüfung vor Freigabe). Artikelgruppen/Belegarten auf semantische Rollen und dann Mandantenkonto abbilden; fehlende oder mehrdeutige Zuordnung blockiert automatische Buchung.
## Abnahme
Keine Produktivdaten ändern. Keine Originalkonten aus L3 ins öffentliche Repo. Globaler Katalog nur lesbar für Mandanten; tenant-spezifische Zuordnungen mit RLS, zusammengesetzten Tenant-FKs und nicht überlappenden freigegebenen Gültigkeiten absichern. Änderungen historisieren, Freigabe mit Akteur und Begründung; veröffentlichte Version unveränderlich. Tests mit Nicht-Owner-RLS-Rolle, Cross-Tenant-FKs, Wiederholungsimport, konkurrierender Freigabe, fehlenden Zuordnungen, Vorzeichenwechsel, Debitor/Kreditor-Bruttoausweis, BWA-Formelzyklen, Doppelzählung, historische Reproduktion und SuSa-Abstimmung. Bestehende Finance-Berichte und Workboard vor Implementierung abgleichen; Architekturindex, RLS-Matrix, Tabellenkatalog und OpenAPI nach Schemaänderung regenerieren. CI/Sonar müssen grün sein. D4a zuerst mergen; danach Folgebranch auf main rebasen. Keine Behauptung einer GoBD-Zertifizierung.


## Umsetzungsstand (Claude Code, 05.12.2026)

Uebernommen aus PR #285 (ChatGPT, Entwurf). Abgleich mit dem Repository:

- **D4a** (PR #284): Branchenvorlage ohne Mandant (`kontenrahmen_vorlagen`), Uebernahme je Mandant mit Protokoll,
  versionierte `konto_berichtszuordnungen` mit Ausweisverfahren `ausweis` = `fest` (FIXED), `wechsel`
  (SWITCH_ACCOUNT), `personenkonten` (GROSS_SUBLEDGER).
- **D4b** (dieser Schritt): `app/finance/bilanzausweis.py` erweitert `app/finance/jahresabschluss.py` (dieselben
  Kontensalden und dasselbe Jahresergebnis, keine zweite Bilanzlogik). Vorzeichen Soll minus Haben; Aktivposten
  zeigen den Saldo, Passivposten den negierten Saldo. Fest: eine Seite, Gegensaldo bleibt (keine pauschale
  Umgliederung). Wechsel: Soll-Saldo aktiv, Haben-Saldo passiv, Null kein Ausweis. Personenkonten: je
  `journal_entry_lines.partner_konto` brutto, keine Nettosaldierung von Sammelkonten; Buchungen ohne Personenkonto sind
  Klaerung. Konten ohne freigegebene Zuordnung erscheinen unter `ohne_zuordnung` und sind Klaerung. Leseweg
  `GET /api/v1/financial-reports/balance-sheet/ausweis?period=` mit Anteilen je Konto und Personenkonto (Drilldown;
  Einzelbuchungen ueber den bestehenden Drilldown). Der Periodenabschluss zum Geschaeftsjahresende ist gesperrt,
  solange der Ausweis Klaerungen hat - auch mit `force`; Mandanten ohne freigegebene Berichtszuordnungen behalten den
  bisherigen Abschluss (Verhaeltnismaessigkeit).
- **Offen D4b:** Restlaufzeiten der Verbindlichkeiten, Waehrung je Ausweis, nicht ueberlappende freigegebene
  Gueltigkeiten als Datenbankregel, Tests mit Nicht-Owner-RLS-Rolle.
- **D4c/D4d:** folgen als eigene Schritte.

## AGRAR-Kontierung V1

Der globale Katalog trennt Spartendimension und Kontierungsrolle. Eine Finanzleitung kann je Mandant, Artikelgruppe, Belegart und Rolle eine datierte Zuordnung zu einem bebuchbaren Mandantenkonto freigeben. PostgreSQL schließt überlappende Zeiträume aus. Freigabedatum, Bearbeiter und Begründung bleiben erhalten. Für Änderungen wird ein neuer Zeitraum angelegt. Das Genossenschaftsprofil enthält Vorschläge für die fachliche Prüfung.

Die erste gültige Zuordnung aktiviert den AGRAR-Weg für die jeweilige Belegart ab ihrem Beginn. Bei abgelaufenen oder unvollständigen Regeln blockiert die Buchung. DocFlow-Verkaufsrechnungen verwenden die Rolle Umsatz. Einkaufsrechnungen erfordern genau eine passende Einkaufsrolle. Bewertete Lagerabgänge erfordern Bestand und Wareneinsatz derselben Sparte. Die bestehenden Dienste ermitteln weiterhin Steuerbeträge, Personenkonten, Bestandswerte und offene Posten. Eine Journalzeile verweist auf die unveränderliche Regel, die ihre Sparte und ihr Konto belegt. Verkaufsgutschriften verwenden Erlösschmälerung, Einkaufsgutschriften die ausdrücklich freigegebene Einkaufsrolle. Ein Storno übernimmt die Referenz. Auf gebuchten Zeilen sperrt die Datenbank spätere Änderungen des Regelbezugs. Die BWA kann nach einer Sparte ausgewertet werden.
