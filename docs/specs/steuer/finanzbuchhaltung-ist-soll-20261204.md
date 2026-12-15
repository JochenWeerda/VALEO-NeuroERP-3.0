---
title: Finanzbuchhaltung - Ist-Soll und Wellenplan D3-D7 (04.12.2026)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-04
---

# Finanzbuchhaltung - Ist-Soll und Wellenplan D3-D7

Anlass: Auftrag vom 04.12.2026 ("Finanzbuchhaltung, Kontenplan, Steuerautomatik und betriebswirtschaftliches
Reporting") auf Grundlage eines historischen L3-Kontenplans eines Landhandels. Diese Seite haelt fest, was es im
Repository gibt, was fehlt und in welcher Welle es kommt. Fortsetzung von `ist-soll-20261203.md` (Steuerfindung).

## Quellenlage

- **Originalfotos:** nicht im Arbeitsverzeichnis und nicht auf dem Rechner auffindbar.
- **Privates Paket** (ausserhalb des Repositorys, Stand 04.12.2026): **0 am Foto gepruefte Kontenzeilen**. Es enthaelt
  nur Fundstellen aus einem frueheren Chat (238 Namensfundstellen zu 222 Kontonummern, 9 Aktiva/Passiva-Paare,
  59 Berichtscodes, 18 Mehrfachnennungen, 1 abweichende Bezeichnung). Das Paket kennzeichnet sie selbst als nicht
  importierbar. Eine vollstaendige Extraktion wird hier **nicht** behauptet.
- **Das Repository ist oeffentlich.** Der betriebliche Kontenplan, historische Betraege, Bank- und
  Darlehensbezeichnungen und die Originale gehoeren nicht hinein - auch nicht in Fixtures oder Logs. Import nur als
  privater Probelauf aus einem Pfad ausserhalb des Repositorys; Tests mit neutralen Daten.
- Die historische Vorlage ist **keine steuerliche Freigabe fuer 2026**.

## Ist (wird weiterverwendet)

| Bereich | Bestand |
|---|---|
| Steuerfindung | `app/finance/steuerfindung/` - Kategorien, Engine, Saetze mit Freigabe, Partnerstatus mit Gueltigkeit, USt-IdNr.-Pruefung (VIES), Gutschrift/Widerspruch, Nachweise, **Zuordnungen** Kategorie -> Konten/Kennzahlen/DATEV-BU mit Freigabe (Waves A-D2) |
| Steuerschluessel | `domain_erp.tax_keys` als eine Quelle der Buchungssteuer (`app/finance/steuerschluessel.py`) |
| UStVA | `app/finance/ustva.py` (Vorberechnung aus Steuerschluesseln; Reverse Charge nur als Klaerung), Anmeldung und ELSTER-XML (`vat_return_export.py`, `app/elster`) |
| Journal/Hauptbuch | `domain_erp.journal_entries`/`journal_entry_lines` mit Hash-Kette, Periode, Status, Storno-Bezug; Kontosperre per Trigger |
| Kontenplan | `domain_erp.chart_of_accounts` je Mandant (Nummer, Name, Art, Kategorie, Elternkonto, Buchungssperre, DATEV-Automatikkonto) |
| Berichte | Bilanz, GuV, BWA, Drilldown, Export (`financial_reports.py`); Jahresabschluss, Ergebnisverwendung, Rueckverguetung, Geschaeftsjahr |
| DATEV | Buchungsstapel-Export (`app/finance/export_datev.py`, `datev_buchungssaetze.py`) |
| E-Bilanz/ELSTER | `ebilanz_elster.py` (Verfuegbarkeitspruefung, Uebermittlungsliste) |
| Perioden, OP | `accounting_periods`, `finance_period`, OP-Saldo, Skonto-Auszifferung, Mahnwesen, SEPA |

## Luecken und Welle

| Luecke | Welle |
|---|---|
| UStVA nach freigegebenen Zuordnungen mit doppelter Erfassung (Reverse Charge 46/47, 84/85 + 67; ig. Erwerb 89/93 + 61) | **D3a - erledigt in diesem Schritt** |
| Steuerjournal (Buchung -> Kennzahl -> Beleg) | **D3a - erledigt in diesem Schritt** |
| Anmeldung (Snapshot, Freigabe, ELSTER) aus dem Zuordnungsweg statt aus Steuerschluesseln; Umschaltung je Mandant erst nach Freigabe | D3b |
| DATEV: BU-Schluessel aus freigegebener Zuordnung, Schutz vor doppelter Steuer bei Automatikkonten, Doppelexport-Sperre, Abstimmung mit Hauptbuch | D3b |
| Zusammenfassende Meldung (je USt-IdNr., Meldeart, Berichtigung) | D3c |
| Widerspruch gegen Gutschrift -> Vorsteuerkorrektur im Zeitraum des Widerspruchs, Meldungskorrektur | D3d |
| § 24 UStG beim Einkauf (pauschalierender Landwirt) in Journal und Voranmeldung pruefen | D3d |
| Kontenplanversion je Mandant, Bilanz-/GuV-/Berichtscodes getrennt (Aktiva, Passiva, GuV), Gueltigkeit, Freigabe | D4 |
| Privater Kontenplan-Import (nur bildgepruefte Zeilen, idempotent, Belege nebeneinander, Konflikte offen; Vorschlag neben bestehender Zuordnung, Mandant waehlt) | D4 |
| Saldenabhaengiger Ausweis nur nach bestaetigter Berichtsregel; Summen- und Saldenliste mit Drilldown | D4 |
| Rohertrag, Warengruppenergebnis, Deckungsbeitraege, Niederlassungsvergleich (Vorzeichen der Formel erst bestaetigen) | D5 |
| Monats-/Jahresabschluss, Saldenvortrag, Anlagen, E-Bilanz-Mapping, Verfahrensdokumentation | D6 |
| KI-Vorschlaege (Kontierung, Anomalien, Erlaeuterung) - nur Vorschlaege, Buchung bleibt deterministisch | D7 |

## Regeln fuer alle Wellen

- Keine produktive Aktivierung ungepruefter Konten- und Buchungsregeln; Entwurf, synthetische Tests, Sperre.
- Keine erfundenen Kennzahlen, DATEV-BU-Schluessel oder Konten; Offenes bleibt offen und sichtbar.
- Historische Berichtscodes sind weder DATEV-BU noch UStVA-Kennzahl, ELSTER-Feld oder E-Bilanz-Element.
- Keine destruktiven Migrationen am Hauptbuch, keine stille Aenderung historischer Steuerzuordnungen.

## Offene fachliche Freigaben

- Steuerzuordnungen (SKR03-Vorlage) und DATEV-BU-Schluessel: Nutzer/Kanzlei.
- Bildgepruefte Kontenzeilen des historischen Kontenplans: Ersteller des privaten Pakets.
- Berichtsregel fuer Konten mit zwei Bilanzcodes, Vorzeichen der Rohertragsformel: Nutzer.
