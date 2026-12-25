---
title: Verfahrensdokumentation Kasse
type: reference
audience: [tenant-admin, betrieb, steuerberatung]
owner: Claude
status: entwurf
last_reviewed: 2026-12-25
version: 1.1.0
---

# Verfahrensdokumentation Kasse (Barverkauf)

Stand: 25.12.2026 · Grundlage: GoBD Rz. 151 ff., § 146a AO mit KassenSichV, AEAO zu § 146a (Fassung 26.10.2026),
§ 147 AO,
[ADR-FIN-CASH-001](../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md),
[Neuaufbau der Kasse](../adr/adr-kasse-neuaufbau-20261221.md),
[Provider](../architecture/pos-fiscalization-providers.md).

Dieses Dokument beschreibt das Verfahren, wie VALEO NeuroERP es umsetzt. Der Mandant ergänzt es um seine Angaben
(Abschnitt 7) und lässt es von seiner Steuerberatung abnehmen (ABN-01). Erst dann ist es seine
Verfahrensdokumentation. Es ersetzt keine steuerrechtliche Prüfung. Der Stand der Freigabe (GOBD-02) steht in
Abschnitt 8.

## 1. Allgemeine Beschreibung

- **Zweck:** Barverkauf im Landhandel. Erfasst werden Ware, Rücknahmen, Gutscheine, Einlagen und Entnahmen. Mit
  Karte bezahlt der Kunde am eigenständigen Terminal.
- **Abgrenzung:** Kauf auf Rechnung läuft über Lieferschein und Rechnung, nicht über die Kasse. Lohnleistungen und
  Agrarabrechnungen laufen ebenfalls nicht über die Kasse.
- **Aufzeichnungspflicht:** Jeder Vorgang wird einzeln, vollständig, richtig, zeitgerecht und geordnet aufgezeichnet
  (§ 146 Abs. 1 AO). Es gibt keine Summenerfassung.
- **Belegausgabe:** Zu jedem Vorgang gibt es einen Beleg nach § 6 KassenSichV: ESC/POS-Bondrucker, Standarddrucker
  oder PDF. Ein Bondrucker ist kein Freigabekriterium. Den E-Beleg per Mail gibt es nur mit Zustimmung des
  Empfängers (§ 6 Satz 2 KassenSichV): Die Kasse hakt sie ausdrücklich an, der Server hält Empfänger, Zeit, Kassierer
  und Message-ID unveränderlich fest (`domain_pos.pos_ebelege`).

## 2. Anwenderdokumentation

| Vorgang | Ablauf | Aufzeichnung |
|---|---|---|
| Kassentag öffnen | Anfangsbestand = gezählter Endbestand des Vortags; frei nur am ersten Tag | Kassenvorgang mit TSE-Transaktion |
| Verkauf | Die erste Position legt den Bon (DocFlow `pos_receipt`) mit Nummer an und startet die TSE-Transaktion. Preis, Steuer und Summen rechnet nur der Server | Bon, TSE-Signatur, Lagerabgang |
| Parken | Der Bon bleibt offen. Der Tagesabschluss sperrt, solange Bons offen sind | – |
| Abbruch | Wird signiert, Beleg `cancelled`, die Nummer bleibt | TSE-Abbruch |
| Storno, Rückgabe | Nur auf Grundlage des Originalbons, mit eigener Signatur. Auf die Karte geht höchstens zurück, was mit Karte bezahlt wurde | Rücknahmebeleg, Signatur |
| Gutschein | Nur Mehrzweckgutschein, eigener TSE-Vorgang. Einlösung als Zahlart mit Code | Gutscheinkonto wird nur fortgeschrieben |
| Einlage, Entnahme | Kassenvorgang mit eigener TSE-Transaktion, kein Umsatz. Entnahme zur Bank oder privat | Kassenbewegung |
| Nachdruck | Mit Vermerk „Nachdruck“. Bucht nichts; Erlös bucht nur der Tagesabschluss | – |
| Tagesabschluss | Der Kassierer zählt; den Sollbestand sieht er erst danach. Jede Differenz braucht eine Begründung. Danach DSFinV-K-Abschluss und Buchung. Der Tag ist danach unveränderlich | Z-Bon, Kassenabschluss, Buchung |
| Notbetrieb ohne Netz | Verkauf mit den zuletzt geladenen Preisen, Notbon im Browser. Er wird einmal nachgereicht; Abweichungen werden zum Klärfall | Notbon, Klärfall |
| TSE-Ausfall | Siehe Abschnitt 4 | Ausfallzeitraum |

