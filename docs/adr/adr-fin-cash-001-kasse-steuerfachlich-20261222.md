---
title: Steuerfachliche Architekturentscheidung Kassenmodul (ADR-FIN-CASH-001)
status: accepted
type: adr
owner: Claude Code
last_reviewed: 2026-12-22
---

# ADR-FIN-CASH-001 – Steuerfachliche Architekturentscheidung Kassenmodul

**Status:** Fachliche Entwicklungsvorgabe beschlossen (Nutzer, 22.12.2026); technische und steuerliche
Produktionsabnahme ausstehend.
**Datum:** 2026-12-22
**Ergänzt:** [Neuaufbau der Kasse](adr-kasse-neuaufbau-20261221.md) (K1–K6b). Entscheidung 18 dort wird für
Kartenzahlungen durch Abschnitt 3 ersetzt.

## Kontext

Die Kasse ist neu aufgebaut (K1–K6b) und laeuft gegen eine simulierte TSE. Fuer die Produktionsfreigabe legt der
Nutzer am 22.12.2026 die steuerfachlichen Vorgaben fest; diese ADR haelt sie fest und gleicht sie mit dem Code ab.

### Rechtsgrundlagen

§ 146 AO (Ordnungsvorschriften), § 146a AO (elektronische Aufzeichnungssysteme), § 146b AO (Kassen-Nachschau),
KassenSichV, GoBD (Nachvollziehbarkeit, Vollständigkeit, Unveränderbarkeit), DSFinV-K. Für den Weiterbetrieb bei
vorübergehendem TSE-Ausfall nennt die Vorgabe den aktualisierten Anwendungserlass zu § 146a AO vom 26.10.2026,
Abschnitt 1.14. Keine Rechtsberatung; die mandantenspezifische steuerfachliche Abnahme (ABN-01) bleibt Tor.

## Entscheidungen

### 1. TSE

- Herstellerunabhängige Schnittstelle für zertifizierte TSE; Hardware- und Cloud-TSE sind grundsätzlich
  integrierbar. Mehrere TSE-Anbieter sind Architekturvorgabe.
- **Eine interne Hash-Chain ersetzt keine TSE.**
- Verbindlich: zertifizierte TSE, eindeutige Transaktionsnummer, Absicherung aller relevanten Kassenvorgänge mit
  Beginn und Ende, Storno mit nachvollziehbarer Historie, DSFinV-K-Export, TSE-Datenexport, Dokumentation von
  TSE-Ausfällen, Überwachung der Zertifikatsgültigkeit. Unterstützung der Kassenmeldepflicht ist Produktvorgabe.
- **Ein TSE-pflichtiger Produktivbetrieb ohne eingerichtete TSE ist ausgeschlossen.** Ein ausdrücklich
  gekennzeichneter Test- und Demonstrationsbetrieb bleibt möglich.
- Ein tatsächlicher technischer Ausfall ist nicht dasselbe wie eine fehlende Integration: VALEO erkennt Ausfälle,
  dokumentiert sie, kennzeichnet sie sichtbar und gibt dem Anwender die Mittel zur schnellstmöglichen
  Wiederherstellung.

### 2. Bondrucker und Belegausgabe

- Ein physischer Thermobondrucker ist **kein** generelles Release-Gate.
- Release-Gate ist eine rechtskonforme Belegausgabe mit allen Pflichtangaben nach § 6 KassenSichV.
- Unterstützt werden ESC/POS, Standarddrucker, PDF und elektronische Belegbereitstellung. Elektronische Belege
  setzen die Zustimmung des Belegempfängers voraus.
- Druckfehler und Nachdrucke erzeugen keine zusätzliche Umsatzbuchung.

### 3. Geldtransit und Karte

