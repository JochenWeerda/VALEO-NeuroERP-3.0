---
title: Zahlungsverkehr und Zahlungsbedingungen - Bestands- und Gap-Analyse
status: analyse
stand: 2026-12-07
---

# Zahlungsverkehr und Zahlungsbedingungen: Bestand, Luecken, Konsolidierungsplan

Architekturentscheidung 07.12.2026: den Zahlungsverkehr nicht isoliert neu bauen, sondern vorhandene VALEO-Teile
konsolidieren und etablierte Open-Source-Systeme als **Referenz** auswerten. Grundlage: Repository-Stand `main` nach
#311 plus die offenen PRs #310/#312 (Zahlungslauf-Altwege, Zahlungsbuchung), Schema des Pruefstands.

## 1. Bestand

### Tabellen (Pruefstand)

| Bereich | Tabellen | Befund |
|---|---|---|
| Eigene Bankkonten | `domain_erp.bank_accounts` (mit `gl_account_id`), `domain_ops.ops_bankkonten`, `domain_shared.hausbankenstamm` | **drei** Stammquellen fuer eigene Konten |
| Partner-Bankverbindung | `domain_crm.business_partners.iban/bic`, `domain_erp.business_partners.iban/bic`, `domain_shared.kunden_bankverbindungen`, `domain_shared.genossenschaft_mitglieder.iban` | keine kanonische Quelle, keine Gueltigkeit/Historie |
| SEPA-Mandate | `domain_finance.finance_sepa_mandate`, `domain_shared.sepa_mandates` | **zwei** Mandatsstaemme |
| Lastschrift | `domain_finance.finance_sepa_batches`, `domain_shared.direct_debit_items` | zwei Wege |
| Zahlungsbedingungen | `domain_shared.zahlungsbedingungen` (Skonto 1/2 mit Tagen), `domain_einkauf.lieferanten.zahlungsbedingungen/skonto_prozent`, Kreditoren `payment_terms_days/discount_days/discount_percent`, Belegbaustein `zahlung` | Vorlage vorhanden, aber mehrere Kopien; keine Historisierung am Beleg ausser Baustein |
| Offene Posten | `domain_erp.offene_posten` (inkl. `skonto_bis`, `skonto_prozent`) | zentral |
| Auszifferung | `domain_shared.op_auszifferungen` (mit `skonto_konto`), `domain_shared.fibu_zahlungsmeldungen` | zwei Protokolle |
| Bankabstimmung | `domain_erp.bank_statements`, `bank_statement_lines`, `bank_matches` | vorhanden, ohne Buchung |
| Zahlungslauf | `domain_erp.payment_runs`, `payment_run_items`, `payment_returns` | Vier-Augen-Freigabe vorhanden |
| Raten | `domain_finance.finance_ratenzahlungsplaene/-raten` | eigener Weg |
| Artikel | `domain_inventory.articles.skontofaehig` | Positionsbezug moeglich |

### Schreibwege auf `offene_posten`