Masken: Kasse (`/pos`), Kassentag, Klärfälle (`pos/klaerfaelle`), Kundenanzeige (`pos/customer-display`, nur
lesend).

## 3. Technische Systemdokumentation

- **TSE:** herstellerunabhängige Schnittstelle (`app/services/fiscalization`). Referenzprovider ist fiskaly SIGN DE v2
  (Cloud-TSE); Swissbit (Hardware) ist im Code. Die Umgebungen sind MOCK, TEST und LIVE. Im Produktivbetrieb ist nur
  LIVE zugelassen, technisch erzwungen. Belege aus MOCK oder TEST tragen „TESTBELEG“ und werden nie gebucht.
  Die Sandbox-Abnahme gegen fiskaly TEST ist bestanden: 4 von 4 Tests (Verkauf signiert und Testbeleg, Abbruch
  signiert, Zertifikat lesbar, TSE-Export als vollständiges TAR), Workflow `fiskaly-sandbox`, Lauf vom 24.12.2026.
  Das ist eine technische Entwicklungsabnahme, keine steuerrechtliche Produktionsfreigabe. Die Zugangsdaten stehen
  nur in Umgebungsvariablen und GitHub Secrets.
- **Datenhaltung** (PostgreSQL, mandantengetrennt durch Row Level Security):

  | Tabelle | Inhalt |
  |---|---|
  | `domain_docflow` Belege `pos_receipt`, `pos_storno`, `pos_retoure` | Bon mit Positionen und Zahlungen |
  | `domain_docflow.pos_fiscal_transactions` | TSE-Vorgang je Bon und Kassenvorgang: Signatur, Zähler, Zeiten, Umgebung, Ausfallgrund |
  | `domain_docflow.pos_fiscal_closings`, `pos_fiscal_exports` | Kassenabschluss (DSFinV-K), TSE-Exporte mit Prüfergebnis |
  | `domain_pos.pos_tagesabschluesse` | Kassentag: Bestand, Zählung, Differenz, Umsätze, Gutscheine |
  | `domain_pos.pos_kassenbewegungen` | Anfangsbestand, Einlage, Entnahme |
  | `domain_pos.pos_tse_ausfaelle` | Ausfallzeitraum je Kasse mit Grund und Zahl der Vorgänge |
  | `domain_pos.pos_gutscheine`, `pos_gutschein_bewegungen` | Gutschein und sein Konto |
  | `domain_pos.pos_klaerfaelle` | Klärfälle aus dem Notbetrieb |
  | `domain_pos.pos_ebelege` | Versandte E-Belege mit Zustimmung (Empfänger, Zeit, Kassierer, Message-ID) |

- **Unveränderbarkeit:** Abgeschlossene Tage, Gutscheinbewegungen und Klärfälle sind durch Trigger gegen Ändern und
  Löschen gesperrt (`pos_gutschein_fest`, `pos_klaerfall_fest`). Korrekturen laufen nur über neue Vorgänge
  (Storno, Rückgabe, Gegenbuchung). Gebuchtes wird nie umgeschrieben (GoBD Rz. 107 ff.).
- **Buchung** (Tagesabschluss, `app/services/pos_accounting_service.py`; ein Buchungsweg über den Fibu-Dienst):

  | Sachverhalt | SKR03 | SKR04 |
  |---|---|---|
  | Bargeld | 1000 Kasse | 1600 Kasse |
  | Kartenzahlung bis zur Gutschrift des Acquirers | 1360 Geldtransit | 1460 |
  | Bargeld zur Bank und von der Bank (erfolgsneutral, ohne USt; Kontenrolle GELDTRANSIT_KASSE_BANK) | 1361 Geldtransit Kasse/Bank | 1461 |
  | Gutscheine (Verkauf, Einlösung) | 1700 | je Kasse festzulegen |
  | Erlöse je Steuersatz | aus den Verkaufs-Steuerschlüsseln (z. B. 8300/8400) | ebenso |
  | Kassendifferenz | 2150 | je Kasse festzulegen |
  | Privatentnahme | 1800 | je Kasse festzulegen |

  Die Konten lassen sich je Kasse überschreiben (`settings.konten`) und sind mit der Buchhaltung abzustimmen.
