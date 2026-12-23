---
title: Verfahrensdokumentation Kasse
type: reference
audience: [tenant-admin, betrieb, steuerberatung]
owner: Claude
status: entwurf
last_reviewed: 2026-12-23
version: 1.0.0
---

# Verfahrensdokumentation Kasse (Barverkauf)

Stand: 23.12.2026 · Grundlage: GoBD Rz. 151 ff., § 146a AO mit KassenSichV, AEAO zu § 146a (Fassung 26.10.2026),
[ADR-FIN-CASH-001](../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md),
[Neuaufbau der Kasse](../adr/adr-kasse-neuaufbau-20261221.md),
[Provider](../architecture/pos-fiscalization-providers.md).

Dieses Dokument beschreibt das Verfahren, wie VALEO NeuroERP es umsetzt. Der Mandant ergänzt es um seine Angaben
(Abschnitt 7) und lässt es von seiner Steuerberatung abnehmen (ABN-01). Erst dann ist es seine
Verfahrensdokumentation. Es ersetzt keine steuerrechtliche Prüfung.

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
- **Exporte:** DSFinV-K über den Provider (`/pos/dsfinvk/export`). Der TSE-Export (TAR nach BSI TR-03153) wird
  angestoßen, abgefragt und auf Vollständigkeit geprüft (`/pos/fiscalization/exports`, `…/{id}/pruefung`). Die
  Validierung mit dem amtlichen Prüfwerkzeug ist offen (TSE-04).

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
  Kontentrennung, Geldtransit. Die Sandbox-Abnahme gegen fiskaly läuft wöchentlich, sobald der Zugang hinterlegt ist.

## 6. Aufbewahrung

Alle Aufzeichnungen und Exporte bleiben 10 Jahre im System (§ 147 AO). Löschen ist für abgeschlossene Vorgänge
technisch gesperrt. Der Datenzugriff der Finanzverwaltung erfolgt über den DSFinV-K- und den TSE-Export.

## 7. Angaben des Mandanten (auszufüllen)

| Angabe | Wert |
|---|---|
| Kassenstandorte und Kassen (Kennung, Seriennummer) | |
| TSE je Kasse (Anbieter, Seriennummer, Zertifikats-ID, Inbetriebnahme) | |
| Meldung nach § 146a Abs. 4 AO (Datum, Übermittlung) | Datensatz und Frist: `GET /pos/fiscalization/kassenmeldung`; Angaben in `settings.meldung`, Tag der Meldung als `gemeldet_am` |
| Kontenplan (SKR03/SKR04) und abweichende Kassenkonten | |
| Kartenterminal und Acquirer | |
| Verantwortliche (Kasse, Buchhaltung, Administration) | |
| Abnahme durch die Steuerberatung (Datum, Name) | |
