---
title: Z3 - Der Bankabgleich bucht
status: umgesetzt
stand: 2026-12-07
---

# Z3: Bankabgleich bucht (Zahlungsverkehr-Konsolidierung)

* **Ein Abgleichsweg:** `payment_matching._apply_bank_line_match` (Sperre je Mandant, Zeilen- und OP-Sperre,
  Idempotenz, Audit-Kette). Der zweite Weg `auto_matching /match/{line_id}/apply` markierte bisher nur die Zeile -
  OP und Fibu blieben unveraendert; er delegiert jetzt an denselben Weg.
* **Buchung im Abgleich:** Bankeingang auf Debitorenposten = Bank an Forderung; Bankausgang auf Kreditorenposten =
  Verbindlichkeit an Bank. Bankkonto aus dem Kontoauszug (`bank_statements.bank_account_id` bzw. IBAN), nie geraten.
  Buchung, OP-Ausgleich, Zeilenstatus und Audit in **einer** Transaktion - scheitert die Buchung (z. B. Periodensperre),
  wird nichts ausgeziffert.
* **Zahlungslauf bestaetigen:** `POST /finance/payment-runs/{id}/bank-confirm` ordnet die Bankbelastung dem
  ausgefuehrten Lauf zu und bucht Geldtransit an Bank - genau einmal, nur bei passender Summe; Lauf -> `confirmed`.
  Eine abgelehnte oder abweichende Ueberweisung bestaetigt nichts, Geldtransit bleibt offen (Klaerung).
* **Doppelter Kontoauszugsimport** war schon idempotent (`prepare_statement_import`).

Tests: `tests/test_bankabgleich_bucht.py` (Pruefstand, zurueckgerollt, ohne Stub). Die Integritaets- und Replay-Tests
mit committeten Daten ersetzen nur den Buchungsschritt durch einen protokollierenden Stub.