- **Geldtransit:** Jede Bareinzahlung zur Bank und jedes Wechselgeld von der Bank erhält eine Transitreferenz
  (`GT-` und zehn Zeichen), die an der Kassenbewegung und an der Buchungszeile des Tagesabschlusses steht. Sie gehört in
  den Verwendungszweck bzw. auf den Einzahlungsbeleg. Die Fibu ordnet die Kontoauszugszeile in der Maske
  „Geldtransit Kasse/Bank“ (`finance/geldtransit`, Vorschläge aus dem Verwendungszweck) dem Vorgang zu; die Bestätigung bucht Bank gegen
  Geldtransit zum Buchungstag der Bank. Eine Bankzeile bestätigt genau einmal, Teilbeträge bleiben bis zum Ausgleich
  offen.
  „Automatisch abgleichen“ bestätigt nur eindeutige Treffer (Referenz im Verwendungszweck, Betrag = offener Betrag).
  Eine falsche Bestätigung wird mit Begründung storniert (Gegenbuchung; die Bankzeile wird wieder frei), nie gelöscht.
  Teilbestätigungen und Beträge, die fünf Tage ohne Bankbestätigung offen sind, legt das System als Befund in den
  Prüfkorb des Controllers.
- **Exporte:** Es gibt zwei getrennte Artefakte.
  - **DSFinV-K 2.4:** VALEO erzeugt den Export selbst und anbieterneutral aus den abgeschlossenen Kassentagen, mit
    jeder TSE: `GET /api/v1/pos/dsfinvk/export-datei?von=…&bis=…[&kasse=…]` (ZIP, höchstens ein Jahr). Vor der
    Auslieferung wird er gegen die amtliche Strukturbeschreibung 2.4 des BZSt geprüft
    (`config/dsfinvk/v2_4/`, Prüfsumme gesperrt); besteht er nicht, kommt eine Fehlermeldung statt einer Datei.
    Die TSE-Zertifikate stehen in `tse.csv`. Ohne Steuernummer des Mandanten wird kein Export ausgeliefert. Der Weg
    über einen Anbieter (`/pos/dsfinvk/export`) bleibt für TSE-Anbieter mit eigenem DSFinV-K-Produkt. Der Wechsel
    auf DSFinV-K 3.0 ist eine eigene, protokollierte Entscheidung und entsteht nicht durch ein Update des
    Prüfwerkzeugs ([TSE-04](../specs/kasse/tse-04-dsfinvk-validierung.md)).
  - **TSE-Export (TAR nach BSI TR-03153):** wird beim TSE-Anbieter angestoßen, abgefragt und auf Vollständigkeit
    geprüft (`/pos/fiscalization/exports`, `…/{id}/pruefung`). Er ist vom DSFinV-K-Export getrennt.

## 4. Fehlerbehandlung und Wiederanlauf

| Lage | Verfahren |
|---|---|
| TSE oder Netz antworten nicht | Verkauf und Rücknahme laufen weiter. Der Vorgang wird ohne Signatur als `AUSFALL` festgehalten, mit dem Bonvermerk „TSE ausgefallen“. Ein Ausfallzeitraum je Kasse beginnt (AEAO zu § 146a, 1.14) |
| Wiederanlauf | Die nächste gelungene Signatur beendet den Ausfallzeitraum. Ein im Ausfall begonnener Vorgang bleibt ohne Signatur; eine falsche Beginnzeit wäre schlechter |
| Netzfehler beim Senden | Die Wiederholung derselben Revision ist idempotent. Ein gespeicherter Vorgang wird ohne neuen Aufruf geliefert |
| Fehlende oder falsche Einrichtung (Zugang, Umgebung, Produktion ohne LIVE-TSE) | Das ist kein Ausfall: Der Vorgang wird abgewiesen |
| Zertifikat läuft ab | Warnung 30 Tage vorher (`/pos/fiscalization/zertifikat`). Ist es abgelaufen, gilt das als Ausfall |
| Einlage, Entnahme | Warten auf ihre Signatur; für sie gibt es keinen Ausfallbetrieb |
| Abbruch beim Bezahlen oder Abschluss | Ein erneuter Aufruf setzt fort, ohne zweite Signatur oder zweite Buchung |
| Druckfehler | Nachdruck mit Vermerk. Es entsteht keine neue Umsatzbuchung |