- Geldbewegungen Kasse ↔ Bank werden zweistufig über ein Geldtransitkonto gebucht. **Fachliche Entscheidung ABN-01
  (23.12.2026):** eigenes Konto **Geldtransit Kasse/Bank, SKR03 1361 / SKR04 1461** (Kontenrolle
  `GELDTRANSIT_KASSE_BANK`); der allgemeine Geldtransit SKR03 1360 / SKR04 1460 bleibt für andere Zahlungswege
  (Zahlungslauf, Kartenverrechnung). Buchungsregeln: Kassenentnahme Transit an Kasse, Bankgutschrift Bank an
  Transit, Bankabhebung Transit an Bank, Kasseneinlage Kasse an Transit. Die Konten sind je Kasse konfigurierbar
  (`settings.konten`) und nicht in der Geschäftslogik verdrahtet; die Bestätigung gleicht das Konto aus, auf dem der
  Tagesabschluss gebucht hat. Produktiv erst nach Abgleich mit dem tatsächlichen Kontenplan des Mandanten.
- Geldtransitbuchungen sind erfolgsneutral und ohne Umsatzsteuer.
- Jeder Transitvorgang trägt eine eindeutige Referenz zur Abstimmung von Ausgangs- und Eingangsbuchung.
  Bankimporte werden idempotent verarbeitet. Offene Transitbeträge bleiben bis zur Abstimmung bestehen.
- **Kartenzahlungen laufen über separate Verrechnungskonten** und verändern den physischen Bargeldbestand nicht.
  Seit ABN-01 (23.12.2026, Entscheidung des Nutzers): Karte auf dem allgemeinen Geldtransit **SKR03 1360 / SKR04
  1460** bis zur Gutschrift des Acquirers, getrennt vom Bargeldtransit 1361/1461 (je Kasse überschreibbar). Vom 23.12.
  bis zur Umsetzung von ABN-01 stand die Karte auf 1361/1461, davor auf Geldtransit.

### 4. GoBD und Qualitätssicherung

- Gebuchte Vorgänge werden nicht gelöscht oder überschrieben; Korrektur nur über nachvollziehbare Gegenbuchung.
- Alle kritischen Geschäftsvorfälle sind durch automatisierte Integrations- und End-to-End-Tests abgesichert.
- Die vorhandene Fibu-Architektur wird wiederverwendet: keine parallelen Buchhaltungsmodelle, keine redundanten
  Buchungswege.

## Freigabeliste mit Iststand (main `0f4222ecb`, 22.12.2026)

Iststand aus dem Code gelesen; „erfüllt“ heißt hier nur: im Code vorhanden. Abgehakt wird ein Punkt erst mit
Nachweis (Test, Protokoll, Abnahme).