21 Module schreiben offene Posten. **Mit** Hauptbuchbezug: Ausgangs-/Eingangsrechnung, Gutschriften, Self-Billing,
Agrarabrechnung, Zinsabrechnung, Zahlungseingang und Zahlungslauf (ab #312). **Ohne** Hauptbuchbuchung - OP aendert
sich, Fibu nicht:

* `op_skonto_auszifferung.py` (Skonto-Auszifferung)
* `fibu_zahlungsmeldungen.py` (Zahlungsmeldungen)
* `payment_matching.py` (Bank-Zuordnung)
* `dauerauftraege.py`, `strecke.py`, `credit_debit_memos.py`, `finance_dunning_service.py` (Gebuehren),
  `wf_trigger_service.py`

Das ist die Kernluecke: OP-Saldo und Personenkonto-Saldo laufen auseinander.

### Berechnungslogik

* Skonto: `finance_clearing_service.clearing_result`, `op_skonto_auszifferung`, `finance_sepa_service`
  (Lastschrift mit Skonto), `agents/workflows/skonto_optimizer.py` (KI-Vorschlag) - vier Rechenwege, teils `float`.
* SEPA-XML: `sepa_xml_generator.py` (pain.001.001.03, schemageprueft ab #310), `finance/export_sepa.py`
  (pain.001.001.03, zweiter Erzeuger), `finance_sepa_service.py` (Lastschrift, pain.008 nicht schemageprueft).
* Zahlungsbedingung -> Faelligkeit: `beleg_kopfauswahl.py` (Baustein `zahlung`), Kreditorenfelder, OP-Faelligkeit -
  ohne gemeinsamen Rechenkern.

## 2. Luecken (Gap)

| # | Luecke | Risiko | Schwere |
|---|---|---|---|
| G1 | Mehrere OP-Schreiber ohne Hauptbuchbuchung | Personenkonten/Bank falsch, GoBD | hoch |
| G2 | Zahlungslauf: die Empfaenger-IBAN kommt aus dem **Anlage-Request** (`PaymentItem.iban` -> `payment_run_items.iban`) und wird nicht gegen freigegebene Stammdaten geprueft; die Vier-Augen-Freigabe sieht den Inhalt, vergleicht ihn aber mit nichts | Zahlungsumleitung (Betrug) | hoch - **mit Z1 behoben (#315)** |
| G3 | Keine kanonische Partner-Bankverbindung, keine Gueltigkeit, kein Vier-Augen-Wechsel, keine erneute Freigabe bei IBAN-Aenderung | Betrug, Fehlzahlung | hoch - **mit Z1 behoben (#315)** |
| G4 | Zahlungsstatus vermischt (Auftrag = bezahlt) | Doppel-/Fehlbuchung bei Ablehnung | hoch - **mit #312 behoben** (Geldtransit) |
| G5 | Bankabstimmung bucht nicht; Bestaetigung des Zahlungsauftrags (Geldtransit an Bank) nicht angebunden | Geldtransit bleibt offen | mittel |
| G6 | Skonto ohne Steuerkorrektur (§ 17), ohne Positionsbezug, ohne ZM-Entgeltaenderung; mehrere Rechenwege, `float` | falsche UStVA/ZM | hoch - bis zur Loesung **Klaerung** (#312) |
| G7 | Zahlungsbedingungen ohne gemeinsamen Rechenkern (Monatsende, 15. Folgemonat, Saison, Ernte, Raten, Kontrakt) und ohne Historisierung | falsche Faelligkeit/Skontofrist | mittel |
| G8 | Doppelte Stammquellen (eigene Bank x3, Mandate x2, Lastschrift x2, SEPA-Erzeuger x2) | Inkonsistenz | mittel |
| G9 | Lastschrift (pain.008) ohne Schemapruefung; Ruecklastschrift ohne Buchung | Bankablehnung, falsche OP | mittel |
| G10 | Verrechnung Forderung/Verbindlichkeit (Landhandel: Ernte gegen Betriebsmittel) ohne Buchungsweg | manuelle Nebenrechnung | mittel |
| G11 | Ueberzahlung, Bankgebuehren, Sammelzahlung ueber mehrere Rechnungen ohne zentralen Weg | Restposten | mittel |

## 3. Open-Source-Referenzen (nur Konzepte - Lizenz)

VALEO steht unter **MIT**. Alle Referenzen sind **Copyleft**: ERPNext (GPL-3.0), OCA bank-payment und
account-reconcile (AGPL-3.0), alyf-de/banking (GPL-3.0). **Kein Code wird uebernommen** - nur Konzepte, Datenmodell-Ideen
und Testszenarien, in eigener Umsetzung (Clean-Room, mit Quellenangabe im Spezifikationstext).

| Thema | Referenz | Konzept fuer VALEO |
|---|---|---|
| Zahlungsbedingungen | ERPNext *Payment Terms Template* / *Payment Schedule* | Vorlage aus Zeilen (Anteil, Faelligkeitsbasis: Tage nach Rechnung / nach Monatsende / Monate nach Monatsende, Skontoart, -satz, -frist); bei Rechnungsfreigabe als **Zahlungsplan am Beleg** festgeschrieben |
| Zahlungszuordnung | ERPNext *Payment Entry* | eine Zahlung -> mehrere Rechnungen (Zuordnungsbetraege), Abzuege (Skonto, Ausbuchung) als eigene Zeilen, nicht zugeordneter Rest = Ueberzahlung |
| Zahlungslauf-Status | OCA `account_payment_order` | Status Entwurf -> bestaetigt -> Datei erzeugt -> uebermittelt -> erledigt; Buchung beim Uebermitteln auf ein **Transferkonto** (= Geldtransit), Abgleich mit dem Kontoauszug |
| Zahlungsarten, Mandate | OCA `account_payment_mode`, `account_banking_mandate` | Zahlungsart je Partner/Beleg; Mandat mit Status, Erst-/Folgelastschrift, Gueltigkeit |
| Bankabstimmung | OCA `account-reconcile` | regelbasierte Abstimmung (Referenz, Betrag, Partner, Toleranz/Skonto), Massenabgleich |
| Deutsches Banking | alyf-de/banking | Kontoauszugsimport, Zuordnung mit Skontoerkennung |

## 4. Zielbild und Konsolidierungsplan

**Eine Payment Engine** (`app/finance/zahlungsbuchung.py` als Kern): Zahlungsauftrag, Bankbewegung und Auszifferung
getrennt, alle Wege ueber denselben Buchungs- und Auszifferungsdienst, idempotent und atomar (Hauptbuch, Personenkonto,
OP, Steuerjournal in einer Transaktion).

| Schritt | Inhalt | Abhaengigkeit |
|---|---|---|
| Z1 | **Bankverbindung kanonisch**: eine Tabelle Partner-Bankverbindung (mehrere, bevorzugt, gueltig von/bis, Kontoinhaber, Waehrung, Mandant); Wechsel nur mit Vier-Augen-Freigabe und Protokoll; Zahlungslauf liest die IBAN **aus dem Stamm**, IBAN-Aenderung = erneute Freigabe (behebt G2/G3) | - |
| Z2 | **OP-Schreiber ohne Buchung** auf die Payment Engine umstellen oder als Klaerung sperren (G1): Skonto-Auszifferung, Zahlungsmeldungen, Bank-Zuordnung zuerst | Z1 fuer Bank |
| Z3 | **Bankabstimmung bucht**: Kontoauszugszeile -> Zuordnung -> Buchung (Zahlungseingang Bank an Forderung; Zahlungsauftrag Geldtransit an Bank); doppelter Import idempotent (G5) | #312 |
| Z4 | **Zahlungsbedingungen-Kern**: Vorlage (mehrstufiges Skonto, Monatsende, 15. Folgemonat, Saison, Ernte, Raten, Anzahlung/Schluss, Kontrakt, nicht skontierbare Positionen), Zahlungsplan bei Freigabe historisiert, Stammaenderung wirkt nie rueckwirkend (G7) | - |
| Z5 | **Skonto** aus dem Zahlungsplan: Frist nach tatsaechlichem Zahlungstag, positionsbezogen (`skontofaehig`), gemischte Saetze, Steuerkorrektur aus der festgehaltenen Steuerentscheidung, ZM-Entgeltaenderung ueber `entgeltaenderung_erfassen`; gewaehrte/erhaltene Skonti; Skontokonten je Steuerfall als freigegebene Zuordnung (G6) | Z4, Kanzleifreigabe |
| Z6 | **Lastschrift/Ruecklastschrift** auf einen Mandatsstamm, pain.008 gegen ISO-20022-Schema, Ruecklastschrift bucht und eroeffnet den OP (G9) | Z1 |
| Z7 | **Verrechnung, Ueberzahlung, Gebuehren, Sammelzahlung** als Buchungsarten der Engine (G10/G11) | Z3 |
| Z8 | **Doppelte Staemme abbauen** (eigene Bank, Mandate, SEPA-Erzeuger) - additive Migration, Altbestand lesend bis zur Ablösung (G8) | Z1, Z6 |

Durchgaengig: `Decimal` statt `float`; keine destruktive Aenderung gebuchter Saetze; Referenzvalidatoren (ISO 20022 fuer
pain.001/pain.008/camt).

## 5. Tests (Pflicht je Schritt)

Echte Integrationstests in zurueckgerollten Pruefstand-Transaktionen (Stubs nur dort, wo committete Daten die Atomaritaet
pruefen - nie als Ersatz fuer die Buchungspruefung; Nachweis seit #312: `test_zahlungslauf_fibu_atomar.py`):
doppelter Kontoauszugsimport, doppelte Ausfuehrung, Teilzahlung, Sammelzahlung, Skonto mit gemischten Saetzen,
abgelaufene Skontofrist, geaenderte Bankverbindung, abgelehnte Ueberweisung, Ruecklastschrift, Periodensperre,
Mandantentrennung, Zahlung mit ZM-Entgeltaenderung.

## 6. Stand und Reihenfolge

Erledigt: Z1 (#315), Zahlungsstatus/Geldtransit und Zahlungsbuchung (#312), ISO-20022-Pruefung pain.001 (#310).

Z1 (Betrugsrisiko G2/G3) zuerst, dann Z3 (Bankabstimmung schliesst den Geldtransit), danach Z2, Z4/Z5 (mit
Kanzleifreigabe der Skontokonten), Z6-Z8.