## 5. Internes Kontrollsystem

- Funktionstrennung über Rollen; Schreibwege der Kasse verlangen Verkaufsrechte. Identität kommt nur aus dem Token.
- Zählung vor Sollbestand. Jede Differenz braucht eine Begründung, auf eigenem Konto gebucht.
- Der Tagesabschluss sperrt bei offenen Bons, wartenden Notbons und offenen Rücknahmen.
- Klärfälle werden erledigt, nie geändert. Der Erledigungsvermerk hält fest, wer wann erledigt hat.
- Kartenverrechnungskonto und Geldtransit werden regelmäßig mit dem Kontoauszug abgestimmt; offene Beträge bleiben
  stehen, bis sie abgestimmt sind. Die Maske „Geldtransit Kasse/Bank“ zeigt jeden Vorgang mit
  Referenz; die Abgleiche werden nur fortgeschrieben.
- Automatisierte Tests in jeder Pipeline: Kassentag, Verkauf, Rücknahme, Gutschein, Notbetrieb, TSE-Vertrag,
  Kontentrennung, Geldtransit, DSFinV-K-Export. Die Sandbox-Abnahme gegen fiskaly TEST läuft wöchentlich aus GitHub
  Secrets; ohne Zugang wird sie als übersprungen ausgewiesen, nicht als bestanden. Nachweise: Abschnitt 8.

## 6. Betrieb, Datensicherung und Aufbewahrung

### 6.1 Datensicherung

| Was | Wie | Nachweis |
|---|---|---|
| PostgreSQL (führend, alle Kassendaten, TSE-Vorgänge, Abschlüsse, Exportprotokolle) | `pg_dump` im Custom-Format, verschlüsselt und zugriffsbeschränkt abgelegt, getrennt vom Produktivsystem | [Backup & Restore](../admin/backup-restore.md) |
| DMS (Belege, Dokumente) | Sicherung des Dokumentbestands | ebenda |
| Konfiguration | Compose, Umgebung; Secrets (TSE-Zugang) nur verschlüsselt und getrennt | ebenda |
| TSE-Daten | liegen zusätzlich beim TSE-Anbieter; der TSE-Export (TAR) wird mit den Daten aufbewahrt | Abschnitt 3 |

Rhythmus, Speicherort und Aufbewahrungsdauer der Sicherungen legt der Betreiber fest (Abschnitt 7.6). Die
Mandantentrennung bleibt in der Sicherung erhalten (Mandantenbezug je Datensatz).

### 6.2 Restore-Test

Eine Sicherung gilt erst als belastbar, wenn die Rücksicherung geprüft ist. Mindestens quartalsweise wird eine
Sicherung in eine getrennte Umgebung zurückgespielt und geprüft (`scripts/run_restore_drill.sh`; Protokoll unter
`docs/operations/drill-protocols/`, Prüfung `scripts/check_restore_drill_evidence.py`). Zu prüfen sind mindestens:
ein abgeschlossener Kassentag ist vollständig lesbar, der DSFinV-K-Export des Tages wird erzeugt und besteht die
Prüfung, die Unveränderbarkeits-Trigger sind aktiv. Ergebnis, Datum und Durchführende trägt der Betreiber in
Abschnitt 7.6 ein.

### 6.3 Verantwortlichkeiten