| ID | Kriterium | Iststand | Nächster Schritt |
|---|---|---|---|
| TSE-01 | Echte zertifizierte TSE angebunden | fiskaly SIGN DE v2 als Referenzprovider (#493), TEST/LIVE getrennt, Sandbox-Abnahme als Workflow `fiskaly-sandbox`; Swissbit im Code ([Provider](../architecture/pos-fiscalization-providers.md)). **23.12.2026: erster Lauf gegen die fiskaly-TEST-Umgebung** – Verkauf und Abbruch echt signiert; Zertifikatsformat (Base64-DER) und Exportzertifikate (`_X509.der`) an die echte API angepasst, danach alle vier Sandbox-Tests grün (technische Entwicklungsabnahme, keine Produktionsfreigabe) | Workflow-Lauf auf `main` nach Merge; LIVE-TSE nach Vertragsfreigabe |
| TSE-02 | Verkauf, Storno, Ein-/Auszahlung abgesichert | umgesetzt gegen Simulation: Verkauf (K1), Storno/Retoure mit eigener Signatur (K3), Anfangsbestand/Einlage/Entnahme (K4), Gutschein (K6a) | Nachweis mit echter TSE |
| TSE-03 | TSE-Ausfall und Wiederanlauf getestet | Ausfallzeitraum je Kasse, Bonvermerk, Tagesabschluss nennt Vorgänge ohne TSE (K5) | Test gegen echte TSE; Abgleich mit AEAO 1.14 |
| TSE-04 | DSFinV-K- und TSE-Export validiert | TSE-Export: anstoßen, abfragen, TAR-Struktur prüfen (`/pos/fiscalization/exports/{id}/pruefung`); **Eigener, anbieterneutraler DSFinV-K-Export 2.4** (23.12.2026, Entscheidung des Nutzers), geprüft gegen die amtliche `index.xml` von zwei unabhängigen Prüfstrecken; ein echter Kassentag auf dem Prüfstand besteht beide ([TSE-04](../specs/kasse/tse-04-dsfinvk-validierung.md)). Ein amtliches Prüfwerkzeug veröffentlicht die Finanzverwaltung nicht | Lauf mit Daten aus dem Betrieb; TSE-Zertifikat in `tse.csv` je Anbieter |
| – | Überwachung der Zertifikatsgültigkeit | `GET /pos/fiscalization/zertifikat`: Ablauf aus dem TSS-Zertifikat, Warnung 30 Tage vorher; abgelaufen = Ausfall (`E_CERTIFICATE_EXPIRED`) | Warnung in der Kasse und im Leitstand anzeigen |
| – | Kassenmeldepflicht (§ 146a Abs. 4 AO) | `GET /pos/fiscalization/kassenmeldung`: Datensatz (Unternehmen, Betriebsstätte, TSE, Kassensystem), fehlende Angaben, Frist ein Monat nach Anschaffung oder Außerbetriebnahme, Status; nur LIVE meldepflichtig (23.12.2026) | Übermittlung über ELSTER durch den Mandanten; Anzeige in der Kasse |
| – | Produktivbetrieb ohne TSE ausgeschlossen | in Produktion nur LIVE-TSE, Mock und Sandbox technisch gesperrt; Tag mit Test-TSE wird nie gebucht; Bon und Z-Bon tragen „TESTBELEG“, die Maske einen Hinweis (#493) | – |
| BON-01 | Beleg mit allen Pflichtangaben | Bondaten aus dem Server (K1); Test gegen den Katalog § 6 KassenSichV (`test_bon_traegt_alle_pflichtangaben_nach_paragraf_6_kassensichv`) | Abnahme mit echter TSE |
| BON-02 | Papier- oder Digitalbeleg | ESC/POS, Standarddrucker/PDF; E-Beleg per Mail nur mit angehakter Zustimmung, festgehalten mit Zeit, Kassierer und Message-ID (`POST /pos/verkauf/{id}/ebeleg`, `domain_pos.pos_ebelege`, unveränderlich; 23.12.2026) | – |
| BON-03 | Nachdruck ohne erneute Umsatzbuchung | Nachdruck mit Vermerk „Nachdruck“; Erlös bucht nur der Tagesabschluss (Kasse E7); Test: Nachdruck bucht nicht, signiert nicht neu, erzeugt kein Ereignis | – |
| BON-04 | Druck- und Übertragungsfehler getestet | Fehler am Bondrucker: Meldung, Gerät getrennt, Browserdruck als Ausweg, kein Serveraufruf; Nachdruck mit Vermerk, sonst unverändert (`bon-druck-fehler.test.ts`); Netzfehler beim Signieren: TSE-Ausfall bzw. Notbetrieb (K5) | Abnahme am echten Gerät |
| GT-01 | Geldtransit Kasse → Bank | **erledigt (23.12.):** je Einzahlung Transitreferenz `GT-…` an Bewegung und Buchungszeile; `GET /finance/geldtransit/offen` mit Vorschlägen aus dem Verwendungszweck; `POST /finance/geldtransit/{referenz}/bestaetigen` bucht Bank an Geldtransit | — |
| GT-02 | Geldtransit Bank → Kasse | **erledigt (23.12.):** Wechselgeld von der Bank je Vorgang Kasse an Geldtransit mit Referenz; Bankbelastung bucht Geldtransit an Bank | — |
| GT-03 | Keine Doppelbuchung beim Bankimport | **erledigt (23.12.):** eine Bankzeile bestätigt genau einmal (`uq_pos_transit_abgleich_zeile`, Zeile danach `MATCHED`); Abgleiche nur fortgeschrieben (Trigger) | — |
| GT-04 | Teilbeträge und Jahreswechsel | **erledigt (23.12.):** Teilbeträge bis zum offenen Betrag, Rest bleibt offen; Buchung zum Buchungstag der Bank, also über den Jahreswechsel in die Periode der Bank (Periodensperre greift) | — |
| FIBU-01 | SKR03 und SKR04 korrekt kontiert | Kontensätze SKR03/SKR04 der Kasse vorhanden; **Kontenplan von der Steuerberatung bestätigt (23.12.2026)** | — |
| FIBU-02 | Debitorenzahlung ohne doppelten Umsatz | an der Kasse nicht vorgesehen (Kauf auf Rechnung über Lieferschein, Kasse E8) | klären, ob Zahlungseingang auf offene Posten an der Kasse gefordert ist |
| FIBU-03 | Karte ohne Erhöhung des Bargeldbestands | Karte auf 1360/1460, Bargeldtransit auf 1361/1461 (ABN-01); kein Konto für zwei Kassenfunktionen (`pruefe_kassenkonten`); Bargeld unberührt | Ausgleich durch die Acquirer-Gutschrift im Bankabgleich (Gebühren getrennt) |
| GOBD-01 | Kassenabschluss und Stornoprotokoll | Tag nach Abschluss unveränderlich (Kasse E16); Storno mit eigener Signatur | Stornoprotokoll als Auswertung prüfen |
| GOBD-02 | Verfahrensdokumentation | Technisch vorbereitet: [Verfahrensdokumentation Kasse](../compliance/verfahrensdokumentation-kasse.md) 1.1.0 (25.12.2026): Verfahren, Daten, DSFinV-K 2.4 aus eigenen Kassendaten, Fehlerbehandlung, IKS, Datensicherung, Restore-Test, Verantwortlichkeiten, Änderungsprotokoll, Aufbewahrung je Dokumentart (§ 147 AO), Mandantendokumentation mit synthetischem Referenzwert je Angabe | Mandant trägt seine tatsächlichen Angaben ein (Abschnitt 7), Abnahme Steuerberatung; synthetische Testdaten sind keine Freigabe |
| ABN-01 | Mandantenspezifische steuerfachliche Abnahme | **Architektur fachlich freigegeben (23.12.):** Kontenrolle `GELDTRANSIT_KASSE_BANK` 1361/1461, Karte 1360/1460, konfigurierbar je Kasse; Transit-ID, automatischer Abgleich nur bei eindeutigem Treffer, Idempotenz, offene Posten über Monats- und Jahreswechsel, Teilbeträge und alte Beträge im Prüfkorb, Storno mit Gegenbuchung | Kontenplan von der Steuerberatung bestätigt (Nutzer 23.12.2026); offen bleibt die echte TSE (TSE-01 bis TSE-04) |

## Konsequenzen

- Workboard-Abschnitt `KASSE-FREIGABE-ADR-FIN-CASH-001` führt die Liste; der Fahrplan nennt sie als Tor (M3 für die
  Fibu-Punkte, M6 für TSE und Belegausgabe).
- Umsetzung in dieser Reihenfolge: FIBU-03 (Kartenverrechnung, erledigt), Zertifikatsüberwachung (erledigt), Kassenmeldepflicht (Datensatz erledigt),
  E-Bon mit Zustimmung (erledigt), Transitreferenz (GT-01 bis GT-03), Verfahrensdokumentation; danach die Tests BON-01, BON-03,
  BON-04 und GT-04. TSE-01 bis TSE-04 und ABN-01 brauchen eine echte TSE; der Kontenplan ist von der Steuerberatung bestätigt (23.12.2026), die Verfahrensdokumentation (GOBD-02) braucht noch die Angaben des Mandanten und ihre Abnahme.