| Aufgabe | Verantwortlich |
|---|---|
| Verfahren und Software (dieses Dokument, Abschnitte 1–6) | Hersteller VALEO NeuroERP |
| Betrieb, Datensicherung, Restore-Test | Betreiber (Mandant oder beauftragter Dienstleister), Abschnitt 7.6 |
| Kassenführung, Tagesabschluss, Klärfälle | Mandant, Abschnitt 7.6 |
| Buchhaltung, Geldtransit, Abstimmung | Mandant, Abschnitt 7.6 |
| Meldung nach § 146a Abs. 4 AO | Mandant (VALEO stellt den Datensatz bereit, übermittelt nicht) |
| Abnahme der Verfahrensdokumentation | Steuerberatung des Mandanten, Abschnitt 7.7 |

### 6.4 Änderungsprotokoll

Änderungen am Verfahren werden versioniert festgehalten. Für die Software ist das die Versionsgeschichte dieses
Dokuments (Kopf: `version`, `last_reviewed`) und des Quellcodes. Für den Mandanten sind es die Einträge in
Abschnitt 7.8, etwa ein neues Kassengerät, eine neue TSE, geänderte Konten oder neue Verantwortliche. Ältere
Fassungen der Verfahrensdokumentation werden aufbewahrt (Abschnitt 6.5).

| Version | Datum | Änderung |
|---|---|---|
| 1.0.0 | 23.12.2026 | Erste Fassung |
| 1.1.0 | 25.12.2026 | DSFinV-K 2.4 aus eigenen Kassendaten, fiskaly-Sandbox bestanden, Betrieb und Aufbewahrung je Dokumentart, Mandantendokumentation strukturiert, Stand GOBD-02 |

### 6.5 Aufbewahrung je Dokumentart

§ 147 AO unterscheidet die Fristen nach der Art der Unterlage; eine pauschale Frist von zehn Jahren für alle
Unterlagen schreibt das Gesetz nicht vor. Die Frist beginnt mit dem Schluss des Kalenderjahres, in dem die letzte
Eintragung gemacht oder der Beleg entstanden ist (§ 147 Abs. 4 AO). Sie läuft nicht ab, solange die Unterlagen für
Steuern von Bedeutung sind, deren Festsetzungsfrist noch nicht abgelaufen ist (§ 147 Abs. 3 AO). Die Zuordnung im
Einzelfall bestätigt die Steuerberatung.

| Dokumentart in VALEO | Einordnung nach § 147 Abs. 1 AO | Frist (Abs. 3) |
|---|---|---|
| Einzelaufzeichnungen der Kasse, TSE-Vorgänge, Kassenabschlüsse, Journal, DSFinV-K- und TSE-Exporte | Aufzeichnungen (Nr. 1) | 10 Jahre |
| Diese Verfahrensdokumentation mit allen früheren Fassungen, Kassen- und TSE-Einrichtung, Kontenzuordnung | Arbeitsanweisungen und Organisationsunterlagen (Nr. 1) | 10 Jahre |
| Bons (auch als E-Beleg versandt), Storno- und Rücknahmebelege, Z-Bon, Einzahlungsbelege, Gutscheinbelege, Kontoauszugszeilen des Geldtransits | Buchungsbelege (Nr. 4) | 8 Jahre |
| Schriftverkehr mit Kunden und Lieferanten | Handels- und Geschäftsbriefe (Nr. 2, 3) | 6 Jahre |
| Zustimmungsnachweise zum E-Beleg, Klärfälle, Prüfkorb-Befunde, Restore-Protokolle | sonstige steuerlich bedeutsame Unterlagen (Nr. 5) | 6 Jahre |

Technisch bleibt in VALEO alles erhalten, was abgeschlossen ist: Löschen und Ändern ist gesperrt. Gelöscht wird erst
nach Ablauf der jeweiligen Frist, auf Entscheidung des Mandanten. Der Datenzugriff der Finanzverwaltung erfolgt über
den DSFinV-K- und den TSE-Export.

## 7. Mandantendokumentation (vom Mandanten auszufüllen und abzunehmen)

Je Mandant eine Fassung. Die Spalte „Quelle“ nennt, woher VALEO den Wert liest. „Referenzwert“ zeigt, was die
Schnittstelle mit den synthetischen Referenzdaten des Prüfstands liefert, als Ausfüllbeispiel (siehe Nachweise in
Abschnitt 8); er ist **kein** Wert eines Mandanten. Produktionswerte, die nur der Mandant kennt, bleiben offen, bis er
sie einträgt. Die Spalte „geprüft“ zeichnet die Steuerberatung bei der Abnahme ab.

### 7.1 Unternehmen und Betriebsstätte

| Angabe | Quelle | Referenzwert (synthetisch) | Wert des Mandanten | geprüft |
|---|---|---|---|---|
| Name des Unternehmens | Mandant (`domain_shared.tenants.name`) | Synthetik Landhandel eG | | |
| Steuernummer | Mandanteneinstellungen `steuernummer` | SYN-1 | | |
| Betriebsstätte (Straße, PLZ, Ort) | `settings.meldung.betriebsstaette`, sonst Mandantenanschrift | Hofweg 1, 26000 Probedorf | | |

### 7.2 Kassen und TSE (je Kasse eine Zeile)

| Angabe | Quelle | Referenzwert (synthetisch) | Wert des Mandanten | geprüft |
|---|---|---|---|---|
| Kassen-/TSS-ID, Client-ID | `GET /pos/fiscalization/config` (`cash_register_id`, `client_id`) | tss-1, client-1 | | |
| TSE-Anbieter und Art | `config.provider`; Art aus der Kassenmeldung | fiskaly, Cloud-TSE | | |
| Umgebung | `GET /pos/fiscalization/kassenmeldung` (`umgebung`) | TEST (nicht meldepflichtig) | LIVE | |
| Seriennummer der TSE | zuletzt signierter Vorgang, sonst Provider, sonst `settings.meldung.tse_seriennummer` | TSE-SN-1 | | |
| BSI-Zertifizierungs-ID der TSE | `settings.meldung.tse_bsi_zertifizierungs_id` oder Provider | BSI-K-TR-0000-2026 | | |
| Zertifikat gültig bis, Status | `GET /pos/fiscalization/zertifikat` (`gueltig_bis`, `status`, Warnung 30 Tage vorher) | aus der Sandbox lesbar (Test `test_zertifikat_ist_lesbar`) | | |
| Hersteller, Modell, Seriennummer des Kassensystems | `settings.meldung.hersteller`, `.modell`, `.seriennummer` | Synthetik GmbH, Kasse 1, K-1 | | |
| Software und Version | fest „VALEO NeuroERP“; `settings.meldung.softwareversion` | VALEO NeuroERP | | |
| Inbetriebnahme (Anschaffung), Außerbetriebnahme | `settings.meldung.anschaffung`, `.ausserbetriebnahme` | 01.12.2026, – | | |
| Kartenterminal und Acquirer | Mandant | – | | |

### 7.3 Meldung nach § 146a Abs. 4 AO

| Angabe | Quelle | Referenzwert (synthetisch) | Wert des Mandanten | geprüft |
|---|---|---|---|---|
| Status | `GET /pos/fiscalization/kassenmeldung` (`status`) | zu_melden (bei LIVE) | | |
| Anlass und Frist | ebenda (`anlass`, `frist`: ein Monat nach dem Anlass) | Anschaffung, 01.01.2027 | | |
| Fehlende Angaben | ebenda (`fehlende_angaben`) | keine | | |
| Tag der Meldung über ELSTER | `settings.meldung.gemeldet_am` | – | | |

### 7.4 Konten der Kasse

Vorgaben nach Kontenrahmen, je Kasse überschreibbar in `settings.konten` (Schlüssel `kasse`, `karte`, `bank`,
`paypal`, `forderungen`, `gutscheine`, `privat`, `differenz`). VALEO prüft die Wahl vor der ersten Buchung; zwei
Funktionen dürfen sich kein Konto teilen.

| Funktion (`settings.konten`) | Vorgabe SKR03 | Vorgabe SKR04 | Konto des Mandanten | geprüft |
|---|---|---|---|---|
| Kasse (`kasse`) | 1000 | 1600 | | |
| Kartenzahlung bis zur Gutschrift (`karte`) | 1360 | 1460 | | |
| Geldtransit Kasse/Bank (`bank`) | 1361 | 1461 | | |
| Gutscheine (`gutscheine`) | 1700 | je Kasse festlegen | | |
| Privatentnahme (`privat`) | 1800 | je Kasse festlegen | | |
| Kassendifferenz (`differenz`) | 2150 | je Kasse festlegen | | |
| Kontenrahmen des Mandanten | SKR03 oder SKR04 | | | |

Referenz: Der Test `test_eigenes_transitkonto_der_kasse_und_zweites_bankkonto` setzt `settings.konten.bank = 1362`
und bestätigt über ein zweites Bankkonto (1201).

### 7.5 Ablauf im Betrieb

| Angabe | Wert des Mandanten | geprüft |
|---|---|---|
| Wer öffnet und schließt den Kassentag, wer zählt | | |
| Wie oft und wie wird Bargeld zur Bank gebracht (Transitreferenz auf dem Einzahlungsbeleg) | | |
| Wer stimmt Geldtransit und Kartenverrechnung mit dem Kontoauszug ab, wie oft | | |
| Wer erledigt Klärfälle und Prüfkorb-Befunde | | |

### 7.6 Verantwortliche, Datensicherung, Restore-Test

| Angabe | Wert des Mandanten | geprüft |
|---|---|---|
| Verantwortlich Kasse | | |
| Verantwortlich Buchhaltung | | |
| Verantwortlich Administration und Betrieb (ggf. Dienstleister) | | |
| Rhythmus, Ort und Aufbewahrungsdauer der Datensicherung | | |
| Letzter Restore-Test (Datum, Ergebnis, Durchführende) | | |

### 7.7 Abnahme

| Angabe | Wert |
|---|---|
| Abnahme durch die Steuerberatung (Name, Datum) | |
| Abgenommene Fassung (Version dieses Dokuments) | |
| Vorbehalte | |

### 7.8 Änderungen beim Mandanten

| Datum | Änderung (Kasse, TSE, Konten, Verantwortliche, Ablauf) | Eingetragen von | geprüft |
|---|---|---|---|
| | | | |

## 8. Stand GOBD-02 und Nachweise

**Status: technisch vorbereitet.** Verfahren, Datenhaltung, Exporte, Fehlerbehandlung, internes Kontrollsystem,
Betrieb und Aufbewahrung sind beschrieben; die Mandantendokumentation ist zum Ausfüllen gegliedert. Die
synthetischen Referenzdaten belegen, dass die Schnittstellen die Angaben liefern. Sie sind **keine Freigabe**.

GOBD-02 gilt erst als erfüllt, wenn ein Mandant Abschnitt 7 vollständig mit seinen tatsächlichen Angaben ausgefüllt
hat und seine Steuerberatung die Fassung abgenommen hat (Abschnitt 7.7). Zur produktiven Nutzung gehören außerdem
eine LIVE-TSE und die Meldung nach § 146a Abs. 4 AO.

| Nachweis | Test | Was er belegt |
|---|---|---|
| Kassenmeldung | `tests/test_pos_kassenmeldung.py` | Datensatz, Pflichtangaben, Frist ein Monat nach dem Anlass, Status bis „gemeldet“, Außerbetriebnahme als eigene Meldung, MOCK/TEST nicht meldepflichtig, Angaben des Mandanten vor denen des Providers |
| DSFinV-K-Export | `tests/test_dsfinvk_export_db.py` | Ein echter Kassentag (Prüfstand) wird vollständig exportiert und besteht die Prüfung gegen die Strukturbeschreibung 2.4; ohne Steuernummer kein Export; Download über die Schnittstelle |
| TSE-Sandbox | `tests/test_fiskaly_sandbox.py` | 4/4 bestanden gegen fiskaly TEST (Lauf 24.12.2026): Signatur, Abbruch, Zertifikat, TSE-Export als TAR. Ohne Zugang übersprungen, nie als bestanden gewertet |
| Geldtransit | `tests/test_pos_geldtransit.py` | Transitreferenz, Buchung Bank an Geldtransit zum Buchungstag der Bank, genau eine Bestätigung je Bankzeile, Storno als Gegenbuchung, Prüfkorb nach fünf Tagen, eigenes Transitkonto je Kasse |
